import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MathRichTextArea } from "./MathRichTextArea";

describe("MathRichTextArea", () => {
  it("inserts a LaTeX fraction when clicking the quick toolbar button", () => {
    const onChange = vi.fn();
    render(<MathRichTextArea value="Tính " onChange={onChange} />);

    const textarea = screen.getByRole("textbox") as HTMLTextAreaElement;
    textarea.setSelectionRange(5, 5);
    fireEvent.click(screen.getByRole("button", { name: "Chèn Phân số" }));
    expect(onChange).toHaveBeenCalledWith(String.raw`Tính $\frac{}{}$`);
  });

  it("shows Vietnamese syntax diagnostic and offers 1-click auto-fix", () => {
    const onChange = vi.fn();
    render(<MathRichTextArea value="Tìm $x <= 5" onChange={onChange} />);

    expect(screen.getByText(/Thiếu dấu \$ đóng công thức/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sửa nhanh" }));
    expect(onChange).toHaveBeenCalledWith(String.raw`Tìm $x \le 5$`);
  });

  it("enables 1-click fix when closing a trailing unclosed $ alone", () => {
    const onChange = vi.fn();
    render(<MathRichTextArea value="Tính $x^2 + 1" onChange={onChange} />);

    expect(screen.getByText(/Thiếu dấu \$ đóng công thức/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sửa nhanh" }));
    expect(onChange).toHaveBeenCalledWith("Tính $x^2 + 1$");
  });

  it("toggles live KaTeX preview below the textarea", () => {
    const { container } = render(
      <MathRichTextArea value={String.raw`Giá trị $x^2 + 1$`} onChange={vi.fn()} />,
    );

    expect(container.querySelectorAll(".katex").length).toBe(0);
    fireEvent.click(screen.getByRole("button", { name: /Xem trước/ }));
    expect(container.querySelectorAll(".katex").length).toBe(1);
  });
});
