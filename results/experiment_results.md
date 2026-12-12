# Experiment results (measured by run_experiments.py)

Environment: Python 3.12.0 on Windows-11-10.0.26300-SP0

| Metric | Baseline (request-ID dedup) | CloudFence |
|---|---|---|
| Intended operations | 100 | 100 |
| Cloud executions | 200 | 100 |
| Duplicate commits | 100 | 0 |
| Duplicate execution rate | 100.00% | 0.00% |
| Unauthorized execution rate | not measured | 0.00% |
| Replay attempts blocked | n/a | 300/300 |

| Performance metric (SQLite, one machine) | Value |
|---|---|
| Samples | 500 |
| Average verification latency | 5.24 ms |
| P95 verification latency | 7.31 ms |
| Database overhead vs direct mock call | 10.42 ms per transaction |
| Throughput (sequential) | 90 tx/s |
| Throughput (8 threads) | 87 tx/s |
| Database size after run | 1004.0 KB |

Note: results depend on your computer. Report YOUR numbers and state your hardware.