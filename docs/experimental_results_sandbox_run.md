# Experiment results (measured by run_experiments.py)

Environment: Python 3.12.3 on Linux-6.18.44-fc-v1607-x86_64-with-glibc2.39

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
| Average verification latency | 0.57 ms |
| P95 verification latency | 0.66 ms |
| Database overhead vs direct mock call | 1.31 ms per transaction |
| Throughput (sequential) | 717 tx/s |
| Throughput (8 threads) | 1031 tx/s |
| Database size after run | 1004.0 KB |

Note: results depend on your computer. Report YOUR numbers and state your hardware.