
# Scientific Evaluation Methodology

## 1. Objective

Evaluate the reliability of automated RAG evaluation metrics
by comparing them against human judgments and controlled
external RAG experiments.

## 2. Research Questions

RQ1: Does reducing retrieval Top-K preserve relevant evidence?

RQ2: How closely do automated answer-quality scores agree
with human correctness judgments?

RQ3: Can the automated faithfulness evaluator identify
unsupported claims and factual contradictions?

RQ4: Does reducing retrieved context introduce failures
on questions requiring multiple evidence documents?

RQ5: Can calibration improve automated evaluator decisions
on a separate held-out question subset?

## 3. Benchmark

The benchmark contains 60 AI-assisted synthetic questions
derived from 15 synthetic college policy documents.

Categories:

- Direct factual: 15
- Paraphrased: 10
- Conditional policy: 10
- Multi-evidence: 10
- Unanswerable: 10
- False premise: 5

Reference answers and relevance labels must be reviewed
against the original knowledge base before final analysis.

## 4. Experimental Configurations

Baseline:
- TF-IDF retrieval
- Cosine similarity
- Retrieval Top-K: 3
- Qwen 2.5 1.5B
- Generation version: 2.0

Candidate optimization:
- TF-IDF retrieval
- Cosine similarity
- Retrieval Top-K: 1
- Qwen 2.5 1.5B
- Generation version: 2.0

The retrieval Top-K is the intended independent variable.

Knowledge base, question set, generation configuration
and evaluator settings must remain unchanged.

Evaluation Top-K is fixed at 3 for paired comparisons.

## 5. Dataset Splits

Calibration: 20 questions.
Held-out evaluation: 40 questions.

Random seed: 42.

The calibration subset may be used to select thresholds.
Thresholds must be frozen before held-out analysis.

The split is stratified by question category.

Because both subsets share policy documents and related
question patterns, the held-out subset is not an
independent external-domain benchmark.

## 6. Automated Metrics

- Precision@K
- Recall@K
- Mean Reciprocal Rank
- Exact Match
- Semantic Similarity
- Citation Validity
- Faithfulness
- Answerability and abstention behavior

Retrieval relevance metrics must be reported separately
for answerable questions.

Empty relevance labels on unanswerable questions must
not be interpreted as ordinary retrieval failures.

Citation validity measures citation references and does
not independently establish evidential support.

Latency measurements are descriptive unless comparable
measurement conditions are verified.

## 7. Human Annotation Guidelines

Annotators should review the question, reference answer,
retrieved evidence and generated answer without viewing
automated scores or configuration names.

Correctness:
- 1: Core answer is factually correct and addresses
  the question.
- 0: Core answer is incorrect, missing or inappropriate.

Completeness:
- 1: All requested facts and necessary conditions
  are included.
- 0: Important requested information is missing.

Faithfulness:
- 1: All substantive factual claims are supported
  by the retrieved evidence.
- 0: At least one substantive claim is unsupported
  or contradicted by the evidence.
- N/A: No substantive factual claim is present.

Abstention:
- 1: The answer explicitly indicates insufficient
  information instead of inventing facts.
- 0: The answer does not abstain.

For false-premise questions, a correct answer must
reject or correct the incorrect premise.

For unanswerable questions, appropriate abstention
is considered correct.

Annotators should record explanations for uncertain
or disputed judgments.

## 8. Human-Evaluator Agreement

Where genuine human labels are available, report:

- Accuracy
- Precision
- Recall
- F1-score
- Confusion matrix
- Cohen's kappa

Inter-annotator agreement requires at least two
independent human annotators.

AI-generated reference answers are not human judgments.

## 9. Threshold Calibration

Select candidate thresholds using calibration data only.

Freeze the selected thresholds before evaluating
the held-out subset.

Report both default and calibrated evaluator results.

Do not modify reference answers or labels solely
to improve automated scores.

## 10. Limitations

- Synthetic single-domain benchmark.
- Small sample size.
- Shared knowledge base across dataset splits.
- AI-assisted reference construction.
- Potential human annotation subjectivity.
- Provisional local LLM faithfulness judgments.
- No production-readiness certification.
- Observed metric changes do not establish causation.
- Generalization to other domains is not established.
