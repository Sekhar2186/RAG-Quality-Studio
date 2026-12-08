# RAG Quality Studio

### Evaluate. Diagnose. Improve.

A local-first evaluation and reliability analysis platform for Retrieval-Augmented Generation (RAG) systems.

RAG Quality Studio helps developers measure retrieval effectiveness, evaluate generated answers, detect unsupported claims, diagnose failures, compare configurations and assess deployment readiness using structured evaluation evidence.

## Project Highlights

- End-to-end RAG evaluation platform.
- Independent external RAG system integration.
- Semantic and claim-level faithfulness evaluation.
- Evidence-grounded failure diagnosis.
- Actionable improvement recommendations.
- Configuration comparison and Top-K optimization.
- Deployment readiness assessment.
- Persistent reports with SHA-256 integrity verification.
- PDF, CSV and JSON report exports.
- Browser workspace persistence and saved assessment restoration.
- Local AI inference without paid API keys.
- 2,224 passing automated tests across the platform and demonstration application.

## Problem Statement

Retrieval-Augmented Generation systems combine document retrieval with language model generation. However, retrieving documents does not guarantee that generated answers are correct, complete or supported by evidence.

Common reliability problems include:

- Retrieval of irrelevant documents.
- Missing essential evidence.
- Unsupported generated claims.
- Incorrect or misleading citations.
- Failure to abstain when information is unavailable.
- Quality degradation following configuration changes.
- Excessive response latency.

Evaluating these systems using a single metric can conceal important failure modes.

RAG Quality Studio addresses this problem through a unified, multi-metric evaluation and diagnostic workflow.

## Objectives

1. Measure retrieval quality using labelled evidence.
2. Evaluate generated answers using deterministic and semantic metrics.
3. Assess whether generated claims are supported by retrieved evidence.
4. Identify likely causes of RAG failures.
5. Provide actionable improvement recommendations.
6. Compare alternative RAG configurations.
7. Support evidence-based deployment decisions.
8. Preserve reproducible evaluation reports.

## System Architecture

```mermaid
flowchart TD
    A[Next.js Evaluation Workspace] --> B[FastAPI Backend]
    B --> C[Project and Dataset Management]
    B --> D[External RAG Integration]
    B --> E[Internal RAG Pipeline]
    D --> F[Independent RAG Application]
    E --> G[ChromaDB Vector Store]
    F --> H[Retrieved Evidence and Generated Answers]
    E --> H
    H --> I[Evaluation Engine]
    I --> J[Retrieval Metrics]
    I --> K[Semantic Evaluation]
    I --> L[Claim-Level Faithfulness]
    K --> M[MiniLM Embeddings]
    L --> N[Local Ollama Judge]
    J --> O[Failure Diagnosis]
    K --> O
    L --> O
    O --> P[Improvement Advisor]
    P --> Q[Configuration Comparison]
    Q --> R[Deployment Readiness]
    I --> S[Persistent Assessment Reports]
    R --> S
    S --> T[(SQLite)]
    S --> U[PDF CSV JSON Exports]
```

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript |
| Styling | Tailwind CSS |
| Visualization | Recharts |
| Backend | FastAPI, Python |
| Database | SQLite, SQLAlchemy |
| Validation | Pydantic |
| Vector storage | ChromaDB |
| Embeddings | Sentence Transformers |
| Semantic model | all-MiniLM-L6-v2 |
| Local language model | Qwen 2.5 1.5B |
| Local inference | Ollama |
| Demonstration retrieval | TF-IDF and cosine similarity |
| PDF processing | PyMuPDF |
| PDF generation | ReportLab |
| Testing | pytest, TypeScript, ESLint |
| Version control | Git and GitHub |

## Core Features

### Project and Dataset Management

Create evaluation projects, upload documents, manage benchmark datasets and define reference answers and relevant evidence.

### Internal RAG Evaluation

Index documents, retrieve relevant chunks, generate answers and evaluate retrieval and generation performance.

### External RAG Integration

Evaluate independent RAG applications through configurable local HTTP connections or imported execution traces.

External applications can be assessed without replacing their retrieval or generation implementations.

### Automated Assessment

Evaluate retrieval, generated answers, citations, faithfulness and latency through a unified assessment workflow.

### Trace Inspector

Inspect individual questions, generated answers, retrieved evidence, citations and evaluation results.

### Failure Intelligence

Identify likely retrieval, generation, citation and evidence-related failures using structured diagnostic rules.

### Improvement Advisor

Generate recommendations based on observed failures and evaluation evidence.

### Version Comparison

Compare RAG configurations using matched questions and compatible evaluation settings.

### Top-K Optimization

Investigate the relationship between retrieval depth, evidence coverage, answer quality and latency.

### Deployment Readiness

Assess available evaluation evidence against configurable quality gates and readiness policies.

Readiness assessments are decision-support tools, not production safety certifications.

### Persistent Reporting

Save assessment snapshots, verify payload integrity, export reports and restore previous assessments into the active workspace.

## Evaluation Metrics

| Metric | Purpose |
|---|---|
| Precision@K | Measures relevant retrieved evidence relative to retrieval depth |
| Recall@K | Measures coverage of labelled relevant evidence |
| Mean Reciprocal Rank | Measures the ranking of the first relevant result |
| Exact Match | Compares generated and reference answers |
| Semantic Similarity | Measures embedding-based answer similarity |
| Citation Validity | Checks whether cited identifiers exist in retrieved evidence |
| Faithfulness | Estimates support for generated claims using retrieved evidence |
| Diagnostic Faithfulness | Uses provisionally eligible faithfulness assessments |
| Generation Latency | Measures answer generation time |
| Execution Coverage | Measures successful execution and metric availability |

Citation validity does not establish citation entailment. Semantic similarity does not establish factual correctness.

## Faithfulness Reliability

The faithfulness evaluation pipeline incorporates:

- Question-aware claim extraction.
- Individual claim verification.
- Evidence-grounded support assessment.
- Claim identity validation.
- Numerical consistency auditing.
- Extraction integrity safeguards.
- Reliability classification.
- Manual review indicators.

Automated faithfulness scores remain provisional and are not treated as verified human judgments.

## Installation

### Prerequisites

- Python 3.10 or compatible environment.
- Node.js compatible with Next.js 16.
- npm.
- Git.
- Ollama.
- Internet access for initial dependency and model downloads.

The project was developed using a MacBook Air M1 with 8 GB RAM.

### Clone the Repository

```bash
git clone https://github.com/Sekhar2186/RAG-Quality-Studio.git
cd RAG-Quality-Studio
```

### Backend Setup

```bash
cd backend

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Local Model Setup

Install Ollama from https://ollama.com.

Start Ollama and download the local model:

```bash
ollama pull qwen2.5:1.5b
```

Verify availability:

```bash
ollama list
```

The sentence-transformer embedding model is downloaded when first required if it is not already cached.

### Start the Backend

From the backend directory:

```bash
source .venv/bin/activate

python -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000
```

Backend API: http://127.0.0.1:8000

Swagger documentation: http://127.0.0.1:8000/docs

Health endpoint: http://127.0.0.1:8000/health

### Frontend Setup

Open a separate terminal from the repository root:

```bash
cd frontend
npm ci
```

Create `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

Start the frontend:

```bash
npm run dev
```

Application: http://localhost:3000

## Independent Demonstration Application

The repository includes a separate College Helpdesk RAG application under:

```text
examples/college-helpdesk-rag/
```

It uses synthetic college policies, TF-IDF retrieval and local Qwen generation.

Two configurations are available:

- Baseline: retrieval Top-K = 3.
- Candidate: retrieval Top-K = 1.

The demonstration application runs independently from the evaluation platform and exposes its own HTTP API.

See `docs/DEMO.md` for the complete demonstration workflow.

## Scientific Evaluation

A controlled experiment was conducted to investigate how retrieval depth affects RAG performance.

### Experimental Setup

| Parameter | Value |
|---|---|
| Knowledge base | 15 synthetic college policy documents |
| Benchmark questions | 60 |
| Question categories | 6 |
| Calibration split | 20 questions |
| Held-out split | 40 questions |
| Baseline retrieval depth | 3 |
| Candidate retrieval depth | 1 |
| Evaluation depth | 3 |
| Attempted executions | 120 |
| Accepted executions | 117 |
| Rejected executions | 3 |
| Execution success rate | 97.5% |

The benchmark includes direct, paraphrased, conditional, multi-evidence, unanswerable and false-premise questions.

### Paired Experimental Results

| Metric | Baseline K=3 | Candidate K=1 |
|---|---:|---:|
| Precision@3 | 38.78% | 31.29% |
| Recall@3 | 96.94% | 83.67% |
| MRR | 95.92% | 93.88% |
| Exact Match | 3.45% | 5.17% |
| Semantic Similarity | 70.73% | 70.67% |
| Raw Faithfulness | 73.15% | 71.30% |
| Diagnostic Faithfulness | 74.04% | 72.12% |
| Citation Validity | 100% | 100% |
| Generation Latency | 1.125 s | 0.972 s |
| Total Latency | 1.129 s | 0.976 s |

These results use metric-specific matched question subsets. Sample sizes and coverage are documented in the scientific analysis files.

The 100% citation validity result applies to eligible accepted responses. Three invalid or missing-citation executions were rejected and preserved separately.

### Key Findings

- Reducing retrieval depth improved paired generation latency by approximately 13.63%.
- Retrieval recall decreased by approximately 13.27 percentage points.
- Semantic similarity remained almost unchanged despite retrieval degradation.
- Multi-evidence questions were particularly affected by reduced retrieval depth.
- Valid citation identifiers did not guarantee supported factual claims.
- Both configurations demonstrated limitations in abstention behavior.

For the evaluated knowledge base, Top-K = 3 is preferred when evidence coverage is prioritized.

### Evaluator Reliability

Of the 117 accepted responses:

- 108 received provisionally usable faithfulness assessments.
- 7 required manual review.
- 2 had insufficient retrieved evidence.

Diagnostic faithfulness coverage was approximately 92.31%.

This represents assessment coverage, not evaluator accuracy.

### Scientific Artifacts

The `scientific/` directory contains:

- Benchmark generation scripts.
- Benchmark questions and dataset splits.
- Raw experimental execution records.
- Automated evaluation scripts.
- Detailed evaluation results.
- Paired metric summaries.
- Human annotation worksheets.
- Scientific methodology and findings.

The primary experiment is identified by:

```text
20261201_053504_457603
```

Human reference verification, evaluator agreement analysis and threshold calibration remain pending.

## Testing and Quality Assurance

| Test suite | Passing tests |
|---|---:|
| RAG Quality Studio backend | 2,055 |
| Independent RAG application | 169 |
| Total | 2,224 |

Run backend tests:

```bash
cd backend
source .venv/bin/activate
python -m pytest -q
```

Run frontend checks:

```bash
cd frontend

npx tsc --noEmit
npm run lint
npm run build
```

The application also underwent manual acceptance testing for report restoration, browser refresh persistence, assessment navigation and workspace clearing.

## Repository Structure

```text
RAG-Quality-Studio/
├── backend/
├── frontend/
├── examples/
│   └── college-helpdesk-rag/
├── scientific/
│   ├── datasets/
│   ├── results/
│   ├── annotations/
│   ├── analysis/
│   ├── benchmark.json
│   ├── methodology.md
│   └── findings.md
├── docs/
│   ├── DEMO.md
│   ├── PHASE18_EVALUATION_RELIABILITY.md
│   └── PHASE19_FINAL_VERIFICATION.md
├── README.md
└── .gitignore
```

## Security and Reliability Considerations

- External HTTP execution uses restricted local endpoint configuration.
- Request and response structures are validated.
- Failed executions are preserved explicitly.
- Assessment snapshots include payload integrity verification.
- Missing metrics are distinguished from zero-valued metrics.
- Local model assessments include reliability limitations.
- Database files, environment credentials and model weights are excluded from version control.

The application is intended for local development and academic evaluation. It is not designed as a publicly exposed, authenticated multi-user production service.

## Limitations

- The scientific experiment uses a single synthetic knowledge base.
- Benchmark reference answers have not completed independent human verification.
- Human-evaluator agreement has not been established.
- Automated evaluator thresholds have not been calibrated using human labels.
- The generator and default judge use the same model family.
- Claim extraction and verification can produce errors.
- Latency observations depend on hardware and model state.
- Statistical significance has not been established.
- Browser workspace persistence is subject to storage limits.
- Dependency ranges and model tags do not guarantee identical environments.
- Saved local database records are not distributed with the repository.

## Evaluation Reliability Updates (Phases 18–19)

- **Grounding UI:** Separates lexical overlap from claim-level verification verdicts (`Supported`, `Contradicted`, `Insufficient evidence`, `Mixed evidence support`, `Verification unavailable`, `Evaluator review required`, `Abstention`).
- **Retrieval Consistency:** Distinguishes `complete_retrieval`, `partial_retrieval`, `retrieval_failure`, `unknown`, and `not_applicable` separately from recall threshold pass/fail.
- **Evidence-Aware Generation Diagnosis:** Treats semantic similarity as a diagnostic signal rather than standalone failure proof, emitting `review_recommended` and `semantic_similarity_warning` when grounding passes.
- **Abstention & Scope Preservation:** Deterministically separates explicit abstentions from substantive factual claims and marks pure abstentions as `not_applicable` for faithfulness.
- **Evaluator Versioning:** Tracks `evaluator_version` (`phase18_v1`) and blocks incompatible cross-version comparisons.

Detailed verification notes are recorded in `docs/PHASE18_EVALUATION_RELIABILITY.md` and `docs/PHASE19_FINAL_VERIFICATION.md`. Human evaluation and threshold calibration remain pending.

## Future Scope

- Independent human evaluation and threshold calibration.
- Adaptive retrieval depth.
- Improved abstention detection.
- Multi-domain benchmark evaluation.
- Independent judge model comparison.
- Continuous RAG regression evaluation.
- Authenticated multi-user deployment.

## Conclusion

RAG Quality Studio provides a unified workflow for evaluating, diagnosing and improving Retrieval-Augmented Generation systems.

The controlled experiment demonstrates that optimizing one performance dimension, such as latency, can degrade another, such as evidence coverage. Multi-metric evaluation is therefore essential for understanding RAG reliability.

## Author

Academic Mini Project — Computer Science and Engineering

GitHub: https://github.com/Sekhar2186/RAG-Quality-Studio