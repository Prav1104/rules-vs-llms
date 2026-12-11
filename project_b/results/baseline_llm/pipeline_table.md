| Problem | Mode | Batch detection | Row recall | False-alarm batches | False-alarm rows |
|---|---|---|---|---|---|
| Renamed or dropped column | union | 100% | - | 0% | 0.000% |
| Column type change (numbers arriving as strings) | rules | 100% | - | 0% | 0.000% |
| Date format switch partway through a batch | rules | 100% | 100.0% | 0% | 0.000% |
| Latitude and longitude swapped | rules | 100% | 100.0% | 0% | 0.000% |
| Exact duplicates | rules | 100% | 100.0% | 0% | 0.000% |
| Near-duplicates (timestamp/text slightly altered) | stats | 100% | 89.5% | 40% | 0.040% |
| Null spike in one agency's records | stats | 100% | 100.0% | 0% | 0.000% |
| Closed date earlier than created date | rules | 100% | 100.0% | 0% | 0.000% |
| ZIP code inconsistent with borough | rules | 100% | 100.0% | 0% | 0.000% |
| Complaint Type inconsistent with Descriptor | rules | 100% | 100.0% | 80% | 0.090% |
| Resolution Description contradicting Status | stats_then_llm | 20% | 1.5% | 0% | 0.000% |
| Personal data inside free-text fields | rules_or_llm_confirmed_stats | 100% | 64.0% | 0% | 0.000% |

```
{
 "rows_processed": 130400,
 "seconds": 282.7768628730264,
 "rows_per_sec": 461.1409811790462,
 "llm_calls": 50,
 "llm_cost_usd": 0.021943,
 "llm_used": true,
 "llm_cost_per_million_rows_usd": 0.16827453987730062,
 "llm_seconds": 100.278573513031
}
```
