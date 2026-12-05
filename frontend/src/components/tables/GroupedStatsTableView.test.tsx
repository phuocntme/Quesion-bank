import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { GroupedStatsTableBlock } from "../../api/types";
import { GroupedStatsTableView } from "./GroupedStatsTableView";

describe("GroupedStatsTableView", () => {
  it("renders horizontal grouped stats table with summary_label n = 45 and closed group", () => {
    const block: GroupedStatsTableBlock = {
      type: "grouped_stats_table",
      orientation: "horizontal",
      group_header: "Điểm thi",
      groups: [
        { label: "[0; 2)", lower: 0, upper: 2, lower_closed: true, upper_closed: false },
        { label: "[8; 10]", lower: 8, upper: 10, lower_closed: true, upper_closed: true },
      ],
      value_kind: "frequency",
      unit_suffix: "",
      series: [{ label: "Lớp 12A1", values: [3, 5], summary_label: "n = 45" }],
      summary_col_header: "",
    };
    render(<GroupedStatsTableView block={block} />);
    expect(screen.getByText("Điểm thi")).toBeInTheDocument();
    expect(screen.getByText("[8; 10]")).toBeInTheDocument();
    expect(screen.getByText("n = 45")).toBeInTheDocument();
  });

  it("renders vertical grouped stats table with relative frequency %", () => {
    const block: GroupedStatsTableBlock = {
      type: "grouped_stats_table",
      orientation: "vertical",
      group_header: "Thời gian (giờ)",
      groups: [
        { label: "[0; 1)", lower: 0, upper: 1, lower_closed: true, upper_closed: false },
        { label: "[4; 5]", lower: 4, upper: 5, lower_closed: true, upper_closed: true },
      ],
      value_kind: "relative_frequency_pct",
      unit_suffix: "%",
      series: [{ label: "Tần số tương đối", values: [10, 25] }],
    };
    render(<GroupedStatsTableView block={block} />);
    expect(screen.getByText("10%")).toBeInTheDocument();
    expect(screen.getByText("25%")).toBeInTheDocument();
    expect(screen.getByText("[4; 5]")).toBeInTheDocument();
  });

  it("renders cumulative frequency row and column when show_cumulative is true", () => {
    const horizBlock: GroupedStatsTableBlock = {
      type: "grouped_stats_table",
      orientation: "horizontal",
      group_header: "Chiều cao (cm)",
      groups: [
        { label: "[150; 155)", lower: 150, upper: 155, lower_closed: true, upper_closed: false },
        { label: "[155; 160)", lower: 155, upper: 160, lower_closed: true, upper_closed: false },
        { label: "[160; 165]", lower: 160, upper: 165, lower_closed: true, upper_closed: true },
      ],
      value_kind: "frequency",
      unit_suffix: "",
      series: [{ label: "Số cây", values: [4, 7, 9], summary_label: "n = 20" }],
      show_cumulative: true,
    };

    const { rerender } = render(<GroupedStatsTableView block={horizBlock} />);
    expect(screen.getByText("Tần số tích lũy")).toBeInTheDocument();
    expect(screen.getByText("11")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();

    const vertBlock: GroupedStatsTableBlock = {
      ...horizBlock,
      orientation: "vertical",
      value_kind: "relative_frequency_pct",
      unit_suffix: "%",
      series: [
        { label: "Nhóm A", values: [12.5, 25, 62.5] },
        { label: "Nhóm B", values: [10, 20, 70] },
      ],
    };
    rerender(<GroupedStatsTableView block={vertBlock} />);
    expect(screen.getByText("Tích lũy (Nhóm A)")).toBeInTheDocument();
    expect(screen.getByText("37,5%")).toBeInTheDocument();
    expect(screen.getAllByText("100%")).toHaveLength(2);
  });
});
