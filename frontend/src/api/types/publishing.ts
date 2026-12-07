import type { Question, QuestionType } from "./questions";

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
