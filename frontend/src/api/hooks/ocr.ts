import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  OcrCommitImportOut,
  OcrCommitImportRequest,
  OcrHealthOut,
  OcrInspectOut,
  OcrPageOut,
  OcrPageRequest,
  OcrPostprocessOut,
  OcrPostprocessRequest,
  OcrRegionOut,
  OcrRegionRequest,
  OcrSaveDraftOut,
  OcrSessionOut,
  OcrSessionSummaryOut,
} from "../types";

export function useOcrHealth() {
  return useQuery({
    queryKey: ["ocr-health"],
    queryFn: () => apiFetch<OcrHealthOut>("/api/ocr/health"),
    staleTime: 30_000,
  });
}

export function useOcrSessions() {
  return useQuery({
    queryKey: ["ocr-sessions"],
    queryFn: () => apiFetch<OcrSessionSummaryOut[]>("/api/ocr/sessions"),
  });
}

export function useOcrSession(sessionId: string | undefined) {
  return useQuery({
    queryKey: ["ocr-session", sessionId],
    queryFn: () => apiFetch<OcrSessionOut>(`/api/ocr/sessions/${sessionId}`),
    enabled: Boolean(sessionId),
  });
}

export function useInspectOcrUpload() {
  return useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiFetch<OcrInspectOut>("/api/ocr/inspect", {
        method: "POST",
        body: fd,
      });
    },
  });
}

export function useCreateOcrSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ file, pages = "" }: { file: File; pages?: string }) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("pages", pages);
      return apiFetch<OcrSessionOut>("/api/ocr/sessions", {
        method: "POST",
        body: fd,
      });
    },
    onSuccess: (created) => {
      qc.setQueryData(["ocr-session", created.session_id], created);
      qc.invalidateQueries({ queryKey: ["ocr-sessions"] });
    },
  });
}

export function useDeleteOcrSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (sessionId: string) =>
      apiFetch<void>(`/api/ocr/sessions/${sessionId}`, { method: "DELETE" }),
    onSuccess: (_data, sessionId) => {
      qc.removeQueries({ queryKey: ["ocr-session", sessionId] });
      qc.invalidateQueries({ queryKey: ["ocr-sessions"] });
    },
  });
}

export function useRunOcrPage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      pageNo,
      payload,
    }: {
      sessionId: string;
      pageNo: number;
      payload: OcrPageRequest;
    }) =>
      apiFetch<OcrPageOut>(`/api/ocr/sessions/${sessionId}/pages/${pageNo}/ocr`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["ocr-session", vars.sessionId] });
    },
  });
}

export function useRunOcrRegion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      pageNo,
      payload,
    }: {
      sessionId: string;
      pageNo: number;
      payload: OcrRegionRequest;
    }) =>
      apiFetch<OcrRegionOut>(`/api/ocr/sessions/${sessionId}/pages/${pageNo}/region`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["ocr-session", vars.sessionId] });
    },
  });
}

export function usePostprocessOcrSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      payload,
    }: {
      sessionId: string;
      payload: OcrPostprocessRequest;
    }) =>
      apiFetch<OcrPostprocessOut>(`/api/ocr/sessions/${sessionId}/postprocess`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["ocr-session", vars.sessionId] });
    },
  });
}

export function useSaveOcrDraft() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ sessionId, markdown }: { sessionId: string; markdown: string }) =>
      apiFetch<OcrSaveDraftOut>(`/api/ocr/sessions/${sessionId}/markdown`, {
        method: "PUT",
        body: JSON.stringify({ markdown }),
      }),
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["ocr-session", vars.sessionId] });
    },
  });
}

export function useCommitOcrToImport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      payload,
    }: {
      sessionId: string;
      payload: OcrCommitImportRequest;
    }) =>
      apiFetch<OcrCommitImportOut>(`/api/ocr/sessions/${sessionId}/commit-import`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["import-jobs"] });
    },
  });
}
