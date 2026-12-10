import { useMemo, useState } from "react";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  CornerUpLeft,
  GitMerge,
  Plus,
  Trash2,
} from "lucide-react";
import { uploadAssetFile } from "../../api/hooks/assets";
import type {
  CognitiveLevel,
  EssayPayload,
  EssaySubQuestion,
  McqOption,
  QuestionType,
  TrueFalseStatement,
} from "../../api/types";
import { extractClipboardImageFile } from "../../components/math/ImageInsertToolbar";
import { COGNITIVE_LEVEL_LABELS, QUESTION_TYPE_LABELS } from "../../utils/labels";
import { BlockFramesEditor } from "./BlockFramesEditor";
import {
  appendFigureBlock,
  type DraftQuestionItem,
  ensurePayloadForType,
  formatQuestionShortLabel,
  getDraftQuestionIssues,
  getDraftReadiness,
  getOptionOrStmtCombinedText,
  setOptionOrStmtText,
} from "./draftHelpers";
import { EssayTemplateEditor } from "./EssayTemplateEditor";

interface QuestionTemplateEditorColumnProps {
  questions: DraftQuestionItem[];
  activeIdx: number;
  activeSubIdx: number | null;
  onSelectIdx: (idx: number) => void;
  onSelectSubIdx: (subIdx: number | null) => void;
  onAddQuestion: (qType: QuestionType) => void;
  onUpdateQuestion: (idx: number, next: DraftQuestionItem) => void;
  onDeleteQuestion: (idx: number) => void;
  onMergeWithPrevious: (idx: number) => void;
  onAbsorbIntoPreviousEssay: (idx: number) => void;
}

export function QuestionTemplateEditorColumn({
  questions,
  activeIdx,
  activeSubIdx,
  onSelectIdx,
  onSelectSubIdx,
  onAddQuestion,
  onUpdateQuestion,
  onDeleteQuestion,
  onMergeWithPrevious,
  onAbsorbIntoPreviousEssay,
}: QuestionTemplateEditorColumnProps) {
  const [pasteNotice, setPasteNotice] = useState<string | null>(null);
  const [onlyWarnings, setOnlyWarnings] = useState(false);
  const item = questions[activeIdx] ?? null;

  const issuesByIdx = useMemo(
    () => questions.map((q) => getDraftQuestionIssues(q)),
    [questions],
  );
  const warningCount = useMemo(
    () => issuesByIdx.filter((issues) => issues.length > 0).length,
    [issuesByIdx],
  );
  const effectiveOnlyWarnings = onlyWarnings && warningCount > 0;
  const visibleEntries = useMemo(
    () =>
      questions
        .map((q, idx) => ({ q, idx, issues: issuesByIdx[idx] ?? [] }))
        .filter((entry) => !effectiveOnlyWarnings || entry.issues.length > 0),
    [questions, issuesByIdx, effectiveOnlyWarnings],
  );
  const activeIssues = issuesByIdx[activeIdx] ?? [];
  const activeHasLatexIssue = activeIssues.some((issue) => issue.kind === "latex");

  async function handleColumnPaste(e: React.ClipboardEvent<HTMLElement>) {
    if (!item) return;
    const file = extractClipboardImageFile(e.clipboardData);
    if (!file) return;
    e.preventDefault();
    setPasteNotice(null);
    try {
      const asset = await uploadAssetFile(file);
      const url = asset.url ?? (asset.file_path ? `/media/${asset.file_path}` : "");
      if (!url) throw new Error("Không nhận được đường dẫn ảnh.");
      const fig = { assetId: asset.id, url, caption: "Hình dán" };

      if (item.question_type === "essay" && activeSubIdx !== null) {
        const subs =
          ((item.payload_json as unknown as EssayPayload).sub_questions as
            | EssaySubQuestion[]
            | undefined) ?? [];
        const targetSub = subs[activeSubIdx];
        if (targetSub) {
          onUpdateQuestion(activeIdx, {
            ...item,
            payload_json: {
              ...item.payload_json,
              sub_questions: subs.map((sq, i) =>
                i === activeSubIdx
                  ? { ...sq, prompt_blocks: appendFigureBlock(sq.prompt_blocks, fig) }
                  : sq,
              ),
            },
          });
          setPasteNotice(`Đã dán ảnh vào Bài ${item.question_number} · Ý ${targetSub.key}).`);
          return;
        }
      }

      onUpdateQuestion(activeIdx, {
        ...item,
        stem_blocks: appendFigureBlock(item.stem_blocks, fig),
      });
      setPasteNotice(
        `Đã dán ảnh trực tiếp vào ${item.question_type === "essay" ? "Bài" : "Câu"} ${item.question_number}.`,
      );
    } catch (err) {
      setPasteNotice(err instanceof Error ? err.message : "Không dán được ảnh.");
    }
  }

  const options = item ? ((item.payload_json.options as McqOption[] | undefined) ?? []) : [];
  const statements = item
    ? ((item.payload_json.statements as TrueFalseStatement[] | undefined) ?? [])
    : [];
  const shortAns = item ? String(item.payload_json.answer_display ?? "") : "";

  return (
    <section
      onPaste={(e) => void handleColumnPaste(e)}
      className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-2xs"
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900">2. Sửa Template từng câu</h3>
          <p className="text-[11px] text-slate-500">
            Hỗ trợ cả Trắc nghiệm độc lập lẫn Bài Tự luận nhiều ý a), b), c)
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => onAddQuestion("mcq")}
            className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
          >
            <Plus className="h-3.5 w-3.5" />
            Trắc nghiệm
          </button>
          <button
            type="button"
            onClick={() => onAddQuestion("essay")}
            className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100"
          >
            <Plus className="h-3.5 w-3.5" />
            Tự luận
          </button>
        </div>
      </div>

      {/* Question Pill Strip */}
      {questions.length > 0 && (
        <div className="space-y-1.5 border-b border-slate-100 bg-slate-50/70 px-3 py-2">
          {warningCount > 0 && (
            <div className="flex items-center justify-between gap-2 text-[11px]">
              <button
                type="button"
                onClick={() => {
                  const nextFilter = !effectiveOnlyWarnings;
                  setOnlyWarnings(nextFilter);
                  if (nextFilter && (issuesByIdx[activeIdx]?.length ?? 0) === 0) {
                    const firstFlaggedIdx = issuesByIdx.findIndex((issues) => issues.length > 0);
                    if (firstFlaggedIdx >= 0) onSelectIdx(firstFlaggedIdx);
                  }
                }}
                aria-pressed={effectiveOnlyWarnings}
                className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-semibold transition ${
                  effectiveOnlyWarnings
                    ? "border-amber-400 bg-amber-100 text-amber-950"
                    : "border-amber-200 bg-white text-amber-800 hover:bg-amber-50"
                }`}
              >
                <AlertTriangle className="h-3 w-3 text-amber-600" />
                Chỉ hiện câu có cảnh báo ({warningCount})
              </button>
              {effectiveOnlyWarnings && (
                <span className="text-slate-500">
                  Đang lọc {visibleEntries.length}/{questions.length} câu
                </span>
              )}
            </div>
          )}

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={activeIdx <= 0}
              onClick={() => onSelectIdx(Math.max(0, activeIdx - 1))}
              className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40"
              title="Câu trước"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </button>

            <div className="flex flex-1 flex-wrap items-center gap-1">
              {visibleEntries.map(({ q, idx, issues }) => {
                const ready = getDraftReadiness(q).ok;
                const hasLatexIssue = issues.some((issue) => issue.kind === "latex");
                const isActive = idx === activeIdx;
                const isEssay = q.question_type === "essay";
                const tooltip =
                  issues.length > 0
                    ? issues.map((issue) => `${issue.location}: ${issue.message}`).join("\n")
                    : "Hợp lệ";
                return (
                  <button
                    key={q.uid}
                    type="button"
                    onClick={() => onSelectIdx(idx)}
                    title={tooltip}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                      isActive
                        ? isEssay
                          ? "bg-blue-700 text-white shadow-2xs"
                          : "bg-indigo-600 text-white shadow-2xs"
                        : q.selected
                          ? hasLatexIssue
                            ? "border border-rose-300 bg-rose-50/70 text-rose-900 hover:border-rose-400"
                            : "border border-slate-200 bg-white text-slate-700 hover:border-indigo-300"
                          : "border border-slate-200 bg-slate-100 text-slate-400 line-through"
                    }`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        isActive
                          ? "bg-white"
                          : hasLatexIssue
                            ? "bg-rose-500"
                            : ready
                              ? "bg-emerald-500"
                              : "bg-amber-400"
                      }`}
                    />
                    {formatQuestionShortLabel(q)}
                    {hasLatexIssue && <span aria-hidden="true">⚠</span>}
                  </button>
                );
              })}
            </div>

            <button
              type="button"
              disabled={activeIdx >= questions.length - 1}
              onClick={() => onSelectIdx(Math.min(questions.length - 1, activeIdx + 1))}
              className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40"
              title="Câu sau"
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {pasteNotice && (
        <div className="border-b border-emerald-100 bg-emerald-50 px-4 py-1.5 text-xs font-medium text-emerald-800">
          {pasteNotice}
        </div>
      )}

      {/* Template Body */}
      <div className="max-h-[75vh] overflow-y-auto p-4">
        {!item ? (
          <div className="flex min-h-[300px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-6 text-center text-xs text-slate-500">
            <p className="font-semibold text-slate-700">Chưa có câu hỏi nào.</p>
            <p className="mt-1">
              Tải tài liệu và quét OCR ở cột 1, hoặc chọn <strong>+ Trắc nghiệm</strong> /{" "}
              <strong>+ Tự luận</strong> ở góc trên.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Metadata & Merge Bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-xs">
              <div className="flex flex-wrap items-center gap-1.5">
                <label className="inline-flex cursor-pointer items-center gap-1 font-semibold text-slate-800">
                  <input
                    type="checkbox"
                    checked={item.selected}
                    onChange={(e) =>
                      onUpdateQuestion(activeIdx, { ...item, selected: e.target.checked })
                    }
                    className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600"
                  />
                  Nhập
                </label>

                <select
                  aria-label="Phần"
                  value={item.part_label}
                  onChange={(e) =>
                    onUpdateQuestion(activeIdx, { ...item, part_label: e.target.value })
                  }
                  className="rounded border border-slate-300 bg-white px-1.5 py-1 text-xs font-semibold text-slate-700"
                >
                  <option value="I">Phần I</option>
                  <option value="II">Phần II</option>
                  <option value="III">Phần III</option>
                  <option value="IV">Phần IV</option>
                </select>

                <label className="inline-flex items-center gap-1 text-slate-600">
                  {item.question_type === "essay" ? "Bài" : "Câu"}
                  <input
                    type="number"
                    min={1}
                    value={item.question_number}
                    onChange={(e) => {
                      const val = Number.parseInt(e.target.value, 10);
                      if (!Number.isNaN(val) && val > 0) {
                        onUpdateQuestion(activeIdx, { ...item, question_number: val });
                      }
                    }}
                    className="w-12 rounded border border-slate-300 bg-white px-1.5 py-1 text-xs font-semibold"
                  />
                </label>

                <select
                  aria-label="Dạng câu hỏi"
                  value={item.question_type}
                  onChange={(e) => {
                    const nextType = e.target.value as QuestionType;
                    onSelectSubIdx(null);
                    onUpdateQuestion(activeIdx, {
                      ...item,
                      question_type: nextType,
                      part_label: nextType === "essay" ? "IV" : item.part_label,
                      payload_json: ensurePayloadForType(nextType, item.payload_json),
                    });
                  }}
                  className="rounded border border-slate-300 bg-white px-1.5 py-1 text-xs font-medium text-slate-700"
                >
                  {Object.entries(QUESTION_TYPE_LABELS).map(([k, lbl]) => (
                    <option key={k} value={k}>
                      {lbl}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Mức độ nhận thức"
                  value={item.cognitive_level}
                  onChange={(e) =>
                    onUpdateQuestion(activeIdx, {
                      ...item,
                      cognitive_level: e.target.value as CognitiveLevel,
                    })
                  }
                  className="rounded border border-slate-300 bg-white px-1.5 py-1 text-xs font-medium text-slate-700"
                >
                  {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, lbl]) => (
                    <option key={k} value={k}>
                      {lbl}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-wrap items-center gap-1">
                {activeIdx > 0 && (
                  <>
                    <button
                      type="button"
                      onClick={() => onMergeWithPrevious(activeIdx)}
                      title="Gộp đề bài và đáp án của câu này vào câu phía trên (khi câu bị ngắt qua 2 trang)"
                      className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-2 py-1 text-[11px] font-semibold text-amber-900 hover:bg-amber-100"
                    >
                      <GitMerge className="h-3 w-3" />
                      Gộp vào câu trước
                    </button>

                    <button
                      type="button"
                      onClick={() => onAbsorbIntoPreviousEssay(activeIdx)}
                      title="Biến câu này thành một ý nhỏ a), b), c) thuộc Bài Tự luận phía trên"
                      className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2 py-1 text-[11px] font-semibold text-blue-800 hover:bg-blue-100"
                    >
                      <CornerUpLeft className="h-3 w-3" />
                      Thành ý của Bài trước
                    </button>
                  </>
                )}
                <button
                  type="button"
                  onClick={() => onDeleteQuestion(activeIdx)}
                  className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50"
                  title="Xóa câu này"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            {activeIssues.length > 0 && (
              <div
                data-testid="active-question-issues"
                className={`rounded-xl border px-3 py-2.5 text-xs ${
                  activeHasLatexIssue
                    ? "border-rose-200 bg-rose-50/90 text-rose-900"
                    : "border-amber-200 bg-amber-50/90 text-amber-900"
                }`}
              >
                <div className="flex items-center gap-1.5 font-semibold">
                  <AlertTriangle
                    className={`h-3.5 w-3.5 ${
                      activeHasLatexIssue ? "text-rose-600" : "text-amber-600"
                    }`}
                  />
                  <span>Cần kiểm tra ở {formatQuestionShortLabel(item)}:</span>
                </div>
                <ul className="mt-1 list-disc space-y-0.5 pl-5">
                  {activeIssues.map((issue, idx) => (
                    <li key={`${issue.kind}-${issue.location}-${idx}`}>
                      <strong>{issue.location}:</strong> {issue.message}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Dedicated Multi-Part Essay Template vs Standard Objective Question Template */}
            {item.question_type === "essay" ? (
              <EssayTemplateEditor
                item={item}
                onChange={(nextItem) => onUpdateQuestion(activeIdx, nextItem)}
                activeSubIdx={activeSubIdx}
                onSelectSubIdx={onSelectSubIdx}
              />
            ) : (
              <>
                <BlockFramesEditor
                  title="Các khung Đề bài"
                  blocks={item.stem_blocks}
                  onChangeBlocks={(nextBlocks) =>
                    onUpdateQuestion(activeIdx, { ...item, stem_blocks: nextBlocks })
                  }
                  moveLabel="↓ Sang Lời giải"
                  onMoveBlockToOther={(bIdx) => {
                    const moved = item.stem_blocks[bIdx];
                    if (!moved) return;
                    const nextStem = item.stem_blocks.filter((_, i) => i !== bIdx);
                    onUpdateQuestion(activeIdx, {
                      ...item,
                      stem_blocks:
                        nextStem.length > 0 ? nextStem : [{ type: "rich_text", text: "" }],
                      solution_blocks: [...item.solution_blocks, moved],
                    });
                  }}
                />

                {item.question_type === "mcq" && (
                  <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/50 p-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-700">
                        Phương án trắc nghiệm (chọn 1 đáp án đúng)
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          const nextKey = String.fromCharCode(65 + options.length);
                          onUpdateQuestion(activeIdx, {
                            ...item,
                            payload_json: {
                              ...item.payload_json,
                              options: [
                                ...options,
                                {
                                  key: nextKey,
                                  blocks: [{ type: "rich_text", text: "" }],
                                  is_correct: false,
                                  lock_position: false,
                                },
                              ],
                            },
                          });
                        }}
                        className="text-[11px] font-semibold text-indigo-600 hover:underline"
                      >
                        + Thêm phương án
                      </button>
                    </div>
                    <div className="space-y-1.5">
                      {options.map((opt, oIdx) => (
                        <div
                          key={opt.key}
                          className={`flex items-center gap-2 rounded-lg border px-2.5 py-1.5 ${
                            opt.is_correct
                              ? "border-emerald-300 bg-emerald-50/70"
                              : "border-slate-200 bg-white"
                          }`}
                        >
                          <input
                            type="radio"
                            name={`mcq-${item.uid}`}
                            checked={Boolean(opt.is_correct)}
                            onChange={() =>
                              onUpdateQuestion(activeIdx, {
                                ...item,
                                payload_json: {
                                  ...item.payload_json,
                                  options: options.map((o, j) => ({
                                    ...o,
                                    is_correct: j === oIdx,
                                  })),
                                },
                              })
                            }
                            className="h-4 w-4 text-emerald-600"
                            title={`Chọn ${opt.key} là đáp án đúng`}
                          />
                          <span className="w-5 text-xs font-bold text-slate-700">{opt.key}.</span>
                          <input
                            type="text"
                            value={getOptionOrStmtCombinedText(opt.blocks)}
                            onChange={(e) =>
                              onUpdateQuestion(activeIdx, {
                                ...item,
                                payload_json: {
                                  ...item.payload_json,
                                  options: options.map((o, j) =>
                                    j === oIdx
                                      ? {
                                          ...o,
                                          blocks: setOptionOrStmtText(o.blocks, e.target.value),
                                        }
                                      : o,
                                  ),
                                },
                              })
                            }
                            placeholder={`Nội dung phương án ${opt.key}...`}
                            className="min-w-0 flex-1 rounded border border-slate-200 px-2 py-1 text-xs"
                          />
                          {options.length > 2 && (
                            <button
                              type="button"
                              onClick={() =>
                                onUpdateQuestion(activeIdx, {
                                  ...item,
                                  payload_json: {
                                    ...item.payload_json,
                                    options: options.filter((_, j) => j !== oIdx),
                                  },
                                })
                              }
                              className="p-0.5 text-rose-500 hover:text-rose-700"
                              title="Xóa phương án"
                            >
                              <Trash2 className="h-3 w-3" />
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {item.question_type === "true_false" && (
                  <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/50 p-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-700">
                        Các mệnh đề Đúng / Sai
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          const nextKey = String.fromCharCode(97 + statements.length);
                          onUpdateQuestion(activeIdx, {
                            ...item,
                            payload_json: {
                              ...item.payload_json,
                              statements: [
                                ...statements,
                                {
                                  key: nextKey,
                                  blocks: [{ type: "rich_text", text: "" }],
                                  is_true: null,
                                  lock_position: false,
                                  explanation_blocks: [],
                                },
                              ],
                            },
                          });
                        }}
                        className="text-[11px] font-semibold text-indigo-600 hover:underline"
                      >
                        + Thêm ý
                      </button>
                    </div>
                    <div className="space-y-1.5">
                      {statements.map((stmt, sIdx) => (
                        <div
                          key={stmt.key}
                          className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5"
                        >
                          <span className="w-5 text-xs font-bold text-slate-700">{stmt.key})</span>
                          <input
                            type="text"
                            value={getOptionOrStmtCombinedText(stmt.blocks)}
                            onChange={(e) =>
                              onUpdateQuestion(activeIdx, {
                                ...item,
                                payload_json: {
                                  ...item.payload_json,
                                  statements: statements.map((s, j) =>
                                    j === sIdx
                                      ? {
                                          ...s,
                                          blocks: setOptionOrStmtText(s.blocks, e.target.value),
                                        }
                                      : s,
                                  ),
                                },
                              })
                            }
                            placeholder={`Nội dung mệnh đề ${stmt.key}...`}
                            className="min-w-0 flex-1 rounded border border-slate-200 px-2 py-1 text-xs"
                          />
                          <div className="flex items-center gap-1">
                            {(
                              [
                                { lbl: "Đúng", val: true },
                                { lbl: "Sai", val: false },
                              ] as const
                            ).map((btn) => (
                              <button
                                key={btn.lbl}
                                type="button"
                                onClick={() =>
                                  onUpdateQuestion(activeIdx, {
                                    ...item,
                                    payload_json: {
                                      ...item.payload_json,
                                      statements: statements.map((s, j) =>
                                        j === sIdx ? { ...s, is_true: btn.val } : s,
                                      ),
                                    },
                                  })
                                }
                                className={`rounded px-2 py-1 text-[11px] font-semibold ${
                                  stmt.is_true === btn.val
                                    ? btn.val
                                      ? "bg-emerald-600 text-white"
                                      : "bg-rose-600 text-white"
                                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                                }`}
                              >
                                {btn.lbl}
                              </button>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {item.question_type === "short_answer" && (
                  <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50/50 p-3 text-xs">
                    <label className="font-semibold text-slate-700">Đáp số:</label>
                    <input
                      type="text"
                      value={shortAns}
                      onChange={(e) =>
                        onUpdateQuestion(activeIdx, {
                          ...item,
                          payload_json: {
                            ...item.payload_json,
                            answer_display: e.target.value,
                            accepted_values: e.target.value.trim() ? [e.target.value.trim()] : [],
                          },
                        })
                      }
                      placeholder="vd: 12,5"
                      className="w-44 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold"
                    />
                  </div>
                )}

                <BlockFramesEditor
                  title="Các khung Lời giải chi tiết"
                  blocks={item.solution_blocks}
                  onChangeBlocks={(nextBlocks) =>
                    onUpdateQuestion(activeIdx, { ...item, solution_blocks: nextBlocks })
                  }
                  moveLabel="↑ Lên Đề bài"
                  onMoveBlockToOther={(bIdx) => {
                    const moved = item.solution_blocks[bIdx];
                    if (!moved) return;
                    onUpdateQuestion(activeIdx, {
                      ...item,
                      solution_blocks: item.solution_blocks.filter((_, i) => i !== bIdx),
                      stem_blocks: [...item.stem_blocks, moved],
                    });
                  }}
                />
              </>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
