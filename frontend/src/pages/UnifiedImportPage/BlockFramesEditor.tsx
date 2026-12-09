import { useState } from "react";
import { ArrowDown, ArrowUp, Plus, Table2, Trash2 } from "lucide-react";
import type { ContentBlock, GenericTableBlock } from "../../api/types";
import { ImageInsertToolbar } from "../../components/math/ImageInsertToolbar";
import { MathRichTextArea } from "../../components/math/MathRichTextArea";
import { GroupedStatsTableEditor } from "../../components/tables/GroupedStatsTableEditor";
import {
  appendFigureBlock,
  createEmptyGenericTable,
  moveBlockInList,
} from "./draftHelpers";

const FRAME_TYPE_LABELS: Record<ContentBlock["type"], string> = {
  rich_text: "Chữ & Công thức",
  figure_ref: "Hình ảnh",
  grouped_stats_table: "Bảng thống kê nhóm",
  generic_table: "Bảng dữ liệu",
};

function GenericTableFrameEditor({
  block,
  onChange,
}: {
  block: GenericTableBlock;
  onChange: (next: GenericTableBlock) => void;
}) {
  const cols = Math.max(block.headers.length, ...block.rows.map((r) => r.length), 1);

  function addRow() {
    onChange({ ...block, rows: [...block.rows, Array.from({ length: cols }, () => "")] });
  }

  function addCol() {
    onChange({
      ...block,
      headers: [...block.headers, `Cột ${cols + 1}`],
      rows: block.rows.map((r) => [...r, ""]),
    });
  }

  function removeRow(rIdx: number) {
    if (block.rows.length <= 1) return;
    onChange({ ...block, rows: block.rows.filter((_, i) => i !== rIdx) });
  }

  return (
    <div className="space-y-2 overflow-x-auto">
      <table className="min-w-full border-collapse text-xs">
        <thead>
          <tr>
            {Array.from({ length: cols }).map((_, cIdx) => (
              <th key={cIdx} className="border border-slate-200 bg-slate-100 p-1">
                <input
                  type="text"
                  value={block.headers[cIdx] ?? ""}
                  onChange={(e) => {
                    const nextHeaders = Array.from(
                      { length: cols },
                      (__, i) => block.headers[i] ?? "",
                    );
                    nextHeaders[cIdx] = e.target.value;
                    onChange({ ...block, headers: nextHeaders });
                  }}
                  placeholder={`Cột ${cIdx + 1}`}
                  className="w-full rounded bg-white px-1.5 py-0.5 font-semibold"
                />
              </th>
            ))}
            <th className="w-7 border border-slate-200 bg-slate-100" />
          </tr>
        </thead>
        <tbody>
          {block.rows.map((row, rIdx) => (
            <tr key={rIdx}>
              {Array.from({ length: cols }).map((__, cIdx) => (
                <td key={cIdx} className="border border-slate-200 p-1">
                  <input
                    type="text"
                    value={row[cIdx] ?? ""}
                    onChange={(e) => {
                      const nextRows = block.rows.map((r, ri) => {
                        if (ri !== rIdx) return r;
                        const padded = Array.from({ length: cols }, (___, ci) => r[ci] ?? "");
                        padded[cIdx] = e.target.value;
                        return padded;
                      });
                      onChange({ ...block, rows: nextRows });
                    }}
                    className="w-full rounded px-1.5 py-0.5"
                  />
                </td>
              ))}
              <td className="border border-slate-200 text-center">
                <button
                  type="button"
                  onClick={() => removeRow(rIdx)}
                  className="p-0.5 text-rose-500 hover:text-rose-700"
                  title="Xóa hàng"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="flex items-center gap-2 text-[11px]">
        <button
          type="button"
          onClick={addRow}
          className="rounded border border-slate-300 bg-white px-2 py-0.5 font-medium text-slate-700 hover:bg-slate-100"
        >
          + Thêm hàng
        </button>
        <button
          type="button"
          onClick={addCol}
          className="rounded border border-slate-300 bg-white px-2 py-0.5 font-medium text-slate-700 hover:bg-slate-100"
        >
          + Thêm cột
        </button>
      </div>
    </div>
  );
}

interface BlockFramesEditorProps {
  title: string;
  blocks: ContentBlock[];
  onChangeBlocks: (next: ContentBlock[]) => void;
  moveLabel?: string;
  onMoveBlockToOther?: (idx: number) => void;
  rows?: number;
  headerRight?: React.ReactNode;
  emptyHint?: string;
}

export function BlockFramesEditor({
  title,
  blocks,
  onChangeBlocks,
  moveLabel,
  onMoveBlockToOther,
  rows = 3,
  headerRight,
  emptyHint = "Chưa có khung nào. Dùng các nút bên dưới để thêm chữ, ảnh hoặc bảng.",
}: BlockFramesEditorProps) {
  const [pasteErr, setPasteErr] = useState<string | null>(null);

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold text-slate-800">
          {title} ({blocks.length} khung)
        </span>
        {headerRight}
      </div>

      {blocks.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-3 text-center text-xs text-slate-400">
          {emptyHint}
        </div>
      ) : (
        <div className="space-y-2">
          {blocks.map((blk, idx) => (
            <div
              key={idx}
              className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50/50"
            >
              <div className="flex flex-wrap items-center justify-between gap-1.5 border-b border-slate-200 bg-slate-100/80 px-2.5 py-1.5 text-[11px]">
                <span className="font-bold text-slate-700">
                  Khung #{idx + 1} · {FRAME_TYPE_LABELS[blk.type]}
                </span>

                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => onChangeBlocks(moveBlockInList(blocks, idx, idx - 1))}
                    className="rounded border border-slate-200 bg-white p-0.5 text-slate-600 hover:bg-slate-50 disabled:opacity-35"
                    title="Đẩy lên"
                  >
                    <ArrowUp className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    disabled={idx >= blocks.length - 1}
                    onClick={() => onChangeBlocks(moveBlockInList(blocks, idx, idx + 1))}
                    className="rounded border border-slate-200 bg-white p-0.5 text-slate-600 hover:bg-slate-50 disabled:opacity-35"
                    title="Đẩy xuống"
                  >
                    <ArrowDown className="h-3 w-3" />
                  </button>
                  {moveLabel && onMoveBlockToOther && (
                    <button
                      type="button"
                      onClick={() => onMoveBlockToOther(idx)}
                      className="rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0.5 font-medium text-indigo-700 hover:bg-indigo-100"
                    >
                      {moveLabel}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => onChangeBlocks(blocks.filter((_, i) => i !== idx))}
                    className="rounded p-0.5 text-rose-600 hover:bg-rose-100"
                    title="Xóa khung này"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              </div>

              <div className="bg-white p-2.5">
                {blk.type === "rich_text" && (
                  <MathRichTextArea
                    rows={rows}
                    defaultShowPreview={false}
                    value={blk.text}
                    onChange={(nextText) =>
                      onChangeBlocks(
                        blocks.map((b, i) =>
                          i === idx && b.type === "rich_text" ? { ...b, text: nextText } : b,
                        ),
                      )
                    }
                  />
                )}

                {blk.type === "figure_ref" && (
                  <div className="flex flex-wrap items-center gap-2">
                    {blk.url ? (
                      <img
                        src={blk.url}
                        alt={blk.caption || "Hình minh họa"}
                        className="h-16 w-20 shrink-0 rounded border border-slate-200 bg-slate-50 object-contain"
                      />
                    ) : (
                      <div className="flex h-16 w-20 shrink-0 items-center justify-center rounded bg-slate-100 text-[10px] text-slate-400">
                        Ảnh
                      </div>
                    )}
                    <input
                      type="text"
                      value={blk.caption ?? ""}
                      onChange={(e) =>
                        onChangeBlocks(
                          blocks.map((b, i) =>
                            i === idx && b.type === "figure_ref"
                              ? { ...b, caption: e.target.value }
                              : b,
                          ),
                        )
                      }
                      placeholder="Chú thích hình..."
                      className="min-w-[120px] flex-1 rounded border border-slate-200 px-2 py-1 text-xs"
                    />
                    <select
                      aria-label="Vị trí hình"
                      value={blk.placement}
                      onChange={(e) =>
                        onChangeBlocks(
                          blocks.map((b, i) =>
                            i === idx && b.type === "figure_ref"
                              ? { ...b, placement: e.target.value as "center" | "right_beside" }
                              : b,
                          ),
                        )
                      }
                      className="rounded border border-slate-200 px-2 py-1 text-xs text-slate-700"
                    >
                      <option value="center">Căn giữa</option>
                      <option value="right_beside">Cạnh phải</option>
                    </select>
                  </div>
                )}

                {blk.type === "grouped_stats_table" && (
                  <div className="overflow-x-auto">
                    <GroupedStatsTableEditor
                      value={blk}
                      onChange={(nextTbl) =>
                        onChangeBlocks(blocks.map((b, i) => (i === idx ? nextTbl : b)))
                      }
                    />
                  </div>
                )}

                {blk.type === "generic_table" && (
                  <GenericTableFrameEditor
                    block={blk}
                    onChange={(nextTbl) =>
                      onChangeBlocks(blocks.map((b, i) => (i === idx ? nextTbl : b)))
                    }
                  />
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {pasteErr && <div className="text-xs text-rose-600">{pasteErr}</div>}

      <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
        <button
          type="button"
          onClick={() => onChangeBlocks([...blocks, { type: "rich_text", text: "" }])}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <Plus className="h-3.5 w-3.5 text-indigo-600" />
          Khung chữ / LaTeX
        </button>

        <button
          type="button"
          onClick={() => onChangeBlocks([...blocks, createEmptyGenericTable()])}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <Table2 className="h-3.5 w-3.5 text-amber-600" />
          Khung bảng
        </button>

        <ImageInsertToolbar
          compact
          onUploaded={(info) => {
            setPasteErr(null);
            onChangeBlocks(
              appendFigureBlock(blocks, {
                assetId: info.assetId,
                url: info.url,
                caption: info.alt,
              }),
            );
          }}
          onError={setPasteErr}
        />
      </div>
    </div>
  );
}
