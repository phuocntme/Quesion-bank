import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { FunctionPlot2DSpec } from "../../api/types";
import { FunctionPlot2DView } from "./FunctionPlot2DView";

describe("FunctionPlot2DView", () => {
  it("renders cubic polynomial SVG with grid, axes, and points with projections", () => {
    const spec: FunctionPlot2DSpec = {
      x_min: -3,
      x_max: 3,
      y_min: -3,
      y_max: 5,
      x_step: 1,
      y_step: 1,
      show_grid: true,
      show_ticks: true,
      curves: [{ expr: "x^3 - 3x + 1", color: "#1d4ed8" }],
      points: [
        { x: -1, y: 3, label: "A", project_axes: true },
        { x: 1, y: -1, label: "B", project_axes: true },
      ],
      horizontal_lines: [{ y: 2, label: "y = m" }],
    };

    const { container } = render(<FunctionPlot2DView spec={spec} />);
    expect(screen.getByRole("img", { name: "Đồ thị hàm số 2D" })).toBeInTheDocument();
    expect(container.querySelectorAll("path").length).toBeGreaterThanOrEqual(2); // axis arrowhead + curve
    expect(container.querySelectorAll("circle").length).toBe(2);
    expect(screen.getByText("A")).toBeInTheDocument();
    expect(screen.getByText("y = m")).toBeInTheDocument();
  });

  it("splits rational curve cleanly across vertical asymptote without bogus vertical segments", () => {
    const spec: FunctionPlot2DSpec = {
      x_min: -4,
      x_max: 6,
      y_min: -4,
      y_max: 8,
      curves: [{ expr: "(2x - 1)/(x - 1)" }],
      asymptotes: [
        { kind: "vertical", value: 1, label: "x = 1" },
        { kind: "horizontal", value: 2, label: "y = 2" },
      ],
    };

    const { container } = render(<FunctionPlot2DView spec={spec} />);
    // Two curve branches (<clipPath> contains curve <path> elements)
    const clippedGroup = container.querySelectorAll("path");
    // 1 arrowhead path in <defs> + at least 2 split curve paths
    expect(clippedGroup.length).toBeGreaterThanOrEqual(3);
    expect(screen.getByText("x = 1")).toBeInTheDocument();
    expect(screen.getByText("y = 2")).toBeInTheDocument();
  });

  it("surfaces Vietnamese validation error without crashing on unsafe expression", () => {
    const spec: FunctionPlot2DSpec = {
      x_min: -5,
      x_max: 5,
      y_min: -5,
      y_max: 5,
      curves: [{ expr: "window.alert(1)" }],
    };

    render(<FunctionPlot2DView spec={spec} />);
    expect(screen.getByText(/không được hỗ trợ/)).toBeInTheDocument();
  });
});
