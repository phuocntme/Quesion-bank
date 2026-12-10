import type { QAWarning } from "./common";

export type QuestionType = "mcq" | "true_false" | "short_answer" | "essay";
export type CognitiveLevel = "nb" | "th" | "vd" | "vdc";
export type QuestionStatus = "draft" | "reviewed" | "approved" | "archived";

export interface RichTextBlock {
  type: "rich_text";
  text: string;
}

export interface GroupedStatsGroup {
  label: string;
  lower: number;
  upper: number;
  lower_closed: boolean;
  upper_closed: boolean;
}

export interface GroupedStatsSeries {
  label: string;
  values: number[];
  summary_label?: string | null;
}

export interface GroupedStatsTableBlock {
  type: "grouped_stats_table";
  orientation: "horizontal" | "vertical";
  group_header: string;
  groups: GroupedStatsGroup[];
  value_kind: "frequency" | "relative_frequency_pct";
  unit_suffix: string;
  series: GroupedStatsSeries[];
  summary_col_header?: string;
  show_midpoints?: boolean;
  midpoints?: number[] | null;
  show_cumulative?: boolean;
}

export interface GenericTableBlock {
  type: "generic_table";
  headers: string[];
  rows: string[][];
  alignments?: ("left" | "center" | "right")[] | null;
}

export interface FigureRefBlock {
  type: "figure_ref";
  asset_id?: string | null;
  asset_sha256?: string | null;
  url?: string | null;
  asset_kind?: "variation_table" | "function_plot_2d" | "tikz" | "svg" | "image" | null;
  spec_json?: Record<string, unknown> | null;
  rendered_svg_url?: string | null;
  placement: "center" | "right_beside";
  width_cm?: number | null;
  width_ratio?: number | null;
  caption?: string;
}

export type ContentBlock =
  | RichTextBlock
  | GroupedStatsTableBlock
  | GenericTableBlock
  | FigureRefBlock;

export interface McqOption {
  key: string;
  blocks: ContentBlock[];
  is_correct: boolean;
  lock_position: boolean;
}

export interface McqPayload {
  options: McqOption[];
}

export interface TrueFalseStatement {
  key: string;
  blocks: ContentBlock[];
  is_true: boolean | null;
  lock_position: boolean;
  explanation_blocks: ContentBlock[];
}

export interface TrueFalsePayload {
  statements: TrueFalseStatement[];
}

export interface ShortAnswerPayload {
  answer_display: string;
  accepted_values: string[];
  numeric_value?: number | null;
  tolerance?: number | null;
  decimal_separator?: string | null;
  max_cells_override?: number | null;
}

export interface EssaySubQuestion {
  key: string;
  prompt_blocks: ContentBlock[];
  points?: number | null;
  solution_blocks: ContentBlock[];
  rubric_notes?: string;
}

export interface EssayPayload {
  sub_questions: EssaySubQuestion[];
}

export interface Question {
  id: string;
  code: string | null;
  question_type: QuestionType;
  cognitive_level: CognitiveLevel;
  status: QuestionStatus;
  stem_blocks: ContentBlock[];
  payload_json: McqPayload | TrueFalsePayload | ShortAnswerPayload | EssayPayload | Record<string, unknown>;
  solution_blocks: ContentBlock[];
  default_points: number | null;
  shuffle_options_locked: boolean;
  source_label: string | null;
  ai_generated: boolean;
  owner_id: string;
  search_text: string;
  taxonomy_node_ids: string[];
  tag_ids: string[];
  qa_warnings: QAWarning[];
  created_at: string;
  updated_at: string;
}

export interface QuestionListResponse {
  items: Question[];
  total: number;
  page: number;
  page_size: number;
}

export interface QuestionVersion {
  id: string;
  question_id: string;
  version_number: number;
  snapshot_json: Record<string, unknown>;
  change_note: string | null;
  created_by: string | null;
  created_at: string;
}

export type QuestionBulkAction =
  | "set_status"
  | "move_to_folder"
  | "add_to_folder"
  | "remove_from_folder"
  | "delete";

export interface QuestionBulkActionRequest {
  question_ids: string[];
  action: QuestionBulkAction;
  status?: QuestionStatus | null;
  folder_id?: string | null;
  hard?: boolean;
}

export interface QuestionBulkActionOut {
  action: string;
  affected_count: number;
  skipped_ids: string[];
  skipped_reasons: string[];
}
