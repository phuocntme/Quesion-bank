import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  QuestionTemplateBase,
  QuestionTemplateOut,
  TemplateGenerateQuestionsOut,
  TemplatePreviewOut,
} from "../types";

export function useTemplates() {
  return useQuery({
    queryKey: ["templates"],
    queryFn: () => apiFetch<QuestionTemplateOut[]>("/api/templates"),
  });
}

export function useTemplate(id: string | undefined) {
  return useQuery({
    queryKey: ["template", id],
    queryFn: () => apiFetch<QuestionTemplateOut>(`/api/templates/${id}`),
    enabled: Boolean(id),
  });
}

export function useCreateTemplate() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: QuestionTemplateBase) =>
      apiFetch<QuestionTemplateOut>("/api/templates", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["templates"] }),
  });
}

export function useUpdateTemplate() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string } & Partial<QuestionTemplateBase>) =>
      apiFetch<QuestionTemplateOut>(`/api/templates/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["templates"] });
      qc.invalidateQueries({ queryKey: ["template", vars.id] });
    },
  });
}

export function useDeleteTemplate() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch<void>(`/api/templates/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["templates"] }),
  });
}

export function usePreviewTemplateDraft() {
  return useMutation({
    mutationFn: ({
      template,
      count = 5,
      seed = 42,
    }: {
      template: QuestionTemplateBase;
      count?: number;
      seed?: number;
    }) =>
      apiFetch<TemplatePreviewOut>("/api/templates/preview-draft", {
        method: "POST",
        body: JSON.stringify({ template, count, seed }),
      }),
  });
}

export function usePreviewTemplate() {
  return useMutation({
    mutationFn: ({ id, count = 5, seed = 42 }: { id: string; count?: number; seed?: number }) =>
      apiFetch<TemplatePreviewOut>(`/api/templates/${id}/preview`, {
        method: "POST",
        body: JSON.stringify({ count, seed }),
      }),
  });
}

export function useGenerateQuestionsFromTemplate() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, count = 5, seed = 42 }: { id: string; count?: number; seed?: number }) =>
      apiFetch<TemplateGenerateQuestionsOut>(`/api/templates/${id}/generate`, {
        method: "POST",
        body: JSON.stringify({ count, seed }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
    },
  });
}
