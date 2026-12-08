# Phase 18 — Evaluation Reliability and Diagnostic Consistency

## 1. Root Cause of Each Issue

1. **Misleading Grounding Highlighter (Phase 18.1):**
   `GroundingHighlighter.tsx` previously computed only lexical token overlap (`>= 35%`) against retrieved chunks and rendered a green checkmark with `"1/1 sentences supported"`. It did not incorporate claim-level verification verdicts (`claims`), contradiction, or insufficient-evidence states, causing high-overlap but unverified answers (such as Trace #41's scholarship guarantee claim) to appear grounded.

2. **Retrieval Diagnosis Consistency (Phase 18.2):**
   `diagnosis_service.py` set `retrieval_status = "adequate"` whenever `recall_at_k >= RETRIEVAL_RECALL_THRESHOLD` (`0.5`). When multi-evidence questions (such as Trace #43) achieved 50% recall with missing required contexts (`attendance_policy`), `external_diagnosis_service.py` flagged `missing_relevant_contexts` and set `failure_type = "retrieval_failure"` while `retrieval_status` remained `"adequate"`.

3. **False-Positive Generation Failure Diagnoses (Phase 18.3):**
   `diagnosis_service.py` unconditionally set `answer_status = "poor"` whenever `semantic_similarity < SEMANTIC_SIMILARITY_THRESHOLD` (`0.75`), even when retrieval coverage, citation validity, and faithfulness checks all passed (`100%`). This misclassified valid concise or paraphrased answers (such as Trace #39's 160-credit answer at `73.52%` similarity) as `generation_failure`.

4. **Abstention and Evidence-Scope Preservation (Phase 18.4):**
   `evaluate_contextual_faithfulness` and `assess_extraction_integrity` only recognized a fixed list of short strings in `ABSTENTION_RESPONSES`. Domain-specific abstentions (such as `"The minimum attendance requirement is not specified in the evidence provided."`) fell through to LLM claim extraction, which could strip the `"in the evidence provided"` scope qualifier and turn an abstention into an unsupported substantive factual claim.

---

## 2. Previous Behaviour vs. Revised Behaviour

| Area | Previous Behaviour | Revised Behaviour |
| --- | --- | --- |
| **Grounding Highlighter** | Green `"supported"` badge on `>= 35%` lexical overlap. | Strictly separates **Lexical Overlap** (`Potential evidence match` / `Low lexical overlap` / `No candidate evidence match`) from **Claim-Verification Verdict** (`Supported`, `Contradicted`, `Insufficient evidence`, `Mixed evidence support`, `Verification unavailable`, `Evaluator review required`, `Abstention`). |
| **Retrieval Status** | Binary `"poor"` vs `"adequate"` based solely on `recall_at_k >= 0.5`. | Distinguishes `complete_retrieval` (`adequate`), `partial_retrieval` (`partial`), `retrieval_failure` (`poor`), `unknown`, and `not_applicable` (unanswerable questions with `[]` relevant IDs). |
| **Generation Failure** | Any `semantic_similarity < 0.75` forced `answer_status = "poor"` and `generation_failure`. | Evidence-aware: when faithfulness passes and no claims fail, low/moderate semantic similarity emits `answer_status = "review_recommended"` and an informational `semantic_similarity_warning` without forcing `generation_failure`. |
| **Abstention Handling** | Domain abstentions extracted as factual claims and penalized as `unsupported_claim`. | Deterministic `abstention_service` separates explicit abstention sentences from substantive claims, preserves scope qualifiers, marks pure abstentions as `not_applicable` for faithfulness, and detects false abstentions (`inappropriate_abstention`) and omitted available parts (`incomplete_partial_response`). |

---

## 3. Updated Evaluation and Diagnosis Logic

- **Frontend Grounding Analysis (`frontend/src/lib/groundingAnalysis.ts` & `GroundingHighlighter.tsx`):**
  - Reuses existing claim-verification results (`claims`) without invoking additional LLM calls.
  - Multi-claim sentences require all mapped substantive claims to be `supported`; mixed verdicts yield `mixed_evidence_support`.
  - Displays an explicit notice that lexical overlap identifies candidate passages by shared words and does not prove factual correctness or entailment.
- **Backend Diagnosis (`backend/app/services/diagnosis_service.py` & `external_diagnosis_service.py`):**
  - Adds `evaluator_version: "phase18_v1"`, `retrieval_coverage_status`, and structured `retrieval_assessment` (`required_relevant_count`, `retrieved_relevant_count`, `missing_relevant_ids`, `recall_score`, `recall_threshold`, `threshold_passed`).
- **Abstention Service (`backend/app/services/abstention_service.py`):**
  - Separates `abstention_sentences` from `substantive_sentences`, checks evidence availability in `retrieved_contexts`, and feeds `faithfulness_service.py`, `extraction_integrity_service.py`, and `external_diagnosis_service.py`.

---

## 4. Files Modified and Added

- **Backend Added:**
  - `backend/app/services/abstention_service.py`
  - `backend/tests/test_phase18_reliability.py`
- **Backend Modified:**
  - `backend/app/services/diagnosis_service.py`
  - `backend/app/services/external_diagnosis_service.py`
  - `backend/app/services/faithfulness_service.py`
  - `backend/app/services/extraction_integrity_service.py`
  - `backend/app/services/question_aware_extraction_service.py`
- **Frontend Added:**
  - `frontend/src/lib/groundingAnalysis.ts`
  - `frontend/tests/groundingAnalysis.test.mjs`
- **Frontend Modified:**
  - `frontend/src/components/ui/GroundingHighlighter.tsx`
  - `frontend/src/components/LiveQuestionAnalysis.tsx`
  - `frontend/src/app/trace-inspector/page.tsx`

---

## 5. New Tests & Test Execution Results

- **Backend Regression Suite (`backend/tests/test_phase18_reliability.py`):** 11 deterministic unit tests covering full/partial/zero coverage, missing vs. intentionally empty relevance labels, duplicate context IDs, Trace #39 160-credit paraphrase, contradicted claim failure, abstention scope preservation, appropriate abstention (`not_applicable`), false abstention (`inappropriate_abstention`), and partial abstention splitting.
  - **Full Backend Run:** `python3 -m pytest -q` → **2,066 passed** (2,055 existing + 11 new), 0 failures.
- **Frontend Grounding Suite (`frontend/tests/groundingAnalysis.test.mjs`):** 9 deterministic tests via `node --experimental-strip-types --test` covering all Phase 18.1 regression cases.
  - **Result:** **9 passed**, 0 failures.
- **Frontend Validation:**
  - `npm run lint` (`eslint`): **0 errors, 0 warnings**.
  - `npx tsc --noEmit`: **0 errors**.
  - `npm run build`: **22/22 routes compiled and prerendered cleanly**.

---

## 6. Before-and-After Examples (College Helpdesk Candidate K1 — Run #9)

Evaluated against saved metrics from Report #12 without regenerating answers:

- **Trace #37 (Attendance):** Remained `retrieval=adequate (complete_retrieval)`, `answer=adequate`, `failure=no_detected_failure`.
- **Trace #39 (160 credits, 73.52% semantic similarity):**
  - *Before:* `answer=poor`, `failure=generation_failure`.
  - *After:* `answer=review_recommended`, `failure=no_detected_failure`, `findings=['reference_answer_mismatch', 'semantic_similarity_warning']`.
- **Trace #41 (Scholarship eligibility vs guarantee):**
  - *Diagnosis:* `retrieval=adequate (complete_retrieval)`, `answer=poor`, `failure=generation_failure`.
  - *Grounding UI:* No longer shows green `supported`; displays `Insufficient evidence (provisional)` alongside `Potential evidence match`.
- **Trace #43 (Partial retrieval & incomplete abstention):**
  - *Before:* `retrieval=adequate`, `failure=retrieval_failure`, `findings=[..., 'unsupported_claim']`.
  - *After:* `retrieval=partial (partial_retrieval)`, `failure=retrieval_failure`, `findings=['missing_relevant_contexts', 'reference_answer_mismatch', 'incomplete_partial_response']`.
- **Trace #45 (Placement paraphrase):**
  - *Before:* `answer=poor`, `failure=generation_failure`.
  - *After:* `answer=review_recommended`, `failure=no_detected_failure`, `findings=['reference_answer_mismatch', 'semantic_similarity_warning']`.
- **Trace #46 (Unsupported ₹50 fine on unanswerable question):**
  - *Before:* `retrieval=unknown`, `answer=poor`, `failure=answer_quality_issue`.
  - *After:* `retrieval=not_applicable (not_applicable)`, `answer=poor`, `failure=answer_quality_issue`.

---

## 7. Metric Applicability, Coverage, and Evaluator Versioning

- When an answer is a pure abstention with no substantive factual claims, `faithfulness_score` is `None` (`not_applicable`) rather than `0.0` or `1.0`, preserving metric coverage accounting.
- `diagnose_rag_failure` emits `evaluator_version: "phase18_v1"` so downstream comparisons and reports can track diagnostic semantics without mutating historical snapshots.

---

## 8. Remaining Limitations & Human Validation Requirements

- Lexical and heuristic abstention checks cannot replace human domain review for subtle semantic or legal edge cases.
- Local LLM claim extraction and verification (`qwen2.5:1.5b`) remain provisional automated signals; human calibration against annotated benchmarks is required before treating any automated metric as scientifically validated.

---

## 9. Demo Launch & Verification Commands

```bash
# Backend tests
cd backend && python3 -m pytest -q

# Start FastAPI backend
cd backend && uvicorn app.main:app --reload

# Frontend validation
cd frontend && npm run lint && npx tsc --noEmit && npm run build
cd frontend && node --experimental-strip-types --test tests/groundingAnalysis.test.mjs

# Start Next.js frontend
cd frontend && npm run dev
```
