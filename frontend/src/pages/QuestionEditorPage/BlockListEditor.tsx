import { useState } from "react";
import { ImagePlus, Plus, Sparkles } from "lucide-react";
import type { ContentBlock, FigureRefBlock } from "../../api/types";
import { GroupedStatsTableEditor } from "../../components/tables/GroupedStatsTableEditor";
import { ASSET_KIND_LABELS, CONTENT_BLOCK_LABELS } from "../../utils/labels";
import { defaultGroupedStatsTable } from "./defaults";

interface BlockListEditorProps {
  section: "stem" | "solution";
  title: string;
  blocks: ContentBlock[];
  allowEmpty?: boolean;
  richTextRows?: number;
  richTextPlaceholder: string;
  onChange: (next: ContentBlock[]) => void;
  onUploadImage: (input: HTMLInputElement) => void;
  onOpenNewBuilder: (kind: "variation_table" | "function_plot_2d" | "tikz") => void;
  onEditVector: (idx: number, block: FigureRefBlock) => void;
  onUpgradeImage: (
    idx: number,
    block: FigureRefBlock,
    targetKind: "variation_table" | "function_plot_2d" | "tikz",
  ) => void;
}

export function BlockListEditor({
  section,
  title,
  blocks,
  allowEmpty = false,
  richTextRows = 3,
  richTextPlaceholder,
  onChange,
  onUploadImage,
  onOpenNewBuilder,
  onEditVector,
  onUpgradeImage,
}: BlockListEditorProps) {
  const [collapsedTables, setCollapsedTables] = useState<Record<number, boolean>>({});

  function updateBlock(idx: number, nextBlock: ContentBlock) {
    const copy = [...blocks];
    copy[idx] = nextBlock;
    onChange(copy);
  }

  return (
    <div className="space-y-2 border-t border-slate-100 pt-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold tracking-wide text-slate-700 uppercase">{title}</span>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => onChange([...blocks, { type: "rich_text", text: "" }])}
            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"
          >
            <Plus className="h-3 w-3" /> Khối chữ
          </button>
          <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50">
            <ImagePlus className="h-3 w-3" /> Tải ảnh
            <input
              type="file"
              accept="image/*,.svg"
              className="hidden"
              onChange={(e) => onUploadImage(e.currentTarget)}
            />
          </label>
          <button
            type="button"
            onClick={() => onChange([...blocks, defaultGroupedStatsTable()])}
            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"
          >
            + Bảng thống kê
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("variation_table")}
            className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100"
          >
            + Bảng biến thiên
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("function_plot_2d")}
            className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100"
          >
            + Đồ thị 2D
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("tikz")}
            className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100"
          >
            + TikZ / SVG
          </button>
        </div>
      </div>

      {blocks.map((b, idx) => (
        <div key={`${section}-${idx}`} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
          <div className="mb-1.5 flex items-center justify-between text-xs text-slate-500">
            <span>
              Khối #{idx + 1}: {CONTENT_BLOCK_LABELS[b.type] ?? b.type}
              {b.type === "figure_ref" && b.asset_kind
                ? ` (${ASSET_KIND_LABELS[b.asset_kind] ?? b.asset_kind})`
                : ""}
            </span>
            <div className="flex items-center gap-2">
              {b.type === "grouped_stats_table" && (
                <button
                  type="button"
                  onClick={() =>
                    setCollapsedTables((prev) => ({ ...prev, [idx]: !prev[idx] }))
                  }
                  className="text-blue-600 hover:underline"
                >
                  {collapsedTables[idx] ? "Mở trình soạn bảng" : "Thu gọn"}
                </button>
              )}
              {(allowEmpty || blocks.length > 1) && (
                <button
                  type="button"
                  onClick={() => onChange(blocks.filter((_, i) => i !== idx))}
                  className="text-red-600 hover:underline"
                >
                  Xóa
                </button>
              )}
            </div>
          </div>

          {b.type === "rich_text" ? (
            <textarea
              rows={richTextRows}
              value={b.text}
              onChange={(e) => updateBlock(idx, { type: "rich_text", text: e.target.value })}
              placeholder={richTextPlaceholder}
              className="w-full rounded border border-slate-300 bg-white p-2 font-mono text-xs"
            />
          ) : b.type === "grouped_stats_table" ? (
            collapsedTables[idx] ? (
              <div className="text-xs text-slate-600">
                Bảng thống kê ({b.groups.length} nhóm, {b.series.length} chuỗi)
              </div>
            ) : (
              <GroupedStatsTableEditor
                value={b}
                onChange={(nextTable) => updateBlock(idx, nextTable)}
              />
            )
          ) : b.type === "figure_ref" ? (
            <div className="space-y-2 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={b.placement}
                  onChange={(e) =>
                    updateBlock(idx, {
                      ...b,
                      placement: e.target.value as "center" | "right_beside",
                    })
                  }
                  className="rounded border border-slate-300 bg-white px-2 py-1"
                >
                  <option value="center">Căn giữa dưới chữ</option>
                  <option value="right_beside">Đặt cạnh chữ bên phải (\immini)</option>
                </select>

                <label className="inline-flex items-center gap-1">
                  <span>Tỷ lệ rộng:</span>
                  <input
                    type="number"
                    min={0.2}
                    max={0.95}
                    step={0.05}
                    value={b.width_ratio ?? 0.4}
                    onChange={(e) =>
                      updateBlock(idx, {
                        ...b,
                        width_ratio: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                    className="w-16 rounded border border-slate-300 bg-white px-1.5 py-1"
                  />
                </label>

                {b.placement === "right_beside" && (b.width_ratio ?? 0.35) > 0.45 && (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] text-amber-800">
                    &gt; 0,45 sẽ tự căn giữa khi in
                  </span>
                )}

                {b.asset_kind && b.asset_kind !== "image" ? (
                  <button
                    type="button"
                    onClick={() => onEditVector(idx, b)}
                    className="ml-auto rounded border border-blue-300 bg-white px-2.5 py-1 font-medium text-blue-700 hover:bg-blue-50"
                  >
                    Sửa vector
                  </button>
                ) : (
                  <div className="ml-auto inline-flex items-center gap-1">
                    <Sparkles className="h-3.5 w-3.5 text-amber-600" />
                    <select
                      value=""
                      onChange={(e) => {
                        const target = e.target.value as
                          | "variation_table"
                          | "function_plot_2d"
                          | "tikz";
                        if (target) onUpgradeImage(idx, b, target);
                      }}
                      className="rounded border border-amber-300 bg-amber-50 px-2 py-1 font-medium text-amber-900"
                    >
                      <option value="">Nâng cấp → vector...</option>
                      <option value="variation_table">Bảng biến thiên</option>
                      <option value="function_plot_2d">Đồ thị 2D</option>
                      <option value="tikz">TikZ / SVG</option>
                    </select>
                  </div>
                )}
              </div>

              <input
                type="text"
                value={b.caption ?? ""}
                onChange={(e) => updateBlock(idx, { ...b, caption: e.target.value })}
                placeholder="Chú thích hình (tùy chọn)"
                className="w-full rounded border border-slate-300 bg-white px-2.5 py-1"
              />
            </div>
          ) : (
            <pre className="overflow-x-auto text-xs text-slate-600">
              {JSON.stringify(b, null, 2)}
            </pre>
          )}
        </div>
      ))}
    </div>
  );
}
