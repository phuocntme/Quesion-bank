import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type { AccessStatus } from "../types";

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
