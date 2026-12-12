# Rules vs LLMs

A comparative study of deterministic rule-based systems, Large Language Models (LLMs), statistical methods, and hybrid architectures for structured computation and data quality validation.

The project evaluates these approaches across two domains, focusing on accuracy, determinism, explainability, latency, computational cost, and maintainability.

## 1. Project Overview

### Project A: Indian Income Tax Computation

A tax computation system for salaried individuals supporting the old and new tax regimes for FY 2024-25 and FY 2025-26.

Three implementation strategies are evaluated:

- Implementation A: Deterministic, manually defined tax rules.
- Implementation B: Query-time tax computation using an LLM.
- Implementation C: LLM-generated structured rules executed through a deterministic engine.

The system also includes natural language input processing, clarification mechanisms, input validation, statutory references, and financial-year consistency checks.

### Project B: Data Quality and Anomaly Detection

A data validation framework evaluated on 300,000 records from the NYC 311 Service Requests dataset.

The system compares:

- Deterministic rule-based detection.
- Statistical anomaly detection.
- LLM-based anomaly detection.
- Hybrid detection pipelines.

The evaluation covers 12 categories of data corruption, including structural, statistical, semantic, temporal, and privacy-related anomalies.

## 2. System Architecture

### Project A

```text
Natural Language Input
          |
          v
Input Extraction and Validation
          |
          v
Clarification of Missing Information
          |
          v
Structured Tax Input
          |
          +-----------------------+
          |                       |
          v                       v
Deterministic Engine       Query-Time LLM
          |
          v
Versioned Tax Rules
          |
          v
Old and New Regime Computation
          |
          v
Tax Breakdown and Recommendation
```

The compiled-rule implementation separates rule generation from rule execution. An LLM generates structured tax rules, which are reviewed and approved before deterministic execution.

### Project B

```text
NYC 311 Dataset
       |
       v
Data Loading and Profiling
       |
       v
Data Validation Pipeline
       |
       +-------------------------+
       |            |            |
       v            v            v
     Rules      Statistics      LLM
       |            |            |
       +------------+------------+
                    |
                    v
          Configurable Routing
                    |
                    v
          Anomaly Detection Report
                    |
                    v
       Performance and Cost Analysis
```

The hybrid pipeline selects detection methods according to the characteristics of each anomaly category.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Data processing | Pandas, NumPy |
| Statistical analysis | NumPy, Scikit-learn |
| Cloud LLM | Google Gemini |
| Optional local LLM | Ollama |
| Rule representation | JSON |
| Dataset source | NYC Open Data |
| Configuration | Environment variables, JSON |
| Version control | Git |

## 4. Repository Structure

```text
rules-vs-llms/
├── common/
│   └── llm.py
├── project_a/
│   ├── app.py
│   ├── compiler.py
│   ├── engine.py
│   ├── engine_llm.py
│   ├── evaluate.py
│   ├── models.py
│   ├── parser.py
│   ├── rules/
│   ├── rule_text/
│   ├── compiled/
│   ├── tests/
│   └── results/
├── project_b/
│   ├── data/
│   ├── detectors/
│   │   ├── base.py
│   │   ├── rules.py
│   │   ├── stats.py
│   │   └── llm_review.py
│   ├── data_io.py
│   ├── download.py
│   ├── evaluate.py
│   ├── injector.py
│   ├── pipeline.py
│   ├── pipeline_config.json
│   ├── profile_data.py
│   ├── reference.py
│   ├── scale.py
│   ├── synthetic.py
│   └── results/
├── .env.example
├── .gitignore
├── requirements.txt
├── run_all.py
├── RESULTS_A.md
├── RESULTS_B.md
├── DECISION_MATRIX.md
├── AI_USAGE.md
└── README.md
```

## 5. Installation

### Prerequisites

- Python 3.10 or higher
- Git
- Internet access for dependency installation and dataset acquisition
- Gemini API credentials or Ollama for LLM-enabled experiments

Clone the repository:

```bash
git clone https://github.com/Prav1104/rules-vs-llms.git
cd rules-vs-llms
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create the environment configuration:

```bash
cp .env.example .env
```

## 6. Environment Configuration

### Deterministic Execution

Configure the environment file:

```env
LLM_BACKEND=none
```

This configuration enables execution without external LLM API calls.

### Google Gemini

Obtain an API key from Google AI Studio:

https://aistudio.google.com/

Configure the environment:

```env
LLM_BACKEND=gemini
GEMINI_API_KEY=your_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_RPM=4
```

Gemini was used for the recorded LLM-enabled experiments.

### Ollama

Ollama provides an optional local inference backend.

Install Ollama from:

https://ollama.com/

Download a compatible model:

```bash
ollama pull qwen2.5:7b-instruct
```

Configure the environment:

```env
LLM_BACKEND=ollama
```

Ensure the Ollama service is running before executing LLM-dependent components.

Local inference performance depends on available hardware resources. The reported LLM benchmarks were obtained using Gemini rather than Ollama.

## 7. Dataset Acquisition

Project B uses the NYC 311 Service Requests dataset.

Source:

https://data.cityofnewyork.us/

Dataset identifier:

```text
erm2-nwe9
```

Download the sampled 2023 dataset:

```bash
python -m project_b.download --random-days 60 --per-day 5000
```

The dataset is stored at:

```text
project_b/data/nyc311_2023.csv
```

The experimental dataset contains 300,000 records and 16 columns.

A synthetic dataset is available as a fallback for development and offline testing when the real dataset is unavailable. Synthetic-data results should be distinguished from real-data experimental results.

Datasets are excluded from version control and can be acquired or generated locally.

## 8. Running the Project

### Deterministic Evaluation

Execute both projects without external LLM calls:

```bash
python run_all.py
```

Execute individual projects:

```bash
python run_all.py --only a
```

```bash
python run_all.py --only b
```

### LLM-Enabled Evaluation

After configuring an LLM backend:

```bash
python run_all.py --llm
```

LLM-enabled execution time depends on model latency, API rate limits, and cache availability.

Evaluation commands may regenerate existing result files. Recorded benchmark artifacts should be preserved separately when comparing experimental runs.

## Reproducibility and Benchmark Preservation

Both projects were successfully executed end-to-end in offline mode from a fresh GitHub clone on an Apple Silicon Mac using Python 3.13.

### Execution

```
pip install -r requirements.txt
python run_all.py
```

For live Gemini-dependent evaluations:

```
python run_all.py --llm
```

The runner automatically configures SSL certificates, validates the NYC 311 dataset and preserves existing benchmark artifacts.

### Results directories

- `benchmarks/historical/project_a/` — Original Project A benchmark results, including LLM evaluations.
- `benchmarks/historical/project_b/` — Original Project B benchmark results, including LLM evaluations.
- `project_a/results/` — Fresh Project A evaluation results.
- `project_b/results/` — Fresh Project B evaluation results.

### Verification status

- 836 successful deterministic tax calculation test executions across both financial years.
- 30/30 recorded official calculator comparisons matched.
- 300,000 real NYC 311 records downloaded and validated.
- All 12 corruption types evaluated using rule-based and statistical detectors.
- Optimized hybrid pipeline achieved 100% batch-level detection across the tested corruption types.
- Latest measured hybrid throughput: approximately 10,790 rows per second.

### Reproducibility limitations

The complete offline workflow has been successfully rerun. Historical LLM benchmark results are preserved, but live LLM experiments have not been rerun during the final fresh-clone verification. The current runner does not reproduce every historical experiment.

LLM outputs, execution latency and throughput may vary across runs, model versions, API availability and hardware configurations. Infrastructure cost estimates are projections rather than measured production costs.

## 9. Project A: Tax Computation System

### Supported Financial Years

- FY 2024-25
- FY 2025-26

### Core Features

- Old and new tax regime computation.
- Financial-year-specific tax slabs.
- Age-dependent exemption limits.
- Standard deductions.
- House Rent Allowance exemptions.
- Supported deductions under Sections 80C, 80CCD(1B), and 80D.
- Supported home loan interest deductions.
- Section 87A rebates.
- Surcharge and marginal relief calculations.
- Health and education cess.
- Statutory rounding.
- Structured tax breakdowns.
- Financial-year consistency validation.
- Natural language input extraction.
- Clarification of incomplete or ambiguous information.

### Interactive Tax Calculator

```bash
python -m project_a.app
```

Example input:

```text
I am 28 years old, earn 15 lakh annually,
and invest 1.5 lakh in PPF.
```

The application extracts relevant financial information, requests clarification where necessary, and computes tax under both regimes.

### Rule Compilation

The rule compiler converts natural language tax provisions into structured JSON configurations.

For FY 2024-25:

```bash
python -m project_a.compiler compile --fy 2024-25
python -m project_a.compiler review --fy 2024-25
python -m project_a.compiler approve --fy 2024-25
```

For FY 2025-26:

```bash
python -m project_a.compiler compile --fy 2025-26
python -m project_a.compiler review --fy 2025-26
python -m project_a.compiler approve --fy 2025-26
```

The review stage exposes differences between generated and reference rules. Approval enables deterministic execution of the compiled configuration.

Schema validation and approval do not independently establish statutory correctness. Generated rules require substantive review before operational use.

### Calculator Reference Checks

The reference comparison records are stored in:

```text
project_a/tests/official_checks.csv
```

Execute the comparison:

```bash
python -m project_a.tests.check_official
```

The script compares saved reference values against expected tax amounts. It does not automatically retrieve or independently verify values from the government calculator.

Official calculator:

https://eportal.incometax.gov.in/iec/foservices/#/TaxCalc/calculator

Thirty test cases were manually verified against
the official Income Tax Department calculator.

All 30 recorded comparisons matched exactly,
with zero mismatches.

The verification script reproduces the comparison
against the saved official calculator values.

## 10. Project A: Experimental Results

The deterministic implementations were evaluated against 418 generated test cases across two financial years.

### Tax Computation Accuracy

| Implementation | FY 2024-25 | FY 2025-26 |
|---|---:|---:|
| Hand-written rules | 100% | 100% |
| Query-time LLM | 20.0% | 23.3% |
| LLM-compiled rules | 100% | 100% |

The deterministic implementations were evaluated on 207 and 211 cases respectively. The query-time LLM was evaluated on a smaller sample of 30 cases per financial year.

Accuracy represents agreement with the project test oracle rather than independently certified statutory correctness.

### Mean Execution Latency

| Implementation | FY 2024-25 | FY 2025-26 |
|---|---:|---:|
| Hand-written rules | 0.02 ms | 0.02 ms |
| Query-time LLM | 4066.19 ms | 5934.74 ms |
| LLM-compiled rules | 0.09 ms | 0.05 ms |

### Natural Language Processing

| Method | Development-set accuracy |
|---|---:|
| Initial rule-based parser | 98% |
| LLM-based parser | 94% |
| Initial hybrid parser | 96% |
| Refined rule-based parser | 100% |

The refined rule-based parser correctly handled all 16 clarification cases in the 50-description development set.

An additional 12-case evaluation initially achieved 91.67% accuracy. The identified CTC ambiguity was subsequently addressed through an explicit clarification mechanism. The original evaluation is preserved for transparency.

### Financial-Year Consistency

Applying FY 2024-25 rules to FY 2025-26 inputs produced:

- Accuracy: 39.3%.
- Silent incorrect results: 128.

The engine includes a financial-year consistency guard to prevent accidental execution with stale rules. An explicit override supports controlled stale-rule experiments.

## 11. Project B: Data Quality Framework

### Supported Anomaly Categories

| Category | Detection approach |
|---|---|
| Renamed or dropped columns | Rules and statistics |
| Column type changes | Rules |
| Date format inconsistencies | Rules |
| Swapped latitude and longitude | Rules |
| Exact duplicates | Rules |
| Near duplicates | Statistics |
| Agency-specific null spikes | Statistics |
| Invalid date ordering | Rules |
| ZIP and borough inconsistencies | Rules |
| Complaint and descriptor inconsistencies | Rules |
| Resolution and status contradictions | Statistics |
| Personal data in free-text fields | Statistics |

The routing configuration is defined in:

```text
project_b/pipeline_config.json
```

LLM-based detection remains available for comparative experiments and configurable review workflows.

### Execute the Hybrid Pipeline

```bash
python -m project_b.pipeline
```

### Generate Scale and Cost Projections

```bash
python -m project_b.scale
```

## 12. Project B: Experimental Results

### Optimized Pipeline

| Metric | Recorded result |
|---|---:|
| Dataset size | 300,000 records |
| Benchmark records processed | 130,400 |
| Corruption categories | 12 |
| Batch detection rate | 100% |
| Execution time | 12.06 seconds |
| Processing throughput | 10,811 rows/second |
| LLM API calls | 0 |
| LLM API cost | USD 0 |

A subsequent execution reproduced the same detection results with a runtime of approximately 12.51 seconds.

### Row-Level Detection

| Anomaly category | Recall |
|---|---:|
| Date format inconsistencies | 100% |
| Swapped coordinates | 100% |
| Exact duplicates | 100% |
| Near duplicates | 89.5% |
| Null spikes | 100% |
| Invalid date ordering | 100% |
| ZIP and borough inconsistencies | 100% |
| Complaint and descriptor inconsistencies | 100% |
| Resolution and status contradictions | 90.0% |
| Personal data detection | 100% |

Schema and column-type anomalies are evaluated at batch level.

The reported detection metrics are based on controlled corruption-injection experiments. They do not establish equivalent accuracy on all naturally occurring anomalies.

### Pipeline Optimization

| Metric | LLM-enabled baseline | Optimized pipeline |
|---|---:|---:|
| Records processed | 130,400 | 130,400 |
| Execution time | 282.78 s | 12.06 s |
| Throughput | 461 rows/s | 10,811 rows/s |
| LLM calls | 50 | 0 |
| Resolution anomaly recall | 1.5% | 90.0% |
| Personal data recall | 64.0% | 100% |
| Projected monthly cost | USD 298 | USD 2 |

The optimized pipeline achieved approximately 23.4 times higher throughput by removing synchronous LLM confirmation from selected anomaly detection paths.

This optimization increases false-alarm rates for some anomaly categories. The resulting trade-offs are documented in RESULTS_B.md.

Monthly costs are modeled estimates for processing 50 million records per day, rather than measured production infrastructure expenses.

## 13. Design Principles

The system adopts the following architectural principles:

- Deterministic execution for explicitly defined computational requirements.
- Structured and versioned rule configurations.
- Separation of rule generation from rule execution.
- Input validation before financial computation.
- Clarification instead of unsupported assumptions.
- Statistical methods for distribution-dependent anomalies.
- Selective use of LLMs for semantic interpretation.
- Reproducible evaluation using controlled test cases.
- Explicit measurement of accuracy, latency, throughput, and cost.
- Preservation of baseline results for comparative analysis.

## 14. Limitations

### Tax Computation

- The tax engine covers a defined subset of salaried individual taxation.
- Generated test cases and the reference oracle may share assumptions.
- Complete statutory verification requires independent review of applicable provisions.
- Natural language extraction may encounter unsupported or ambiguous financial descriptions.
- Query-time LLM results depend on model behavior and configuration.

### Data Quality Detection

- Injected corruptions may not represent every production anomaly.
- Statistical detectors depend on reference data quality.
- Semantic detectors can produce false positives.
- Personal data detection does not guarantee identification of every sensitive-data category.
- The optimized pipeline bypasses the synchronous LLM confirmation bottleneck rather than correcting its underlying candidate-budget behavior.
- Scale and cost projections exclude several production infrastructure and operational expenses.

## 15. Troubleshooting

| Issue | Resolution |
|---|---|
| Missing Python dependency | Activate the virtual environment and install requirements |
| LLM backend unavailable | Verify backend configuration and service availability |
| Gemini rate-limit error | Reduce GEMINI_RPM or retry after the rate-limit window |
| Compiled rules unavailable | Execute the compilation and review workflow |
| Dataset unavailable | Execute the dataset download command |
| Synthetic dataset warning | Acquire the real NYC 311 dataset for real-data evaluation |
| Financial-year mismatch | Select the appropriate financial-year rule configuration |

API credentials, virtual environments, local caches, downloaded datasets, and generated binary artifacts are excluded from version control.

## 16. Documentation

| Document | Description |
|---|---|
| [RESULTS_A.md](RESULTS_A.md) | Tax computation experiments and evaluation |
| [RESULTS_B.md](RESULTS_B.md) | Data quality experiments and pipeline analysis |
| [DECISION_MATRIX.md](DECISION_MATRIX.md) | Comparative architectural decisions |
| [AI_USAGE.md](AI_USAGE.md) | AI-assisted development methodology and technical verification |
| [Project A Results](project_a/results/) | Tax computation benchmark artifacts |
| [Project B Results](project_b/results/) | Data quality benchmark artifacts |
| [LLM Baseline](project_b/results/baseline_llm/) | Original LLM-enabled pipeline measurements |

## 17. Conclusion

The experimental results demonstrate that deterministic systems provide substantial advantages for explicitly defined computational tasks, particularly in accuracy, consistency, latency, and operational cost.

Statistical methods complement deterministic rules when detecting distribution-dependent and less explicitly defined anomalies.

LLMs provide useful capabilities for natural language interpretation, structured rule generation, and semantic analysis. However, their integration requires careful validation and evaluation.

A hybrid architecture that combines deterministic execution, statistical detection, and selective LLM integration provides a practical balance between reliability, flexibility, explainability, and computational efficiency.