import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type { ExamCollection, ExamCollectionItem } from "../types";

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
