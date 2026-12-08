import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  AiDraftTemplateOut,
  AiDraftTemplateRequest,
  AiEmbedQuestionsOut,
  AiGeneratedQuestionOut,
  AiGenerateFromSlotRequest,
  AiGenerateVariantRequest,
  AiProviderCreate,
  AiProviderOut,
  AiProviderUpdate,
  AiSolveQuestionOut,
  AiSolveQuestionRequest,
  AiStatusOut,
  AiSuggestTagsOut,
  AiSuggestTagsRequest,
  AiTestOut,
} from "../types";

export function useAiStatus() {
  return useQuery({
    queryKey: ["ai-status"],
    queryFn: () => apiFetch<AiStatusOut>("/api/ai/status"),
    staleTime: 30_000,
  });
}

export function useAiProviders() {
  return useQuery({
    queryKey: ["ai-providers"],
    queryFn: () => apiFetch<AiProviderOut[]>("/api/ai/providers"),
  });
}

export function useCreateAiProvider() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AiProviderCreate) =>
      apiFetch<AiProviderOut>("/api/ai/providers", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ai-providers"] });
      qc.invalidateQueries({ queryKey: ["ai-status"] });
    },
  });
}

export function useUpdateAiProvider() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string } & AiProviderUpdate) =>
      apiFetch<AiProviderOut>(`/api/ai/providers/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ai-providers"] });
      qc.invalidateQueries({ queryKey: ["ai-status"] });
    },
  });
}

export function useDeleteAiProvider() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch<void>(`/api/ai/providers/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ai-providers"] });
      qc.invalidateQueries({ queryKey: ["ai-status"] });
    },
  });
}

export function useTestAiProvider() {
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<AiTestOut>(`/api/ai/providers/${id}/test`, { method: "POST" }),
  });
}

export function useAiGenerateVariant() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AiGenerateVariantRequest) =>
      apiFetch<AiGeneratedQuestionOut>("/api/ai/generate-variant", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
    },
  });
}

export function useAiGenerateFromSlot() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AiGenerateFromSlotRequest) =>
      apiFetch<AiGeneratedQuestionOut>("/api/ai/generate-from-slot", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
    },
  });
}

export function useAiSuggestTags() {
  return useMutation({
    mutationFn: (payload: AiSuggestTagsRequest) =>
      apiFetch<AiSuggestTagsOut>("/api/ai/suggest-tags", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  });
}

export function useAiSolveQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AiSolveQuestionRequest) =>
      apiFetch<AiSolveQuestionOut>("/api/ai/solve-question", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data, vars) => {
      if (vars.apply_to_question) {
        qc.invalidateQueries({ queryKey: ["question", vars.question_id] });
      }
    },
  });
}

export function useAiDraftTemplate() {
  return useMutation({
    mutationFn: (payload: AiDraftTemplateRequest) =>
      apiFetch<AiDraftTemplateOut>("/api/ai/draft-template", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  });
}

export function useAiEmbedQuestions() {
  return useMutation({
    mutationFn: (payload?: { limit?: number; provider_id?: string | null }) =>
      apiFetch<AiEmbedQuestionsOut>("/api/ai/embed-questions", {
        method: "POST",
        body: JSON.stringify(payload ?? { limit: 50 }),
      }),
  });
}
