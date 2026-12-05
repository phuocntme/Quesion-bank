import type {
  ContentBlock,
  EssayPayload,
  McqPayload,
  Question,
  QuestionType,
  ShortAnswerPayload,
  TrueFalsePayload,
} from "../../api/types";
import { ContentBlocksRenderer } from "../math/ContentBlocksRenderer";

interface QuestionCardBodyProps {
  questionType: QuestionType;
  stemBlocks: ContentBlock[];
  payload: Question["payload_json"];
  solutionBlocks: ContentBlock[];
  showSolution: boolean;
}

export function QuestionCardBody({
  questionType,
  stemBlocks,
  payload,
  solutionBlocks,
  showSolution,
}: QuestionCardBodyProps) {
  const mcq = payload as unknown as McqPayload;
  const tf = payload as unknown as TrueFalsePayload;
  const sa = payload as unknown as ShortAnswerPayload;
  const essay = payload as unknown as EssayPayload;

  return (
    <div className="space-y-3">
      <ContentBlocksRenderer blocks={stemBlocks} />

      {questionType === "mcq" && Array.isArray(mcq.options) && (
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {mcq.options.map((opt) => {
            const highlight = showSolution && opt.is_correct;
            return (
              <div
                key={opt.key}
                className={`flex items-start gap-2 rounded-lg border px-3 py-2 text-sm ${
                  highlight
                    ? "border-emerald-400 bg-emerald-50 text-emerald-950"
                    : "border-slate-200 bg-slate-50/70"
                }`}
              >
                <span
                  className={`mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded font-bold ${
                    highlight ? "bg-emerald-600 text-white" : "bg-white text-slate-700"
                  }`}
                >
                  {opt.key}
                </span>
                <div className="min-w-0 flex-1">
                  <ContentBlocksRenderer blocks={opt.blocks} />
                </div>
              </div>
            );
          })}
        </div>
      )}

      {questionType === "true_false" && Array.isArray(tf.statements) && (
        <div className="space-y-1.5">
          {tf.statements.map((stmt) => (
            <div
              key={stmt.key}
              className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 text-sm"
            >
              <div className="flex min-w-0 flex-1 items-start gap-2">
                <span className="font-semibold text-blue-800">{stmt.key})</span>
                <div className="min-w-0 flex-1">
                  <ContentBlocksRenderer blocks={stmt.blocks} />
                </div>
              </div>
              {showSolution && stmt.is_true !== null && (
                <span
                  className={`shrink-0 rounded px-2 py-0.5 text-xs font-semibold ${
                    stmt.is_true ? "bg-emerald-600 text-white" : "bg-slate-300 text-slate-800"
                  }`}
                >
                  {stmt.is_true ? "Đúng" : "Sai"}
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      {questionType === "short_answer" && showSolution && (
        <div className="inline-flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-sm font-semibold text-rose-800">
          <span>Đáp số:</span>
          <span className="font-mono">{sa.answer_display || "(chưa có)"}</span>
        </div>
      )}

      {questionType === "essay" && Array.isArray(essay.sub_questions) && essay.sub_questions.length > 0 && (
        <div className="space-y-1.5">
          {essay.sub_questions.map((sub) => (
            <div key={sub.key} className="flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm">
              <span className="font-semibold text-blue-800">{sub.key})</span>
              <div className="min-w-0 flex-1">
                <ContentBlocksRenderer blocks={sub.prompt_blocks} />
              </div>
              {sub.points != null && (
                <span className="shrink-0 rounded bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-800">
                  {String(sub.points).replace(".", ",")} điểm
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      {showSolution && solutionBlocks && solutionBlocks.length > 0 && (
        <div className="mt-3 rounded-lg border border-blue-200 bg-blue-50/50 p-3">
          <div className="mb-1.5 text-xs font-bold tracking-wide text-blue-800 uppercase">
            Lời giải chi tiết
          </div>
          <ContentBlocksRenderer blocks={solutionBlocks} />
        </div>
      )}
    </div>
  );
}
