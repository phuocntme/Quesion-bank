import type { CognitiveLevel, Question, QuestionType } from "./questions";
import type { QuestionTemplateBase } from "./templates";

export type AiProviderKind = "gemini" | "openai" | "anthropic" | "openai_compatible";

export interface AiProviderCreate {
  provider: AiProviderKind;
  display_name: string;
  base_url?: string | null;
  model_name: string;
  embedding_model?: string | null;
  api_key?: string | null;
  is_default?: boolean;
  enabled?: boolean;
}

export interface AiProviderUpdate {
  display_name?: string;
  base_url?: string | null;
  model_name?: string;
  embedding_model?: string | null;
  api_key?: string | null;
  is_default?: boolean;
  enabled?: boolean;
}

export interface AiProviderOut {
  id: string;
  provider: AiProviderKind | string;
  display_name: string;
  base_url?: string | null;
  model_name: string;
  embedding_model?: string | null;
  has_api_key: boolean;
  api_key_masked: string;
  is_default: boolean;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface AiStatusOut {
  enabled: boolean;
  active_provider?: AiProviderOut | null;
  total_configs: number;
}

export interface AiTestOut {
  ok: boolean;
  provider: string;
  model_name: string;
  message: string;
}

export interface AiGenerateVariantRequest {
  question_id: string;
  target_question_type?: QuestionType | null;
  instruction?: string | null;
  save_to_bank?: boolean;
  provider_id?: string | null;
}

export interface AiGenerateFromSlotRequest {
  question_type?: QuestionType;
  cognitive_level?: CognitiveLevel;
  topic_name: string;
  taxonomy_node_ids?: string[];
  context_hint?: string | null;
  sample_question_ids?: string[];
  validation_profile_code?: string;
  save_to_bank?: boolean;
  provider_id?: string | null;
}

export interface AiSuggestTagsRequest {
  import_item_id?: string | null;
  question_id?: string | null;
  stem_text?: string | null;
  provider_id?: string | null;
}

export interface AiSuggestTagsOut {
  taxonomy_node_ids: string[];
  taxonomy_names: string[];
  cognitive_level: CognitiveLevel;
  suggested_tags: string[];
  rationale: string;
}

export interface AiSolveQuestionRequest {
  question_id: string;
  apply_to_question?: boolean;
  provider_id?: string | null;
}

export interface AiSolveQuestionOut {
  question_id: string;
  payload_json: Record<string, unknown>;
  solution_blocks: Record<string, unknown>[];
  warnings: Record<string, unknown>[];
  applied: boolean;
}

export interface AiDraftTemplateRequest {
  question_id?: string | null;
  prompt_text?: string | null;
  question_type?: QuestionType | null;
  provider_id?: string | null;
}

export interface AiDraftTemplateOut {
  template: QuestionTemplateBase;
  rationale: string;
}

export interface AiGeneratedQuestionOut {
  question?: Question | null;
  draft: Record<string, unknown>;
  warnings: Record<string, unknown>[];
}

export interface AiEmbedQuestionsOut {
  embedded_count: number;
  skipped_count: number;
}
