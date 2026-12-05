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

export interface QAWarning {
  code: string;
  severity: string;
  message: string;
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

export interface TaxonomyNode {
  id: string;
  parent_id: string | null;
  name: string;
  code: string | null;
  level_kind: string;
  sort_order: number;
  created_at: string;
  updated_at: string;
  children: TaxonomyNode[];
}

export interface Tag {
  id: string;
  name: string;
  slug: string;
  color_hex: string | null;
  created_at: string;
}

export interface ExamBlueprint {
  id: string;
  code: string;
  name: string;
  description: string | null;
  duration_minutes: number;
  total_points: number;
  sections_json: Record<string, unknown>[];
  scoring_policy_json: Record<string, unknown>;
  validation_profile_json: Record<string, unknown>;
  is_system: boolean;
}

export interface ImportJob {
  id: string;
  job_record_id: string;
  mode: "combined" | "split_pair";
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
  taxonomy_node_ids: string[];
  tag_names: string[];
  status: "pending" | "approved" | "rejected";
  approved_question_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobRecord {
  id: string;
  job_type: string;
  status: "queued" | "running" | "completed" | "failed";
  progress_pct: number;
  stage_message: string;
  result_json: Record<string, unknown> | null;
  error_message: string | null;
}

export interface Asset {
  id: string;
  kind: string;
  file_path: string | null;
  url: string | null;
  sha256: string | null;
  mime_type: string | null;
  byte_size: number | null;
  width_px: number | null;
  height_px: number | null;
}

export interface AccessStatus {
  auth_required: boolean;
  authenticated: boolean;
}

export interface VariationPoint {
  x: string;
  deriv_mark: "" | "0" | "d";
  y_pos: "top" | "mid" | "bot" | "d_both";
  y_text: string;
  y_left?: string | null;
  y_left_pos?: "top" | "bot" | null;
  y_right?: string | null;
  y_right_pos?: "top" | "bot" | null;
}

export interface VariationTableSpec {
  x_label: string;
  deriv_label: string;
  func_label: string;
  show_deriv_row: boolean;
  points: VariationPoint[];
  interval_signs: Array<"+" | "-" | "" | "h">;
  interval_arrows?: Array<"up" | "down" | "flat" | "none"> | null;
  width_px?: number;
  title?: string | null;
}

export interface PlotCurve {
  expr: string;
  color?: string;
  label?: string | null;
  label_x?: number | null;
  domain_min?: number | null;
  domain_max?: number | null;
  dashed?: boolean;
  stroke_width?: number;
}

export interface PlotAsymptote {
  kind: "vertical" | "horizontal" | "oblique";
  value?: number | null;
  slope?: number | null;
  intercept?: number | null;
  label?: string | null;
  color?: string;
}

export interface PlotPoint {
  x: number;
  y: number;
  label?: string | null;
  x_tick_label?: string | null;
  y_tick_label?: string | null;
  project_axes?: boolean;
  filled?: boolean;
  color?: string;
}

export interface PlotHorizontalLine {
  y: number;
  label?: string | null;
  color?: string;
  dashed?: boolean;
}

export interface FunctionPlot2DSpec {
  x_min: number;
  x_max: number;
  y_min: number;
  y_max: number;
  x_step?: number;
  y_step?: number;
  x_label?: string;
  y_label?: string;
  show_grid?: boolean;
  show_ticks?: boolean;
  curves: PlotCurve[];
  asymptotes?: PlotAsymptote[];
  points?: PlotPoint[];
  horizontal_lines?: PlotHorizontalLine[];
  width_px?: number;
  height_px?: number;
}

export interface VectorAsset extends Asset {
  asset_kind?: "variation_table" | "function_plot_2d" | "tikz" | "svg" | "image" | null;
  spec_json?: Record<string, unknown> | null;
  source_code?: string | null;
  rendered_svg_path?: string | null;
  rendered_svg_url?: string | null;
  width_cm?: number | null;
  caption?: string | null;
  created_at?: string;
}

export interface TikzTemplate {
  code: string;
  name: string;
  description?: string | null;
  source_code: string;
  category?: string | null;
}

export interface TikzPreviewResponse {
  success: boolean;
  svg_url?: string | null;
  svg_content?: string | null;
  asset_id?: string | null;
  log_text: string;
  error_message?: string | null;
}

export interface BrandingProfile {
  id: string;
  name: string;
  is_default: boolean;
  org_name?: string | null;
  author_name?: string | null;
  contact_info?: string | null;
  website?: string | null;
  font_family: "tex_gyre_termes" | "stix_two" | "libertine" | "new_cm" | string;
  primary_color_hex: string;
  accent_color_hex: string;
  logo_asset_id?: string | null;
  watermark_text?: string | null;
  watermark_logo_asset_id?: string | null;
  watermark_opacity: number;
  header_template?: string | null;
  footer_template?: string | null;
  owner_id?: string;
  created_at?: string;
  updated_at?: string;
}

export interface ExamSection {
  id?: string;
  exam_id?: string;
  order_index: number;
  part_label: string;
  title: string;
  instructions?: string | null;
  question_type: QuestionType | string;
  target_points?: number | null;
  items?: ExamItem[];
}

export interface ExamItem {
  id?: string;
  exam_id?: string;
  section_id?: string;
  question_id: string;
  order_index: number;
  points_override?: number | null;
  lock_position?: boolean;
  lock_inner_shuffle?: boolean;
  question?: Question | null;
}

export interface Exam {
  id: string;
  title: string;
  code?: string | null;
  school_year?: string | null;
  subject_label?: string | null;
  grade_label?: string | null;
  duration_minutes: number;
  total_points: number;
  blueprint_id?: string | null;
  branding_profile_id?: string | null;
  status: "draft" | "ready" | "archived" | string;
  notes?: string | null;
  owner_id?: string;
  sections?: ExamSection[];
  items?: ExamItem[];
  created_at: string;
  updated_at: string;
}

export interface ExamCollectionItem {
  id?: string;
  collection_id?: string;
  exam_id: string;
  order_index: number;
  display_title_override?: string | null;
  exam?: Exam | null;
}

export interface ExamCollection {
  id: string;
  title: string;
  subtitle?: string | null;
  school_year?: string | null;
  cover_config_json?: Record<string, unknown> | null;
  foreword_markdown?: string | null;
  include_toc: boolean;
  solution_layout: "interleaved" | "end_of_book";
  branding_profile_id?: string | null;
  owner_id?: string;
  items?: ExamCollectionItem[];
  created_at: string;
  updated_at: string;
}

export interface ExportJob {
  id: string;
  job_record_id: string;
  target_type: "exam" | "collection";
  target_id: string;
  format: "pdf" | "tex_zip" | "docx" | "xlsx" | "csv";
  mode: "exam_only" | "answer_key" | "full_solution";
  options_json?: Record<string, unknown> | null;
  status: "queued" | "running" | "completed" | "failed" | string;
  output_filename?: string | null;
  output_file_key?: string | null;
  output_mime_type?: string | null;
  output_byte_size?: number | null;
  log_text?: string | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ToolchainToolStatus {
  available: boolean;
  version: string;
  returncode: number;
}

export interface ToolchainStatus {
  mode: "local" | "docker_exec" | string;
  container?: string | null;
  healthy: boolean;
  tools?: Record<string, ToolchainToolStatus>;
  xelatex?: string | null;
  dvisvgm?: string | null;
  pandoc?: string | null;
  rsvg_convert?: string | null;
  fonts?: string[];
  error?: string | null;
}

export interface ExportLogResponse {
  id?: string;
  status?: string;
  log_text: string | null;
  error_message?: string | null;
}

export interface FromImportExamsResult {
  exams: Exam[];
  collection_id: string | null;
}
