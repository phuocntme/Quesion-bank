import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { useQuestions } from "../../api/hooks";
import type { Question } from "../../api/types";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import { COGNITIVE_LEVEL_LABELS, QUESTION_TYPE_LABELS } from "../../utils/labels";

interface QuestionPickerModalProps {
  partLabel: string;
  initialQuestionType: string;
  activeQuestionIds: Set<string>;
  flatTax: Array<{ id: string; label: string; total_question_count?: number }>;
  onAddQuestion: (q: Question) => void;
  onClose: () => void;
}

export function QuestionPickerModal({
  partLabel,
  initialQuestionType,
  activeQuestionIds,
  flatTax,
  onAddQuestion,
  onClose,
}: QuestionPickerModalProps) {
  const [pickerSearch, setPickerSearch] = useState("");
  const [debouncedPickerSearch, setDebouncedPickerSearch] = useState("");
  const [pickerType, setPickerType] = useState(initialQuestionType);
  const [pickerLevel, setPickerLevel] = useState("");
  const [pickerTaxId, setPickerTaxId] = useState("");
  const [pickerPage, setPickerPage] = useState(1);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedPickerSearch(pickerSearch), 250);
    return () => window.clearTimeout(t);
  }, [pickerSearch]);

  const { data: pickerQuestions, isLoading: isLoadingPicker } = useQuestions({
    q: debouncedPickerSearch || undefined,
    question_type: pickerType || undefined,
    cognitive_level: pickerLevel || undefined,
    taxonomy_node_id: pickerTaxId && pickerTaxId !== "__unassigned__" ? pickerTaxId : undefined,
    unassigned: pickerTaxId === "__unassigned__" ? true : undefined,
    page: pickerPage,
    page_size: 10,
  });

  const pickerTotalPages = pickerQuestions
    ? Math.max(1, Math.ceil(pickerQuestions.total / pickerQuestions.page_size))
    : 1;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <h3 className="text-base font-bold text-slate-900">Chọn câu hỏi vào Phần {partLabel}</h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid grid-cols-1 gap-2 border-b border-slate-200 bg-slate-50 p-3 sm:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={pickerSearch}
              onChange={(e) => {
                setPickerSearch(e.target.value);
                setPickerPage(1);
              }}
              placeholder="Tìm nội dung..."
              className="w-full rounded border border-slate-300 bg-white py-1 pr-2 pl-8 text-xs"
            />
          </div>
          <select
            value={pickerType}
            onChange={(e) => {
              setPickerType(e.target.value);
              setPickerPage(1);
            }}
            className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
          >
            <option value="">Tất cả dạng</option>
            {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
          <select
            value={pickerLevel}
            onChange={(e) => {
              setPickerLevel(e.target.value);
              setPickerPage(1);
            }}
            className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
          >
            <option value="">Tất cả mức độ</option>
            {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
          <select
            value={pickerTaxId}
            onChange={(e) => {
              setPickerTaxId(e.target.value);
              setPickerPage(1);
            }}
            className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
          >
            <option value="">Tất cả thư mục</option>
            <option value="__unassigned__">Chưa phân thư mục</option>
            {flatTax.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label}
                {n.total_question_count !== undefined ? ` (${n.total_question_count})` : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-4">
          {isLoadingPicker ? (
            <p className="text-center text-sm text-slate-500">Đang tìm câu hỏi...</p>
          ) : !pickerQuestions || pickerQuestions.items.length === 0 ? (
            <p className="text-center text-sm text-slate-500">Không có câu hỏi khớp bộ lọc.</p>
          ) : (
            pickerQuestions.items.map((q) => {
              const alreadyIn = activeQuestionIds.has(q.id);
              return (
                <div key={q.id} className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
                  <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5 text-xs">
                      {q.code && (
                        <span className="rounded bg-slate-900 px-1.5 py-0.5 font-mono text-white">
                          {q.code}
                        </span>
                      )}
                      <span className="rounded bg-blue-50 px-2 py-0.5 font-medium text-blue-700">
                        {QUESTION_TYPE_LABELS[q.question_type] ?? q.question_type}
                      </span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
                        {COGNITIVE_LEVEL_LABELS[q.cognitive_level] ?? q.cognitive_level}
                      </span>
                      {q.source_label && <span className="text-slate-500">{q.source_label}</span>}
                    </div>
                    <button
                      type="button"
                      disabled={alreadyIn}
                      onClick={() => onAddQuestion(q)}
                      className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                        alreadyIn
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-blue-600 text-white hover:bg-blue-700"
                      }`}
                    >
                      {alreadyIn ? "Đã có trong phần" : "+ Chọn"}
                    </button>
                  </div>
                  <QuestionCardBody
                    questionType={q.question_type}
                    stemBlocks={q.stem_blocks}
                    payload={q.payload_json}
                    solutionBlocks={q.solution_blocks}
                    showSolution={false}
                  />
                </div>
              );
            })
          )}
        </div>

        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-5 py-3 text-xs">
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={pickerPage <= 1}
              onClick={() => setPickerPage((p) => p - 1)}
              className="rounded border border-slate-300 bg-white px-2.5 py-1 disabled:opacity-40"
            >
              Trước
            </button>
            <span>
              Trang {pickerPage} / {pickerTotalPages}
            </span>
            <button
              type="button"
              disabled={pickerPage >= pickerTotalPages}
              onClick={() => setPickerPage((p) => p + 1)}
              className="rounded border border-slate-300 bg-white px-2.5 py-1 disabled:opacity-40"
            >
              Sau
            </button>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-medium text-white"
          >
            Xong
          </button>
        </div>
      </div>
    </div>
  );
}
