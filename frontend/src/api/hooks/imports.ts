import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  DirectCommitRequest,
  DirectCommitResponse,
  ImportItem,
  ImportJob,
  Question,
  UnifiedConvertResponse,
  UnifiedPreviewRequest,
  UnifiedPreviewResponse,
} from "../types";

export function useImportJobs() {
  return useQuery({
    queryKey: ["import-jobs"],
    queryFn: () => apiFetch<ImportJob[]>("/api/imports"),
  });
}

export function useImportJob(jobId: string | undefined) {
  return useQuery({
    queryKey: ["import-job", jobId],
    queryFn: () => apiFetch<ImportJob>(`/api/imports/${jobId}`),
    enabled: Boolean(jobId),
  });
}

export function useImportItems(
  jobId: string | undefined,
  filters?: {
    status?: string;
    has_warnings?: string;
    question_type?: string;
    exam_index?: string;
  },
) {
  const params = new URLSearchParams();
  if (filters?.status) params.set("status", filters.status);
  if (filters?.has_warnings === "true" || filters?.has_warnings === "false") {
    params.set("has_warnings", filters.has_warnings);
  }
  if (filters?.question_type) params.set("question_type", filters.question_type);
  if (filters?.exam_index) params.set("exam_index", filters.exam_index);

  return useQuery({
    queryKey: ["import-items", jobId, params.toString()],
    queryFn: () => apiFetch<ImportItem[]>(`/api/imports/${jobId}/items?${params.toString()}`),
    enabled: Boolean(jobId),
  });
}

export function useStartDocxImport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (formData: FormData) =>
      apiFetch<ImportJob>("/api/imports/docx", {
        method: "POST",
        body: formData,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["import-jobs"] }),
  });
}

export function useUpdateImportItem(jobId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ itemId, body }: { itemId: string; body: Record<string, unknown> }) =>
      apiFetch<ImportItem>(`/api/imports/${jobId}/items/${itemId}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["import-items", jobId] });
      qc.invalidateQueries({ queryKey: ["import-job", jobId] });
    },
  });
}

export function useApproveImportItem(jobId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (itemId: string) =>
      apiFetch<Question>(`/api/imports/${jobId}/items/${itemId}/approve`, {
        method: "POST",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["import-items", jobId] });
      qc.invalidateQueries({ queryKey: ["import-job", jobId] });
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
  });
}

export function useRejectImportItem(jobId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (itemId: string) =>
      apiFetch<ImportItem>(`/api/imports/${jobId}/items/${itemId}/reject`, {
        method: "POST",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["import-items", jobId] });
      qc.invalidateQueries({ queryKey: ["import-job", jobId] });
    },
  });
}

export function useApproveCleanItems(jobId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiFetch<{ approved_count: number; skipped_count: number }>(
        `/api/imports/${jobId}/approve-clean`,
        { method: "POST" },
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["import-items", jobId] });
      qc.invalidateQueries({ queryKey: ["import-job", jobId] });
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
  });
}

export function useConvertDocument() {
  return useMutation({
    mutationFn: (formData: FormData) =>
      apiFetch<UnifiedConvertResponse>("/api/imports/convert-document", {
        method: "POST",
        body: formData,
      }),
  });
}

export function usePreviewMarkdown() {
  return useMutation({
    mutationFn: (body: UnifiedPreviewRequest) =>
      apiFetch<UnifiedPreviewResponse>("/api/imports/preview-markdown", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  });
}

export function useDirectCommitImport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: DirectCommitRequest) =>
      apiFetch<DirectCommitResponse>("/api/imports/direct-commit", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
      qc.invalidateQueries({ queryKey: ["import-jobs"] });
      qc.invalidateQueries({ queryKey: ["exams"] });
    },
  });
}
