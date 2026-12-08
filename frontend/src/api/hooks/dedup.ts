import { useMutation, useQuery } from "@tanstack/react-query";
import { apiFetch } from "../client";
import type {
  DuplicateCandidateOut,
  DuplicateCheckOut,
  DuplicateCheckRequest,
  ExamDuplicatesOut,
} from "../types";

export function useCheckTextDuplicates() {
  return useMutation({
    mutationFn: (payload: DuplicateCheckRequest) =>
      apiFetch<DuplicateCheckOut>("/api/dedup/check", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  });
}

export function useQuestionDuplicates(questionId: string | undefined, enabled = false) {
  return useQuery({
    queryKey: ["question-duplicates", questionId],
    queryFn: () => apiFetch<DuplicateCandidateOut[]>(`/api/dedup/questions/${questionId}`),
    enabled: Boolean(questionId) && enabled,
  });
}

export function useExamDuplicates(examId: string | undefined, enabled = false) {
  return useQuery({
    queryKey: ["exam-duplicates", examId],
    queryFn: () => apiFetch<ExamDuplicatesOut>(`/api/dedup/exams/${examId}`),
    enabled: Boolean(examId) && enabled,
  });
}
