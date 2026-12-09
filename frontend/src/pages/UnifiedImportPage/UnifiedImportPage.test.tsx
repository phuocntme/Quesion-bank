import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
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
});
