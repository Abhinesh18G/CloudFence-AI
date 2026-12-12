"""
CloudFence UNKNOWN-state recovery validation
============================================

Runs four recovery scenarios over independent temporary databases:
1. Lost response, resource exists -> reconciliation confirms; retry is blocked.
2. Lost response, resource absent -> reconciliation marks FAILED; fresh retry succeeds.
3. Lookup unavailable -> stays UNKNOWN; retry is blocked; later reconciliation confirms.
4. Simulated crash with PENDING transaction and no cloud resource -> recovery marks
   UNKNOWN, reconciliation marks FAILED.

Run from project root:
    python -m experiments.unknown_recovery_validation

Uses existing CloudFence modules and MockCloud. Does not modify existing source files.
"""

from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from backend import transaction_ledger as ledger
from backend.digest_generator import fingerprint
from backend.mock_cloud import MockCloud
from backend.proxy import CloudFenceProxy
from database import database


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
TRIALS_PER_SCENARIO = 20


def make_request(request_id: str, project_id: str) -> dict:
    return {
        "operation": "create_storage_bucket",
        "request_id": request_id,
        "timestamp": "2026-12-12T09:00:00Z",
        "account_id": "acc-001",
        "project_id": project_id,
        "resource_type": "Storage Bucket",
        "region": "Mumbai",
    }


def run_lost_response_confirmed(trial: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="cf_recovery_confirmed_") as folder:
        db_path = str(Path(folder) / "test.db")
        cloud = MockCloud()
        proxy = CloudFenceProxy(db_path=db_path, cloud=cloud)
        agent = f"recovery-confirm-agent-{trial}"
        request = make_request(f"LOST-{trial}", f"confirmed-project-{trial}")

        cloud.fail_mode = "lose_response"
        token = proxy.authorize(agent, request)
        first = proxy.execute(agent, request, token, proxy.get_epoch(agent))
        cloud.fail_mode = None

        reconcile_result = proxy.reconcile(first["tx_id"])

        retry_request = dict(request, request_id=f"RETRY-{trial}")
        retry_token = proxy.authorize(agent, retry_request)
        retry = proxy.execute(agent, retry_request, retry_token, proxy.get_epoch(agent))

        stats = proxy.stats()
        passed = (
            first.get("tx_status") == "UNKNOWN"
            and reconcile_result.get("result") == "CONFIRMED"
            and retry.get("decision") == "BLOCKED_DUPLICATE"
            and stats["cloud_resources"] == 1
            and stats["confirmed"] == 1
        )
        return {
            "scenario": "lost response; cloud resource exists",
            "trial": trial,
            "initial_status": first.get("tx_status"),
            "reconciliation": reconcile_result.get("result"),
            "retry_decision": retry.get("decision"),
            "resources": stats["cloud_resources"],
            "confirmed": stats["confirmed"],
            "pass": passed,
        }


def run_lost_response_absent(trial: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="cf_recovery_absent_") as folder:
        db_path = str(Path(folder) / "test.db")
        cloud = MockCloud()
        proxy = CloudFenceProxy(db_path=db_path, cloud=cloud)
        agent = f"recovery-absent-agent-{trial}"
        request = make_request(f"ABSENT-{trial}", f"absent-project-{trial}")

        cloud.fail_mode = "lose_response"
        token = proxy.authorize(agent, request)
        first = proxy.execute(agent, request, token, proxy.get_epoch(agent))
        cloud.fail_mode = None

        # Simulate a cloud lookup showing that the operation never took effect.
        conn = database.get_connection(db_path)
        try:
            conn.execute(
                "DELETE FROM mock_cloud_resources WHERE tx_ref=?",
                (first["tx_ref"],),
            )
        finally:
            conn.close()

        reconcile_result = proxy.reconcile(first["tx_id"])

        retry_request = dict(request, request_id=f"RETRY-ABSENT-{trial}")
        retry_token = proxy.authorize(agent, retry_request)
        retry = proxy.execute(
            agent, retry_request, retry_token, proxy.get_epoch(agent)
        )

        stats = proxy.stats()
        passed = (
            first.get("tx_status") == "UNKNOWN"
            and reconcile_result.get("result") == "FAILED"
            and retry.get("final_decision") == "EXECUTED"
            and stats["cloud_resources"] == 1
            and stats["confirmed"] == 1
        )
        return {
            "scenario": "lost response; cloud resource absent",
            "trial": trial,
            "initial_status": first.get("tx_status"),
            "reconciliation": reconcile_result.get("result"),
            "retry_final_decision": retry.get("final_decision"),
            "resources": stats["cloud_resources"],
            "confirmed": stats["confirmed"],
            "pass": passed,
        }


def run_lookup_unavailable_then_recovers(trial: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="cf_recovery_lookup_down_") as folder:
        db_path = str(Path(folder) / "test.db")
        cloud = MockCloud()
        proxy = CloudFenceProxy(db_path=db_path, cloud=cloud)
        agent = f"recovery-lookup-agent-{trial}"
        request = make_request(f"LOOKUP-{trial}", f"lookup-project-{trial}")

        cloud.fail_mode = "lose_response"
        token = proxy.authorize(agent, request)
        first = proxy.execute(agent, request, token, proxy.get_epoch(agent))
        cloud.fail_mode = None

        cloud.lookup_down = True
        unavailable = proxy.reconcile(first["tx_id"])

        retry_request = dict(request, request_id=f"RETRY-LOOKUP-{trial}")
        retry_token = proxy.authorize(agent, retry_request)
        retry = proxy.execute(
            agent, retry_request, retry_token, proxy.get_epoch(agent)
        )

        cloud.lookup_down = False
        recovered = proxy.reconcile(first["tx_id"])
        stats = proxy.stats()

        passed = (
            first.get("tx_status") == "UNKNOWN"
            and unavailable.get("result") == "STILL_UNKNOWN"
            and retry.get("decision") == "BLOCKED_UNKNOWN_OUTCOME"
            and recovered.get("result") == "CONFIRMED"
            and stats["cloud_resources"] == 1
            and stats["confirmed"] == 1
        )
        return {
            "scenario": "lookup unavailable, then restored",
            "trial": trial,
            "first_reconciliation": unavailable.get("result"),
            "retry_decision": retry.get("decision"),
            "later_reconciliation": recovered.get("result"),
            "resources": stats["cloud_resources"],
            "confirmed": stats["confirmed"],
            "pass": passed,
        }


def run_crash_pending_no_cloud_effect(trial: int) -> dict:
    with tempfile.TemporaryDirectory(prefix="cf_recovery_crash_") as folder:
        db_path = str(Path(folder) / "test.db")
        cloud = MockCloud()
        proxy = CloudFenceProxy(db_path=db_path, cloud=cloud)
        agent = f"recovery-crash-agent-{trial}"
        request = make_request(f"CRASH-{trial}", f"crash-project-{trial}")

        token = proxy.authorize(agent, request)
        canon = fingerprint(request)
        conn = database.get_connection(db_path)
        try:
            reserved = ledger.verify_and_reserve(
                conn,
                agent,
                request["request_id"],
                canon,
                canon["digest"],
                token,
                proxy.get_epoch(agent),
            )
            if not reserved.get("accepted"):
                raise RuntimeError(f"Could not reserve test transaction: {reserved}")
            ledger.transition(conn, reserved["tx_id"], "PENDING", "NEW")
        finally:
            conn.close()

        recovery = proxy.recover(older_than_seconds=0)
        stats = proxy.stats()

        reconciled = recovery.get("reconciled", [])
        result = reconciled[0].get("result") if reconciled else None
        passed = (
            recovery.get("marked_unknown") == [reserved["tx_id"]]
            and result == "FAILED"
            and stats["unknown"] == 0
            and stats["failed"] == 1
            and stats["cloud_resources"] == 0
        )
        return {
            "scenario": "crash after reservation; no cloud effect",
            "trial": trial,
            "marked_unknown": recovery.get("marked_unknown"),
            "reconciliation": result,
            "failed": stats["failed"],
            "resources": stats["cloud_resources"],
            "pass": passed,
        }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    runners = (
        run_lost_response_confirmed,
        run_lost_response_absent,
        run_lookup_unavailable_then_recovers,
        run_crash_pending_no_cloud_effect,
    )

    all_results = []
    summaries = []
    for runner in runners:
        results = [runner(i) for i in range(1, TRIALS_PER_SCENARIO + 1)]
        all_results.extend(results)
        summaries.append({
            "scenario": results[0]["scenario"],
            "trials": len(results),
            "passed": sum(1 for item in results if item["pass"]),
            "failed": sum(1 for item in results if not item["pass"]),
            "resources_created_total": sum(item["resources"] for item in results),
        })

    overall_pass = all(item["pass"] for item in all_results)
    report = {
        "title": "CloudFence UNKNOWN-State Recovery Validation",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "trials_per_scenario": TRIALS_PER_SCENARIO,
        "overall_pass": overall_pass,
        "summaries": summaries,
        "trial_results": all_results,
        "limitations": [
            "Uses temporary SQLite databases and the project's MockCloud.",
            "The absent-resource case deliberately deletes the mock resource to simulate a negative lookup.",
            "The crash case simulates a persisted PENDING ledger entry without invoking a real process crash.",
            "This validates prototype recovery logic, not the consistency or availability of a real cloud provider's lookup API.",
        ],
    }

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS_DIR / f"unknown_recovery_validation_{stamp}.json"
    md_path = RESULTS_DIR / f"unknown_recovery_validation_{stamp}.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# CloudFence UNKNOWN-State Recovery Validation",
        "",
        f"- Generated (UTC): {report['generated_at_utc']}",
        f"- Trials per scenario: {TRIALS_PER_SCENARIO}",
        "",
        "| Scenario | Passed | Failed | Resources created |",
        "|---|---:|---:|---:|",
    ]
    for summary in summaries:
        lines.append(
            f"| {summary['scenario']} | {summary['passed']}/{summary['trials']} "
            f"| {summary['failed']} | {summary['resources_created_total']} |"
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

    print("\nUNKNOWN-STATE RECOVERY VALIDATION")
    print(f"{'Scenario':48} {'Passed':>8} {'Failed':>8} {'Resources':>10}")
    for summary in summaries:
        print(
            f"{summary['scenario'][:48]:48} "
            f"{summary['passed']}/{summary['trials']:<6} "
            f"{summary['failed']:>8} "
            f"{summary['resources_created_total']:>10}"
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
