# Project A — Rules vs LLMs for Income Tax Calculation

## 1. Objective

Compare three approaches to Indian salaried income tax
calculation for FY 2024-25 and FY 2025-26:

- A: Hand-coded deterministic rule engine.
- B: Query-time LLM-based tax calculation.
- C: LLM-compiled rules with deterministic execution.

The comparison evaluates correctness, latency,
determinism, cost, auditability and maintainability.

## 2. Tax Rule Sources

Reference sources:

- Income Tax Department:
  https://www.incometax.gov.in/
- Official Income Tax Calculator:
  https://eportal.incometax.gov.in/iec/foservices/#/TaxCalc/calculator
- Income-tax Act, 1961.
- Applicable Finance Acts and annual tax amendments.

Versioned rule definitions are maintained separately
for both financial years.

### Official Calculator Verification

A total of 30 test cases were manually verified against
the Income Tax Department's official income tax calculator
under both the old and new tax regimes.

The official calculator outputs were recorded in the
verification dataset and compared against the deterministic
tax engine outputs.

| Verification Metric | Result |
|---|---:|
| Test cases manually verified | 30 |
| Matching cases | 30 |
| Mismatches | 0 |
| Rupee-exact agreement | 100% |

The official calculator verification script reproduces
the comparison against the manually recorded official
calculator outputs and reports 30/30 matching cases
with zero mismatches.

This satisfies the assignment requirement of checking
at least 30 test cases against the official calculator.

The verification establishes correctness for the selected
cases but does not establish universal statutory correctness.
Complete clause-level statutory validation remains a limitation.

## 3. Benchmark Results

### FY 2024-25

| Metric | A: Rules | B: LLM | C: Compiled |
|---|---:|---:|---:|
| Test cases | 207 | 30 | 207 |
| Accuracy | 100% | 20% | 100% |
| Execution errors | 0 | 1 | 0 |
| Silent wrong answers | 0 | 23 | 0 |
| Mean latency (ms) | 0.02 | 4066.19 | 0.09 |
| P95 latency (ms) | 0.03 | 6100.67 | 0.12 |
| Determinism | 5/5 | 4/5 | 5/5 |
| Estimated cost / 1000 calls | $0 | $3.2638 | $0 |
| Traceability | 100% | 100% | 100% |

### FY 2025-26

| Metric | A: Rules | B: LLM | C: Compiled |
|---|---:|---:|---:|
| Test cases | 211 | 30 | 211 |
| Accuracy | 100% | 23.3% | 100% |
| Execution errors | 0 | 0 | 0 |
| Silent wrong answers | 0 | 23 | 0 |
| Mean latency (ms) | 0.02 | 5934.74 | 0.05 |
| P95 latency (ms) | 0.03 | 14305.82 | 0.06 |
| Determinism | 5/5 | 4/5 | 5/5 |
| Estimated cost / 1000 calls | $0 | $3.0671 | $0 |
| Traceability | 100% | 97% | 100% |

Accuracy measures agreement with the existing test
oracle, not proof of universal statutory correctness.

Additionally, 30 manually verified test cases achieved
100% rupee-exact agreement with the official Income Tax
Department calculator, providing external validation
for the selected cases.

Implementation B was evaluated on a smaller subset.
LLM costs are modeled estimates rather than invoices.
Compiled rules incur an upfront compilation cost.

Determinism was evaluated on five cases with ten
repeated executions per case.

## 4. Natural Language Parsing

| Approach | Original accuracy | Clarifications | Incorrect guesses | Mean latency |
|---|---:|---:|---:|---:|
| Rules | 98% | 16/16 | 0 | 0.3 ms |
| LLM | 94% | 15/16 | 1 | 8611.5 ms |
| Hybrid | 96% | 15/16 | 1 | 0.3 ms |

### Parser Improvements

The original rule-based parser incorrectly classified
parental health insurance as personal insurance and
failed to recognize maximum Section 80C contributions.

Targeted extraction improvements corrected these issues.

Final development benchmark:

- Descriptions: 50
- Accuracy: 100%
- Correct clarification decisions: 16/16
- Incorrect guesses: 0
- Mean latency: 0.153 ms
- Failed descriptions: 0

### Held-out Evaluation

Twelve additional AI-generated descriptions were
evaluated after the initial parser improvements.

- Correct: 11/12
- Accuracy: 91.67%

The failed case involved CTC including employer PF.
The parser incorrectly treated CTC as salary.

A targeted clarification safeguard was added and
successfully regression-tested. The original held-out
score is retained to avoid reporting a tuned result
as independent evaluation.

## 5. Financial Year Changes

| Parameter | FY 2024-25 | FY 2025-26 |
|---|---|---|
| New regime standard deduction | INR 75,000 | INR 75,000 |
| New regime rebate threshold | INR 7 lakh | INR 12 lakh |
| Maximum new regime rebate | INR 25,000 | INR 60,000 |
| New regime zero-tax slab | INR 3 lakh | INR 4 lakh |
| Old regime standard deduction | INR 50,000 | INR 50,000 |

Separate versioned rule configurations allow tax
parameters to change without rewriting the engine.

Observed LLM compilation time was approximately
4.8 seconds per financial year, excluding human
review and verification time.

### Change Management Assessment

- Hand-coded rules: financial-year parameters are
  maintained in separate versioned configurations.
- Query-time LLM: updated statutory text must be
  supplied for the requested financial year.
- LLM-compiled rules: updated rule text is compiled,
  reviewed and executed deterministically.

The stale-rule experiment demonstrated that outdated
tax provisions can produce incorrect results without
execution errors.

Financial-year validation was introduced to prevent
accidental use of an incompatible rule version.

Historical manual update durations were not recorded.
Therefore, no unsupported timing comparison is claimed.

### Implementation Change Log

| Implementation | Change mechanism | Recorded update time |
|---|---|---|
| Hand-coded rules | Update versioned tax configuration | Not separately measured |
| Query-time LLM | Supply updated financial-year rule text | Not separately measured |
| LLM-compiled rules | Compile and review updated rule configuration | Approximately 4.8 seconds for compilation; total review time not measured |

Compilation time excludes human review and statutory verification.

## 6. Stale Rules Experiment

Applying FY 2024-25 rules to FY 2025-26 test cases
produced:

- Accuracy: 39.3%
- Silent wrong answers: 128

For an annual salary of INR 15 lakh:

- Correct FY 2025-26 new regime tax: INR 97,500
- Stale FY 2024-25 new regime tax: INR 130,000
- Difference: INR 32,500

A financial-year mismatch safeguard now prevents
accidental execution using the wrong rule version.

An explicit override preserves the controlled
stale-rules experiment.

## 7. Reliability Improvements

The following safeguards were added and tested:

- Financial-year mismatch protection.
- Invalid age rejection.
- Negative monetary input rejection.
- NaN and infinity rejection.
- Unsupported financial-year rejection.
- Boolean field validation.
- Parser exception handling.
- Targeted CTC ambiguity detection.

All 836 deterministic regression case executions
passed after the structured input validation changes.

## 8. Recommended Architecture

```
Natural language input
    -> Rule-based extraction
    -> Optional LLM extraction
    -> Deterministic validation
    -> Clarification when required
    -> Versioned tax rule engine
    -> Tax calculation and explanation
```

Use LLMs for language understanding and rule
compilation, but deterministic code for final
financial calculations.

Compiled rules