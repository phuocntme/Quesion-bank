import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type { Asset, TikzPreviewResponse, TikzTemplate, VectorAsset } from "../types";

export async function uploadAssetFile(file: File): Promise<Asset> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<Asset>("/api/assets/upload", {
    method: "POST",
    body: form,
  });
}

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
