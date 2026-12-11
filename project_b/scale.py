"""Task 6 - project cost & latency to 50M rows/day across 120 customers.

    python -m project_b.scale [--rows-per-day 50e6 --customers 120]

Uses the measured numbers in results/pipeline_summary.json (throughput, LLM
calls and cost per row). Edit the assumptions below if your measurements differ.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

RES = Path(__file__).resolve().parent / "results"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows-per-day", type=float, default=50e6)
    ap.add_argument("--customers", type=int, default=120)
    ap.add_argument("--vcpu-usd-hour", type=float, default=0.05)
    ap.add_argument("--peak-factor", type=float, default=3.0, help="peak hour vs average hour")
    a = ap.parse_args()
    s = json.loads((RES / "pipeline_summary.json").read_text())
    rps = s["rows_per_sec"]                                     # single core, measured
    llm_per_m = s["llm_cost_per_million_rows_usd"]
    rows_s_avg = a.rows_per_day / 86400
    cores_avg = rows_s_avg / rps
    cores_peak = math.ceil(cores_avg * a.peak_factor)
    compute_day = a.rows_per_day / rps / 3600 * a.vcpu_usd_hour
    llm_day = a.rows_per_day / 1e6 * llm_per_m
    out = f"""## Scale projection ({a.rows_per_day / 1e6:.0f}M rows/day, {a.customers} customers)

| Quantity | Value |
|---|---|
| Measured single-core throughput (rules + stats) | {rps:,.0f} rows/s |
| Average load | {rows_s_avg:,.0f} rows/s -> {cores_avg:.1f} cores |
| Peak load (x{a.peak_factor:g}) | {cores_peak} cores |
| Compute cost / day (@ ${a.vcpu_usd_hour}/vCPU-h) | ${compute_day:,.2f} |
| LLM cost / day (measured ${llm_per_m:.4f} per 1M rows) | ${llm_day:,.2f} |
| LLM calls / day (pro-rata) | {s['llm_calls'] / max(1, s['rows_processed']) * a.rows_per_day:,.0f} |
| Total / month (30 d) | ${30 * (compute_day + llm_day):,.0f} |

Measured on: {s['rows_processed']:,} rows, LLM used = {s['llm_used']}.
Per-customer average: {a.rows_per_day / a.customers / 1e6:.2f}M rows/day.
"""
    (RES / "scale_projection.md").write_text(out)
    print(out)


if __name__ == "__main__":
    main()
