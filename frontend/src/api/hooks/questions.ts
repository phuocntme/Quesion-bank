import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  Question,
  QuestionBulkActionOut,
  QuestionBulkActionRequest,
  QuestionListResponse,
  QuestionStatus,
  QuestionVersion,
} from "../types";

export interface QuestionFilters {
  q?: string;
  question_type?: string;
  cognitive_level?: string;
  status?: string;
  taxonomy_node_id?: string;
  include_subfolders?: boolean;
  unassigned?: boolean;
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
  if (filters.taxonomy_node_id) {
    params.set("taxonomy_node_id", filters.taxonomy_node_id);
    if (filters.include_subfolders === false) {
      params.set("include_subfolders", "false");
    }
  }
  if (filters.unassigned) params.set("unassigned", "true");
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
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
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
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
  });
}

export function usePatchQuestionStatus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      status,
      changeNote,
    }: {
      id: string;
      status: QuestionStatus;
      changeNote?: string;
    }) =>
      apiFetch<Question>(`/api/questions/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status, change_note: changeNote }),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["question", vars.id] });
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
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
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
  });
}

export function useDeleteQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (arg: string | { id: string; hard?: boolean }) => {
      const id = typeof arg === "string" ? arg : arg.id;
      const hard = typeof arg === "string" ? false : Boolean(arg.hard);
      return apiFetch<void>(`/api/questions/${id}${hard ? "?hard=true" : ""}`, {
        method: "DELETE",
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
  });
}

export function useBulkQuestionAction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: QuestionBulkActionRequest) =>
      apiFetch<QuestionBulkActionOut>("/api/questions/bulk", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
  });
}
