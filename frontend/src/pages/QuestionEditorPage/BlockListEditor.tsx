import { useEffect, useMemo, useRef, useState } from "react";
import {
  DndContext,
  type DragEndEvent,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  closestCenter,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { ArrowDown, ArrowUp, GripVertical, ImagePlus, Plus, Sparkles } from "lucide-react";
import type { ContentBlock, FigureRefBlock } from "../../api/types";
import { MathRichTextArea } from "../../components/math/MathRichTextArea";
import { GroupedStatsTableEditor } from "../../components/tables/GroupedStatsTableEditor";
import { ASSET_KIND_LABELS, CONTENT_BLOCK_LABELS } from "../../utils/labels";
import { reorderItems, syncBlockIds } from "./blockOrder";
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

interface SortableBlockCardProps {
  id: string;
  idx: number;
  totalBlocks: number;
  block: ContentBlock;
  allowDelete: boolean;
  richTextRows: number;
  richTextPlaceholder: string;
  isTableCollapsed: boolean;
  onToggleCollapseTable: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onDelete: () => void;
  onUpdate: (nextBlock: ContentBlock) => void;
  onEditVector: (idx: number, block: FigureRefBlock) => void;
  onUpgradeImage: (
    idx: number,
    block: FigureRefBlock,
    targetKind: "variation_table" | "function_plot_2d" | "tikz",
  ) => void;
}

function SortableBlockCard({
  id,
  idx,
  totalBlocks,
  block,
  allowDelete,
  richTextRows,
  richTextPlaceholder,
  isTableCollapsed,
  onToggleCollapseTable,
  onMoveUp,
  onMoveDown,
  onDelete,
  onUpdate,
  onEditVector,
  onUpgradeImage,
}: SortableBlockCardProps) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`rounded-xl border p-3 transition-shadow ${
        isDragging
          ? "relative z-20 border-indigo-400 bg-white shadow-lg ring-2 ring-indigo-200"
          : "border-slate-200 bg-slate-50/90"
      }`}
    >
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            {...attributes}
            {...listeners}
            aria-label={`Kéo để sắp xếp lại khối #${idx + 1}`}
            title="Kéo thả để đổi vị trí khối"
            className="inline-flex cursor-grab touch-none items-center justify-center rounded-md border border-slate-200 bg-white p-1 text-slate-400 hover:border-indigo-300 hover:text-indigo-600 active:cursor-grabbing"
          >
            <GripVertical className="h-3.5 w-3.5" />
          </button>
          <span className="font-semibold text-slate-700">
            Khối #{idx + 1}: {CONTENT_BLOCK_LABELS[block.type] ?? block.type}
            {block.type === "figure_ref" && block.asset_kind
              ? ` (${ASSET_KIND_LABELS[block.asset_kind] ?? block.asset_kind})`
              : ""}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          {totalBlocks > 1 && (
            <div className="inline-flex items-center rounded-md border border-slate-200 bg-white">
              <button
                type="button"
                disabled={idx === 0}
                onClick={onMoveUp}
                aria-label={`Đưa khối #${idx + 1} lên trên`}
                title="Đưa lên trên"
                className="p-1 text-slate-500 hover:bg-slate-100 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-35"
              >
                <ArrowUp className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                disabled={idx === totalBlocks - 1}
                onClick={onMoveDown}
                aria-label={`Đưa khối #${idx + 1} xuống dưới`}
                title="Đưa xuống dưới"
                className="border-l border-slate-200 p-1 text-slate-500 hover:bg-slate-100 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-35"
              >
                <ArrowDown className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {block.type === "grouped_stats_table" && (
            <button
              type="button"
              onClick={onToggleCollapseTable}
              className="rounded px-1.5 py-0.5 font-medium text-indigo-600 hover:bg-indigo-50"
            >
              {isTableCollapsed ? "Mở trình soạn bảng" : "Thu gọn"}
            </button>
          )}

          {allowDelete && (
            <button
              type="button"
              onClick={onDelete}
              className="rounded px-1.5 py-0.5 font-medium text-red-600 hover:bg-red-50"
            >
              Xóa
            </button>
          )}
        </div>
      </div>

      {block.type === "rich_text" ? (
        <MathRichTextArea
          rows={richTextRows}
          value={block.text}
          onChange={(nextText) => onUpdate({ type: "rich_text", text: nextText })}
          placeholder={richTextPlaceholder}
        />
      ) : block.type === "grouped_stats_table" ? (
        isTableCollapsed ? (
          <div className="text-xs text-slate-600">
            Bảng thống kê ({block.groups.length} nhóm, {block.series.length} chuỗi)
          </div>
        ) : (
          <GroupedStatsTableEditor
            value={block}
            onChange={(nextTable) => onUpdate(nextTable)}
          />
        )
      ) : block.type === "figure_ref" ? (
        <div className="space-y-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={block.placement}
              onChange={(e) =>
                onUpdate({
                  ...block,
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
                value={block.width_ratio ?? 0.4}
                onChange={(e) =>
                  onUpdate({
                    ...block,
                    width_ratio: e.target.value ? Number(e.target.value) : null,
                  })
                }
                className="w-16 rounded border border-slate-300 bg-white px-1.5 py-1"
              />
            </label>

            {block.placement === "right_beside" && (block.width_ratio ?? 0.35) > 0.45 && (
              <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] text-amber-800">
                &gt; 0,45 sẽ tự căn giữa khi in
              </span>
            )}

            {block.asset_kind && block.asset_kind !== "image" ? (
              <button
                type="button"
                onClick={() => onEditVector(idx, block)}
                className="ml-auto rounded border border-indigo-300 bg-white px-2.5 py-1 font-medium text-indigo-700 hover:bg-indigo-50"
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
                    if (target) onUpgradeImage(idx, block, target);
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
            value={block.caption ?? ""}
            onChange={(e) => onUpdate({ ...block, caption: e.target.value })}
            placeholder="Chú thích hình (tùy chọn)"
            className="w-full rounded border border-slate-300 bg-white px-2.5 py-1"
          />
        </div>
      ) : (
        <pre className="overflow-x-auto text-xs text-slate-600">
          {JSON.stringify(block, null, 2)}
        </pre>
      )}
    </div>
  );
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
  const idCounterRef = useRef(0);
  const [blockIds, setBlockIds] = useState<string[]>(() =>
    blocks.map((_, idx) => `${section}-init-${idx}`),
  );
  const [collapsedTables, setCollapsedTables] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setBlockIds((prev) =>
      syncBlockIds(prev, blocks.length, section, () => `blk-${++idCounterRef.current}`),
    );
  }, [blocks.length, section]);

  const effectiveIds = useMemo(
    () => blocks.map((_, idx) => blockIds[idx] ?? `${section}-pending-${idx}`),
    [blocks, blockIds, section],
  );

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 150, tolerance: 5 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  function updateBlock(idx: number, nextBlock: ContentBlock) {
    const copy = [...blocks];
    copy[idx] = nextBlock;
    onChange(copy);
  }

  function appendBlock(newBlock: ContentBlock) {
    const nextId = `${section}-blk-${++idCounterRef.current}`;
    setBlockIds([...effectiveIds, nextId]);
    onChange([...blocks, newBlock]);
  }

  function moveBlock(fromIndex: number, toIndex: number) {
    if (
      fromIndex === toIndex ||
      fromIndex < 0 ||
      toIndex < 0 ||
      fromIndex >= blocks.length ||
      toIndex >= blocks.length
    ) {
      return;
    }
    setBlockIds(reorderItems(effectiveIds, fromIndex, toIndex));
    onChange(reorderItems(blocks, fromIndex, toIndex));
  }

  function deleteBlock(idx: number) {
    setBlockIds(effectiveIds.filter((_, i) => i !== idx));
    onChange(blocks.filter((_, i) => i !== idx));
  }

  function handleDragEnd(event: DragEndEvent) {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = effectiveIds.indexOf(String(active.id));
    const newIndex = effectiveIds.indexOf(String(over.id));
    if (oldIndex !== -1 && newIndex !== -1) {
      moveBlock(oldIndex, newIndex);
    }
  }

  return (
    <div className="space-y-2.5 border-t border-slate-100 pt-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold tracking-wide text-slate-700 uppercase">{title}</span>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => appendBlock({ type: "rich_text", text: "" })}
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
            onClick={() => appendBlock(defaultGroupedStatsTable())}
            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"
          >
            + Bảng thống kê
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("variation_table")}
            className="inline-flex items-center gap-1 rounded border border-indigo-200 bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
          >
            + Bảng biến thiên
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("function_plot_2d")}
            className="inline-flex items-center gap-1 rounded border border-indigo-200 bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
          >
            + Đồ thị 2D
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("tikz")}
            className="inline-flex items-center gap-1 rounded border border-indigo-200 bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
          >
            + TikZ / SVG
          </button>
        </div>
      </div>

      {blocks.length > 1 && (
        <p className="text-[11px] text-slate-500">
          Kéo biểu tượng <strong className="font-mono">⋮⋮</strong> hoặc bấm mũi tên ↑ / ↓ để đổi
          thứ tự các khối.
        </p>
      )}

      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragEnd={handleDragEnd}
      >
        <SortableContext items={effectiveIds} strategy={verticalListSortingStrategy}>
          <div className="space-y-2.5">
            {blocks.map((block, idx) => {
              const id = effectiveIds[idx];
              return (
                <SortableBlockCard
                  key={id}
                  id={id}
                  idx={idx}
                  totalBlocks={blocks.length}
                  block={block}
                  allowDelete={allowEmpty || blocks.length > 1}
                  richTextRows={richTextRows}
                  richTextPlaceholder={richTextPlaceholder}
                  isTableCollapsed={Boolean(collapsedTables[id])}
                  onToggleCollapseTable={() =>
                    setCollapsedTables((prev) => ({ ...prev, [id]: !prev[id] }))
                  }
                  onMoveUp={() => moveBlock(idx, idx - 1)}
                  onMoveDown={() => moveBlock(idx, idx + 1)}
                  onDelete={() => deleteBlock(idx)}
                  onUpdate={(nextBlock) => updateBlock(idx, nextBlock)}
                  onEditVector={onEditVector}
                  onUpgradeImage={onUpgradeImage}
                />
              );
            })}
          </div>
        </SortableContext>
      </DndContext>
    </div>
  );
}
