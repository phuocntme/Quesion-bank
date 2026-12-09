import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MathText } from "./MathText";

describe("MathText", () => {
  it("renders plain text and inline/display KaTeX math cleanly", () => {
    const { container } = render(
      <MathText text={String.raw`Giải phương trình $x^2 - 1 = 0$ và tính $$\frac{1}{2}$$`} />,
    );
    expect(screen.getByText(/Giải phương trình/)).toBeInTheDocument();
    expect(container.querySelectorAll(".katex").length).toBe(2);
  });

  it("falls back gracefully without crashing on invalid LaTeX syntax", () => {
    render(<MathText text={String.raw`Biểu thức lỗi $\frac{1{2}$ cần sửa`} />);
    expect(screen.getByTitle("Lỗi cú pháp LaTeX")).toHaveTextContent(String.raw`$\frac{1{2}$`);
  });

  it("renders \\(...\\) inline and \\[...\\] display KaTeX math", () => {
    const { container } = render(
      <MathText text={String.raw`Xét hàm \(f(x) = x^3\) và tích phân \[\int_0^1 x\,dx\]`} />,
    );
    expect(screen.getByText(/Xét hàm/)).toBeInTheDocument();
    expect(container.querySelectorAll(".katex").length).toBe(2);
    expect(container.querySelectorAll(".katex-display").length).toBe(1);
  });

  it("treats literal \\$ as text while treating \\\\$ as escaped backslash plus math delimiter", () => {
    const { container } = render(
      <MathText text={String.raw`Giá \$5 đến \$10 và \\$x^2 + 1$`} />,
    );
    expect(screen.getByText(/Giá \$5 đến \$10/)).toBeInTheDocument();
    expect(container.querySelectorAll(".katex").length).toBe(1);
  });

  it("renders unescaped % inside math delimiters without breaking KaTeX", () => {
    const { container } = render(
      <MathText text={String.raw`Tỉ lệ tăng trưởng đạt $2%$ mỗi năm.`} />,
    );
    expect(container.querySelectorAll(".katex").length).toBe(1);
    expect(screen.queryByTitle("Lỗi cú pháp LaTeX")).not.toBeInTheDocument();
  });
});
