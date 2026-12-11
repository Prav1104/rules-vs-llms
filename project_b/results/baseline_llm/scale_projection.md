## Scale projection (50M rows/day, 120 customers)

| Quantity | Value |
|---|---|
| Measured single-core throughput (rules + stats) | 461 rows/s |
| Average load | 579 rows/s -> 1.3 cores |
| Peak load (x3) | 4 cores |
| Compute cost / day (@ $0.05/vCPU-h) | $1.51 |
| LLM cost / day (measured $0.1683 per 1M rows) | $8.41 |
| LLM calls / day (pro-rata) | 19,172 |
| Total / month (30 d) | $298 |

Measured on: 130,400 rows, LLM used = True.
Per-customer average: 0.42M rows/day.
