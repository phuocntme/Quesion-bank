import type { CognitiveLevel, Question, QuestionType } from "./questions";

export type ParamKind =
  | "randint"
  | "nonzero_int"
  | "choice"
  | "rational"
  | "grouped_freq_list"
  | "uniform_round";

export interface TemplateParamSpec {
  name: string;
  kind: ParamKind;
  low?: number;
  high?: number;
  step?: number;
  choices?: unknown[];
  length?: number;
  decimals?: number;
}

export interface TemplateExprSpec {
  name: string;
  expr: string;
}

export interface QuestionTemplateBase {
  name: string;
  description?: string | null;
  question_type: QuestionType;
  cognitive_level: CognitiveLevel;
  taxonomy_node_ids: string[];
  tag_names: string[];
  params_schema_json: TemplateParamSpec[];
  expressions_json: TemplateExprSpec[];
  constraints_json: string[];
  stem_template: Record<string, unknown>[];
  payload_template: Record<string, unknown>;
  solution_template: Record<string, unknown>[];
  figure_templates_json: Record<string, unknown>[];
  validation_profile_code: string;
}

export interface QuestionTemplateOut extends QuestionTemplateBase {
  id: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface TemplateGeneratedSampleOut {
  sample_index: number;
  variables: Record<string, unknown>;
  stem_blocks: Record<string, unknown>[];
  payload_json: Record<string, unknown>;
  solution_blocks: Record<string, unknown>[];
  warnings: Record<string, unknown>[];
}

export interface TemplatePreviewOut {
  samples: TemplateGeneratedSampleOut[];
  attempts_used: number;
}

export interface TemplateGenerateQuestionsOut {
  created_count: number;
  questions: Question[];
}
