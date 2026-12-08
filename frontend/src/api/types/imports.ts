import type { QAWarning } from "./common";
import type { DuplicateCandidateOut } from "./dedup";
import type { CognitiveLevel, ContentBlock, QuestionType } from "./questions";

export interface ImportJob {
  id: string;
  job_record_id: string;
  mode: "combined" | "split_pair" | "ocr_markdown";
  validation_profile_code: string;
  exam_filename: string;
  solution_filename: string | null;
  status: string;
  total_items: number;
  clean_items: number;
  warning_items: number;
  approved_items: number;
  summary_json: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface ImportItem {
  id: string;
  import_job_id: string;
  item_index: number;
  exam_index: number;
  part_label: string;
  question_number: number;
  question_type: QuestionType;
  cognitive_level: CognitiveLevel;
  stem_blocks: ContentBlock[];
  payload_json: Record<string, unknown>;
  solution_blocks: ContentBlock[];
  source_label: string | null;
  match_status: string;
  warnings_json: QAWarning[];
  duplicate_candidates_json?: DuplicateCandidateOut[] | null;
  taxonomy_node_ids: string[];
  tag_names: string[];
  status: "pending" | "approved" | "rejected";
  approved_question_id: string | null;
  created_at: string;
  updated_at: string;
}
