"""
CloudFence authorization security validation
============================================

Repeatedly validates seven authorization failure/replay cases:
1. Reuse of a consumed token.
2. Token used by a different agent.
3. Token used with a different semantic digest.
4. Forged token signature.
5. Missing token.
6. Unknown token nonce.
7. Unused token invalidated by an epoch restore.

Each case runs in an independent temporary SQLite database for 20 trials.
The experiment checks the rejection reason and verifies that the rejected
attempt does not create an additional mock-cloud resource.

Run from project root:
    python -m experiments.authorization_security_validation

This uses existing CloudFence modules and does not modify source files.
"""

from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from backend.mock_cloud import MockCloud
from backend.proxy import CloudFenceProxy


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
TRIALS_PER_CASE = 20


def make_request(request_id: str, project_id: str = "auth-project-A") -> dict:
    return {
        "operation": "create_storage_bucket",
        "request_id": request_id,
        "timestamp": "2026-12-12T09:00:00Z",
        "account_id": "acc-001",
        "project_id": project_id,
        "resource_type": "Storage Bucket",
        "region": "Mumbai",
    }


def isolated_proxy(folder: str) -> tuple[CloudFenceProxy, MockCloud]:
    db_path = str(Path(folder) / "auth_test.db")
    cloud = MockCloud()
    return CloudFenceProxy(db_path=db_path, cloud=cloud), cloud


def run_case(case_name: str, trial: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="cf_auth_security_") as folder:
        proxy, _cloud = isolated_proxy(folder)
        agent = f"auth-agent-{case_name}-{trial}"
        request = make_request(f"{case_name}-{trial}")
        expected_reason = ""
        resources_before_rejected_call = 0

        if case_name == "consumed_token_replay":
            token = proxy.authorize(agent, request)
            first = proxy.execute(agent, request, token, proxy.get_epoch(agent))
            if first.get("final_decision") != "EXECUTED":
                raise RuntimeError(f"Initial setup execution failed: {first}")
            resources_before_rejected_call = proxy.stats()["cloud_resources"]
            result = proxy.execute(agent, request, token, proxy.get_epoch(agent))
            expected_reason = "AUTH_CONSUMED"

        elif case_name == "wrong_agent":
            token = proxy.authorize(agent, request)
            resources_before_rejected_call = proxy.stats()["cloud_resources"]
            result = proxy.execute(
                f"other-{agent}", request, token,
                proxy.get_epoch(f"other-{agent}")
            )
            expected_reason = "AUTH_AGENT_MISMATCH"

        elif case_name == "wrong_digest":
            token = proxy.authorize(agent, request)
            other_request = make_request(
                f"other-{case_name}-{trial}", project_id="different-project"
            )
            resources_before_rejected_call = proxy.stats()["cloud_resources"]
            result = proxy.execute(
                agent, other_request, token, proxy.get_epoch(agent)
            )
            expected_reason = "AUTH_DIGEST_MISMATCH"

        elif case_name == "forged_signature":
            token = proxy.authorize(agent, request)
            token["signature"] = "0" * 64
            resources_before_rejected_call = proxy.stats()["cloud_resources"]
            result = proxy.execute(
                agent, request, token, proxy.get_epoch(agent)
            )
            expected_reason = "AUTH_INVALID_SIGNATURE"

        elif case_name == "missing_token":
            resources_before_rejected_call = proxy.stats()["cloud_resources"]
            result = proxy.execute(
                agent, request, None, proxy.get_epoch(agent)
            )
            expected_reason = "AUTH_MISSING"

        elif case_name == "unknown_nonce":
            unknown_token = {"nonce": "nonce-that-was-never-issued", "signature": "x"}
            resources_before_rejected_call = proxy.stats()["cloud_resources"]
            result = proxy.execute(
                agent, request, unknown_token, proxy.get_epoch(agent)
            )
            expected_reason = "AUTH_UNKNOWN"

        elif case_name == "stale_epoch_token":
            token = proxy.authorize(agent, request)
            proxy.restore_agent(agent, "authorization security test restore")
            resources_before_rejected_call = proxy.stats()["cloud_resources"]
            result = proxy.execute(
                agent, request, token, proxy.get_epoch(agent)
            )
            expected_reason = "AUTH_EPOCH_MISMATCH"

        else:
            raise ValueError(f"Unknown test case: {case_name}")

        resources_after = proxy.stats()["cloud_resources"]
        actual_reason = result.get("reason")
        passed = (
            result.get("decision") == "REJECTED_AUTH"
            and actual_reason == expected_reason
            and resources_after == resources_before_rejected_call
        )

        return {
            "case": case_name,
            "trial": trial,
            "decision": result.get("decision"),
            "expected_reason": expected_reason,
            "actual_reason": actual_reason,
            "resources_before_rejected_call": resources_before_rejected_call,
            "resources_after_rejected_call": resources_after,
            "pass": passed,
        }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    cases = (
        "consumed_token_replay",
        "wrong_agent",
        "wrong_digest",
        "forged_signature",
        "missing_token",
        "unknown_nonce",
        "stale_epoch_token",
    )

    all_results = []
    summaries = []

    for case in cases:
        results = [
            run_case(case, trial)
            for trial in range(1, TRIALS_PER_CASE + 1)
        ]
        all_results.extend(results)
        summaries.append({
            "case": case,
            "expected_reason": results[0]["expected_reason"],
            "trials": len(results),
            "passed": sum(1 for item in results if item["pass"]),
            "failed": sum(1 for item in results if not item["pass"]),
        })

    overall_pass = all(item["pass"] for item in all_results)
    report = {
        "title": "CloudFence Authorization Security Validation",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "trials_per_case": TRIALS_PER_CASE,
        "overall_pass": overall_pass,
        "summaries": summaries,
        "trial_results": all_results,
        "limitations": [
            "Uses the existing authorization implementation and temporary SQLite databases.",
            "Uses the project's MockCloud; no real cloud provider is contacted.",
            "Validates the listed token misuse cases, not a formal cryptographic audit.",
            "The HMAC secret is taken from the current process environment; secret values are not written to the report.",
        ],
    }

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS_DIR / f"authorization_security_{stamp}.json"
    md_path = RESULTS_DIR / f"authorization_security_{stamp}.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# CloudFence Authorization Security Validation",
        "",
        f"- Generated (UTC): {report['generated_at_utc']}",
        f"- Trials per case: {TRIALS_PER_CASE}",
        "",
        "| Authorization test | Expected rejection | Passed | Failed |",
        "|---|---|---:|---:|",
    ]
    for summary in summaries:
        lines.append(
            f"| {summary['case']} | `{summary['expected_reason']}` "
            f"| {summary['passed']}/{summary['trials']} | {summary['failed']} |"
        )
    lines += [
        "",
        f"**Overall: {'PASS' if overall_pass else 'FAIL'}**",
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- {item}" for item in report["limitations"])
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print("\nAUTHORIZATION SECURITY VALIDATION")
    print(f"{'Test case':28} {'Expected reason':25} {'Passed':>8} {'Failed':>8}")
    for summary in summaries:
        print(
            f"{summary['case'][:28]:28} "
            f"{summary['expected_reason'][:25]:25} "
            f"{summary['passed']}/{summary['trials']:<6} "
            f"{summary['failed']:>8}"
        )

    print(f"\nOverall: {'PASS' if overall_pass else 'FAIL'}")
    if not overall_pass:
        print("\nFailed trial details:")
        for item in all_results:
            if not item["pass"]:
                print(json.dumps(item, indent=2))
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")


if __name__ == "__main__":
    main()
