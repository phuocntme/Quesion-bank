import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { GUIDE_TABS, WORKFLOW_OVERVIEW } from "./guideData";
import { UserGuidePage } from "./UserGuidePage";

describe("UserGuidePage", () => {
  it("renders workflow overview and switches guide tabs cleanly", () => {
    render(
      <MemoryRouter>
        <UserGuidePage />
      </MemoryRouter>,
    );

    expect(screen.getByText(/Sơ đồ 4 bước làm việc chính/)).toBeInTheDocument();
    expect(screen.getByText(/Chọn đúng chế độ tệp/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /2\. Quét PDF \/ Ảnh OCR/ }));
    expect(screen.getByText(/Khoanh vùng cắt hình minh họa 300 DPI/)).toBeInTheDocument();
  });

  it("filters content by search keyword and toggles FAQ accordion", () => {
    render(
      <MemoryRouter>
        <UserGuidePage />
      </MemoryRouter>,
    );

    const searchInput = screen.getByPlaceholderText(/Tìm nhanh hướng dẫn/);
    fireEvent.change(searchInput, { target: { value: "tích phân" } });
    expect(screen.getAllByText(/Tích phân/).length).toBeGreaterThanOrEqual(1);

    fireEvent.change(searchInput, { target: { value: "trộn đề" } });
    expect(screen.getByRole("tab", { name: /4\. Tạo đề & Trộn đề/ })).toBeInTheDocument();
    expect(screen.getByText(/Khi trộn đề/)).toBeInTheDocument();

    fireEvent.change(searchInput, { target: { value: "" } });
    const faqButton = screen.getByRole("button", {
      name: /Không thuộc lệnh LaTeX/i,
    });
    expect(faqButton).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(faqButton);
    expect(faqButton).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(/Bạn không cần học thuộc lệnh/)).toBeInTheDocument();
  });

  it("links workflow and DOCX guide directly to /import rather than legacy /imports", () => {
    expect(WORKFLOW_OVERVIEW[0]?.to).toBe("/import");
    const docxTab = GUIDE_TABS.find((t) => t.id === "docx");
    expect(docxTab?.targetRoute).toBe("/import");
  });
});
