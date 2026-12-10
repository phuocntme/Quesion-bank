export interface QAWarning {
  code: string;
  severity: string;
  message: string;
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
  direct_question_count?: number;
  total_question_count?: number;
  children: TaxonomyNode[];
}

export interface TaxonomyStats {
  total_questions: number;
  unassigned_questions: number;
  archived_questions: number;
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
  created_at?: string;
  updated_at?: string;
}

export interface ExamBlueprintCreate {
  code: string;
  name: string;
  description?: string | null;
  duration_minutes: number;
  total_points: number;
  sections_json: Record<string, unknown>[];
  scoring_policy_json: Record<string, unknown>;
  validation_profile_json: Record<string, unknown>;
}

export interface ExamBlueprintUpdate {
  name?: string;
  description?: string | null;
  duration_minutes?: number;
  total_points?: number;
  sections_json?: Record<string, unknown>[];
  scoring_policy_json?: Record<string, unknown>;
  validation_profile_json?: Record<string, unknown>;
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
