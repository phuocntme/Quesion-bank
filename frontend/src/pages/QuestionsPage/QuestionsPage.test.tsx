import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { QuestionsPage } from "./QuestionsPage";

const mockPatchMutate = vi.fn().mockResolvedValue({});
const mockDeleteMutate = vi.fn().mockResolvedValue(undefined);
const mockBulkMutate = vi.fn().mockResolvedValue({
  action: "set_status",
  affected_count: 2,
  skipped_ids: [],
  skipped_reasons: [],
});
const mockCreateTaxMutate = vi.fn().mockResolvedValue({
  id: "folder-new",
  parent_id: null,
  name: "Thư mục mới",
  code: null,
  level_kind: "chapter",
  sort_order: 0,
  created_at: "2026-12-10T00:00:00Z",
  updated_at: "2026-12-10T00:00:00Z",
  children: [],
});

const mockQuestionsHook = vi.fn();

vi.mock("../../api/hooks", () => ({
  useTaxonomyTree: () => ({
    data: [
      {
        id: "folder-1",
        parent_id: null,
        name: "Toán 12",
        code: null,
        level_kind: "grade",
        sort_order: 0,
        created_at: "2026-12-10T00:00:00Z",
        updated_at: "2026-12-10T00:00:00Z",
        direct_question_count: 1,
        total_question_count: 2,
        children: [
          {
            id: "folder-1a",
            parent_id: "folder-1",
            name: "Hàm số",
            code: null,
            level_kind: "chapter",
            sort_order: 0,
            created_at: "2026-12-10T00:00:00Z",
            updated_at: "2026-12-10T00:00:00Z",
            direct_question_count: 1,
            total_question_count: 1,
            children: [],
          },
        ],
      },
    ],
  }),
  useTaxonomyStats: () => ({
    data: { total_questions: 2, unassigned_questions: 0, archived_questions: 1 },
  }),
  useTags: () => ({ data: [] }),
  useQuestions: (filters: unknown) => {
    mockQuestionsHook(filters);
    return {
      isLoading: false,
      data: {
        total: 2,
        page: 1,
        page_size: 15,
        items: [
          {
            id: "q-1",
            code: "C01",
            question_type: "short_answer",
            cognitive_level: "th",
            status: "draft",
            stem_blocks: [{ type: "rich_text", text: "Câu hỏi nháp 1" }],
            payload_json: { answer_display: "5", accepted_values: ["5"] },
            solution_blocks: [],
            default_points: 0.5,
            shuffle_options_locked: false,
            source_label: "Đề thử",
            ai_generated: false,
            owner_id: "u-1",
            search_text: "Câu hỏi nháp 1",
            taxonomy_node_ids: ["folder-1"],
            tag_ids: [],
            qa_warnings: [],
            created_at: "2026-12-10T00:00:00Z",
            updated_at: "2026-12-10T00:00:00Z",
          },
          {
            id: "q-2",
            code: "C02",
            question_type: "short_answer",
            cognitive_level: "vd",
            status: "approved",
            stem_blocks: [{ type: "rich_text", text: "Câu hỏi đã xuất bản 2" }],
            payload_json: { answer_display: "10", accepted_values: ["10"] },
            solution_blocks: [],
            default_points: 0.5,
            shuffle_options_locked: false,
            source_label: "Đề thử",
            ai_generated: false,
            owner_id: "u-1",
            search_text: "Câu hỏi đã xuất bản 2",
            taxonomy_node_ids: ["folder-1a"],
            tag_ids: [],
            qa_warnings: [],
            created_at: "2026-12-10T00:00:00Z",
            updated_at: "2026-12-10T00:00:00Z",
          },
        ],
      },
    };
  },
  useCreateTaxonomy: () => ({ isPending: false, mutateAsync: mockCreateTaxMutate }),
  useUpdateTaxonomy: () => ({ isPending: false, mutateAsync: vi.fn() }),
  useDeleteTaxonomy: () => ({ isPending: false, mutateAsync: vi.fn() }),
  usePatchQuestionStatus: () => ({ isPending: false, mutateAsync: mockPatchMutate }),
  useDeleteQuestion: () => ({ isPending: false, mutateAsync: mockDeleteMutate }),
  useBulkQuestionAction: () => ({ isPending: false, mutateAsync: mockBulkMutate }),
}));

describe("QuestionsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(window, "confirm").mockReturnValue(true);
  });

  it("renders folder sidebar counts, filters by folder, and handles per-card publish & hard delete", async () => {
    render(
      <MemoryRouter initialEntries={["/questions"]}>
        <QuestionsPage />
      </MemoryRouter>,
    );

    expect(screen.getByText("Toán 12", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("Câu hỏi nháp 1")).toBeInTheDocument();

    // Click folder in sidebar
    const folderButtons = screen.getAllByRole("button", { name: "Toán 12" });
    fireEvent.click(folderButtons[0]);
    await waitFor(() => {
      expect(mockQuestionsHook).toHaveBeenCalledWith(
        expect.objectContaining({ taxonomy_node_id: "folder-1", include_subfolders: true }),
      );
    });

    // Per-card Xuất bản on draft q-1
    fireEvent.click(screen.getByRole("button", { name: "Xuất bản" }));
    await waitFor(() => {
      expect(mockPatchMutate).toHaveBeenCalledWith(
        expect.objectContaining({ id: "q-1", status: "approved" }),
      );
    });

    // Per-card Xóa (hard delete)
    const deleteButtons = screen.getAllByRole("button", { name: "Xóa" });
    fireEvent.click(deleteButtons[0]);
    await waitFor(() => {
      expect(mockDeleteMutate).toHaveBeenCalledWith({ id: "q-1", hard: true });
    });
  });

  it("supports select-all and bulk publish/archive/delete actions", async () => {
    render(
      <MemoryRouter initialEntries={["/questions"]}>
        <QuestionsPage />
      </MemoryRouter>,
    );

    const selectAll = screen.getByLabelText(/Chọn tất cả trang này/);
    fireEvent.click(selectAll);

    expect(screen.getByText("Đã chọn 2 câu hỏi")).toBeInTheDocument();

    // Click bulk Xuất bản inside the sticky bar
    const publishButtons = screen.getAllByRole("button", { name: "Xuất bản" });
    fireEvent.click(publishButtons[0]);

    await waitFor(() => {
      expect(mockBulkMutate).toHaveBeenCalledWith({
        question_ids: ["q-1", "q-2"],
        action: "set_status",
        status: "approved",
      });
    });

    // Re-select and test bulk Lưu trữ
    fireEvent.click(screen.getByLabelText(/Chọn tất cả trang này/));
    const archiveButtons = screen.getAllByRole("button", { name: "Lưu trữ" });
    fireEvent.click(archiveButtons[0]);

    await waitFor(() => {
      expect(mockBulkMutate).toHaveBeenCalledWith({
        question_ids: ["q-1", "q-2"],
        action: "set_status",
        status: "archived",
      });
    });

    // Re-select and test bulk Xóa vĩnh viễn
    fireEvent.click(screen.getByLabelText(/Chọn tất cả trang này/));
    fireEvent.click(screen.getByRole("button", { name: "Xóa vĩnh viễn" }));

    await waitFor(() => {
      expect(mockBulkMutate).toHaveBeenCalledWith({
        question_ids: ["q-1", "q-2"],
        action: "delete",
        hard: true,
      });
    });
  });
});
