import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MarkdownMathPreview } from "./MarkdownMathPreview";

describe("MarkdownMathPreview", () => {
  it("renders KaTeX formulas, real markdown images, pipe tables, and remove action", () => {
    const onRemoveImage = vi.fn();
    const md = [
      "PHẦN I. Trắc nghiệm nhiều phương án",
      "Câu 1. Cho hàm số $y = x^2 + 1$.",
      "![Đồ thị mẫu](/media/ab/graph.png)",
      "| x | 0 | 1 |",
      "| --- | --- | --- |",
      "| y | 1 | 2 |",
      "A. 1   B. 2   C. 3   D. 4",
      "Lời giải.",
      "Chọn B.",
    ].join("\n");

    render(<MarkdownMathPreview markdown={md} onRemoveImage={onRemoveImage} />);

    expect(screen.getByText(/PHẦN I\./)).toBeInTheDocument();
    expect(screen.getByText("Câu 1.")).toBeInTheDocument();

    const img = screen.getByAltText("Đồ thị mẫu");
    expect(img).toHaveAttribute("src", "/media/ab/graph.png");

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByText("Lời giải.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Xóa ảnh/ }));
    expect(onRemoveImage).toHaveBeenCalledWith("/media/ab/graph.png");
  });

  it("supports click-to-place holding figure and moving image to a specific question", () => {
    const onPlaceFigureAtTarget = vi.fn();
    const onMoveImageToTarget = vi.fn();
    const md = [
      "PHẦN I.",
      "Câu 1. Hình chóp S.ABC.",
      "![Hình 1](/media/h1.png)",
      "Câu 2. Hàm số bậc ba.",
    ].join("\n");

    render(
      <MarkdownMathPreview
        markdown={md}
        holdingFigure={{ url: "/media/new_fig.png", label: "Hình mới" }}
        onPlaceFigureAtTarget={onPlaceFigureAtTarget}
        moveTargets={[
          { id: "I::1::1", label: "Câu 1" },
          { id: "I::2::1", label: "Câu 2" },
        ]}
        onMoveImageToTarget={onMoveImageToTarget}
      />,
    );

    expect(screen.getByText(/Đang cầm: Hình mới/)).toBeInTheDocument();
    const placeButtons = screen.getAllByRole("button", { name: /Đặt hình vào đây/ });
    expect(placeButtons).toHaveLength(2);

    fireEvent.click(placeButtons[1]);
    expect(onPlaceFigureAtTarget).toHaveBeenCalledWith("I::2::1", {
      url: "/media/new_fig.png",
      label: "Hình mới",
    });

    const moveSelect = screen.getByLabelText(/Di chuyển Hình 1 tới câu/);
    fireEvent.change(moveSelect, { target: { value: "I::2::1" } });
    expect(onMoveImageToTarget).toHaveBeenCalledWith("/media/h1.png", "I::2::1");
  });
});
