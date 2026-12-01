# RAG Quality Studio — Scientific Analysis

Experiment: 20261201_053504_457603

Embedding model: sentence-transformers/all-MiniLM-L6-v2

Judge model: qwen2.5:1.5b

## Experimental coverage

- Total executions: 120

- success: 117
- failed: 3

## Overall paired comparison

| Metric | Baseline | Candidate | Delta | Matched |
|---|---:|---:|---:|---:|
| precision_at_k | 0.3878 | 0.3129 | -0.0748 | 49 / 60 |
| recall_at_k | 0.9694 | 0.8367 | -0.1327 | 49 / 60 |
| reciprocal_rank | 0.9592 | 0.9388 | -0.0204 | 49 / 60 |
| exact_match | 0.0345 | 0.0517 | 0.0172 | 58 / 60 |
| semantic_similarity | 0.7073 | 0.7067 | -0.0006 | 58 / 60 |
| faithfulness_score | 0.7315 | 0.7130 | -0.0185 | 54 / 60 |
| diagnostic_faithfulness | 0.7404 | 0.7212 | -0.0192 | 52 / 60 |
| citation_validity | 1.0000 | 1.0000 | 0.0000 | 57 / 60 |
| generation_time_seconds | 1.1255 | 0.9721 | -0.1534 | 58 / 60 |
| total_time_seconds | 1.1290 | 0.9757 | -0.1532 | 58 / 60 |

Delta = candidate minus baseline.

## Faithfulness reliability

| Configuration | Raw mean | Diagnostic mean | Diagnostic coverage |
|---|---:|---:|---:|
| baseline | 0.7182 | 0.7264 | 0.8833 |
| candidate | 0.7054 | 0.7182 | 0.9167 |

## Held-out paired comparison

| Metric | Baseline | Candidate | Matched |
|---|---:|---:|---:|
| precision_at_k | 0.3939 | 0.3131 | 33 |
| recall_at_k | 0.9697 | 0.8333 | 33 |
| reciprocal_rank | 0.9545 | 0.9394 | 33 |
| exact_match | 0.0000 | 0.0789 | 38 |
| semantic_similarity | 0.7022 | 0.6946 | 38 |
| faithfulness_score | 0.7500 | 0.7206 | 34 |
| diagnostic_faithfulness | 0.7656 | 0.7344 | 32 |
| citation_validity | 1.0000 | 1.0000 | 37 |
| generation_time_seconds | 1.1638 | 0.9512 | 38 |
| total_time_seconds | 1.1666 | 0.9545 | 38 |

## Human validation

Pending. No human labels have been used.

Human-evaluator agreement and threshold calibration have not been established.

## Limitations

- Automated scores are not human ground truth.
- The benchmark reference review remains pending.
- Semantic similarity does not establish correctness.
- Faithfulness scores are provisional.
- Generator and default judge use the same model family.
- Rejected executions are retained separately.
- Metric-specific coverage must accompany averages.
- The experiment uses one synthetic knowledge base.
- Latency measurements are single observations per configuration.
- No statistical significance or production readiness is established.
