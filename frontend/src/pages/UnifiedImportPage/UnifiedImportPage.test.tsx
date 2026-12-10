import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import {
  createEmptyDraftQuestion,
  formatQuestionShortLabel,
  getDraftQuestionIssues,
} from "./draftHelpers";
import { SourceDocumentViewer } from "./SourceDocumentViewer";
import { UnifiedImportPage } from "./UnifiedImportPage";

vi.mock("../../api/hooks", async () => {
  const actual = await vi.importActual<typeof import("../../api/hooks")>("../../api/hooks");
  return {
    ...actual,
    useOcrHealth: () => ({
      data: {
        available: true,
        status: "ok",
        service_url: "/api/ocr",
        device: "cpu",
        cpu_threads: 4,
        engines: {},
        ai_assist_enabled: false,
        ai_assist_provider: "disabled",
      },
    }),
    useOcrSession: () => ({ data: undefined }),
  };
});

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <UnifiedImportPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("UnifiedImportPage 3-column frame & essay workbench", () => {
  it("supports creating a multi-part Essay template with linked sub-questions and merging/absorbing", () => {
    renderPage();

    expect(screen.getByText("1. Trang OCR")).toBeInTheDocument();
    expect(screen.getByText("2. Sửa Template từng câu")).toBeInTheDocument();
    expect(screen.getByText("3. Xem trước Final")).toBeInTheDocument();

    // Add a multi-part Essay template
    fireEvent.click(screen.getByRole("button", { name: /^Tự luận$/ }));
    expect(screen.getByText(/Đề dẫn chung cho cả bài/)).toBeInTheDocument();
    expect(screen.getByText(/Các ý liên hoàn \(2 ý\)/)).toBeInTheDocument();
    expect(screen.getByText("Phần IV · Bài 1")).toBeInTheDocument();

    // Fill shared stem + sub-question a) + sub-question a) solution -> rendered realtime in Final Preview
    const editors = screen.getAllByPlaceholderText(/Nhập nội dung văn bản/);
    fireEvent.change(editors[0], { target: { value: "Cho hình chóp S.ABCD có đáy là hình vuông." } });
    fireEvent.change(editors[1], { target: { value: "Chứng minh SA vuông góc với (ABCD)." } });

    expect(screen.getAllByText("Cho hình chóp S.ABCD có đáy là hình vuông.").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("Chứng minh SA vuông góc với (ABCD).").length).toBeGreaterThanOrEqual(2);

    // Add a 2nd question then absorb it into Bài 1 as sub-question c)
    fireEvent.click(screen.getByRole("button", { name: /^Trắc nghiệm$/ }));
    const nextStem = screen.getByPlaceholderText(/Nhập nội dung văn bản/);
    fireEvent.change(nextStem, { target: { value: "Tính khoảng cách từ A đến (SCD)." } });

    fireEvent.click(screen.getByRole("button", { name: /Thành ý của Bài trước/ }));
    expect(screen.getByText(/Các ý liên hoàn \(3 ý\)/)).toBeInTheDocument();
    expect(screen.getAllByText("Tính khoảng cách từ A đến (SCD).").length).toBeGreaterThanOrEqual(2);
  });

  it("reports exact question locations for LaTeX and readiness issues", () => {
    const mcq = createEmptyDraftQuestion(2, "mcq");
    mcq.stem_blocks = [{ type: "rich_text", text: "Tìm nghiệm $x^2 = 1$." }];
    mcq.payload_json = {
      options: [
        { key: "A", blocks: [{ type: "rich_text", text: "$x = 1$" }], is_correct: false, lock_position: false },
        { key: "B", blocks: [{ type: "rich_text", text: "$x = 2" }], is_correct: false, lock_position: false },
      ],
    };
    const mcqIssues = getDraftQuestionIssues(mcq);
    expect(mcqIssues).toEqual([
      {
        kind: "latex",
        location: "Đáp án B",
        message: "Lệch hoặc thiếu dấu $ / $$ (cần đóng mở đủ cặp)",
      },
      {
        kind: "readiness",
        location: "Trạng thái câu",
        message: "Chưa chọn đáp án đúng",
      },
    ]);
    expect(formatQuestionShortLabel(mcq)).toBe("PI·C2");

    const tf = createEmptyDraftQuestion(1, "true_false");
    tf.stem_blocks = [{ type: "rich_text", text: "Xét tính đúng sai:" }];
    tf.payload_json = {
      statements: [
        {
          key: "a",
          blocks: [{ type: "rich_text", text: "$f(x) = x" }],
          is_true: true,
          lock_position: false,
          explanation_blocks: [{ type: "rich_text", text: "$$a+b" }],
        },
      ],
    };
    const tfIssues = getDraftQuestionIssues(tf);
    expect(tfIssues.map((i) => i.location)).toEqual(["Ý a)", "Giải thích ý a)"]);

    const essay = createEmptyDraftQuestion(3, "essay");
    essay.payload_json = {
      sub_questions: [
        {
          key: "a",
          prompt_blocks: [{ type: "rich_text", text: "Chứng minh $a > 0$." }],
          solution_blocks: [{ type: "rich_text", text: "Ta có $a > 0" }],
        },
      ],
    };
    const essayIssues = getDraftQuestionIssues(essay);
    expect(essayIssues.map((i) => i.location)).toEqual(["Lời giải ý a)"]);
    expect(formatQuestionShortLabel(essay)).toBe("Bài 3 (1 ý)");
  });

  it("navigates directly to flagged questions, filters warnings, and clears callout once fixed", () => {
    renderPage();

    // Bài 1 (valid essay)
    fireEvent.click(screen.getByRole("button", { name: /^Tự luận$/ }));
    const essayEditors = screen.getAllByPlaceholderText(/Nhập nội dung văn bản/);
    fireEvent.change(essayEditors[0], { target: { value: "Bài 1 hợp lệ $x=1$." } });

    // Câu 1 trắc nghiệm có lỗi lệch dấu $ ở Đề bài
    fireEvent.click(screen.getByRole("button", { name: /^Trắc nghiệm$/ }));
    const mcqStem = screen.getByPlaceholderText(/Nhập nội dung văn bản/);
    fireEvent.change(mcqStem, { target: { value: "Tìm nghiệm $x^2 = 4" } });

    // Switch back to Bài 1 (clean question)
    fireEvent.click(screen.getByRole("button", { name: /Bài 1 \(2 ý\)/ }));
    expect(screen.queryByTestId("active-question-issues")).not.toBeInTheDocument();

    // Jump Bar lists PI·C1 with location Đề bài and header badge allows 1-click jump
    const jumpBar = screen.getByTestId("import-warning-jump-bar");
    expect(within(jumpBar).getByText(/1 câu lệch dấu \$/)).toBeInTheDocument();
    expect(within(jumpBar).getByRole("button", { name: /PI·C1/ })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /1 câu lệch dấu \$ · Nhảy tới/ }));
    const callout = screen.getByTestId("active-question-issues");
    expect(callout).toHaveTextContent("Cần kiểm tra ở PI·C1:");
    expect(callout).toHaveTextContent("Đề bài:");

    // Toggle "Chỉ hiện câu có cảnh báo" filters out Bài 1
    fireEvent.click(screen.getByRole("button", { name: /Chỉ hiện câu có cảnh báo \(1\)/ }));
    expect(screen.queryByRole("button", { name: /Bài 1 \(2 ý\)/ })).not.toBeInTheDocument();
    expect(screen.getByText(/Đang lọc 1\/2 câu/)).toBeInTheDocument();

    // Fix unbalanced $ in Đề bài -> LaTeX warning disappears live
    const activeStem = screen.getByPlaceholderText(/Nhập nội dung văn bản/);
    fireEvent.change(activeStem, { target: { value: "Tìm nghiệm $x^2 = 4$" } });
    expect(screen.queryByRole("button", { name: /câu lệch dấu \$ · Nhảy tới/ })).not.toBeInTheDocument();
    expect(screen.getByTestId("active-question-issues")).not.toHaveTextContent("Đề bài:");
    expect(screen.getByTestId("active-question-issues")).toHaveTextContent("Chưa chọn đáp án đúng");
  });

  it("renders paginated A4 SourceDocumentViewer with search and bidirectional question sync", () => {
    const onSelectAnchor = vi.fn();
    const pages = [
      {
        page_number: 1,
        nodes: [
          {
            kind: "paragraph" as const,
            align: "center" as const,
            runs: [{ kind: "text" as const, text: "ĐỀ KIỂM TRA HỌC KỲ I", bold: true }],
          },
          {
            kind: "paragraph" as const,
            align: "left" as const,
            anchor_part: "I",
            anchor_number: 1,
            anchor_label: "Câu 1",
            runs: [{ kind: "text" as const, text: "Câu 1. Cho tập hợp A." }],
          },
        ],
      },
      {
        page_number: 2,
        nodes: [
          {
            kind: "paragraph" as const,
            align: "left" as const,
            anchor_part: "I",
            anchor_number: 12,
            anchor_label: "Câu 12",
            runs: [{ kind: "text" as const, text: "Câu 12. Tìm giá trị lớn nhất của biểu thức." }],
          },
        ],
      },
    ];

    const { rerender } = render(
      <SourceDocumentViewer
        pages={pages}
        activeAnchor={{ partLabel: "I", questionNumber: 1 }}
        onSelectAnchor={onSelectAnchor}
      />,
    );

    // Starts on Page 1 and lets user click question anchor to focus editor
    expect(screen.getByText("Câu 1. Cho tập hợp A.")).toBeInTheDocument();
    expect(screen.queryByText("Câu 12. Tìm giá trị lớn nhất của biểu thức.")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Câu 1. Cho tập hợp A."));
    expect(onSelectAnchor).toHaveBeenCalledWith("I", 1);

    // Changing activeAnchor auto-flips viewer to Page 2
    rerender(
      <SourceDocumentViewer
        pages={pages}
        activeAnchor={{ partLabel: "I", questionNumber: 12 }}
        onSelectAnchor={onSelectAnchor}
      />,
    );
    expect(screen.getByText("Câu 12. Tìm giá trị lớn nhất của biểu thức.")).toBeInTheDocument();

    // Toggle "Tất cả" shows both pages at once & search counts hits
    fireEvent.click(screen.getByRole("button", { name: "Tất cả" }));
    expect(screen.getByText("Câu 1. Cho tập hợp A.")).toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText(/Tìm từ khóa/), { target: { value: "giá trị" } });
    expect(screen.getByText("1/1")).toBeInTheDocument();
  });
});
