## Scale projection (50M rows/day, 120 customers)

| Quantity | Value |
|---|---|
| Measured single-core throughput (rules + stats) | 10,790 rows/s |
| Average load | 579 rows/s -> 0.1 cores |
| Peak load (x3) | 1 cores |
| Compute cost / day (@ $0.05/vCPU-h) | $0.06 |
| LLM cost / day (measured $0.0000 per 1M rows) | $0.00 |
| LLM calls / day (pro-rata) | 0 |
| Total / month (30 d) | $2 |

Measured on: 130,400 rows, LLM used = False.
Per-customer average: 0.42M rows/day.
