import test from "node:test";
import assert from "node:assert/strict";

import { analyzeSentenceGrounding } from "../src/lib/groundingAnalysis.ts";

test("1. Correctly supported factual claim", () => {
  const res = analyzeSentenceGrounding({
    answer: "Minimum attendance is 75%.",
    contexts: [{ text: "Students must maintain 75% minimum attendance." }],
    claims: [{ claim: "Minimum attendance is 75%.", verdict: "supported" }],
    verificationReliable: true,
  });
  assert.equal(res[0].verificationStatus, "supported");
});

test("2. High lexical overlap but unverified/incorrect meaning (Trace #41 scholarship)", () => {
  const res = analyzeSentenceGrounding({
    answer:
      "Yes, having a CGPA of 8.5 guarantees eligibility for an institutional merit scholarship.",
    contexts: [
      {
        text: "Students with a cumulative grade point average of at least 8.5 may apply for the institutional merit scholarship. Scholarship approval is subject to document verification and available funding.",
      },
    ],
    claims: [
      {
        claim: "Having a CGPA of 8.5 guarantees eligibility for an institutional merit scholarship.",
        verdict: "not_enough_information",
      },
    ],
    verificationReliable: true,
  });
  assert.equal(res[0].lexicalStatus, "potential_evidence_match");
  assert.equal(res[0].verificationStatus, "insufficient_evidence");
});

test("3. Negation reversal classified as contradicted", () => {
  const res = analyzeSentenceGrounding({
    answer: "The library is not open on Sundays.",
    contexts: [{ text: "The library is open on Sundays from 9 AM to 5 PM." }],
    claims: [{ claim: "The library is not open on Sundays.", verdict: "contradicted" }],
    verificationReliable: true,
  });
  assert.equal(res[0].verificationStatus, "contradicted");
});

test("4. Incorrect numerical value classified as contradicted", () => {
  const res = analyzeSentenceGrounding({
    answer: "Students need 180 credits to graduate.",
    contexts: [{ text: "Undergraduate students must complete 160 credits." }],
    claims: [{ claim: "Students need 180 credits to graduate.", verdict: "contradicted" }],
    verificationReliable: true,
  });
  assert.equal(res[0].verificationStatus, "contradicted");
});

test("5. Multiple claims within one sentence yields mixed_evidence_support", () => {
  const res = analyzeSentenceGrounding({
    answer: "Students need 75% attendance and must pay a 5000 rupee fee.",
    contexts: [{ text: "Students need 75% attendance." }],
    claims: [
      { claim: "Students need 75% attendance.", verdict: "supported" },
      { claim: "Students must pay a 5000 rupee fee.", verdict: "not_enough_information" },
    ],
    verificationReliable: true,
  });
  assert.equal(res[0].verificationStatus, "mixed_evidence_support");
});

test("6. Missing evidence and no claims yields verification_unavailable", () => {
  const res = analyzeSentenceGrounding({
    answer: "The fine is 50 rupees.",
    contexts: [{ text: "Students may borrow 4 books." }],
    claims: [],
    verificationReliable: true,
  });
  assert.equal(res[0].lexicalStatus, "no_candidate_evidence_match");
  assert.equal(res[0].verificationStatus, "verification_unavailable");
});

test("7. Low lexical overlap with valid paraphrase supported by claim verdict", () => {
  const res = analyzeSentenceGrounding({
    answer: "Learners qualify after earning 160 academic units.",
    contexts: [{ text: "Undergraduate graduation requires 160 credits." }],
    claims: [
      { claim: "Learners qualify after earning 160 academic units.", verdict: "supported" },
    ],
    verificationReliable: true,
  });
  assert.equal(res[0].verificationStatus, "supported");
});

test("8. Unreliable claim-verification results require evaluator review", () => {
  const res = analyzeSentenceGrounding({
    answer: "Attendance is 75%.",
    contexts: [{ text: "Attendance is 75%." }],
    claims: [{ claim: "Attendance is 75%.", verdict: "supported" }],
    verificationReliable: false,
  });
  assert.equal(res[0].verificationStatus, "evaluator_review_required");
});

test("9. Explicit abstention sentence is not misclassified as supported or unsupported", () => {
  const res = analyzeSentenceGrounding({
    answer: "The minimum attendance requirement is not specified in the evidence provided.",
    contexts: [{ text: "Exam hall tickets are mandatory." }],
    claims: [],
    verificationReliable: true,
  });
  assert.equal(res[0].verificationStatus, "abstention");
});
