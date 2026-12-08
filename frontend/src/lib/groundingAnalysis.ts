export type ClaimVerdict =
  | "supported"
  | "contradicted"
  | "not_enough_information";

export interface GroundingClaimItem {
  claim: string;
  verdict: ClaimVerdict | string;
  reason?: string;
}

export interface GroundingContextItem {
  title?: string;
  text: string;
  score?: number | null;
}

export type SentenceVerificationStatus =
  | "supported"
  | "contradicted"
  | "insufficient_evidence"
  | "mixed_evidence_support"
  | "verification_unavailable"
  | "evaluator_review_required"
  | "abstention";

export type LexicalMatchStatus =
  | "potential_evidence_match"
  | "low_lexical_overlap"
  | "no_candidate_evidence_match";

export interface SentenceGroundingResult {
  sentence: string;
  lexicalStatus: LexicalMatchStatus;
  bestChunkIndex: number;
  lexicalOverlap: number;
  verificationStatus: SentenceVerificationStatus;
  mappedClaims: GroundingClaimItem[];
  isProvisional: boolean;
}

const STOPWORDS = new Set([
  "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
  "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
  "being", "have", "has", "had", "do", "does", "did", "will", "would",
  "could", "should", "may", "might", "that", "this", "these", "those",
  "it", "its", "as", "if", "not", "no", "can", "into", "than", "then",
]);

const ABSTENTION_PATTERNS = [
  /\bnot specified in (?:the )?(?:evidence|context|sources|documents)\b/i,
  /\bnot (?:mentioned|stated|provided|available|found) in (?:the )?(?:evidence|context|sources|documents)\b/i,
  /\b(?:evidence|context|sources|documents) (?:provided )?(?:do|does) not (?:specify|mention|state|contain|provide)\b/i,
  /\binsufficient (?:evidence|information) (?:provided )?to\b/i,
  /\bcannot (?:determine|verify|answer) from (?:the )?(?:evidence|context|sources)\b/i,
];

export function tokenizeForGrounding(text: string): string[] {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9.\s]/g, " ")
    .split(/\s+/)
    .map((word) => word.replace(/^\.+|\.+$/g, ""))
    .filter((word) => word.length > 1 && !STOPWORDS.has(word));
}

export function splitAnswerSentences(text: string): string[] {
  const parts = text
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
  return parts.length > 0 ? parts : text.trim() ? [text.trim()] : [];
}

export function isAbstentionSentence(sentence: string): boolean {
  return ABSTENTION_PATTERNS.some((pattern) => pattern.test(sentence));
}

function claimSentenceAffinity(sentence: string, claimText: string): number {
  const sentenceTokens = new Set(tokenizeForGrounding(sentence));
  const claimTokens = tokenizeForGrounding(claimText);
  if (sentenceTokens.size === 0 || claimTokens.length === 0) return 0;

  const overlapCount = claimTokens.filter((t) => sentenceTokens.has(t)).length;
  return overlapCount / claimTokens.length;
}

export function analyzeSentenceGrounding({
  answer,
  contexts,
  claims,
  verificationReliable = true,
}: {
  answer: string;
  contexts: GroundingContextItem[];
  claims?: GroundingClaimItem[] | null;
  verificationReliable?: boolean;
}): SentenceGroundingResult[] {
  const contextTokens = contexts.map((ctx) => new Set(tokenizeForGrounding(ctx.text)));
  const sentences = splitAnswerSentences(answer);
  const validClaims = Array.isArray(claims) ? claims : [];

  return sentences.map((sentence) => {
    const tokens = tokenizeForGrounding(sentence);

    let bestChunkIndex = -1;
    let bestOverlap = 0;

    if (tokens.length > 0) {
      contextTokens.forEach((ctxSet, idx) => {
        const matches = tokens.filter((token) => ctxSet.has(token)).length;
        const ratio = matches / tokens.length;
        if (ratio > bestOverlap) {
          bestOverlap = ratio;
          bestChunkIndex = idx;
        }
      });
    }

    const lexicalStatus: LexicalMatchStatus =
      bestOverlap >= 0.35
        ? "potential_evidence_match"
        : bestOverlap > 0
          ? "low_lexical_overlap"
          : "no_candidate_evidence_match";

    if (isAbstentionSentence(sentence)) {
      return {
        sentence,
        lexicalStatus,
        bestChunkIndex,
        lexicalOverlap: bestOverlap,
        verificationStatus: "abstention",
        mappedClaims: [],
        isProvisional: false,
      };
    }

    if (!verificationReliable) {
      return {
        sentence,
        lexicalStatus,
        bestChunkIndex,
        lexicalOverlap: bestOverlap,
        verificationStatus: "evaluator_review_required",
        mappedClaims: [],
        isProvisional: true,
      };
    }

    if (validClaims.length === 0) {
      return {
        sentence,
        lexicalStatus,
        bestChunkIndex,
        lexicalOverlap: bestOverlap,
        verificationStatus: "verification_unavailable",
        mappedClaims: [],
        isProvisional: false,
      };
    }

    const mappedClaims = validClaims.filter(
      (c) => claimSentenceAffinity(sentence, c.claim) >= 0.45
    );

    if (mappedClaims.length === 0) {
      return {
        sentence,
        lexicalStatus,
        bestChunkIndex,
        lexicalOverlap: bestOverlap,
        verificationStatus: "verification_unavailable",
        mappedClaims: [],
        isProvisional: false,
      };
    }

    const verdicts = new Set(mappedClaims.map((c) => c.verdict));

    let verificationStatus: SentenceVerificationStatus;
    if (verdicts.has("contradicted")) {
      verificationStatus = "contradicted";
    } else if (
      verdicts.has("supported") &&
      verdicts.has("not_enough_information")
    ) {
      verificationStatus = "mixed_evidence_support";
    } else if (
      verdicts.size === 1 &&
      verdicts.has("supported")
    ) {
      verificationStatus = "supported";
    } else if (verdicts.has("not_enough_information")) {
      verificationStatus = "insufficient_evidence";
    } else {
      verificationStatus = "verification_unavailable";
    }

    return {
      sentence,
      lexicalStatus,
      bestChunkIndex,
      lexicalOverlap: bestOverlap,
      verificationStatus,
      mappedClaims,
      isProvisional: true,
    };
  });
}
