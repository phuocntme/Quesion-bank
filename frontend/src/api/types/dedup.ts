export type MatchKind = "exact" | "near_duplicate" | "semantic";

export interface DuplicateCandidateOut {
  question_id?: string | null;
  code?: string | null;
  question_type?: string;
  source?: "bank" | "batch" | string;
  peer_label?: string | null;
  similarity: number;
  match_kind: MatchKind;
  stem_preview: string;
}

export interface DuplicateCheckRequest {
  text: string;
  question_type?: string | null;
  exclude_question_id?: string | null;
  threshold?: number;
  limit?: number;
}

export interface DuplicateCheckOut {
  normalized_signature: string;
  candidates: DuplicateCandidateOut[];
}

export interface ExamDuplicatePairOut {
  question_a_id: string;
  question_b_id: string;
  question_a_label: string;
  question_b_label: string;
  similarity: number;
  match_kind: MatchKind;
  preview_a: string;
  preview_b: string;
}

export interface ExamDuplicatesOut {
  exam_id: string;
  pairs: ExamDuplicatePairOut[];
}
