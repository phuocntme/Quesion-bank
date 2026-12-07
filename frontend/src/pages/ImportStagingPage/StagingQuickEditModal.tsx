import { useState } from "react";
import { X } from "lucide-react";
import type {
  ImportItem,
  McqOption,
  McqPayload,
  ShortAnswerPayload,
  TrueFalsePayload,
  TrueFalseStatement,
} from "../../api/types";
import { COGNITIVE_LEVEL_LABELS } from "../../utils/labels";
import {
  buildFallbackMcqOptions,
  buildFallbackTfStatements,
  firstRichText,
  PERSISTENT_WARNING_CODES,
  replaceFirstRichText,
} from "./helpers";

interface StagingQuickEditModalProps {
  item: ImportItem;
  flatTax: Array<{ id: string; label: string }>;
  isSaving: boolean;
  errorMsg: string | null;
  onSave: (body: Record<string, unknown>) => Promise<void>;
  onClose: () => void;
}

export function StagingQuickEditModal({
  item,
  flatTax,
  isSaving,
  errorMsg,
  onSave,
  onClose,
}: StagingQuickEditModalProps) {
  const [editStemText, setEditStemText] = useState(() => firstRichText(item.stem_blocks));
  const [editSolText, setEditSolText] = useState(() => firstRichText(item.solution_blocks));
  const [editCogLevel, setEditCogLevel] = useState<string>(item.cognitive_level);
  const [editTaxIds, setEditTaxIds] = useState<string[]>(item.taxonomy_node_ids ?? []);
  const [editTagNamesInput, setEditTagNamesInput] = useState(() =>
    (item.tag_names ?? []).join(", "),
  );

  const initialMcqOptions = (() => {
    if (item.question_type !== "mcq") return [];
    const mcq = item.payload_json as unknown as McqPayload;
    return mcq.options?.length ? mcq.options : buildFallbackMcqOptions();
  })();
  const [editMcqOptions, setEditMcqOptions] = useState<McqOption[]>(initialMcqOptions);
  const [editMcqCorrect, setEditMcqCorrect] = useState<string>(() => {
    const found = initialMcqOptions.find((o) => o.is_correct);
    return found?.key ?? initialMcqOptions[0]?.key ?? "A";
  });

  const initialTfStatements = (() => {
    if (item.question_type !== "true_false") return [];
    const tf = item.payload_json as unknown as TrueFalsePayload;
    return tf.statements?.length ? tf.statements : buildFallbackTfStatements();
  })();
  const [editTfStatements, setEditTfStatements] =
    useState<TrueFalseStatement[]>(initialTfStatements);
  const [editTfTruths, setEditTfTruths] = useState<Record<string, boolean | null>>(() => {
    const map: Record<string, boolean | null> = {};
    initialTfStatements.forEach((s) => {
      map[s.key] = s.is_true;
    });
    return map;
  });

  const [editShortAns, setEditShortAns] = useState(() => {
    if (item.question_type !== "short_answer") return "";
    const sa = item.payload_json as unknown as ShortAnswerPayload;
    return sa.answer_display ?? "";
  });
  const [dismissWarningCodes, setDismissWarningCodes] = useState<string[]>([]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    let nextPayload = { ...item.payload_json };
    if (item.question_type === "mcq") {
      const mcq = item.payload_json as unknown as McqPayload;
      nextPayload = {
        ...mcq,
        options: editMcqOptions.map((o) => ({
          ...o,
          blocks: replaceFirstRichText(o.blocks ?? [], firstRichText(o.blocks ?? [])),
          is_correct: o.key === editMcqCorrect,
        })),
      };
    } else if (item.question_type === "true_false") {
      const tf = item.payload_json as unknown as TrueFalsePayload;
      nextPayload = {
        ...tf,
        statements: editTfStatements.map((s) => ({
          ...s,
          blocks: replaceFirstRichText(s.blocks ?? [], firstRichText(s.blocks ?? [])),
          is_true: s.key in editTfTruths ? editTfTruths[s.key] : s.is_true,
        })),
      };
    } else if (item.question_type === "short_answer") {
      const sa = item.payload_json as unknown as ShortAnswerPayload;
      nextPayload = {
        ...sa,
        answer_display: editShortAns.trim(),
        accepted_values: editShortAns.trim() ? [editShortAns.trim()] : [],
      };
    }

    const parsedTagNames = editTagNamesInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    await onSave({
      cognitive_level: editCogLevel,
      stem_blocks: replaceFirstRichText(item.stem_blocks, editStemText),
      payload_json: nextPayload,
      solution_blocks: replaceFirstRichText(item.solution_blocks, editSolText),
      taxonomy_node_ids: editTaxIds,
      tag_names: parsedTagNames,
      ...(dismissWarningCodes.length > 0 ? { dismiss_warning_codes: dismissWarningCodes } : {}),
    });
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/50">
      <form
        onSubmit={handleSubmit}
        className="flex h-full w-full max-w-2xl flex-col overflow-y-auto bg-white p-6 shadow-2xl"
      >
        <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
          <h3 className="text-lg font-bold text-slate-900">Sửa nhanh: {item.source_label}</h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Mức độ nhận thức
              </label>
              <select
                value={editCogLevel}
                onChange={(e) => setEditCogLevel(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Gắn nhánh phân loại (Taxonomy)
              </label>
              <select
                multiple
                value={editTaxIds}
                onChange={(e) =>
                  setEditTaxIds(Array.from(e.target.selectedOptions, (o) => o.value))
                }
                className="h-24 w-full rounded-lg border border-slate-300 px-2 py-1 text-xs"
              >
                {flatTax.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Nhãn / Tag (phân cách bằng dấu phẩy)
            </label>
            <input
              type="text"
              value={editTagNamesInput}
              onChange={(e) => setEditTagNamesInput(e.target.value)}
              placeholder="VD: Hàm số, Cực trị, Đề minh họa"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Nội dung đề bài (Văn bản + LaTeX)
            </label>
            <textarea
              rows={4}
              value={editStemText}
              onChange={(e) => setEditStemText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
            />
          </div>

          {item.question_type === "mcq" && (
            <div className="space-y-2">
              <label className="block text-xs font-medium text-slate-700">
                Phương án & Đáp án đúng (MCQ)
              </label>
              <div className="space-y-2">
                {editMcqOptions.map((opt, idx) => (
                  <div
                    key={opt.key}
                    className="flex items-start gap-2 rounded-lg border border-slate-200 p-2"
                  >
                    <input
                      type="radio"
                      name="mcq-correct"
                      checked={editMcqCorrect === opt.key}
                      onChange={() => setEditMcqCorrect(opt.key)}
                      className="mt-2"
                      title="Đáp án đúng"
                    />
                    <span className="mt-1.5 w-5 text-sm font-bold">{opt.key}.</span>
                    <input
                      type="text"
                      value={firstRichText(opt.blocks ?? [])}
                      onChange={(e) =>
                        setEditMcqOptions((prev) =>
                          prev.map((o, i) =>
                            i === idx
                              ? {
                                  ...o,
                                  blocks: replaceFirstRichText(o.blocks ?? [], e.target.value),
                                }
                              : o,
                          ),
                        )
                      }
                      className="flex-1 rounded border border-slate-300 px-2.5 py-1 font-mono text-xs"
                    />
                  </div>
                ))}
              </div>
            </div>
          )}

          {item.question_type === "true_false" && (
            <div className="space-y-2">
              <label className="block text-xs font-medium text-slate-700">
                Mệnh đề & Đáp án Đúng / Sai
              </label>
              <div className="space-y-2">
                {editTfStatements.map((stmt, idx) => (
                  <div
                    key={stmt.key}
                    className="flex items-start gap-2 rounded-lg border border-slate-200 p-2"
                  >
                    <span className="mt-1.5 text-sm font-semibold text-blue-800">{stmt.key})</span>
                    <input
                      type="text"
                      value={firstRichText(stmt.blocks ?? [])}
                      onChange={(e) =>
                        setEditTfStatements((prev) =>
                          prev.map((s, i) =>
                            i === idx
                              ? {
                                  ...s,
                                  blocks: replaceFirstRichText(s.blocks ?? [], e.target.value),
                                }
                              : s,
                          ),
                        )
                      }
                      className="flex-1 rounded border border-slate-300 px-2.5 py-1 font-mono text-xs"
                    />
                    <select
                      value={
                        editTfTruths[stmt.key] === true
                          ? "true"
                          : editTfTruths[stmt.key] === false
                            ? "false"
                            : ""
                      }
                      onChange={(e) =>
                        setEditTfTruths({
                          ...editTfTruths,
                          [stmt.key]:
                            e.target.value === "true"
                              ? true
                              : e.target.value === "false"
                                ? false
                                : null,
                        })
                      }
                      className="rounded border border-slate-300 px-2 py-1 text-xs"
                    >
                      <option value="">--</option>
                      <option value="true">Đúng</option>
                      <option value="false">Sai</option>
                    </select>
                  </div>
                ))}
              </div>
            </div>
          )}

          {item.question_type === "short_answer" && (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Đáp số trả lời ngắn
              </label>
              <input
                type="text"
                value={editShortAns}
                onChange={(e) => setEditShortAns(e.target.value)}
                className="w-48 rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Lời giải chi tiết (Văn bản + LaTeX)
            </label>
            <textarea
              rows={5}
              value={editSolText}
              onChange={(e) => setEditSolText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
            />
          </div>

          {item.warnings_json.some((w) => PERSISTENT_WARNING_CODES.has(w.code)) && (
            <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3">
              <div className="text-xs font-semibold text-amber-900">
                Xác nhận bỏ qua cảnh báo kỹ thuật (tùy chọn)
              </div>
              {Array.from(
                new Map(
                  item.warnings_json
                    .filter((w) => PERSISTENT_WARNING_CODES.has(w.code))
                    .map((w) => [w.code, w]),
                ).values(),
              ).map((w) => (
                <label key={w.code} className="flex items-start gap-2 text-xs text-amber-900">
                  <input
                    type="checkbox"
                    checked={dismissWarningCodes.includes(w.code)}
                    onChange={(e) =>
                      setDismissWarningCodes((prev) =>
                        e.target.checked
                          ? [...prev, w.code]
                          : prev.filter((c) => c !== w.code),
                      )
                    }
                    className="mt-0.5"
                  />
                  <span>
                    Đã kiểm tra và bỏ qua <strong>[{w.code}]</strong>: {w.message}
                  </span>
                </label>
              ))}
            </div>
          )}

          {errorMsg && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {errorMsg}
            </div>
          )}
        </div>

        <div className="mt-6 flex justify-end gap-2 border-t border-slate-200 pt-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={isSaving}
            className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            {isSaving ? "Đang lưu..." : "Lưu & Kiểm định lại"}
          </button>
        </div>
      </form>
    </div>
  );
}
