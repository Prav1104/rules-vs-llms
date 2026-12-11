# AI Usage and Development Workflow

## 1. AI Tools Used

- Claude: AI-assisted project scaffolding and implementation.
- ChatGPT: Environment setup, debugging, code refinement,
  testing, benchmark analysis and documentation.
- Gemini: Query-time tax calculation, rule compilation,
  natural language extraction and anomaly detection.

## 2. Project A Development and Improvements

- Gemini API configuration.
- Deterministic tax calculation.
- Versioned financial-year rule configurations.
- Financial-year mismatch protection.
- Structured input validation.
- Parser exception handling.
- Health insurance extraction improvements.
- Maximum Section 80C recognition.
- CTC ambiguity detection.
- Additional parser evaluation cases.
- Regression testing and benchmark analysis.

## 3. Project B Development and Improvements

- NYC Open Data integration.
- Real dataset profiling.
- Controlled corruption injection.
- Rule-based, statistical and LLM detector evaluation.
- Analysis of the LLM confirmation bottleneck.
- Hybrid pipeline routing optimization.
- Throughput and cost projection analysis.

## 4. Verification

The following checks were executed locally:

- 836 deterministic tax regression case executions.
- Financial-year protection tests.
- Eight invalid input validation tests.
- Fifty parser development tests.
- Twelve additional AI-generated parser tests.
- Twelve corruption-category evaluations.
- Original and optimized pipeline benchmarks.

The original held-out parser accuracy of 91.67%
was preserved after correcting the identified
CTC ambiguity failure.

## 5. Errors and Lessons

Query-time LLM tax calculations produced silent
wrong answers despite returning structured responses.

The original parser incorrectly classified parental
health insurance and accepted ambiguous CTC inputs.

The initial data quality pipeline lost detection
coverage because of the LLM candidate review budget.

These findings demonstrate the importance of
deterministic validation, regression testing,
benchmarking and careful review of AI outputs.

## 6. Remaining Technical Limitations

- Complete statutory verification remains pending.
- Official calculator comparison records require
  confirmation of their provenance.
- The test oracle is not independently certified.
- Production-scale performance is extrapolated.
- The original LLM review-budget limitation is
  bypassed in the optimized pipeline.
