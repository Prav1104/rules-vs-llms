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
| Resolution Description contradicting Status | stats | 100% | 90.0% | 60% | 0.060% |
| Personal data inside free-text fields | stats | 100% | 100.0% | 0% | 0.000% |

```
{
 "rows_processed": 130400,
 "seconds": 12.085367665975355,
 "rows_per_sec": 10789.907564593403,
 "llm_calls": 0,
 "llm_cost_usd": 0,
 "llm_used": false,
 "llm_cost_per_million_rows_usd": 0.0,
 "llm_seconds": 0
}
```
