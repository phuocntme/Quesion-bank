import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type { ExportJob, ExportLogResponse, ToolchainStatus } from "../types";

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
      target_type: ExportJob["target_type"];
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
