# Decision Matrix — Rules vs LLMs

## 1. Project A — Income Tax Calculation

| Component | Selected approach | Measured evidence and justification |
|---|---|---|
| Tax calculation | Rules | 100% oracle agreement across 418 distinct cases; 30/30 official calculator checks |
| Tax slab selection | Rules | Deterministic engine achieved 100% oracle agreement in both financial years |
| Deductions and rebates | Rules | Deterministic engine achieved 100% overall accuracy; individual component accuracy was not separately measured |
| Rule compilation | Hybrid | Approximately 4.8 seconds compilation time per financial year; compiled engine achieved 100% oracle agreement |
| Natural language parsing | Hybrid | Refined rules achieved 100% development accuracy and 91.67% initial held-out accuracy; optional LLM fallback handles unresolved language |
| Input validation | Rules | All 836 deterministic regression executions passed after validation changes |
| Financial-year selection | Rules | Stale rules produced 128 silent wrong answers and only 39.3% accuracy |
| Tax explanations | Rules | 100% citation presence for deterministic implementations; complete clause correctness remains unverified |
| Rule completeness | Hybrid | 418 distinct oracle cases and 30 official calculator comparisons support human-reviewed validation |

### Decision

Use deterministic computation for financial calculations.

Query-time LLM calculation achieved only 20% and 23.3% accuracy on the evaluated subsets, with mean latency of approximately 4.07 and 5.93 seconds.

Hand-coded rules achieved 100% oracle agreement with approximately 0.02 ms mean latency.

LLM-assisted compilation provides a useful maintenance mechanism without introducing query-time inference costs.

Rule compilation requires human review and approval before deployment.

The optional language fallback is a proposed routing choice rather than evidence that the original hybrid parser outperformed the refined rule-based parser.

## 2. Project B — Data Quality Detection

| Corruption category | Selected approach | Measured evidence and justification |
|---|---|---|
| Renamed or dropped columns | Hybrid | Rules and statistics achieved 100% batch detection and 0% false-alarm batches |
| Column type change | Rules | 100% batch detection and 0% false-alarm batches |
| Date format switch | Rules | 100% row recall and 0% false-alarm batches |
| Swapped latitude and longitude | Rules | 100% row recall and 0% false-alarm batches |
| Exact duplicates | Rules | 100% row recall and 0% false-alarm batches |
| Near duplicates | Statistical | 91.5% recall versus 62.2% for rules; higher false-alarm rate accepted for recall |
| Agency-specific null spike | Statistical | Both approaches achieved 100% recall, but statistics reduced false-alarm batches from 100% to 0% |
| Closed before created | Rules | 100% recall and 0% false-alarm batches |
| ZIP-borough mismatch | Rules | 100% recall versus 99.8% for statistics |
| Complaint-descriptor mismatch | Rules | 99.8% recall versus 94.7% for statistics; higher false-alarm rate remains a limitation |
| Resolution-status contradiction | Statistical | 91.2% recall versus 77% for rules; additional false alarms require review |
| Potential PII | Statistical | 100% recall versus 61% for rules, with 0% false-alarm batches in the controlled benchmark |

The measurements above come from the individual detector benchmark rather than the separate optimized pipeline benchmark.

## 3. Pipeline-Level Decisions

| Component | Selected approach | Measured evidence |
|---|---|---|
| Structural validation | Rules | 100% batch detection for schema and type corruption |
| Statistical anomaly detection | Statistical | Improved recall for near duplicates, resolution contradictions and potential PII |
| Synchronous LLM confirmation | Excluded from optimized pipeline | Original review budget reduced resolution recall to 1.5% |
| Optional semantic review | LLM | Proposed asynchronous review; additional production benefit remains unverified |
| Final detection pipeline | Hybrid | 100% batch detection across all 12 corruption categories |
| Cost optimization | Hybrid | Modeled monthly processing cost reduced from USD 298 to USD 2 |
| Throughput optimization | Hybrid | Throughput increased from 461 to 10,811 rows per second |

## 4. Operational Trade-offs

### Rules

Rules are preferred when constraints are explicit, correctness is critical and deterministic explanations are required.

Their main limitation is maintenance when requirements or business definitions change.

### Statistics

Statistical detectors are preferred when anomalies depend on similarity, distributions or historical reference patterns.

Their main limitations are reference-data quality, threshold selection and false alarms.

### LLMs

LLMs are useful for language interpretation, assisted rule generation and contextual explanations.

Their main limitations are latency, inference cost, nondeterminism and unsupported conclusions.

### Hybrid

Hybrid systems combine complementary approaches while keeping deterministic validation in control of critical outputs.

Additional components must justify their operational complexity through measured benefits.

## 5. Final Recommendation

### Project A

Versioned deterministic tax computation with LLM-assisted rule compilation, optional language extraction and mandatory validation.

### Project B

Rules-plus-statistics detection with optional asynchronous semantic review.

The optimized pipeline improved throughput by approximately 23.4 times while eliminating runtime LLM calls in the measured workload.

The asynchronous LLM review architecture remains proposed production work.

## 6. Evidence and Limitations

Supporting evidence:

- [Project A Results](RESULTS_A.md)
- [Project B Results](RESULTS_B.md)
- [Detector Benchmark](project_b/results/detection_table.md)
- [Optimized Pipeline](project_b/results/pipeline_table.md)
- [Baseline LLM Pipeline](project_b/results/baseline_llm/pipeline_table.md)

Results apply to the evaluated datasets and configurations.

Aggregate tax accuracy does not establish independently measured accuracy for every individual statutory component.

Controlled corruption recall does not establish equivalent performance on every naturally occurring data anomaly.

Cost projections exclude production infrastructure and human review expenses.