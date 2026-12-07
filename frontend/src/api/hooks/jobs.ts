import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type { JobRecord } from "../types";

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
