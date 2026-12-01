# Scientific Findings — RAG Quality Studio

## Experimental Objective

Evaluate the impact of retrieval context size on retrieval quality, generated answer quality, faithfulness and response latency.

## Experimental Setup

- Knowledge base: 15 synthetic college policy documents.
- Benchmark: 60 questions across six categories.
- Calibration split: 20 questions.
- Held-out split: 40 questions.
- Retrieval method: TF-IDF with cosine similarity.
- Baseline configuration: Top-K = 3.
- Candidate configuration: Top-K = 1.
- Generation model: Qwen 2.5 1.5B.
- Default faithfulness judge: Qwen 2.5 1.5B.
- Semantic evaluation model: all-MiniLM-L6-v2.
- Total attempted executions: 120.

## Execution Results

- Successful executions: 117.
- Rejected executions: 3.
- Execution success rate: 97.5%.
- Responses evaluated without metric errors: 115.
- Responses with partial metric errors: 2.

The three rejected executions involved missing or invalid citations. They were preserved in the experimental records.

## Paired Experimental Results

| Metric | Baseline | Candidate | Matched questions |
|---|---:|---:|---:|
| Precision@3 | 0.387755 | 0.312925 | 49 |
| Recall@3 | 0.969388 | 0.836735 | 49 |
| MRR | 0.959184 | 0.938776 | 49 |
| Exact match | 0.034483 | 0.051724 | 58 |
| Semantic similarity | 0.707252 | 0.706691 | 58 |
| Raw faithfulness | 0.731481 | 0.712963 | 54 |
| Diagnostic faithfulness | 0.740385 | 0.721154 | 52 |
| Citation validity | 1.000000 | 1.000000 | 57 |
| Generation latency (seconds) | 1.125491 | 0.972073 | 58 |
| Total latency (seconds) | 1.128955 | 0.975721 | 58 |

## Major Findings

1. Reducing retrieval Top-K from three to one reduced mean paired generation latency by approximately 13.63%.
2. Retrieval recall decreased by approximately 13.27 percentage points.
3. Semantic similarity remained almost unchanged despite substantial retrieval degradation.
4. Diagnostic faithfulness decreased by approximately 1.92 percentage points.
5. Multi-evidence retrieval was particularly affected by reducing context size.
6. Citation validity alone did not guarantee that generated claims were supported by evidence.
7. Both configurations demonstrated inadequate abstention behavior on unanswerable questions.

## Evaluator Reliability

Of the 117 accepted responses:

- 108 received provisionally usable faithfulness assessments.
- 7 required manual review.
- 2 had insufficient retrieved evidence.

Diagnostic faithfulness coverage was approximately 92.31% of accepted responses.

Coverage must not be interpreted as evaluator accuracy.

## Recommendation

Retain Top-K = 3 as the preferred configuration for the evaluated knowledge base when evidence coverage is prioritized.

Adaptive retrieval depth and improved abstention mechanisms are potential future improvements.

## Limitations

- Human reference verification remains pending.
- Human-evaluator agreement has not been established.
- Evaluator thresholds have not been calibrated using human judgments.
- Automated faithfulness scores remain provisional.
- The generator and default judge use the same model family.
- The experiment uses a single synthetic knowledge base.
- Latency measurements are based on individual observations.
- Statistical significance has not been established.
- The results do not establish production readiness.

## Conclusion

RAG Quality Studio identifies measurable trade-offs between retrieval quality, response latency and evidence-grounded generation. Its multi-metric evaluation approach reveals reliability problems that could be overlooked when evaluating RAG systems using semantic similarity or latency alone.