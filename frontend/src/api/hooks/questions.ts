import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type { Question, QuestionListResponse, QuestionVersion } from "../types";

export interface QuestionFilters {
  q?: string;
  question_type?: string;
  cognitive_level?: string;
  status?: string;
  taxonomy_node_id?: string;
  tag_id?: string;
  page?: number;
  page_size?: number;
}

export function useQuestions(filters: QuestionFilters) {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.question_type) params.set("question_type", filters.question_type);
  if (filters.cognitive_level) params.set("cognitive_level", filters.cognitive_level);
  if (filters.status) params.set("status", filters.status);
  if (filters.taxonomy_node_id) params.set("taxonomy_node_id", filters.taxonomy_node_id);
  if (filters.tag_id) params.set("tag_id", filters.tag_id);
  params.set("page", String(filters.page ?? 1));
  params.set("page_size", String(filters.page_size ?? 20));

  return useQuery({
    queryKey: ["questions", params.toString()],
    queryFn: () => apiFetch<QuestionListResponse>(`/api/questions?${params.toString()}`),
  });
}

export function useQuestion(id: string | undefined) {
  return useQuery({
    queryKey: ["question", id],
    queryFn: () => apiFetch<Question>(`/api/questions/${id}`),
    enabled: Boolean(id),
  });
}

export function useQuestionVersions(id: string | undefined) {
  return useQuery({
    queryKey: ["question-versions", id],
    queryFn: () => apiFetch<QuestionVersion[]>(`/api/questions/${id}/versions`),
    enabled: Boolean(id),
  });
}

export function useCreateQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      apiFetch<Question>("/api/questions", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["questions"] }),
  });
}

export function useUpdateQuestion(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      apiFetch<Question>(`/api/questions/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["question", id] });
      qc.invalidateQueries({ queryKey: ["question-versions", id] });
      qc.invalidateQueries({ queryKey: ["questions"] });
    },
  });
}

export function useRestoreQuestionVersion(questionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (versionId: string) =>
      apiFetch<Question>(`/api/questions/${questionId}/versions/${versionId}/restore`, {
        method: "POST",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["question", questionId] });
      qc.invalidateQueries({ queryKey: ["question-versions", questionId] });
      qc.invalidateQueries({ queryKey: ["questions"] });
    },
  });
}

export function useDeleteQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch<void>(`/api/questions/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["questions"] }),
  });
}
