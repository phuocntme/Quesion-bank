import { useState } from "react";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import { COGNITIVE_LEVEL_LABELS, QUESTION_TYPE_LABELS } from "../../utils/labels";
import {
  type DraftQuestionItem,
  getDraftReadiness,
  getEssayTotalPoints,
} from "./draftHelpers";

interface QuestionFinalPreviewColumnProps {
  questions: DraftQuestionItem[];
  activeIdx: number;
  onSelectIdx: (idx: number) => void;
}

export function QuestionFinalPreviewColumn({
  questions,
  activeIdx,
  onSelectIdx,
}: QuestionFinalPreviewColumnProps) {
  const [scope, setScope] = useState<"active" | "all">("active");
  const activeItem = questions[activeIdx] ?? null;

  const listToRender =
    scope === "all"
      ? questions.map((q, idx) => ({ q, idx }))
      : activeItem
        ? [{ q: activeItem, idx: activeIdx }]
        : [];

  return (
    <section className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-2xs">
      {/* Header */}
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900">3. Xem trước Final</h3>
          <p className="text-[11px] text-slate-500">
            Bản hiển thị cuối cùng chuẩn xác khi lưu vào Kho đề
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-[11px] font-semibold">
          <button
            type="button"
            onClick={() => setScope("active")}
            className={`rounded-md px-2.5 py-1 transition ${
              scope === "active" ? "bg-white text-indigo-700 shadow-2xs" : "text-slate-600"
            }`}
          >
            Câu đang sửa
          </button>
          <button
            type="button"
            onClick={() => setScope("all")}
            className={`rounded-md px-2.5 py-1 transition ${
              scope === "all" ? "bg-white text-indigo-700 shadow-2xs" : "text-slate-600"
            }`}
          >
            Toàn bộ ({questions.length})
          </button>
        </div>
      </div>

      {/* Read-only Realtime Preview Body */}
      <div className="max-h-[75vh] space-y-3 overflow-y-auto bg-slate-50/50 p-4">
        {listToRender.length === 0 ? (
          <div className="flex min-h-[300px] items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center text-xs text-slate-500">
            Chưa có nội dung xem trước. Chọn hoặc tạo câu hỏi ở cột giữa để xem kết quả realtime.
          </div>
        ) : (
          listToRender.map(({ q, idx }) => {
            const readiness = getDraftReadiness(q);
            const isEssay = q.question_type === "essay";
            const totalPts = getEssayTotalPoints(q);
            return (
              <article
                key={q.uid}
                onClick={scope === "all" ? () => onSelectIdx(idx) : undefined}
                className={`rounded-2xl border bg-white p-4 shadow-xs transition ${
                  scope === "all" ? "cursor-pointer hover:border-indigo-300" : ""
                } ${
                  idx === activeIdx
                    ? "border-indigo-300 ring-1 ring-indigo-100"
                    : "border-slate-200"
                }`}
              >
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                  <div className="flex flex-wrap items-center gap-1.5 text-xs">
                    <span
                      className={`rounded-md px-2 py-0.5 font-bold text-white ${
                        isEssay ? "bg-blue-700" : "bg-indigo-600"
                      }`}
                    >
                      Phần {q.part_label} · {isEssay ? "Bài" : "Câu"} {q.question_number}
                    </span>
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                      {QUESTION_TYPE_LABELS[q.question_type] ?? q.question_type}
                    </span>
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-600">
                      {COGNITIVE_LEVEL_LABELS[q.cognitive_level] ?? q.cognitive_level}
                    </span>
                    {totalPts !== null && (
                      <span className="rounded-md bg-blue-50 px-2 py-0.5 font-semibold text-blue-800">
                        {String(totalPts).replace(".", ",")} điểm
                      </span>
                    )}
                  </div>

                  {readiness.ok ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3 w-3" />
                      Sẵn sàng
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                      <AlertTriangle className="h-3 w-3" />
                      {readiness.hint}
                    </span>
                  )}
                </div>

                <QuestionCardBody
                  questionType={q.question_type}
                  stemBlocks={q.stem_blocks}
                  payload={q.payload_json}
                  solutionBlocks={q.solution_blocks}
                  showSolution
                />
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}
