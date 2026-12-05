import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "./client";
import type {
  AccessStatus,
  Asset,
  BrandingProfile,
  Exam,
  ExamBlueprint,
  ExamCollection,
  ExamCollectionItem,
  ExamSection,
  ExportJob,
  ExportLogResponse,
  FromImportExamsResult,
  ImportItem,
  ImportJob,
  JobRecord,
  Question,
  QuestionListResponse,
  QuestionVersion,
  Tag,
  TaxonomyNode,
  TikzPreviewResponse,
  TikzTemplate,
  ToolchainStatus,
  VectorAsset,
} from "./types";

export function useAccessStatus() {
  return useQuery({
    queryKey: ["access-status"],
    queryFn: () => apiFetch<AccessStatus>("/api/access/status"),
    retry: false,
  });
}

export function useVerifyAccessKey() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (accessKey: string) =>
      apiFetch<{ authenticated: boolean; message: string }>("/api/access/verify", {
        method: "POST",
        body: JSON.stringify({ access_key: accessKey }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["access-status"] });
      qc.invalidateQueries();
    },
  });
}

export function useLogoutAccess() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<{ authenticated: boolean }>("/api/access/logout", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["access-status"] });
    },
  });
}

export function useTaxonomyTree() {
  return useQuery({
    queryKey: ["taxonomy-tree"],
    queryFn: () => apiFetch<TaxonomyNode[]>("/api/taxonomy/tree"),
  });
}

export function useCreateTaxonomy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      parent_id: string | null;
      name: string;
      code?: string | null;
      level_kind: string;
      sort_order?: number;
    }) =>
      apiFetch<TaxonomyNode>("/api/taxonomy", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["taxonomy-tree"] }),
  });
}

export function useUpdateTaxonomy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      ...body
    }: {
      id: string;
      parent_id?: string | null;
      update_parent?: boolean;
      name?: string;
      code?: string | null;
      level_kind?: string;
      sort_order?: number;
    }) =>
      apiFetch<TaxonomyNode>(`/api/taxonomy/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["taxonomy-tree"] }),
  });
}

export function useDeleteTaxonomy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, cascade = false }: { id: string; cascade?: boolean }) =>
      apiFetch<void>(`/api/taxonomy/${id}?cascade=${cascade}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["taxonomy-tree"] }),
  });
}

export function useTags() {
  return useQuery({
    queryKey: ["tags"],
    queryFn: () => apiFetch<Tag[]>("/api/tags"),
  });
}

export function useCreateTag() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { name: string; color_hex?: string }) =>
      apiFetch<Tag>("/api/tags", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tags"] }),
  });
}

export function useBlueprints() {
  return useQuery({
    queryKey: ["blueprints"],
    queryFn: () => apiFetch<ExamBlueprint[]>("/api/blueprints"),
  });
}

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

export async function uploadAssetFile(file: File): Promise<Asset> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<Asset>("/api/assets/upload", {
    method: "POST",
    body: form,
  });
}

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
    },
  });
}

export function useJobRecord(
  jobRecordId: string | undefined,
  options?: { enabled?: boolean; refetchInterval?: number | false },
) {
  return useQuery({
    queryKey: ["job-record", jobRecordId],
    queryFn: () => apiFetch<JobRecord>(`/api/jobs/${jobRecordId}`),
    enabled: Boolean(jobRecordId) && (options?.enabled ?? true),
    refetchInterval: options?.refetchInterval ?? false,
  });
}

// --- Phase 2: Vector Assets & TikZ ---

export function useVectorAssets(kind?: string) {
  const qs = kind ? `?kind=${encodeURIComponent(kind)}` : "";
  return useQuery({
    queryKey: ["vector-assets", kind ?? ""],
    queryFn: () => apiFetch<VectorAsset[]>(`/api/assets/vector${qs}`),
  });
}

export function useCreateVectorAsset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      kind: "variation_table" | "function_plot_2d" | "tikz" | "svg";
      spec_json?: Record<string, unknown> | null;
      source_code?: string | null;
      width_cm?: number | null;
      caption?: string | null;
    }) =>
      apiFetch<VectorAsset>("/api/assets/vector", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["vector-assets"] }),
  });
}

export function useUpdateVectorAsset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      ...body
    }: {
      id: string;
      spec_json?: Record<string, unknown> | null;
      source_code?: string | null;
      width_cm?: number | null;
      caption?: string | null;
    }) =>
      apiFetch<VectorAsset>(`/api/assets/vector/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["vector-assets"] }),
  });
}

export function useTikzTemplates() {
  return useQuery({
    queryKey: ["tikz-templates"],
    queryFn: () => apiFetch<TikzTemplate[]>("/api/assets/tikz/templates"),
  });
}

export function usePreviewTikz() {
  return useMutation({
    mutationFn: (body: { source_code: string; font_family?: string }) =>
      apiFetch<TikzPreviewResponse>("/api/assets/tikz/preview", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  });
}

// --- Phase 2: Branding Profiles ---

export function useBrandingProfiles() {
  return useQuery({
    queryKey: ["branding-profiles"],
    queryFn: () => apiFetch<BrandingProfile[]>("/api/branding"),
  });
}

export function useCreateBranding() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<BrandingProfile> & { name: string }) =>
      apiFetch<BrandingProfile>("/api/branding", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["branding-profiles"] }),
  });
}

export function useUpdateBranding() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string } & Partial<BrandingProfile>) =>
      apiFetch<BrandingProfile>(`/api/branding/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["branding-profiles"] }),
  });
}

export function useDeleteBranding() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch<void>(`/api/branding/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["branding-profiles"] }),
  });
}

// --- Phase 2: Exams ---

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

// --- Phase 2: Collections (Booklets) ---

export function useCollections() {
  return useQuery({
    queryKey: ["collections"],
    queryFn: () => apiFetch<ExamCollection[]>("/api/collections"),
  });
}

export function useCollection(id: string | undefined) {
  return useQuery({
    queryKey: ["collection", id],
    queryFn: () => apiFetch<ExamCollection>(`/api/collections/${id}`),
    enabled: Boolean(id),
  });
}

export function useCreateCollection() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (
      body: Partial<ExamCollection> & { title: string; items?: ExamCollectionItem[] },
    ) =>
      apiFetch<ExamCollection>("/api/collections", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["collections"] }),
  });
}

export function useUpdateCollection() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string } & Partial<ExamCollection>) =>
      apiFetch<ExamCollection>(`/api/collections/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["collections"] });
      qc.invalidateQueries({ queryKey: ["collection", vars.id] });
    },
  });
}

export function useDeleteCollection() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch<void>(`/api/collections/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["collections"] }),
  });
}

export function useUpdateCollectionItems() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, items }: { id: string; items: ExamCollectionItem[] }) =>
      apiFetch<ExamCollection>(`/api/collections/${id}/items`, {
        method: "PUT",
        body: JSON.stringify({ items }),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["collections"] });
      qc.invalidateQueries({ queryKey: ["collection", vars.id] });
    },
  });
}

// --- Phase 2: Exports & Toolchain ---

export function useExportJobs() {
  return useQuery({
    queryKey: ["export-jobs"],
    queryFn: () => apiFetch<ExportJob[]>("/api/exports"),
  });
}

export function useExportJob(id: string | undefined, options?: { refetchInterval?: number | false }) {
  return useQuery({
    queryKey: ["export-job", id],
    queryFn: () => apiFetch<ExportJob>(`/api/exports/${id}`),
    enabled: Boolean(id),
    refetchInterval: options?.refetchInterval ?? false,
  });
}

export function useStartExport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      target_type: "exam" | "collection";
      target_id: string;
      format: ExportJob["format"];
      mode?: ExportJob["mode"];
      options_json?: Record<string, unknown>;
    }) =>
      apiFetch<ExportJob>("/api/exports", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["export-jobs"] }),
  });
}

export function useExportLog(id: string | undefined, enabled = false) {
  return useQuery({
    queryKey: ["export-log", id],
    queryFn: () => apiFetch<ExportLogResponse>(`/api/exports/${id}/log`),
    enabled: Boolean(id) && enabled,
  });
}

export function useToolchainStatus() {
  return useQuery({
    queryKey: ["toolchain-status"],
    queryFn: () => apiFetch<ToolchainStatus>("/api/exports/toolchain-status"),
  });
}
