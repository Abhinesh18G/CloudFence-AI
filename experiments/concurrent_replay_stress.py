"""
CloudFence concurrent replay stress experiment
===============================================

Runs 10 independent trials at each concurrency level: 2, 8, 16, 32.
Each worker submits the same semantic operation with a distinct request ID
and its own freshly issued authorization token.

Expected per trial:
- exactly 1 EXECUTED
- concurrency - 1 BLOCKED_DUPLICATE
- exactly 1 transaction
- exactly 1 mock cloud resource
- no worker errors

Run from project root:
    python -m experiments.concurrent_replay_stress

This uses temporary SQLite databases and does not modify project source files.
"""

from __future__ import annotations

import json
import threading
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from backend.mock_cloud import MockCloud
from backend.proxy import CloudFenceProxy


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
CONCURRENCY_LEVELS = (2, 8, 16, 32)
TRIALS_PER_LEVEL = 10
JOIN_TIMEOUT_SECONDS = 60


def make_request(request_id: str) -> dict:
    # All requests have the same effect-bearing fields. Only request_id and
    # timestamp differ, so CloudFence should calculate the same digest.
    return {
        "operation": "create_storage_bucket",
        "request_id": request_id,
        "timestamp": "2026-12-12T09:00:00Z",
        "account_id": "acc-001",
        "project_id": "concurrency-stress-project",
        "resource_type": "Storage Bucket",
        "region": "Mumbai",
    }


def run_trial(concurrency: int, trial_number: int) -> dict:
    with tempfile.TemporaryDirectory(
        prefix=f"cloudfence_concurrency_{concurrency}_{trial_number}_"
    ) as temp_dir:
        db_path = str(Path(temp_dir) / "stress.db")
        proxy = CloudFenceProxy(db_path=db_path, cloud=MockCloud())
        agent_id = f"stress-agent-{concurrency}-{trial_number}"

        prepared = []
        for i in range(concurrency):
            request = make_request(f"REQ-{concurrency}-{trial_number}-{i}")
            token = proxy.authorize(agent_id, request)
            prepared.append((request, token))

        barrier = threading.Barrier(concurrency)
        result_lock = threading.Lock()
        results = []
        errors = []

        def worker(request: dict, token: dict) -> None:
            try:
                barrier.wait(timeout=JOIN_TIMEOUT_SECONDS)
                result = proxy.execute(agent_id, request, token)
                with result_lock:
                    results.append(result)
            except Exception as exc:
                with result_lock:
                    errors.append(f"{type(exc).__name__}: {exc}")

        threads = [
            threading.Thread(target=worker, args=item, daemon=True)
            for item in prepared
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=JOIN_TIMEOUT_SECONDS)

        alive_threads = sum(thread.is_alive() for thread in threads)
        decisions = Counter(
            result.get("decision", result.get("final_decision", "UNKNOWN"))
            for result in results
        )
        final_decisions = Counter(
            result.get("final_decision", result.get("decision", "UNKNOWN"))
            for result in results
        )

        stats = proxy.stats()
        executed = sum(
            1 for result in results
            if result.get("final_decision") == "EXECUTED"
        )
        blocked_replays = sum(
            1 for result in results
            if result.get("decision") in ("BLOCKED_DUPLICATE", "BLOCKED_UNKNOWN_OUTCOME")
        )

        passed = (
            len(results) == concurrency
            and alive_threads == 0
            and not errors
            and executed == 1
            and blocked_replays == concurrency - 1
            and stats["transactions"] == 1
            and stats["cloud_resources"] == 1
        )

        return {
            "concurrency": concurrency,
            "trial": trial_number,
            "threads_started": len(threads),
            "results_received": len(results),
            "threads_still_alive": alive_threads,
            "executed": executed,
            "blocked_replays": blocked_replays,
            "decision_counts": dict(decisions),
            "final_decision_counts": dict(final_decisions),
            "transactions": stats["transactions"],
            "cloud_resources": stats["cloud_resources"],
            "worker_errors": errors,
            "pass": passed,
        }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_trials = []
    summaries = []

    for concurrency in CONCURRENCY_LEVELS:
        trials = [
            run_trial(concurrency, trial)
            for trial in range(1, TRIALS_PER_LEVEL + 1)
        ]
        all_trials.extend(trials)

        passed_trials = sum(1 for trial in trials if trial["pass"])
        summaries.append({
            "concurrency": concurrency,
            "trials": TRIALS_PER_LEVEL,
            "passed_trials": passed_trials,
            "failed_trials": TRIALS_PER_LEVEL - passed_trials,
            "total_executed": sum(t["executed"] for t in trials),
            "total_duplicate_blocks": sum(
                t["blocked_replays"] for t in trials
            ),
            "total_cloud_resources": sum(
                t["cloud_resources"] for t in trials
            ),
            "total_transactions": sum(
                t["transactions"] for t in trials
            ),
        })

    overall_pass = all(trial["pass"] for trial in all_trials)
    report = {
        "title": "CloudFence Concurrent Replay Stress Experiment",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "trials_per_concurrency_level": TRIALS_PER_LEVEL,
        "concurrency_levels": list(CONCURRENCY_LEVELS),
        "overall_pass": overall_pass,
        "summaries": summaries,
        "trials": all_trials,
        "limitations": [
            "Uses the project's MockCloud and temporary SQLite databases.",
            "All requests in each trial have the same agent and semantic effect.",
            "Each request has a distinct request ID and a separately issued authorization.",
            "This tests concurrent duplicate verification, not real cloud-provider concurrency.",
            "Results are specific to this machine, SQLite configuration, and prototype."
        ],
    }

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS_DIR / f"concurrent_replay_stress_{stamp}.json"
    md_path = RESULTS_DIR / f"concurrent_replay_stress_{stamp}.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# CloudFence Concurrent Replay Stress Experiment",
        "",
        f"- Generated (UTC): {report['generated_at_utc']}",
        f"- Trials per level: {TRIALS_PER_LEVEL}",
        "",
        "| Concurrent requests | Passed trials | Executions | Duplicate blocks | Cloud resources |",
        "|---:|---:|---:|---:|---:|",
    ]
    for summary in summaries:
        lines.append(
            f"| {summary['concurrency']} "
            f"| {summary['passed_trials']}/{summary['trials']} "
            f"| {summary['total_executed']} "
            f"| {summary['total_duplicate_blocks']} "
            f"| {summary['total_cloud_resources']} |"
        )

    lines += [
        "",
        f"**Overall result: {'PASS' if overall_pass else 'FAIL'}**",
        "",
        "## Trial details",
        "",
        "| Concurrency | Trial | Executed | Duplicate blocks | Resources | Errors | Result |",
        "|---:|---:|---:|---:|---:|---:|---|",
    ]
    for trial in all_trials:
        lines.append(
            f"| {trial['concurrency']} | {trial['trial']} "
            f"| {trial['executed']} | {trial['blocked_replays']} "
            f"| {trial['cloud_resources']} | {len(trial['worker_errors'])} "
            f"| {'PASS' if trial['pass'] else 'FAIL'} |"
        )

    lines += [
        "",
        "## Limitations",
        "",
        "- Uses the project's MockCloud and temporary SQLite databases.",
        "- All requests in each trial have the same agent and semantic effect.",
        "- Each request has a distinct request ID and a separately issued authorization.",
        "- This tests concurrent duplicate verification, not real cloud-provider concurrency.",
        "- Results are specific to this machine, SQLite configuration, and prototype.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print("\nCONCURRENT REPLAY STRESS EXPERIMENT")
    print(
        f"{'Threads':>8} {'Passed':>9} {'Executed':>10} "
        f"{'Blocked':>10} {'Resources':>11}"
    )
    for summary in summaries:
        print(
            f"{summary['concurrency']:>8} "
            f"{summary['passed_trials']}/{summary['trials']: <7} "
            f"{summary['total_executed']:>10} "
            f"{summary['total_duplicate_blocks']:>10} "
            f"{summary['total_cloud_resources']:>11}"
        )

    print(f"\nOverall: {'PASS' if overall_pass else 'FAIL'}")
    if not overall_pass:
        failures = [trial for trial in all_trials if not trial["pass"]]
        print(f"Failed trials: {len(failures)}")
        for failure in failures:
            print(json.dumps(failure, indent=2))
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")


if __name__ == "__main__":
    main()
