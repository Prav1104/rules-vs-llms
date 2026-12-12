# Project B — Data Quality Detection

## 1. Objective

Evaluate rule-based, statistical, LLM-based and hybrid
approaches to detecting data quality problems in
large-scale datasets.

The evaluation considers detection accuracy, recall,
false alarms, throughput, cost and scalability.

## 2. Dataset

- Source: NYC Open Data, 311 Service Requests.
- Dataset identifier: erm2-nwe9.
- Data period: 2023.
- Records downloaded: 300,000.
- Local dataset size: approximately 111 MB.

Source:
https://data.cityofnewyork.us/

Real records were used for profiling and controlled
corruption experiments.

## 3. Real Data Quality Profile

| Potential issue | Records | Percentage |
|---|---:|---:|
| Closed before created | 381 | 0.127% |
| Dates outside expected range | 156 | 0.052% |
| Identical creation and closure time | 5328 | 1.776% |
| Closed status without closure date | 1953 | 0.651% |
| Open status with closure date | 508 | 0.169% |
| Missing coordinates | 4103 | 1.368% |
| Missing or invalid ZIP | 3204 | 1.068% |
| ZIP and borough mismatch | 188 | 0.063% |
| Near-duplicate records | 10811 | 3.604% |
| Casing or spelling issues | 6988 | 2.329% |
| Resolution text contradictions | 14339 | 4.780% |
| Potential PII patterns | 9499 | 3.166% |
| Missing descriptor | 3841 | 1.280% |

These are detector-generated candidate issues rather
than independently confirmed data errors.

Near duplicates, resolution inconsistencies and
potential PII require contextual interpretation.

## 4. Corruption Detection Benchmark

Twelve corruption categories were evaluated using
controlled injection into sampled records.

The detector benchmark used ten batches of 2,000
records with a 2% corruption rate.

| Approach | Batch-level detection |
|---|---|
| Rule-based | 100% across all 12 categories |
| Statistical | 100% across all 12 categories |
| LLM-based | Variable across categories |

The LLM detector achieved strong batch detection
for schema, type and coordinate corruption, but
performed poorly on several other categories.

Batch detection does not imply perfect row-level
recall.

### Selected Row-Level Results

| Corruption | Rules recall | Statistics recall |
|---|---:|---:|
| Near duplicates | 62.2% | 91.5% |
| Null corruption | 100% | 100% |
| Complaint mismatch | 99.8% | 94.7% |
| Resolution contradiction | 77% | 91.2% |
| Potential PII | 61% | 100% |

Statistical detection improved recall for several
categories where fixed rules were insufficient.

However, improved recall sometimes increased
false alarms.

LLM row-level results were measured on sampled
records and are not directly comparable with
full-batch detector coverage.

### Complete Benchmark Evidence

The complete per-problem measurements are available in
[Detection Benchmark](project_b/results/detection_table.md).

This table contains all 36 detector-category combinations,
including batch detection, row recall, false-alarm rates,
raw-data alert rates, throughput, estimated cost per
million rows and example explanations.

| Detector | Throughput | Estimated cost per million rows |
|---|---:|---:|
| Rules | 38,106 rows/s | $0.0004 |
| Statistics | 15,164 rows/s | $0.0009 |
| LLM: schema detection | 293 rows/s | $0.2641 |
| LLM: exact duplicates | 3 rows/s | $76.4435 |
| LLM: near duplicates | 3 rows/s | $30.6380 |

LLM measurements depend on the sampling strategy,
request latency and modeled token prices.

Real-data profiling counts and examples are available in
[Data Profile](project_b/results/profile.md).

## 5. Hybrid Pipeline

The initial hybrid pipeline combined deterministic
rules, statistical detection and selective LLM
confirmation.

The LLM confirmation stage introduced a significant
recall bottleneck because candidate rows beyond the
review budget could be excluded from final alerts.

Two routing decisions were changed:

- Resolution contradictions: statistical detection.
- Potential PII: statistical detection.

The remaining routing decisions were retained.

The optimized pipeline uses rules and statistics
without query-time LLM calls.

## 6. Optimization Results

| Metric | Initial hybrid | Optimized hybrid |
|---|---:|---:|
| Records processed | 130400 | 130400 |
| Execution time | 282.78 s | 12.06 s |
| Throughput | 461 rows/s | 10811 rows/s |
| LLM calls | 50 | 0 |
| Resolution batch detection | 20% | 100% |
| Resolution row recall | 1.5% | 90% |
| PII row recall | 64% | 100% |
| Estimated LLM cost | $0.021943 | $0 |

The optimized pipeline achieved approximately
23.44 times higher throughput and a 95.73%
reduction in execution time.

All twelve corruption categories achieved 100%
batch-level detection in the optimized experiment.

### False Alarm Trade-off

| Category | Optimized false-alarm batches |
|---|---:|
| Near duplicates | 40% |
| Complaint mismatch | 80% |
| Resolution contradictions | 60% |
| Potential PII | 0% |

The optimized configuration prioritizes recall and
throughput, but some categories require additional
review to manage false positives.

The original LLM candidate-budget implementation
remains a limitation. The optimized configuration
bypasses rather than repairs that behavior.

### Reproducibility and Benchmark Variation

A subsequent local real-data pipeline execution processed
130,400 rows in 12.514 seconds at approximately 10,420
rows per second, with zero LLM calls.

The original benchmark remains the basis of the reported
optimization comparison.

Supporting artifacts:

- [Optimized pipeline results](project_b/results/pipeline_table.md)
- [Initial LLM pipeline results](project_b/results/baseline_llm/pipeline_table.md)
- [Initial pipeline summary](project_b/results/baseline_llm/pipeline_summary.json)

## 7. Production Scale Projection

Target workload:

- 50 million records per day.
- 120 customers.
- Average throughput requirement: 579 rows/s.
- Peak workload assumption: three times average.

| Metric | Initial hybrid | Optimized hybrid |
|---|---:|---:|
| Throughput | 461 rows/s | 10811 rows/s |
| Projected LLM calls/day | 19172 | 0 |
| Projected monthly cost | $298 | $2 |

The modeled processing cost decreases by
approximately 99.33%.

These projections extrapolate local benchmark
throughput using assumed compute and API prices.

They exclude storage, networking, orchestration,
monitoring, redundancy, human review and other
production infrastructure expenses.

Single-core performance has not been independently
verified. A production load test is required.

### Processing Latency and Capacity Projection

At 50 million rows per day:

| Metric | Estimate |
|---|---:|
| Average incoming throughput | 579 rows/s |
| Assumed peak throughput | 1,736 rows/s |
| Optimized measured throughput | 10,811 rows/s |
| Processing time per 2,000-row batch | 0.185 seconds |
| Processing time per million rows | 92.5 seconds |
| Total daily processing workload | 77.1 minutes |
| Average daily rows per customer | 416,667 |

These estimates assume sustained benchmark throughput
and exclude queueing, network latency, storage,
customer-specific initialization and orchestration.

The projected capacity exceeds the assumed peak
arrival rate by approximately 6.2 times.

These are modeled estimates, not measured production
service-level guarantees.

### Alert Management

The optimized pipeline prioritizes recall.

To reduce operational alert fatigue, production
alerts should be grouped by customer, corruption
category and affected batch.

High-confidence deterministic violations can be
reported immediately. Lower-confidence semantic
alerts should enter a separate review queue.

Optional asynchronous LLM review must not discard
unreviewed candidates when its budget is exhausted.

This alert-management design is proposed production
work and has not been independently benchmarked.

## 8. Recommended Architecture

Incoming data
    -> Schema and type validation
    -> Deterministic business rules
    -> Statistical anomaly detection
    -> Candidate alerts
    -> Optional asynchronous LLM review
    -> Human review for uncertain cases
    -> Monitoring and reporting

LLMs should assist contextual interpretation and
explanation rather than block deterministic alerts.

Unreviewed candidates should remain visible.

### Multi-Customer Production Design

Maintain customer-specific schema definitions, business
constraints and statistical reference profiles.

Partition incoming workloads by customer and process
batches through independently scalable validation workers.

Use queues to absorb peak traffic and prevent slow
semantic reviews from blocking deterministic checks.

Maintain separate alert severity, confidence and review
status. Preserve unreviewed candidates instead of
silently discarding them when review budgets are exhausted.

Monitor processing latency, queue depth, false alarms,
schema drift and statistical reference drift per customer.

At production scale, introduce bounded review budgets,
customer-level isolation, retry policies and backpressure.
These are proposed architectural extensions rather than
features validated by the current laptop benchmark.

## 9. Limitations

- The dataset represents one operational domain.
- Injected corruptions do not represent every
  possible real-world anomaly.
- Raw detector alerts are not confirmed errors.
- Batch detection differs from row-level recall.
- LLM evaluation uses sampled records.
- Some statistical detectors produce false alarms.
- Potential PII detection is pattern-based.
- Cost projections are not production invoices.
- Results are dependent on hardware and workload.
- The original LLM review-budget issue remains
  unresolved in the underlying implementation.

## 10. Conclusion

Rules are effective for explicit constraints.
Statistical methods improve detection of patterns
and contextual anomalies.

The optimized rules-plus-statistics pipeline
provided the strongest observed combination of
recall, throughput and modeled processing cost.

LLMs remain useful for selective semantic review,
provided that their cost, latency and uncertainty
do not compromise detection coverage.
