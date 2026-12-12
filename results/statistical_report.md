# CloudFence Experimental Evaluation

## Experimental methodology

- Independent experiment runs: 10
- Rollback tests per run: 100
- Latency samples per run: 500
- Database: SQLite
- Execution environment: single machine
- Confidence intervals: two-sided 95% Student's t interval, 9 degrees of freedom.
- Standard deviation: sample standard deviation.

## Hardware and software environment

- Laptop: Acer ALG AL15G-52
- CPU: Intel Core i5-12450H, 8 cores, 12 logical processors
- RAM: 15.7 GB
- GPU: NVIDIA GeForce RTX 3050 6 GB Laptop GPU
- Integrated graphics: Intel UHD Graphics
- OS: Windows 10 Home Single Language, version 26H2, build 26300
- Python: 3.12.0
- Database: SQLite

## Performance results

| Metric | Mean | Std. deviation | 95% CI | Minimum | Maximum |
|---|---:|---:|---:|---:|---:|
| Average verification latency (ms) | 5.961 | 1.859 | 4.631–7.291 | 3.961 | 9.699 |
| Mean run-level P95 latency (ms) | 8.588 | 4.583 | 5.309–11.866 | 5.273 | 18.666 |
| Database overhead (ms/transaction) | 12.382 | 3.736 | 9.709–15.054 | 8.156 | 19.621 |
| Sequential throughput (tx/s) | 80.221 | 18.901 | 66.701–93.741 | 49.037 | 112.844 |
| 8-thread throughput (tx/s) | 93.904 | 14.261 | 83.702–104.105 | 58.365 | 110.258 |

## Security results

- Baseline duplicate commits: 1000
- CloudFence duplicate commits: 0
- CloudFence replay attempts blocked: 3000/3000
- CloudFence observed duplicate execution rate: 0.00%

## Interpretation and limitations

Across the tested scenarios, CloudFence prevented duplicate commits while the request-ID baseline produced duplicate commits.
The performance measurements show the cost of the SQLite verification path on this machine.
The P95 result is the mean of the ten per-run P95 measurements; it is not a pooled percentile across all latency samples.
These are single-machine prototype measurements using a mock cloud execution path. They do not establish distributed scalability or exactly-once execution guarantees with real external cloud providers.
The observed zero duplicate commits apply only to the tested scenarios and sample sizes.

## Reproducibility

This report was generated from the ten repeat_XX.json files in the results directory. Run scripts/analyze_results.py again to regenerate the statistical summary and this report.
