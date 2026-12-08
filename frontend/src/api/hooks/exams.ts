import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  Exam,
  ExamGenerateOut,
  ExamGenerateRequest,
  ExamItemSwapRequest,
  ExamSection,
  ExamVariantOut,
  ExamVariantsGenerateRequest,
  FromImportExamsResult,
} from "../types";

export function useExams() {
  return useQuery({
    queryKey: ["exams"],
    queryFn: () => apiFetch<Exam[]>("/api/exams"),
  });
}

export function useExam(id: string | undefined) {
  return useQuery({
    queryKey: ["exam", id],
    queryFn: () => apiFetch<Exam>(`/api/exams/${id}`),
    enabled: Boolean(id),
  });
}

export function useCreateExam() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<Exam> & { title: string; sections?: ExamSection[] }) =>
      apiFetch<Exam>("/api/exams", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["exams"] }),
  });
}

export function useUpdateExam() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string } & Partial<Exam>) =>
      apiFetch<Exam>(`/api/exams/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["exams"] });
      qc.invalidateQueries({ queryKey: ["exam", vars.id] });
    },
  });
}

export function useDeleteExam() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch<void>(`/api/exams/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["exams"] }),
  });
}

export function useUpdateExamStructure() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, sections }: { id: string; sections: ExamSection[] }) =>
      apiFetch<Exam>(`/api/exams/${id}/structure`, {
        method: "PUT",
        body: JSON.stringify({ sections }),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["exams"] });
      qc.invalidateQueries({ queryKey: ["exam", vars.id] });
    },
  });
}

export function useCreateExamsFromImport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      importJobId,
      ...body
    }: {
      importJobId: string;
      branding_profile_id?: string | null;
      blueprint_code?: string | null;
      title_prefix?: string;
      school_year?: string | null;
      create_collection?: boolean;
      collection_title?: string | null;
    }) =>
      apiFetch<FromImportExamsResult>(`/api/exams/from-import/${importJobId}`, {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["exams"] });
      qc.invalidateQueries({ queryKey: ["collections"] });
    },
  });
}

export function useGenerateExamFromMatrix() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ExamGenerateRequest) =>
      apiFetch<ExamGenerateOut>("/api/exams/generate", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["exams"] }),
  });
}

export function useSwapExamItem() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      examId,
      itemId,
      payload,
    }: {
      examId: string;
      itemId: string;
      payload?: ExamItemSwapRequest;
    }) =>
      apiFetch<Exam>(`/api/exams/${examId}/items/${itemId}/swap`, {
        method: "POST",
        body: JSON.stringify(payload ?? {}),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["exams"] });
      qc.invalidateQueries({ queryKey: ["exam", vars.examId] });
      qc.invalidateQueries({ queryKey: ["exam-duplicates", vars.examId] });
    },
  });
}

export function useExamVariants(examId: string | undefined) {
  return useQuery({
    queryKey: ["exam-variants", examId],
    queryFn: () => apiFetch<ExamVariantOut[]>(`/api/exams/${examId}/variants`),
    enabled: Boolean(examId),
  });
}

export function useGenerateExamVariants() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      examId,
      payload,
    }: {
      examId: string;
      payload: ExamVariantsGenerateRequest;
    }) =>
      apiFetch<ExamVariantOut[]>(`/api/exams/${examId}/variants`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["exam-variants", vars.examId] });
    },
  });
}

export function useDeleteExamVariant() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ examId, variantId }: { examId: string; variantId: string }) =>
      apiFetch<void>(`/api/exams/${examId}/variants/${variantId}`, { method: "DELETE" }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["exam-variants", vars.examId] });
    },
  });
}
