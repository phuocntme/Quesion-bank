import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { VariationTableSpec } from "../../api/types";
import { VariationTableView } from "./VariationTableView";

describe("VariationTableView", () => {
  it("renders cubic variation table SVG with formatted math tokens and arrows", () => {
    const spec: VariationTableSpec = {
      x_label: "x",
      deriv_label: "f'(x)",
      func_label: "f(x)",
      show_deriv_row: true,
      title: "Bảng biến thiên hàm bậc 3",
      points: [
        { x: "-\\infty", deriv_mark: "", y_pos: "bot", y_text: "-\\infty" },
        { x: "-1", deriv_mark: "0", y_pos: "top", y_text: "3" },
        { x: "1", deriv_mark: "0", y_pos: "bot", y_text: "-1" },
        { x: "+\\infty", deriv_mark: "", y_pos: "top", y_text: "+\\infty" },
      ],
      interval_signs: ["+", "-", "+"],
    };

    const { container } = render(<VariationTableView spec={spec} />);
    expect(screen.getByRole("img", { name: "Bảng biến thiên hàm bậc 3" })).toBeInTheDocument();
    expect(container.textContent).toContain("-∞");
    expect(container.textContent).toContain("+∞");
    expect(container.querySelectorAll("marker").length).toBe(1);
    expect(container.querySelectorAll("line[marker-end]").length).toBe(3);
  });

  it("renders rational discontinuity double-bar (||), limits, and hatched intervals", () => {
    const spec: VariationTableSpec = {
      x_label: "x",
      deriv_label: "y'",
      func_label: "y",
      show_deriv_row: true,
      points: [
        { x: "-\\infty", deriv_mark: "", y_pos: "mid", y_text: "2" },
        {
          x: "1",
          deriv_mark: "d",
          y_pos: "d_both",
          y_text: "",
          y_left: "-\\infty",
          y_left_pos: "bot",
          y_right: "+\\infty",
          y_right_pos: "top",
        },
        { x: "2", deriv_mark: "0", y_pos: "bot", y_text: "3" },
        { x: "+\\infty", deriv_mark: "", y_pos: "top", y_text: "+\\infty" },
      ],
      interval_signs: ["-", "h", "+"],
    };

    const { container } = render(<VariationTableView spec={spec} />);
    expect(container.querySelector("pattern")).toBeInTheDocument();
    // Hatched interval skips arrow 2 (only intervals 0 and 2 draw arrows)
    expect(container.querySelectorAll("line[marker-end]").length).toBe(2);
    expect(container.textContent).toContain("-∞");
    expect(container.textContent).toContain("+∞");
  });
});
