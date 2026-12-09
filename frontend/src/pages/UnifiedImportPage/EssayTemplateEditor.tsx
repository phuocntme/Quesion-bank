import { useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  ChevronDown,
  ChevronUp,
  Crosshair,
  Plus,
  Trash2,
} from "lucide-react";
import type { EssayPayload, EssaySubQuestion } from "../../api/types";
import { BlockFramesEditor } from "./BlockFramesEditor";
import {
  createEmptyEssaySubQuestion,
  type DraftQuestionItem,
  getEssayTotalPoints,
  moveBlockInList,
} from "./draftHelpers";

interface EssayTemplateEditorProps {
  item: DraftQuestionItem;
  onChange: (next: DraftQuestionItem) => void;
  activeSubIdx: number | null;
  onSelectSubIdx: (subIdx: number | null) => void;
}

export function EssayTemplateEditor({
  item,
  onChange,
  activeSubIdx,
  onSelectSubIdx,
}: EssayTemplateEditorProps) {
  const [collapsedMap, setCollapsedMap] = useState<Record<number, boolean>>({});
  const [showGeneralSol, setShowGeneralSol] = useState(item.solution_blocks.length > 0);

  const subQuestions =
    ((item.payload_json as unknown as EssayPayload).sub_questions as
      | EssaySubQuestion[]
      | undefined) ?? [];
  const totalPts = getEssayTotalPoints(item);

  function updateSubs(nextSubs: EssaySubQuestion[]) {
    onChange({
      ...item,
      payload_json: {
        ...item.payload_json,
        sub_questions: nextSubs,
      },
    });
  }

  function addSubQuestion() {
    const nextKey = String.fromCharCode(97 + subQuestions.length);
    const nextSubs = [...subQuestions, createEmptyEssaySubQuestion(nextKey, 1)];
    updateSubs(nextSubs);
    onSelectSubIdx(nextSubs.length - 1);
  }

  return (
    <div className="space-y-4">
      {/* Zone 1: Shared Problem Context */}
      <div
        className={`rounded-xl border p-3 transition ${
          activeSubIdx === null
            ? "border-indigo-300 bg-indigo-50/25"
            : "border-slate-200 bg-slate-50/40"
        }`}
      >
        <BlockFramesEditor
          title="Đề dẫn chung cho cả bài"
          blocks={item.stem_blocks}
          onChangeBlocks={(nextBlocks) => onChange({ ...item, stem_blocks: nextBlocks })}
          rows={3}
          emptyHint="Nhập giả thiết chung dùng chung cho các ý a), b), c) bên dưới (nếu có)..."
          headerRight={
            <button
              type="button"
              onClick={() => onSelectSubIdx(null)}
              className={`inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-[11px] font-semibold ${
                activeSubIdx === null
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-300 bg-white text-slate-600 hover:border-indigo-300"
              }`}
            >
              <Crosshair className="h-3 w-3" />
              {activeSubIdx === null ? "Đang cắt OCR vào Đề chung" : "Cắt OCR vào Đề chung"}
            </button>
          }
        />
      </div>

      {/* Zone 2: Linked Sub-Questions (a, b, c...) */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold text-slate-900">
              Các ý liên hoàn ({subQuestions.length} ý)
            </span>
            {totalPts !== null && (
              <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[11px] font-bold text-blue-800">
                Tổng: {String(totalPts).replace(".", ",")} điểm
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={addSubQuestion}
            className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700 hover:bg-blue-100"
          >
            <Plus className="h-3.5 w-3.5" />
            Thêm ý nhỏ
          </button>
        </div>

        {subQuestions.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-center text-xs text-slate-500">
            Chưa có ý nhỏ nào. Bấm <strong>+ Thêm ý nhỏ</strong> để chia thành ý a), b), c)...
          </div>
        ) : (
          <div className="space-y-3">
            {subQuestions.map((sub, sIdx) => {
              const isFocused = activeSubIdx === sIdx;
              const isCollapsed = Boolean(collapsedMap[sIdx]);
              return (
                <div
                  key={`${sIdx}-${sub.key}`}
                  className={`rounded-xl border transition ${
                    isFocused
                      ? "border-indigo-400 bg-indigo-50/20 ring-1 ring-indigo-200"
                      : "border-slate-200 bg-white"
                  }`}
                >
                  {/* Sub-question Header */}
                  <div className="flex flex-wrap items-center justify-between gap-1.5 border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs">
                    <div className="flex items-center gap-1.5">
                      <span className="font-bold text-blue-900">Ý</span>
                      <input
                        type="text"
                        aria-label={`Ký hiệu ý ${sIdx + 1}`}
                        value={sub.key}
                        onChange={(e) =>
                          updateSubs(
                            subQuestions.map((sq, i) =>
                              i === sIdx ? { ...sq, key: e.target.value } : sq,
                            ),
                          )
                        }
                        className="w-10 rounded border border-slate-300 bg-white px-1.5 py-0.5 text-center font-bold text-blue-800"
                      />

                      <label className="inline-flex items-center gap-1 text-[11px] text-slate-600">
                        Điểm:
                        <input
                          type="number"
                          step="0.25"
                          min="0"
                          aria-label={`Điểm ý ${sub.key}`}
                          value={sub.points ?? ""}
                          onChange={(e) => {
                            const raw = e.target.value;
                            const val = raw === "" ? null : Number.parseFloat(raw);
                            updateSubs(
                              subQuestions.map((sq, i) =>
                                i === sIdx
                                  ? { ...sq, points: val !== null && Number.isFinite(val) ? val : null }
                                  : sq,
                              ),
                            );
                          }}
                          className="w-14 rounded border border-slate-300 bg-white px-1.5 py-0.5 text-xs font-semibold"
                        />
                      </label>
                    </div>

                    <div className="flex flex-wrap items-center gap-1">
                      <button
                        type="button"
                        onClick={() => onSelectSubIdx(sIdx)}
                        className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-semibold ${
                          isFocused
                            ? "bg-indigo-600 text-white"
                            : "border border-slate-300 bg-white text-slate-600 hover:border-indigo-300"
                        }`}
                      >
                        <Crosshair className="h-3 w-3" />
                        {isFocused ? "Đang cắt OCR vào ý này" : "Cắt OCR vào ý này"}
                      </button>

                      <button
                        type="button"
                        disabled={sIdx === 0}
                        onClick={() => updateSubs(moveBlockInList(subQuestions, sIdx, sIdx - 1))}
                        className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-35"
                        title="Đẩy lên"
                      >
                        <ArrowUp className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        disabled={sIdx >= subQuestions.length - 1}
                        onClick={() => updateSubs(moveBlockInList(subQuestions, sIdx, sIdx + 1))}
                        className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-35"
                        title="Đẩy xuống"
                      >
                        <ArrowDown className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setCollapsedMap((prev) => ({ ...prev, [sIdx]: !prev[sIdx] }))
                        }
                        className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100"
                        title={isCollapsed ? "Mở rộng" : "Thu gọn"}
                      >
                        {isCollapsed ? (
                          <ChevronDown className="h-3 w-3" />
                        ) : (
                          <ChevronUp className="h-3 w-3" />
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          updateSubs(subQuestions.filter((_, i) => i !== sIdx));
                          if (activeSubIdx === sIdx) onSelectSubIdx(null);
                        }}
                        className="rounded p-1 text-rose-600 hover:bg-rose-50"
                        title={`Xóa ý ${sub.key})`}
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </div>

                  {/* Sub-question Body */}
                  {!isCollapsed && (
                    <div className="space-y-3 p-3">
                      <BlockFramesEditor
                        title={`Đề yêu cầu ý ${sub.key})`}
                        blocks={sub.prompt_blocks}
                        rows={2}
                        onChangeBlocks={(nextPrompt) =>
                          updateSubs(
                            subQuestions.map((sq, i) =>
                              i === sIdx ? { ...sq, prompt_blocks: nextPrompt } : sq,
                            ),
                          )
                        }
                      />

                      <BlockFramesEditor
                        title={`Lời giải riêng ý ${sub.key})`}
                        blocks={sub.solution_blocks ?? []}
                        rows={2}
                        emptyHint={`Chưa có lời giải cho ý ${sub.key}).`}
                        onChangeBlocks={(nextSol) =>
                          updateSubs(
                            subQuestions.map((sq, i) =>
                              i === sIdx ? { ...sq, solution_blocks: nextSol } : sq,
                            ),
                          )
                        }
                      />

                      <div>
                        <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                          Biểu điểm / Ghi chú chấm ý {sub.key})
                        </label>
                        <input
                          type="text"
                          value={sub.rubric_notes ?? ""}
                          onChange={(e) =>
                            updateSubs(
                              subQuestions.map((sq, i) =>
                                i === sIdx ? { ...sq, rubric_notes: e.target.value } : sq,
                              ),
                            )
                          }
                          placeholder="vd: Lập đúng phương trình (0,5đ); giải ra kết quả (0,5đ)..."
                          className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs"
                        />
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Zone 3: Optional General Solution (collapsed unless populated) */}
      <div className="rounded-xl border border-slate-200 bg-slate-50/50">
        <button
          type="button"
          onClick={() => setShowGeneralSol((p) => !p)}
          className="flex w-full items-center justify-between px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100/70"
        >
          <span>Lời giải tổng quát chung ({item.solution_blocks.length} khung)</span>
          {showGeneralSol ? (
            <ChevronUp className="h-3.5 w-3.5" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" />
          )}
        </button>

        {showGeneralSol && (
          <div className="border-t border-slate-200 p-3">
            <BlockFramesEditor
              title="Các khung Lời giải chung"
              blocks={item.solution_blocks}
              rows={2}
              onChangeBlocks={(nextBlocks) => onChange({ ...item, solution_blocks: nextBlocks })}
            />
          </div>
        )}
      </div>
    </div>
  );
}
