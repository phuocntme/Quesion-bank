import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  ExamBlueprint,
  ExamBlueprintCreate,
  ExamBlueprintUpdate,
  Tag,
  TaxonomyNode,
  TaxonomyStats,
} from "../types";

export function useTaxonomyTree() {
  return useQuery({
    queryKey: ["taxonomy-tree"],
    queryFn: () => apiFetch<TaxonomyNode[]>("/api/taxonomy/tree"),
  });
}

export function useTaxonomyStats() {
  return useQuery({
    queryKey: ["taxonomy-stats"],
    queryFn: () => apiFetch<TaxonomyStats>("/api/taxonomy/stats"),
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
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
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
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
    },
  });
}

export function useDeleteTaxonomy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, cascade = false }: { id: string; cascade?: boolean }) =>
      apiFetch<void>(`/api/taxonomy/${id}?cascade=${cascade}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["taxonomy-tree"] });
      qc.invalidateQueries({ queryKey: ["taxonomy-stats"] });
      qc.invalidateQueries({ queryKey: ["questions"] });
    },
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

export function useCreateBlueprint() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ExamBlueprintCreate) =>
      apiFetch<ExamBlueprint>("/api/blueprints", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["blueprints"] }),
  });
}

export function useUpdateBlueprint() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string } & ExamBlueprintUpdate) =>
      apiFetch<ExamBlueprint>(`/api/blueprints/id/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["blueprints"] }),
  });
}

export function useDeleteBlueprint() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<void>(`/api/blueprints/id/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["blueprints"] }),
  });
}
