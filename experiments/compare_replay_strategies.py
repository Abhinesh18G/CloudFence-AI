"""
CloudFence comparative replay experiment
========================================

Compares three mock execution policies:
1. Request-ID deduplication
2. Provider-style idempotency keys
3. CloudFence semantic digest + transaction ledger

This is a research prototype experiment, not a test of a real cloud provider.
It uses the project's existing SQLite schema, MockCloud, and CloudFenceProxy.

Run from the project root:
    python experiments/compare_replay_strategies.py

The script creates a timestamped JSON and Markdown report in results/.
It does not modify existing source files or the existing experiment runner.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from backend.mock_cloud import MockCloud
from backend.proxy import CloudFenceProxy
from database import database


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TRIALS = 100


class IdempotencyConflict(Exception):
    """The same provider idempotency key was reused for a different payload."""


def make_request(index: int, suffix: str, project: str | None = None) -> dict:
    return {
        "operation": "create_storage_bucket",
        "request_id": f"{suffix}-{index}",
        "timestamp": "2026-12-12T09:00:00Z",
        "account_id": "acc-001",
        "project_id": project or f"project-{index}",
        "resource_type": "Storage Bucket",
        "region": "Mumbai",
    }


def resource_count(db_path: str) -> int:
    conn = database.get_connection(db_path)
    try:
        return MockCloud.count_all(conn)
    finally:
        conn.close()


def create_direct(cloud: MockCloud, db_path: str, request: dict) -> str:
    """Call the deliberately non-idempotent mock provider directly."""
    conn = database.get_connection(db_path)
    try:
        return cloud.create(
            conn,
            {
                "account_id": request["account_id"],
                "project_id": request["project_id"],
                "resource_type": "storage_bucket",
                "region": "ap-south-1",
            },
            tx_ref=None,
            request_id=request["request_id"],
        )
    finally:
        conn.close()


def run_request_id_policy(db_path: str, pairs: list[tuple[dict, dict]]) -> dict:
    """A simple client-side dedup table keyed only by request_id."""
    database.init_db(db_path)
    cloud = MockCloud()
    seen_request_ids: set[str] = set()
    executed = 0
    blocked = 0

    for first, retry in pairs:
        for request in (first, retry):
            if request["request_id"] in seen_request_ids:
                blocked += 1
                continue
            seen_request_ids.add(request["request_id"])
            create_direct(cloud, db_path, request)
            executed += 1

    return {
        "executed_calls": executed,
        "blocked_calls": blocked,
        "conflicts": 0,
        "resources_created": resource_count(db_path),
    }


def run_idempotency_key_policy(
    db_path: str,
    pairs: list[tuple[dict, dict]],
    keys: list[tuple[str, str]],
) -> dict:
    """
    Model a provider that stores key -> (payload, original resource ID).
    Reusing a key with the same payload returns the original result.
    Reusing a key with a different payload returns a conflict.
    """
    database.init_db(db_path)
    cloud = MockCloud()
    key_records: dict[str, tuple[str, str]] = {}
    executed = 0
    deduplicated = 0
    conflicts = 0

    for (first, retry), (first_key, retry_key) in zip(pairs, keys):
        for request, key in ((first, first_key), (retry, retry_key)):
            payload = json.dumps(
                {
                    "account_id": request["account_id"],
                    "project_id": request["project_id"],
                    "resource_type": "storage_bucket",
                    "region": "ap-south-1",
                },
                sort_keys=True,
                separators=(",", ":"),
            )

            if key in key_records:
                original_payload, _original_resource_id = key_records[key]
                if original_payload != payload:
                    conflicts += 1
                else:
                    deduplicated += 1
                continue

            resource_id = create_direct(cloud, db_path, request)
            key_records[key] = (payload, resource_id)
            executed += 1

    return {
        "executed_calls": executed,
        "blocked_calls": deduplicated,
        "conflicts": conflicts,
        "resources_created": resource_count(db_path),
    }


def run_cloudfence_policy(db_path: str, pairs: list[tuple[dict, dict]]) -> dict:
    """Restore the agent epoch, then retry with a fresh authorization and changed request ID."""
    proxy = CloudFenceProxy(db_path=db_path, cloud=MockCloud())
    executed = 0
    blocked = 0
    rejected = 0

    for index, (first, retry) in enumerate(pairs):
        agent_id = f"comparison-agent-{index}"

        token1 = proxy.authorize(agent_id, first)
        result1 = proxy.execute(agent_id, first, token1, proxy.get_epoch(agent_id))
        if result1.get("final_decision") == "EXECUTED":
            executed += 1
        else:
            rejected += 1

        # Simulate a checkpoint restore. The agent is brought to the new
        # authoritative epoch before obtaining a fresh authorization. This
        # deliberately isolates semantic duplicate detection from stale-token
        # and stale-epoch rejection.
        proxy.restore_agent(agent_id, "comparative experiment restore")
        retry_epoch = proxy.get_epoch(agent_id)
        token2 = proxy.authorize(agent_id, retry)
        result2 = proxy.execute(agent_id, retry, token2, retry_epoch)

        if result2.get("decision") in ("BLOCKED_DUPLICATE", "BLOCKED_UNKNOWN_OUTCOME"):
            blocked += 1
        elif result2.get("final_decision") == "EXECUTED":
            executed += 1
        else:
            rejected += 1

    return {
        "executed_calls": executed,
        "blocked_calls": blocked,
        "conflicts": 0,
        "rejected_calls": rejected,
        "resources_created": resource_count(db_path),
    }


def run_scenario(name: str, key_mode: str, different_payload: bool = False) -> dict:
    """
    key_mode:
      preserved  -> same idempotency key on retry
      regenerated -> a new idempotency key on retry
    """
    pairs: list[tuple[dict, dict]] = []
    keys: list[tuple[str, str]] = []

    for i in range(TRIALS):
        first = make_request(i, "request-A")
        retry = make_request(i, "request-B")

        if different_payload:
            retry["project_id"] = f"changed-project-{i}"

        pairs.append((first, retry))
        first_key = f"stable-key-{i}"
        retry_key = first_key if key_mode == "preserved" else f"new-key-{i}"
        keys.append((first_key, retry_key))

    with tempfile.TemporaryDirectory(prefix="cloudfence_comparison_") as temp_dir:
        request_id_result = run_request_id_policy(
            str(Path(temp_dir) / "request_id.db"), pairs
        )
        idempotency_result = run_idempotency_key_policy(
            str(Path(temp_dir) / "idempotency.db"), pairs, keys
        )
        cloudfence_result = run_cloudfence_policy(
            str(Path(temp_dir) / "cloudfence.db"), pairs
        )

    return {
        "scenario": name,
        "trials": TRIALS,
        "request_id_dedup": request_id_result,
        "stable_idempotency_key": idempotency_result,
        "cloudfence": cloudfence_result,
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)

    scenarios = [
        run_scenario(
            "Same operation, different request IDs, idempotency key preserved",
            "preserved",
        ),
        run_scenario(
            "Same operation after restore, idempotency key regenerated",
            "regenerated",
        ),
        run_scenario(
            "Different operation payload, same idempotency key",
            "preserved",
            different_payload=True,
        ),
    ]

    report = {
        "title": "CloudFence Comparative Replay Strategy Experiment",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "trials_per_scenario": TRIALS,
        "environment": {
            "database": "SQLite temporary databases",
            "cloud": "Project MockCloud (not a real cloud provider)",
            "cloudfence": "Existing CloudFenceProxy and transaction ledger",
        },
        "scenarios": scenarios,
        "interpretation": [
            "A preserved idempotency key should prevent a duplicate in the modeled provider.",
            "A regenerated idempotency key does not identify the earlier request in a key-only provider.",
            "CloudFence compares canonical effect fields and scopes its digest uniqueness by agent_id.",
            "A reused idempotency key with a different payload is modeled as a provider conflict.",
            "The experiment measures resource creation in a mock provider, not real cloud behavior.",
        ],
    }

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS / f"replay_comparison_{stamp}.json"
    md_path = RESULTS / f"replay_comparison_{stamp}.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# CloudFence Comparative Replay Strategy Experiment",
        "",
        f"- Generated (UTC): {report['generated_at_utc']}",
        f"- Trials per scenario: {TRIALS}",
        "- Provider: project MockCloud (SQLite simulation)",
        "",
        "| Scenario | Request-ID resources | Stable-key resources | CloudFence resources |",
        "|---|---:|---:|---:|",
    ]

    for scenario in scenarios:
        lines.append(
            "| {scenario} | {rid} | {idem} | {cf} |".format(
                scenario=scenario["scenario"],
                rid=scenario["request_id_dedup"]["resources_created"],
                idem=scenario["stable_idempotency_key"]["resources_created"],
                cf=scenario["cloudfence"]["resources_created"],
            )
        )

    lines += [
        "",
        "## Detailed results",
        "",
    ]

    for scenario in scenarios:
        lines += [
            f"### {scenario['scenario']}",
            "",
            "```json",
            json.dumps(
                {
                    "request_id_dedup": scenario["request_id_dedup"],
                    "stable_idempotency_key": scenario["stable_idempotency_key"],
                    "cloudfence": scenario["cloudfence"],
                },
                indent=2,
            ),
            "```",
            "",
        ]

    lines += [
        "## Interpretation and limitations",
        "",
        "- A preserved idempotency key should prevent a duplicate in the modeled provider.",
        "- A regenerated idempotency key does not identify the earlier request in a key-only provider.",
        "- CloudFence compares canonical effect fields and scopes uniqueness by agent ID.",
        "- Reusing a provider idempotency key with a different payload is modeled as a conflict.",
        "- These results apply to this mock provider and prototype implementation only; they do not establish behavior for every cloud API.",
        "- The CloudFence retry is re-authorized at the restored authoritative epoch so the test isolates semantic deduplication rather than stale-epoch rejection.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print("\nCOMPARATIVE EXPERIMENT COMPLETE")
    for scenario in scenarios:
        print(f"\n{scenario['scenario']}")
        for label in ("request_id_dedup", "stable_idempotency_key", "cloudfence"):
            result = scenario[label]
            print(
                f"  {label}: resources={result['resources_created']}, "
                f"executed={result['executed_calls']}, "
                f"blocked={result['blocked_calls']}, "
                f"conflicts={result['conflicts']}"
            )
    print(f"\nJSON report: {json_path}")
    print(f"Markdown report: {md_path}")


if __name__ == "__main__":
    main()
