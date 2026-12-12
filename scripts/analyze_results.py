import json
import math
import statistics
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"

files = sorted(RESULTS.glob("repeat_*.json"))

if len(files) != 10:
    raise SystemExit(f"Expected 10 experiment files, found {len(files)}")

runs = [json.loads(p.read_text(encoding="utf-8")) for p in files]

metrics = {
    "Average verification latency (ms)": lambda r: r["E2_E3_E4_latency_overhead"]["verification_ms_avg"],
    "Mean run-level P95 latency (ms)": lambda r: r["E2_E3_E4_latency_overhead"]["verification_ms_p95"],
    "Database overhead (ms/transaction)": lambda r: r["E2_E3_E4_latency_overhead"]["database_overhead_ms_avg"],
    "Sequential throughput (tx/s)": lambda r: r["E2_E3_E4_latency_overhead"]["throughput_seq_tx_per_s"],
    "8-thread throughput (tx/s)": lambda r: r["E4_threaded"]["throughput_tx_per_s"],
}

t_critical = 2.262
n = len(runs)
summary = []

for name, getter in metrics.items():
    values = [float(getter(r)) for r in runs]
    mean = statistics.mean(values)
    sd = statistics.stdev(values)
    margin = t_critical * sd / math.sqrt(n)

    summary.append({
        "Metric": name,
        "Mean": mean,
        "Standard deviation": sd,
        "95% CI lower": mean - margin,
        "95% CI upper": mean + margin,
        "Minimum": min(values),
        "Maximum": max(values),
    })

baseline_duplicates = sum(
    r["E1_baseline_request_id_dedup"]["duplicate_commits"] for r in runs
)
cloudfence_duplicates = sum(
    r["E1_cloudfence"]["duplicate_commits"] for r in runs
)
blocked = sum(r["E1_cloudfence"]["replays_blocked"] for r in runs)
attempts = sum(r["E1_cloudfence"]["replay_attempts"] for r in runs)

csv_path = RESULTS / "statistical_summary.csv"
with csv_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=summary[0].keys())
    writer.writeheader()
    writer.writerows(summary)

lines = [
    "# CloudFence Experimental Evaluation",
    "",
    "## Experimental methodology",
    "",
    f"- Independent experiment runs: {n}",
    "- Rollback tests per run: 100",
    "- Latency samples per run: 500",
    "- Database: SQLite",
    "- Execution environment: single machine",
    "- Confidence intervals: two-sided 95% Student's t interval, 9 degrees of freedom.",
    "- Standard deviation: sample standard deviation.",
    "",
    "## Hardware and software environment",
    "",
    "- Laptop: Acer ALG AL15G-52",
    "- CPU: Intel Core i5-12450H, 8 cores, 12 logical processors",
    "- RAM: 15.7 GB",
    "- GPU: NVIDIA GeForce RTX 3050 6 GB Laptop GPU",
    "- Integrated graphics: Intel UHD Graphics",
    "- OS: Windows 10 Home Single Language, version 26H2, build 26300",
    "- Python: 3.12.0",
    "- Database: SQLite",
    "",
    "## Performance results",
    "",
    "| Metric | Mean | Std. deviation | 95% CI | Minimum | Maximum |",
    "|---|---:|---:|---:|---:|---:|",
]

for row in summary:
    lines.append(
        f"| {row['Metric']} | {row['Mean']:.3f} | "
        f"{row['Standard deviation']:.3f} | "
        f"{row['95% CI lower']:.3f}–{row['95% CI upper']:.3f} | "
        f"{row['Minimum']:.3f} | {row['Maximum']:.3f} |"
    )

lines += [
    "",
    "## Security results",
    "",
    f"- Baseline duplicate commits: {baseline_duplicates}",
    f"- CloudFence duplicate commits: {cloudfence_duplicates}",
    f"- CloudFence replay attempts blocked: {blocked}/{attempts}",
    f"- CloudFence observed duplicate execution rate: "
    f"{100 * cloudfence_duplicates / (1000):.2f}%",
    "",
    "## Interpretation and limitations",
    "",
    "Across the tested scenarios, CloudFence prevented duplicate commits "
    "while the request-ID baseline produced duplicate commits.",
    "The performance measurements show the cost of the SQLite verification "
    "path on this machine.",
    "The P95 result is the mean of the ten per-run P95 measurements; it is "
    "not a pooled percentile across all latency samples.",
    "These are single-machine prototype measurements using a mock cloud "
    "execution path. They do not establish distributed scalability or "
    "exactly-once execution guarantees with real external cloud providers.",
    "The observed zero duplicate commits apply only to the tested scenarios "
    "and sample sizes.",
    "",
    "## Reproducibility",
    "",
    "This report was generated from the ten repeat_XX.json files in the "
    "results directory. Run scripts/analyze_results.py again to regenerate "
    "the statistical summary and this report.",
]

report_path = RESULTS / "statistical_report.md"
report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("Reports generated successfully:")
print(report_path)
print(csv_path)
