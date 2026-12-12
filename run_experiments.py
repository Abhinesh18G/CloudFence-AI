"""Experiments for Stage 8. Everything printed here is MEASURED on your computer.

E1: 100 controlled rollback tests - baseline (request-ID dedup only) vs CloudFence
E2: verification latency (average, P95) over N unique transactions
E3: database overhead (CloudFence path vs calling the mock cloud directly)
E4: throughput (sequential and with threads)
E5: rejected/blocked counts
"""
import json
import os
import platform
import statistics
import tempfile
import threading
import time

from backend.agent_simulator import SimulatedAgent
from backend.mock_cloud import MockCloud
from backend.proxy import CloudFenceProxy
from database import database

ROLLBACK_TESTS = int(os.environ.get("CF_ROLLBACK_TESTS", "100"))
LATENCY_N = int(os.environ.get("CF_LATENCY_N", "500"))


def pct(values, p):
    v = sorted(values)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))]


def req(i, rid=None, project=None):
    return {"operation": "create_storage_bucket", "request_id": rid or f"REQ{i}",
            "account_id": "acc-001", "project_id": project or f"proj-{i}",
            "resource_type": "Storage Bucket", "region": "Mumbai"}


def baseline_rollback_test(n):
    """No CloudFence: only request-ID deduplication (the conventional approach)."""
    tmp = tempfile.mkdtemp()
    db = os.path.join(tmp, "base.db")
    database.init_db(db)
    cloud, seen, conn = MockCloud(), set(), database.get_connection(db)
    for i in range(n):
        first, replay = req(i, f"A{i}"), req(i, f"B{i}")     # same effect, different request id
        for r in (first, replay):
            if r["request_id"] not in seen:                  # request-ID dedup
                seen.add(r["request_id"])
                cloud.create(conn, r, request_id=r["request_id"])
    total = cloud.count_all(conn)
    conn.close()
    return {"intended_operations": n, "cloud_executions": total, "duplicate_commits": total - n}


def cloudfence_rollback_test(n):
    tmp = tempfile.mkdtemp()
    px = CloudFenceProxy(os.path.join(tmp, "cf.db"))
    dup_attempts = blocked = unauthorized_exec = 0
    for i in range(n):
        agent = SimulatedAgent(px, f"agent-{i}")
        agent.save_checkpoint()
        r1 = agent.act(req(i, f"A{i}"))
        stale_token = agent.state["token"]
        agent.crash_and_restore()
        # three different replay styles after restoration
        out = [px.execute(agent.agent_id, req(i, f"B{i}"), stale_token, agent.state["epoch"]),   # stale epoch+token
               px.execute(agent.agent_id, req(i, f"C{i}"), stale_token, px.get_epoch(agent.agent_id)),  # old token only
               ]
        agent.resync_epoch()
        out.append(agent.act(req(i, f"D{i}")))                                                     # fresh token
        for o in out:
            dup_attempts += 1
            if o.get("final_decision") == "EXECUTED":
                unauthorized_exec += 1
            else:
                blocked += 1
    st = px.stats()
    return {"intended_operations": n, "replay_attempts": dup_attempts, "replays_blocked": blocked,
            "replays_executed": unauthorized_exec, "cloud_executions": st["cloud_resources"],
            "duplicate_commits": st["cloud_resources"] - n,
            "duplicate_execution_rate": (st["cloud_resources"] - n) / n,
            "unauthorized_execution_rate": unauthorized_exec / dup_attempts}


def latency_and_overhead(n):
    tmp = tempfile.mkdtemp()
    px = CloudFenceProxy(os.path.join(tmp, "lat.db"))
    reqs = [req(i) for i in range(n)]
    tokens = [px.authorize("agent-L", r) for r in reqs]
    verify, total = [], []
    t_all = time.perf_counter()
    for r, t in zip(reqs, tokens):
        t0 = time.perf_counter()
        res = px.execute("agent-L", r, t)
        total.append((time.perf_counter() - t0) * 1000)
        verify.append(res["verification_latency_ms"])
    seq_time = time.perf_counter() - t_all
    # direct (unprotected) path for overhead comparison
    base_db = os.path.join(tmp, "direct.db"); database.init_db(base_db)
    conn, cloud, direct = database.get_connection(base_db), MockCloud(), []
    for r in reqs:
        t0 = time.perf_counter()
        cloud.create(conn, r, request_id=r["request_id"])
        direct.append((time.perf_counter() - t0) * 1000)
    conn.close()
    return {"n": n,
            "verification_ms_avg": statistics.mean(verify), "verification_ms_p95": pct(verify, 95),
            "verification_ms_max": max(verify),
            "total_ms_avg_cloudfence_path": statistics.mean(total),
            "total_ms_avg_direct_path": statistics.mean(direct),
            "database_overhead_ms_avg": statistics.mean(total) - statistics.mean(direct),
            "throughput_seq_tx_per_s": n / seq_time,
            "db_size_kb": round(os.path.getsize(os.path.join(tmp, "lat.db")) / 1024, 1)}


def threaded_throughput(n, threads=8):
    tmp = tempfile.mkdtemp()
    px = CloudFenceProxy(os.path.join(tmp, "thr.db"))
    reqs = [req(i) for i in range(n)]
    tokens = [px.authorize("agent-T", r) for r in reqs]
    chunks = [list(zip(reqs, tokens))[k::threads] for k in range(threads)]
    ok = []

    def work(chunk):
        for r, t in chunk:
            ok.append(px.execute("agent-T", r, t).get("final_decision") == "EXECUTED")
    ths = [threading.Thread(target=work, args=(c,)) for c in chunks]
    t0 = time.perf_counter()
    [t.start() for t in ths]; [t.join() for t in ths]
    dt = time.perf_counter() - t0
    return {"threads": threads, "n": n, "executed": sum(ok), "throughput_tx_per_s": n / dt}


def run():
    print(f"Running experiments (rollback tests={ROLLBACK_TESTS}, latency samples={LATENCY_N}) ...")
    out = {"environment": {"python": platform.python_version(), "os": platform.platform(),
                           "machine": platform.machine(), "note": "values measured by run_experiments.py"},
           "E1_baseline_request_id_dedup": baseline_rollback_test(ROLLBACK_TESTS),
           "E1_cloudfence": cloudfence_rollback_test(ROLLBACK_TESTS),
           "E2_E3_E4_latency_overhead": latency_and_overhead(LATENCY_N),
           "E4_threaded": threaded_throughput(LATENCY_N)}
    os.makedirs("results", exist_ok=True)
    with open(os.path.join("results", "experiment_results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    b, c, l, t = (out["E1_baseline_request_id_dedup"], out["E1_cloudfence"],
                  out["E2_E3_E4_latency_overhead"], out["E4_threaded"])
    print("\n=== E1: rollback tests ===")
    print(f"Baseline (request-ID dedup): {b['duplicate_commits']} duplicate commits in {b['intended_operations']} tests")
    print(f"CloudFence: {c['duplicate_commits']} duplicate commits in {c['intended_operations']} tests; "
          f"{c['replays_blocked']}/{c['replay_attempts']} replays blocked; "
          f"unauthorized execution rate {c['unauthorized_execution_rate']:.2%}")
    print("\n=== E2-E4: performance (SQLite, single machine) ===")
    print(f"Verification latency avg {l['verification_ms_avg']:.2f} ms | P95 {l['verification_ms_p95']:.2f} ms")
    print(f"DB overhead vs direct mock call: {l['database_overhead_ms_avg']:.2f} ms/tx")
    print(f"Throughput sequential {l['throughput_seq_tx_per_s']:.0f} tx/s | {t['threads']} threads {t['throughput_tx_per_s']:.0f} tx/s")
    print(f"Database size {l['db_size_kb']} KB")
    md = ["# Experiment results (measured by run_experiments.py)", "",
          f"Environment: Python {out['environment']['python']} on {out['environment']['os']}", "",
          "| Metric | Baseline (request-ID dedup) | CloudFence |", "|---|---|---|",
          f"| Intended operations | {b['intended_operations']} | {c['intended_operations']} |",
          f"| Cloud executions | {b['cloud_executions']} | {c['cloud_executions']} |",
          f"| Duplicate commits | {b['duplicate_commits']} | {c['duplicate_commits']} |",
          f"| Duplicate execution rate | {b['duplicate_commits']/b['intended_operations']:.2%} | {c['duplicate_execution_rate']:.2%} |",
          f"| Unauthorized execution rate | not measured | {c['unauthorized_execution_rate']:.2%} |",
          f"| Replay attempts blocked | n/a | {c['replays_blocked']}/{c['replay_attempts']} |", "",
          "| Performance metric (SQLite, one machine) | Value |", "|---|---|",
          f"| Samples | {l['n']} |",
          f"| Average verification latency | {l['verification_ms_avg']:.2f} ms |",
          f"| P95 verification latency | {l['verification_ms_p95']:.2f} ms |",
          f"| Database overhead vs direct mock call | {l['database_overhead_ms_avg']:.2f} ms per transaction |",
          f"| Throughput (sequential) | {l['throughput_seq_tx_per_s']:.0f} tx/s |",
          f"| Throughput ({t['threads']} threads) | {t['throughput_tx_per_s']:.0f} tx/s |",
          f"| Database size after run | {l['db_size_kb']} KB |", "",
          "Note: results depend on your computer. Report YOUR numbers and state your hardware."]
    with open(os.path.join("results", "experiment_results.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\nSaved to results/experiment_results.json and results/experiment_results.md")
    return out


if __name__ == "__main__":
    run()
