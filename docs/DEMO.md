# RAG Quality Studio — Demonstration Guide

## Objective

Demonstrate how RAG Quality Studio evaluates an independent RAG application, identifies reliability problems and compares alternative retrieval configurations.

## Architecture

Three independent processes are used:

| Process | Port |
|---|---:|
| RAG Quality Studio frontend | 3000 |
| RAG Quality Studio backend | 8000 |
| College Helpdesk RAG | 9000 |

Ollama provides local model inference on port 11434.

## Step 1 — Start Ollama

Ensure Ollama is running and the required model is installed.

```bash
ollama list
```

If necessary:

```bash
ollama pull qwen2.5:1.5b
```

## Step 2 — Start the Evaluation Backend

From the repository root:

```bash
cd backend
source .venv/bin/activate

python -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000
```

Verify:

```bash
curl http://127.0.0.1:8000/health
```

## Step 3 — Start the Frontend

In another terminal, from the repository root:

```bash
cd frontend
npm run dev
```

Open http://localhost:3000.

## Step 4 — Start the Independent Baseline RAG

In another terminal, from the repository root:

```bash
source backend/.venv/bin/activate

cd examples/college-helpdesk-rag

python -m pip install -r requirements.txt

python -m uvicorn main:app \
  --host 127.0.0.1 \
  --port 9000
```

The baseline uses retrieval Top-K = 3.

Verify:

```bash
curl http://127.0.0.1:9000/health
```

Test the application:

```bash
curl -X POST http://127.0.0.1:9000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the minimum attendance requirement?"}'
```

The response contains the generated answer, retrieved evidence, citation identifiers, generation status and timing information.

## Step 5 — Create an Evaluation Project

In RAG Quality Studio:

1. Open Projects.
2. Create a project named College Helpdesk Evaluation.
3. Open Datasets.
4. Create an evaluation dataset.
5. Import a compatible benchmark dataset.

The scientific calibration and held-out datasets are available under `scientific/datasets/`.

Use a small number of questions for the live presentation to minimize execution time.

## Step 6 — Configure the External Connection

Open External Connections and create a connection.

| Setting | Value |
|---|---|
| Connection name | College Helpdesk Baseline |
| Endpoint | http://127.0.0.1:9000/ask |
| HTTP method | POST |
| Timeout | 120 seconds |
| Question field | question |
| Answer path | answer |
| Contexts path | retrieved_contexts |
| Citations path | citation_ids |
| Generation time path | generation_time_seconds |
| Context ID field | id |
| Context text field | text |
| Context score field | score |

Test the connection before running an assessment.

## Step 7 — Run the Baseline Assessment

Open Automated Assessment.

Select the project, connection and dataset.

Use:

- Evaluation K = 3.
- Semantic evaluation enabled.
- Faithfulness evaluation enabled.
- Failure diagnosis enabled.
- Improvement advice enabled.

For a live demonstration, select three questions.

Run the assessment and inspect the execution results.

Successful execution traces are persisted and evaluated. Failed executions are retained separately.

## Step 8 — Inspect Evaluation Results

Demonstrate:

- Retrieval precision and recall.
- Reciprocal rank.
- Exact match and semantic similarity.
- Citation validity.
- Faithfulness and reliability indicators.
- Generation latency.
- Failure diagnosis.
- Improvement recommendations.

Explain that no single metric establishes overall RAG reliability.

## Step 9 — Start the Candidate Configuration

Stop the independent baseline application using Ctrl+C.

From the independent application directory:

```bash
python -m uvicorn optimized_app:app \
  --host 127.0.0.1 \
  --port 9000
```

The candidate uses retrieval Top-K = 1.

Verify the active configuration using:

```bash
curl http://127.0.0.1:9000/health
```

Both configurations use the same endpoint, so the currently running server determines which configuration is evaluated.

## Step 10 — Run the Candidate Assessment

Create or select a connection named College Helpdesk Candidate.

Use the same dataset, question selection and evaluation settings as the baseline.

Run the candidate assessment.

## Step 11 — Compare Configurations

Open Version Comparison.

Select the baseline and candidate runs.

Compare retrieval metrics, answer quality, faithfulness, latency and failure resolution.

Explain the trade-off between retrieving more evidence and reducing context size.

## Step 12 — Demonstrate Deployment Readiness

Open Deployment Readiness.

Select an evaluation run and review the available evidence against the configured policy.

Explain that a small demonstration dataset is insufficient to establish production readiness.

## Step 13 — Demonstrate Persistent Reports

Open Reports.

Demonstrate:

- PDF export.
- CSV export.
- JSON export.
- SHA-256 payload verification.
- Saved evidence inspection.
- Load into Workspace.
- Assessment restoration after browser refresh.

Loading saved reports does not require regenerating answers.

## Step 14 — Present Scientific Results

The completed controlled experiment contains 60 benchmark questions and 120 attempted executions.

The primary experimental files are located in:

```text
scientific/results/experiment_20261201_053504_457603.json
```

```text
scientific/analysis/20261201_053504_457603/
```

The main conclusion is that reducing retrieval Top-K from three to one improved generation latency but reduced evidence coverage.

Present the completed scientific results instead of rerunning the entire experiment during the live demonstration.

## Recommended Presentation Sequence

| Demonstration | Approximate time |
|---|---:|
| Project overview | 1 minute |
| External RAG application | 1 minute |
| Automated assessment | 1–2 minutes |
| Trace inspection and failure diagnosis | 2 minutes |
| Version comparison | 1 minute |
| Scientific findings | 2 minutes |
| Reports and readiness | 1 minute |

## Troubleshooting

### Backend disconnected

Verify that the evaluation backend is running on port 8000.

### External connection failed

Verify that the independent RAG application is running on port 9000 and the configured endpoint is correct.

### Local model unavailable

Verify Ollama connectivity and the installed model list.

### Slow model evaluation

Stop unnecessary applications and use a small demonstration dataset.

### No saved reports after cloning

Local SQLite databases are intentionally excluded from GitHub. Create an assessment to generate new reports.

### Assessment unavailable after refresh

Check browser local storage availability or restore the assessment again from Reports.

## Important Limitations

The demonstration uses synthetic college policies. Automated faithfulness assessments are provisional. Human validation and evaluator threshold calibration remain pending.

The demonstration establishes application functionality and illustrates experimental trade-offs, not certified production reliability.