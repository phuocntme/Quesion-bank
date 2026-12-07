import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type { BrandingProfile } from "../types";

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
