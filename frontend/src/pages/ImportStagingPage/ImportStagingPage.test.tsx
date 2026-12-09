import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ImportStagingPage } from "./ImportStagingPage";

const mockMutation = () => ({ isPending: false, mutateAsync: vi.fn() });

vi.mock("../../api/hooks", () => ({
  useImportJob: () => ({
    data: {
      id: "job-1",
      job_record_id: "rec-1",
      mode: "ocr_markdown",
      validation_profile_code: "cv_7991_thpt",
      exam_filename: "de-toan-12.pdf",
      solution_filename: null,
      status: "ready_for_review",
      total_items: 1,
      clean_items: 0,
      warning_items: 1,
      approved_items: 0,
      summary_json: null,
      error_message: null,
      created_at: "2026-12-09T08:44:06Z",
      updated_at: "2026-12-09T08:44:06Z",
    },
  }),
  useTaxonomyTree: () => ({ data: [] }),
  useAiStatus: () => ({ data: { enabled: false, total_configs: 0 } }),
  useApproveImportItem: () => mockMutation(),
  useRejectImportItem: () => mockMutation(),
  useApproveCleanItems: () => mockMutation(),
  useUpdateImportItem: () => mockMutation(),
  useCreateExamsFromImport: () => mockMutation(),
  useAiSuggestTags: () => mockMutation(),
  useImportItems: () => ({
    isLoading: false,
    data: [
      {
        id: "item-1",
        import_job_id: "job-1",
        item_index: 0,
        exam_index: 1,
        part_label: "I",
        question_number: 1,
        question_type: "mcq",
        cognitive_level: "th",
        stem_blocks: [{ type: "rich_text", text: "Đường tiệm cận ngang của đồ thị hàm số" }],
        payload_json: {
          options: [
            { key: "A", blocks: [{ type: "rich_text", text: "$y = 1$" }], is_correct: true, lock_position: false },
          ],
        },
        solution_blocks: [],
        source_label: "Đề 1 · Câu 1",
        match_status: "matched",
        warnings_json: [],
        duplicate_candidates_json: [
          {
            source: "batch",
            match_kind: "near_duplicate",
            peer_label: "Đề 1 · P.I · Câu 2",
            similarity: 0.61,
            question_id: null,
            stem_preview: "Tiệm cận đứng của đồ thị hàm số",
          },
          {
            source: "bank",
            match_kind: "near_duplicate",
            similarity: 0.85,
            question_id: "11111111-2222-3333-4444-555555555555",
            code: null,
            stem_preview: "Câu đã lưu trong kho",
          },
        ],
        taxonomy_node_ids: [],
        tag_names: [],
        status: "pending",
        approved_question_id: null,
        created_at: "2026-12-09T08:44:06Z",
        updated_at: "2026-12-09T08:44:06Z",
      },
    ],
  }),
}));

describe("ImportStagingPage", () => {
  it("renders both batch duplicates with null question_id and bank duplicates safely", () => {
    render(
      <MemoryRouter initialEntries={["/imports/job-1"]}>
        <Routes>
          <Route path="/imports/:jobId" element={<ImportStagingPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByText(/Cảnh báo nghi trùng lặp \(2\)/)).toBeInTheDocument();
    expect(screen.getByText("Trùng trong cùng tệp")).toBeInTheDocument();
    expect(screen.getByText("Đề 1 · P.I · Câu 2")).toBeInTheDocument();
    expect(screen.getByText("Trùng trong kho")).toBeInTheDocument();
    const bankLink = screen.getByRole("link", { name: "11111111" });
    expect(bankLink).toHaveAttribute(
      "href",
      "/questions/11111111-2222-3333-4444-555555555555/edit",
    );
  });
});
