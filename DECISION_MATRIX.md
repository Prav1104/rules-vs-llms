# Decision Matrix — Rules vs LLMs

## 1. Technology Selection

| Criterion | Rules | Statistics | LLM |
|---|---|---|---|
| Determinism | High | High with fixed configuration | Limited |
| Execution speed | Very high | High | Low |
| Runtime API cost | None | None | Variable |
| Explainability | High | Moderate to high | Variable |
| Explicit constraints | Excellent | Moderate | Unreliable |
| Pattern detection | Limited | Strong | Context-dependent |
| Language understanding | Limited | Limited | Strong |
| Maintenance | Manual updates | Reference updates | Prompt and model updates |

## 2. Project A — Income Tax Calculation

| Component | Recommended approach | Reason |
|---|---|---|
| Tax calculation | Rules | Exact arithmetic and reproducibility |
| Tax slab selection | Rules | Explicit statutory thresholds |
| Deductions and rebates | Rules | Financial correctness |
| Rule compilation | LLM + human review | Faster rule extraction and maintenance |
| Natural language parsing | Rules + optional LLM | Efficient extraction with semantic fallback |
| Input validation | Rules | Prevent invalid and ambiguous inputs |
| Financial-year selection | Rules | Prevent stale-rule execution |
| Tax explanations | Templates | Traceable and reproducible output |
| Rule completeness | Tests + human review | Detect missing or incorrect provisions |

### Evidence

The deterministic implementations achieved 100%
agreement with the existing oracle across 418
distinct tax cases.

Query-time LLM accuracy was 20% and 23.3%
for the two financial years on smaller samples.

The stale-rules experiment produced 128 silent
wrong answers, demonstrating the importance
of version control and financial-year validation.

The final rule-based parser achieved 100% on
development tests and 91.67% on the original
fresh AI-generated evaluation before the CTC fix.

### Decision

Use deterministic rules for financial calculations.
Use LLMs for assisted compilation and language
understanding, with validation and human review.

## 3. Project B — Data Quality Detection

| Corruption category | Selected approach | Reason |
|---|---|---|
| Schema drift | Rules + statistics | Detect structural and distribution changes |
| Type corruption | Rules | Explicit data type constraints |
| Date corruption | Rules | Deterministic date validation |
| Coordinate corruption | Rules | Geographic bounds |
| Exact duplicates | Rules | Exact matching |
| Near duplicates | Statistics | Similarity-based detection |
| Closed before created | Rules | Explicit temporal constraint |
| Null corruption | Statistics | Detect abnormal missingness |
| ZIP-borough mismatch | Rules | Reference-based validation |
| Complaint mismatch | Rules | Known category relationships |
| Resolution contradictions | Statistics | Higher observed recall |
| Potential PII | Statistics | Higher observed pattern coverage |

### Evidence

The optimized pipeline detected all twelve
corruption categories at the batch level.

Compared with the initial LLM-assisted pipeline:

- Throughput increased from 461 to 10811 rows/s.
- Resolution row recall increased from 1.5% to 90%.
- PII row recall increased from 64% to 100%.
- Runtime LLM calls decreased from 50 to zero.
- Projected monthly processing cost decreased
  from $298 to $2.

Higher recall introduced additional false alarms
for resolution contradictions.

### Decision

Use rules and statistics as the primary detection
pipeline. Use LLMs selectively for asynchronous
semantic review and explanations.

LLM confirmation should not silently discard
unreviewed deterministic alerts.

## 4. Operational Decision Framework

Use rules when:

- Constraints are explicitly defined.
- Errors have significant financial consequences.
- Reproducibility and auditability are essential.

Use statistics when:

- Abnormal patterns must be detected.
- Similarity and distributions matter.
- Fixed thresholds are insufficient.

Use LLMs when:

- Natural language interpretation is required.
- Unstructured information must be extracted.
- Semantic explanations provide additional value.

Use hybrid systems when:

- Different subtasks require different capabilities.
- Deterministic validation can constrain uncertainty.
- The benefits justify additional complexity.

## 5. Final Recommendation

Project A:
Versioned deterministic tax execution with
LLM-assisted compilation and optional extraction.

Project B:
Rules-plus-statistics detection with optional
asynchronous LLM review.

The recommended LLM review architecture is a
proposed production design, not a fully validated
implementation.

The benchmark results support these decisions
within the tested workloads. They do not establish
universal superiority across all applications.

Cost projections exclude production infrastructure
and human review expenses.
