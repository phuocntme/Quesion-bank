import { useState } from "react";
import { ArrowDown, ArrowUp, ChevronDown, ChevronUp, RefreshCw, Trash2 } from "lucide-react";
import { useQuestion } from "../../api/hooks";
import type { ExamItem } from "../../api/types";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import { COGNITIVE_LEVEL_LABELS, QUESTION_TYPE_LABELS } from "../../utils/labels";

interface ExamSectionItemRowProps {
  index: number;
  totalCount: number;
  item: ExamItem;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onRemove: () => void;
  onSwap?: () => void;
  isSwapping?: boolean;
  onChange: (patch: Partial<ExamItem>) => void;
}

export function ExamSectionItemRow({
  index,
  totalCount,
  item,
  onMoveUp,
  onMoveDown,
  onRemove,
  onSwap,
  isSwapping = false,
  onChange,
}: ExamSectionItemRowProps) {
  const [expanded, setExpanded] = useState(false);
  const { data: q } = useQuestion(item.question_id);

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-slate-900 px-2 py-0.5 font-semibold text-white">
            Câu {index + 1}
          </span>
          {q?.code && (
            <span className="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-slate-800">
              {q.code}
            </span>
          )}
          {q && (
            <>
              <span className="rounded bg-blue-50 px-2 py-0.5 font-medium text-blue-700">
                {QUESTION_TYPE_LABELS[q.question_type] ?? q.question_type}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
                {COGNITIVE_LEVEL_LABELS[q.cognitive_level] ?? q.cognitive_level}
              </span>
            </>
          )}
          <span className="max-w-md truncate text-slate-600">
            {q?.search_text || q?.source_label || item.question_id}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-1">
            <span className="font-medium text-slate-700">Điểm:</span>
            <input
              type="number"
              step="0.05"
              min={0}
              aria-label={`Điểm câu ${index + 1}`}
              value={item.points_override ?? ""}
              onChange={(e) => {
                const raw = e.target.value;
                onChange({
                  points_override:
                    raw === "" ? null : Number.isFinite(Number(raw)) ? Number(raw) : null,
                });
              }}
              placeholder="Nhập điểm"
              className={`w-20 rounded border px-1.5 py-0.5 font-semibold ${
                item.points_override == null
                  ? "border-amber-300 bg-amber-50/60 text-amber-900 placeholder:font-normal placeholder:text-amber-600"
                  : "border-emerald-300 bg-white text-slate-900"
              }`}
            />
          </label>

          <label className="inline-flex items-center gap-1 text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(item.lock_position)}
              onChange={(e) => onChange({ lock_position: e.target.checked })}
            />
            Khóa vị trí
          </label>

          <label className="inline-flex items-center gap-1 text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(item.lock_inner_shuffle)}
              onChange={(e) => onChange({ lock_inner_shuffle: e.target.checked })}
            />
            Khóa đảo ý
          </label>

          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-0.5 rounded border border-slate-300 bg-white px-2 py-0.5 text-slate-700 hover:bg-slate-100"
          >
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            {expanded ? "Ẩn đề" : "Xem KaTeX"}
          </button>

          {onSwap && item.id && (
            <button
              type="button"
              disabled={isSwapping}
              onClick={onSwap}
              className="inline-flex items-center gap-1 rounded border border-amber-300 bg-amber-50 px-2 py-0.5 text-amber-800 hover:bg-amber-100 disabled:opacity-50"
              title="Hoán đổi nhanh bằng 1 câu hỏi khác cùng loại trong kho"
            >
              <RefreshCw className={`h-3 w-3 ${isSwapping ? "animate-spin" : ""}`} />
              Đổi câu
            </button>
          )}

          <button
            type="button"
            disabled={index === 0}
            onClick={onMoveUp}
            className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
            title="Di chuyển lên"
          >
            <ArrowUp className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            disabled={index >= totalCount - 1}
            onClick={onMoveDown}
            className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
            title="Di chuyển xuống"
          >
            <ArrowDown className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onRemove}
            className="rounded border border-slate-200 bg-white p-1 text-red-500 hover:bg-red-50"
            title="Gỡ câu hỏi"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {expanded && q && (
        <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3">
          <QuestionCardBody
            questionType={q.question_type}
            stemBlocks={q.stem_blocks}
            payload={q.payload_json}
            solutionBlocks={q.solution_blocks}
            showSolution={true}
          />
        </div>
      )}
    </div>
  );
}
