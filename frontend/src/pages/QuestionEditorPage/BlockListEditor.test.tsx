import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ContentBlock } from "../../api/types";
import { BlockListEditor } from "./BlockListEditor";
import { reorderItems } from "./blockOrder";
import { defaultGroupedStatsTable } from "./defaults";

describe("blockOrder & BlockListEditor", () => {
  it("reorders items safely and ignores invalid/noop indices", () => {
    expect(reorderItems(["a", "b", "c"], 0, 2)).toEqual(["b", "c", "a"]);
    expect(reorderItems(["a", "b", "c"], 2, 0)).toEqual(["c", "a", "b"]);
    expect(reorderItems(["a", "b"], 1, 1)).toEqual(["a", "b"]);
    expect(reorderItems(["a", "b"], -1, 1)).toEqual(["a", "b"]);
    expect(reorderItems(["a", "b"], 0, 5)).toEqual(["a", "b"]);
  });

  it("renders drag handles and reorders blocks via up/down buttons and delete", () => {
    const rich: ContentBlock = { type: "rich_text", text: "Đề bài khối 1" };
    const table: ContentBlock = defaultGroupedStatsTable();
    const onChange = vi.fn();

    render(
      <BlockListEditor
        section="stem"
        title="Nội dung đề bài"
        blocks={[rich, table]}
        richTextPlaceholder="Nhập..."
        onChange={onChange}
        onUploadImage={vi.fn()}
        onOpenNewBuilder={vi.fn()}
        onEditVector={vi.fn()}
        onUpgradeImage={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Kéo để sắp xếp lại khối #1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Kéo để sắp xếp lại khối #2" })).toBeInTheDocument();

    const up1 = screen.getByRole("button", { name: "Đưa khối #1 lên trên" });
    const down2 = screen.getByRole("button", { name: "Đưa khối #2 xuống dưới" });
    expect(up1).toBeDisabled();
    expect(down2).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Đưa khối #2 lên trên" }));
    expect(onChange).toHaveBeenLastCalledWith([table, rich]);

    fireEvent.click(screen.getByRole("button", { name: "Đưa khối #1 xuống dưới" }));
    expect(onChange).toHaveBeenLastCalledWith([table, rich]);

    const deleteButtons = screen.getAllByRole("button", { name: "Xóa" });
    fireEvent.click(deleteButtons[0]);
    expect(onChange).toHaveBeenLastCalledWith([table]);
  });
});
