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

export interface UnifiedAsset {
  asset_id: string;
  url: string;
  filename: string;
  mime_type?: string | null;
  width_px?: number | null;
  height_px?: number | null;
}

export interface SourceRun {
  kind: "text" | "math" | "image" | "tab" | "ole";
  text?: string;
  latex?: string;
  display_math?: boolean;
  url?: string | null;
  bold?: boolean;
  italic?: boolean;
  underline?: boolean;
  color?: string | null;
  highlight?: string | null;
}

export interface SourceParagraphNode {
  kind: "paragraph";
  align: "left" | "center" | "right" | "justify";
  runs: SourceRun[];
  anchor_part?: string | null;
  anchor_number?: number | null;
  anchor_label?: string | null;
}

export interface SourceTableCell {
  paragraphs: SourceParagraphNode[];
}

export interface SourceTableNode {
  kind: "table";
  rows: SourceTableCell[][];
}

export type SourceDocumentNode = SourceParagraphNode | SourceTableNode;

export interface SourcePage {
  page_number: number;
  nodes: SourceDocumentNode[];
}

export interface UnifiedConvertResponse {
  file_type: "docx" | "tex";
  filename: string;
  markdown: string;
  raw_source?: string | null;
  assets: UnifiedAsset[];
  summary: Record<string, unknown>;
  source_pages?: SourcePage[];
  solution_source_pages?: SourcePage[];
}

export interface UnifiedPreviewRequest {
  markdown: string;
  ocr_session_id?: string | null;
  validation_profile_code?: string;
  source_label?: string | null;
}

export interface UnifiedPreviewItem {
  item_index: number;
  exam_index: number;
  part_label: string;
  question_number: number;
  question_type: QuestionType;
  cognitive_level: CognitiveLevel;
  stem_blocks: ContentBlock[];
  payload_json: Record<string, unknown>;
  solution_blocks: ContentBlock[];
  source_label?: string | null;
  match_status: string;
  warnings_json: QAWarning[];
  duplicate_candidates_json?: DuplicateCandidateOut[];
}

export interface UnifiedPreviewResponse {
  total_items: number;
  clean_items: number;
  warning_items: number;
  items: UnifiedPreviewItem[];
  summary: Record<string, unknown>;
}

export interface DirectCommitItemInput {
  item_index: number;
  exam_index: number;
  part_label: string;
  question_number: number;
  question_type: QuestionType;
  cognitive_level: CognitiveLevel;
  stem_blocks: ContentBlock[];
  payload_json: Record<string, unknown>;
  solution_blocks: ContentBlock[];
  source_label?: string | null;
  match_status: string;
  warnings_json: QAWarning[];
  taxonomy_node_ids: string[];
  tag_names: string[];
}

export interface DirectCommitRequest {
  filename: string;
  mode: "docx" | "tex" | "ocr_markdown" | "unified_markdown";
  validation_profile_code: string;
  markdown: string;
  ocr_session_id?: string | null;
  items: DirectCommitItemInput[];
  create_exam: boolean;
  exam_title?: string | null;
}

export interface DirectCommitResponse {
  import_job_id: string;
  created_count: number;
  question_ids: string[];
  exam_id?: string | null;
}
