"""
CloudFence semantic identity and scope validation
=================================================

Validates:
1. Normalized aliases + changed transient fields -> same semantic operation.
2. Changed effect-bearing field -> different semantic operation.
3. Same semantic operation under different agents -> separate agent-scoped operations.
4. Unknown request fields -> rejected as ambiguous.

Run from project root:
    python -m experiments.semantic_identity_validation

Uses temporary SQLite databases and the existing CloudFence implementation.
Does not modify existing source files or experiment results.
"""

from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from backend.mock_cloud import MockCloud
from backend.proxy import CloudFenceProxy
from database import database


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def bucket_request(
    request_id: str,
    project_id: str = "project-alpha",
    region: str = "Mumbai",
    resource_type: str = "Storage Bucket",
    timestamp: str = "2026-12-12T09:00:00Z",
) -> dict:
    return {
        "operation": "create_storage_bucket",
        "request_id": request_id,
        "timestamp": timestamp,
        "account_id": "acc-001",
        "project_id": project_id,
        "resource_type": resource_type,
        "region": region,
    }


def authorize_and_execute(proxy: CloudFenceProxy, agent_id: str, request: dict) -> dict:
    token = proxy.authorize(agent_id, request)
    return proxy.execute(agent_id, request, token, proxy.get_epoch(agent_id))


def resource_count(db_path: str) -> int:
    conn = database.get_connection(db_path)
    try:
        return MockCloud.count_all(conn)
    finally:
        conn.close()


def run() -> dict:
    with tempfile.TemporaryDirectory(prefix="cloudfence_semantic_") as temp_dir:
        db_path = str(Path(temp_dir) / "semantic_validation.db")
        database.init_db(db_path)
        proxy = CloudFenceProxy(db_path=db_path, cloud=MockCloud())

        # Case 1: same effect, different aliases and transient metadata.
        agent = "normalization-agent"
        original = bucket_request("REQ-ORIGINAL")
        first = authorize_and_execute(proxy, agent, original)

        proxy.restore_agent(agent, "normalization replay test")
        alias_retry = bucket_request(
            "REQ-ALIAS",
            region="ap-south-1",
            resource_type="bucket",
            timestamp="2026-12-12T10:30:00Z",
        )
        normalized_retry = authorize_and_execute(proxy, agent, alias_retry)

        # Case 2: changed project ID is an effect-bearing change.
        changed_project_agent = "changed-project-agent"
        project_a = bucket_request("REQ-PROJECT-A", project_id="project-A")
        project_b = bucket_request("REQ-PROJECT-B", project_id="project-B")
        project_first = authorize_and_execute(proxy, changed_project_agent, project_a)
        project_second = authorize_and_execute(proxy, changed_project_agent, project_b)

        # Case 3: the same semantic effect under two different agent identities.
        cross_agent_request = bucket_request("REQ-CROSS-AGENT")
        agent_one = authorize_and_execute(proxy, "agent-one", cross_agent_request)
        agent_two = authorize_and_execute(proxy, "agent-two", cross_agent_request)

        # Case 4: an unregistered field is ambiguous and must be rejected.
        invalid_request = bucket_request("REQ-UNKNOWN-FIELD")
        invalid_request["unregistered_parameter"] = "must-not-be-ignored"
        invalid = proxy.execute(
            "invalid-field-agent",
            invalid_request,
            token=None,
            agent_epoch=proxy.get_epoch("invalid-field-agent"),
        )

        results = {
            "normalization_equivalence": {
                "first_decision": first.get("final_decision"),
                "retry_decision": normalized_retry.get("decision"),
                "same_digest": first.get("digest") == normalized_retry.get("digest"),
                "expected": "first EXECUTED; retry BLOCKED_DUPLICATE; same_digest true",
                "pass": (
                    first.get("final_decision") == "EXECUTED"
                    and normalized_retry.get("decision") == "BLOCKED_DUPLICATE"
                    and first.get("digest") == normalized_retry.get("digest")
                ),
            },
            "effect_field_difference": {
                "first_decision": project_first.get("final_decision"),
                "second_decision": project_second.get("final_decision"),
                "different_digests": project_first.get("digest") != project_second.get("digest"),
                "expected": "both EXECUTED; different digests",
                "pass": (
                    project_first.get("final_decision") == "EXECUTED"
                    and project_second.get("final_decision") == "EXECUTED"
                    and project_first.get("digest") != project_second.get("digest")
                ),
            },
            "cross_agent_scope": {
                "agent_one_decision": agent_one.get("final_decision"),
                "agent_two_decision": agent_two.get("final_decision"),
                "same_digest": agent_one.get("digest") == agent_two.get("digest"),
                "expected": "both EXECUTED; same digest; separate agent-scoped ledger entries",
                "pass": (
                    agent_one.get("final_decision") == "EXECUTED"
                    and agent_two.get("final_decision") == "EXECUTED"
                    and agent_one.get("digest") == agent_two.get("digest")
                ),
            },
            "unknown_field_rejection": {
                "decision": invalid.get("decision"),
                "reason": invalid.get("reason"),
                "expected": "REJECTED_INVALID with UNKNOWN_FIELDS",
                "pass": (
                    invalid.get("decision") == "REJECTED_INVALID"
                    and "UNKNOWN_FIELDS" in invalid.get("reason", "")
                ),
            },
            "total_mock_resources": resource_count(db_path),
        }

    results["all_tests_passed"] = all(
        results[name]["pass"]
        for name in (
            "normalization_equivalence",
            "effect_field_difference",
            "cross_agent_scope",
            "unknown_field_rejection",
        )
    )
    return results


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    result = run()
    report = {
        "title": "CloudFence Semantic Identity and Scope Validation",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": result,
        "scope_note": (
            "This is a deterministic validation of the current prototype using "
            "temporary SQLite and MockCloud; it is not a real cloud-provider test."
        ),
    }

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS / f"semantic_identity_{stamp}.json"
    md_path = RESULTS / f"semantic_identity_{stamp}.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# CloudFence Semantic Identity and Scope Validation",
        "",
        f"- Generated (UTC): {report['generated_at_utc']}",
        "",
        "| Test | Result |",
        "|---|---|",
    ]
    for key, label in (
        ("normalization_equivalence", "Normalization equivalence"),
        ("effect_field_difference", "Changed effect-bearing field"),
        ("cross_agent_scope", "Cross-agent scope"),
        ("unknown_field_rejection", "Unknown-field rejection"),
    ):
        lines.append(f"| {label} | {'PASS' if result[key]['pass'] else 'FAIL'} |")

    lines += [
        "",
        f"**Overall:** {'PASS' if result['all_tests_passed'] else 'FAIL'}",
        "",
        f"**Mock resources created:** {result['total_mock_resources']}",
        "",
        "## Detailed results",
        "",
        "```json",
        json.dumps(result, indent=2),
        "```",
        "",
        "## Scope",
        "",
        report["scope_note"],
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print("\nSEMANTIC IDENTITY VALIDATION")
    for key in (
        "normalization_equivalence",
        "effect_field_difference",
        "cross_agent_scope",
        "unknown_field_rejection",
    ):
        item = result[key]
        print(f"{'PASS' if item['pass'] else 'FAIL'}: {key}")
        for field, value in item.items():
            if field not in ("expected", "pass"):
                print(f"    {field}: {value}")
    print(f"\nMock resources created: {result['total_mock_resources']}")
    print(f"Overall: {'PASS' if result['all_tests_passed'] else 'FAIL'}")
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")


if __name__ == "__main__":
    main()
