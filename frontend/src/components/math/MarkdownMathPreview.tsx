import { useMemo, useRef, useState } from "react";
import { Crosshair, ImagePlus, MapPin, RefreshCw, Trash2, X } from "lucide-react";
import { MathText } from "./MathText";

export interface PreviewTargetOption {
  id: string;
  label: string;
}

export interface HoldingFigure {
  url: string;
  label: string;
}

interface MarkdownMathPreviewProps {
  markdown: string;
  onRemoveImage?: (url: string) => void;
  onReplaceImage?: (oldUrl: string, file: File) => void;
  emptyText?: string;

  // Visual target & interactive figure placement
  activeTargetId?: string | null;
  onSelectTarget?: (targetId: string) => void;
  holdingFigure?: HoldingFigure | null;
  onCancelHolding?: () => void;
  onPlaceFigureAtTarget?: (targetId: string, figure: HoldingFigure) => void;
  onUploadImageToTarget?: (targetId: string, file: File) => void;
  moveTargets?: PreviewTargetOption[];
  onMoveImageToTarget?: (url: string, targetId: string) => void;
}

type ParsedPreviewBlock =
  | { kind: "section"; text: string }
  | { kind: "question"; targetId: string; header: string; body: string }
  | { kind: "solution_header"; text: string }
  | { kind: "short_answer"; text: string }
  | { kind: "table"; headers: string[]; rows: string[][] }
  | { kind: "code"; lang: string; code: string }
  | { kind: "image"; alt: string; url: string }
  | { kind: "text"; text: string };

const MD_IMAGE_RE = /!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g;
const TABLE_SEP_RE = /^\|?(?:\s*:?-{2,}:?\s*\|)+\s*$/;
const SECTION_RE =
  /^(?:#{1,4}\s+.*|(?:PHẦN|ĐỀ\s*SỐ|ĐÁP\s*ÁN(?:\s+VÀ\s+LỜI\s*GIẢI(?:\s+CHI\s*TIẾT)?)?|LỜI\s*GIẢI\s+CHI\s*TIẾT)\b.*)$/i;
const PART_EXTRACT_RE = /^(?:#{1,4}\s*)?PHẦN\s+([IVX]+|\d+)\b/i;
const QUESTION_LINE_RE = /^((?:Câu|Bài)\s+(\d+)\s*[.:])(.*)$/i;
const SOLUTION_HEADER_RE = /^(Lời\s*giải\s*[.:]?)(.*)$/i;
const SHORT_ANSWER_RE = /^(Đáp\s*số\s*:.*)$/i;

function normalizePart(raw: string): string {
  const map: Record<string, string> = { "1": "I", "2": "II", "3": "III", "4": "IV" };
  const up = raw.trim().toUpperCase();
  return map[up] ?? up;
}

function splitMdRow(line: string): string[] {
  let trimmed = line.trim();
  if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
  if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
  return trimmed.split("|").map((c) => c.trim());
}

function pushLineWithInlineImages(
  out: ParsedPreviewBlock[],
  line: string,
  state: { currentPart: string; inSolutions: boolean; seenCounts: Map<string, number> },
): void {
  const matches = [...line.matchAll(MD_IMAGE_RE)];
  if (matches.length === 0) {
    const pm = PART_EXTRACT_RE.exec(line);
    if (pm) {
      state.currentPart = normalizePart(pm[1]);
    }
    if (/^(?:ĐÁP\s*ÁN(?:\s+VÀ\s+LỜI\s*GIẢI)?|LỜI\s*GIẢI\s+CHI\s*TIẾT)\b/i.test(line)) {
      state.inSolutions = true;
    }

    const qm = QUESTION_LINE_RE.exec(line);
    if (qm) {
      let targetId = "";
      if (!state.inSolutions) {
        const qNum = Number.parseInt(qm[2], 10);
        const baseKey = `${state.currentPart || "P"}::${qNum}`;
        const occ = (state.seenCounts.get(baseKey) ?? 0) + 1;
        state.seenCounts.set(baseKey, occ);
        targetId = `${state.currentPart || "P"}::${qNum}::${occ}`;
      }
      out.push({ kind: "question", targetId, header: qm[1].trim(), body: qm[3].trim() });
      return;
    }
    const sm = SOLUTION_HEADER_RE.exec(line);
    if (sm) {
      out.push({ kind: "solution_header", text: sm[1].trim() });
      if (sm[2].trim()) out.push({ kind: "text", text: sm[2].trim() });
      return;
    }
    if (SHORT_ANSWER_RE.test(line)) {
      out.push({ kind: "short_answer", text: line.trim() });
      return;
    }
    if (SECTION_RE.test(line)) {
      out.push({ kind: "section", text: line.replace(/^#{1,4}\s+/, "").trim() });
      return;
    }
    out.push({ kind: "text", text: line });
    return;
  }

  let cursor = 0;
  for (const m of matches) {
    const idx = m.index ?? 0;
    const before = line.slice(cursor, idx).trim();
    if (before) {
      pushLineWithInlineImages(out, before, state);
    }
    out.push({
      kind: "image",
      alt: (m[1] || "Hình minh họa").trim(),
      url: m[2].trim(),
    });
    cursor = idx + m[0].length;
  }
  const tail = line.slice(cursor).trim();
  if (tail) {
    pushLineWithInlineImages(out, tail, state);
  }
}

function parsePreviewBlocks(markdown: string): ParsedPreviewBlock[] {
  const cleaned = (markdown || "").replace(/<!--[\s\S]*?-->/g, "");
  const lines = cleaned.replace(/\r\n/g, "\n").split("\n");
  const blocks: ParsedPreviewBlock[] = [];
  const state = { currentPart: "", inSolutions: false, seenCounts: new Map<string, number>() };
  let textBuf: string[] = [];

  function flushTextBuf() {
    if (textBuf.length > 0) {
      blocks.push({ kind: "text", text: textBuf.join("\n") });
      textBuf = [];
    }
  }

  let i = 0;
  while (i < lines.length) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    if (!trimmed) {
      flushTextBuf();
      i += 1;
      continue;
    }

    if (trimmed.startsWith("```")) {
      flushTextBuf();
      const lang = trimmed.slice(3).trim();
      const codeLines: string[] = [];
      let j = i + 1;
      while (j < lines.length && !lines[j].trim().startsWith("```")) {
        codeLines.push(lines[j]);
        j += 1;
      }
      blocks.push({ kind: "code", lang: lang || "latex", code: codeLines.join("\n") });
      i = j + 1;
      continue;
    }

    if (trimmed.startsWith("$$")) {
      flushTextBuf();
      if (trimmed.endsWith("$$") && trimmed.length > 4) {
        blocks.push({ kind: "text", text: trimmed });
        i += 1;
        continue;
      }
      const mathLines = [trimmed];
      let j = i + 1;
      while (j < lines.length) {
        mathLines.push(lines[j]);
        if (lines[j].trim().endsWith("$$")) break;
        j += 1;
      }
      blocks.push({ kind: "text", text: mathLines.join("\n") });
      i = j + 1;
      continue;
    }

    if (trimmed.includes("|") && i + 1 < lines.length && TABLE_SEP_RE.test(lines[i + 1].trim())) {
      flushTextBuf();
      const headers = splitMdRow(trimmed);
      const rows: string[][] = [];
      let j = i + 2;
      while (j < lines.length && lines[j].includes("|") && !TABLE_SEP_RE.test(lines[j].trim())) {
        rows.push(splitMdRow(lines[j]));
        j += 1;
      }
      blocks.push({ kind: "table", headers, rows });
      i = j;
      continue;
    }

    if (
      MD_IMAGE_RE.test(trimmed) ||
      QUESTION_LINE_RE.test(trimmed) ||
      SOLUTION_HEADER_RE.test(trimmed) ||
      SHORT_ANSWER_RE.test(trimmed) ||
      SECTION_RE.test(trimmed)
    ) {
      MD_IMAGE_RE.lastIndex = 0;
      flushTextBuf();
      pushLineWithInlineImages(blocks, trimmed, state);
      i += 1;
      continue;
    }

    textBuf.push(rawLine);
    i += 1;
  }

  flushTextBuf();
  return blocks;
}

export function MarkdownMathPreview({
  markdown,
  onRemoveImage,
  onReplaceImage,
  emptyText = "Chưa có nội dung xem trước. Hãy tải tài liệu hoặc nhập LaTeX để bắt đầu.",
  activeTargetId,
  onSelectTarget,
  holdingFigure,
  onCancelHolding,
  onPlaceFigureAtTarget,
  onUploadImageToTarget,
  moveTargets,
  onMoveImageToTarget,
}: MarkdownMathPreviewProps) {
  const blocks = useMemo(() => parsePreviewBlocks(markdown), [markdown]);
  const replaceInputRef = useRef<HTMLInputElement | null>(null);
  const replaceTargetRef = useRef<string | null>(null);
  const uploadQuestionInputRef = useRef<HTMLInputElement | null>(null);
  const uploadQuestionTargetRef = useRef<string | null>(null);
  const [dragTargetId, setDragTargetId] = useState<string | null>(null);

  if (!markdown.trim()) {
    return (
      <div className="flex min-h-[240px] items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-6 text-center text-sm text-slate-500">
        {emptyText}
      </div>
    );
  }

  return (
    <div className="space-y-3 text-sm leading-relaxed text-slate-800">
      {onReplaceImage && (
        <input
          ref={replaceInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            const targetUrl = replaceTargetRef.current;
            e.target.value = "";
            replaceTargetRef.current = null;
            if (file && targetUrl) {
              onReplaceImage(targetUrl, file);
            }
          }}
        />
      )}

      {onUploadImageToTarget && (
        <input
          ref={uploadQuestionInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            const qTargetId = uploadQuestionTargetRef.current;
            e.target.value = "";
            uploadQuestionTargetRef.current = null;
            if (file && qTargetId) {
              onUploadImageToTarget(qTargetId, file);
            }
          }}
        />
      )}

      {/* Sticky Holding Banner when teacher cropped a figure and wants to click-to-place */}
      {holdingFigure && (
        <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 rounded-xl border-2 border-emerald-400 bg-emerald-50 px-3 py-2 shadow-sm">
          <div className="flex items-center gap-2.5">
            <img
              src={holdingFigure.url}
              alt={holdingFigure.label}
              className="h-10 w-12 rounded border border-emerald-200 bg-white object-contain p-0.5"
            />
            <div className="text-xs">
              <div className="font-bold text-emerald-950">
                Đang cầm: {holdingFigure.label}
              </div>
              <div className="text-emerald-800">
                Bấm nút <strong>&ldquo;Đặt hình vào đây&rdquo;</strong> ngay ở câu hỏi muốn chèn bên dưới.
              </div>
            </div>
          </div>
          {onCancelHolding && (
            <button
              type="button"
              onClick={onCancelHolding}
              className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-2.5 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-100"
            >
              <X className="h-3.5 w-3.5" />
              Hủy
            </button>
          )}
        </div>
      )}

      {blocks.map((blk, idx) => {
        if (blk.kind === "section") {
          return (
            <div
              key={idx}
              className="rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-2 text-xs font-bold uppercase tracking-wide text-blue-900"
            >
              {blk.text}
            </div>
          );
        }

        if (blk.kind === "question") {
          const isTargetable = Boolean(blk.targetId);
          const isSelected = isTargetable && activeTargetId === blk.targetId;
          const isDraggingOver = isTargetable && dragTargetId === blk.targetId;

          return (
            <div
              key={idx}
              onDragOver={(e) => {
                if (!isTargetable || !onPlaceFigureAtTarget) return;
                if (e.dataTransfer.types.includes("application/x-qbank-figure")) {
                  e.preventDefault();
                  setDragTargetId(blk.targetId);
                }
              }}
              onDragLeave={() => {
                if (dragTargetId === blk.targetId) setDragTargetId(null);
              }}
              onDrop={(e) => {
                if (!isTargetable || !onPlaceFigureAtTarget) return;
                const raw = e.dataTransfer.getData("application/x-qbank-figure");
                setDragTargetId(null);
                if (!raw) return;
                e.preventDefault();
                try {
                  const fig = JSON.parse(raw) as HoldingFigure;
                  if (fig?.url) onPlaceFigureAtTarget(blk.targetId, fig);
                } catch {
                  // ignore invalid drag payload
                }
              }}
              className={`mt-2 rounded-xl border p-2.5 transition first:mt-0 ${
                isDraggingOver
                  ? "border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-200"
                  : isSelected
                    ? "border-indigo-400 bg-indigo-50/40 ring-1 ring-indigo-200"
                    : "border-transparent border-t-slate-200 hover:border-slate-200"
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-2">
                  <span className="inline-flex shrink-0 items-center rounded-md bg-indigo-600 px-2 py-0.5 text-xs font-bold text-white">
                    {blk.header}
                  </span>
                  {blk.body && (
                    <div className="min-w-0 flex-1">
                      <MathText text={blk.body} />
                    </div>
                  )}
                </div>

                {isTargetable && (
                  <div className="flex shrink-0 flex-wrap items-center gap-1">
                    {holdingFigure && onPlaceFigureAtTarget ? (
                      <button
                        type="button"
                        onClick={() => onPlaceFigureAtTarget(blk.targetId, holdingFigure)}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white shadow-xs hover:bg-emerald-700"
                      >
                        <MapPin className="h-3 w-3" />
                        Đặt hình vào đây
                      </button>
                    ) : (
                      <>
                        {onSelectTarget && (
                          <button
                            type="button"
                            onClick={() => onSelectTarget(blk.targetId)}
                            title="Chọn làm câu nhận hình tiếp theo khi khoanh cắt trên PDF"
                            className={`inline-flex items-center gap-1 rounded-lg border px-2 py-0.5 text-[11px] font-medium ${
                              isSelected
                                ? "border-indigo-400 bg-indigo-600 text-white"
                                : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300 hover:text-indigo-700"
                            }`}
                          >
                            <Crosshair className="h-3 w-3" />
                            {isSelected ? "Đang chọn cắt hình" : "Chọn cắt hình"}
                          </button>
                        )}
                        {onUploadImageToTarget && (
                          <button
                            type="button"
                            onClick={() => {
                              uploadQuestionTargetRef.current = blk.targetId;
                              uploadQuestionInputRef.current?.click();
                            }}
                            title="Tải ảnh từ máy gắn thẳng vào câu này"
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:border-emerald-300 hover:text-emerald-700"
                          >
                            <ImagePlus className="h-3 w-3" />
                            + Ảnh
                          </button>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        }

        if (blk.kind === "solution_header") {
          return (
            <div
              key={idx}
              className="inline-flex items-center rounded-md bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-900"
            >
              {blk.text}
            </div>
          );
        }

        if (blk.kind === "short_answer") {
          return (
            <div
              key={idx}
              className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-900"
            >
              <MathText text={blk.text} />
            </div>
          );
        }

        if (blk.kind === "image") {
          return (
            <figure
              key={idx}
              className="group relative my-2 overflow-hidden rounded-xl border border-slate-200 bg-white p-2.5 shadow-2xs"
            >
              <div className="flex justify-center rounded-lg bg-slate-50 p-2">
                <img
                  src={blk.url}
                  alt={blk.alt}
                  className="max-h-72 w-auto rounded object-contain"
                />
              </div>
              <figcaption className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                <span className="font-medium">{blk.alt || "Hình minh họa"}</span>
                {(onReplaceImage || onRemoveImage || (moveTargets && moveTargets.length > 0 && onMoveImageToTarget)) && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    {moveTargets && moveTargets.length > 0 && onMoveImageToTarget && (
                      <select
                        aria-label={`Di chuyển ${blk.alt || "hình"} tới câu`}
                        defaultValue=""
                        onChange={(e) => {
                          const targetId = e.target.value;
                          e.target.value = "";
                          if (targetId) onMoveImageToTarget(blk.url, targetId);
                        }}
                        className="rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-800"
                      >
                        <option value="" disabled>
                          Chuyển tới câu...
                        </option>
                        {moveTargets.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.label}
                          </option>
                        ))}
                      </select>
                    )}

                    {onReplaceImage && (
                      <button
                        type="button"
                        onClick={() => {
                          replaceTargetRef.current = blk.url;
                          replaceInputRef.current?.click();
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <RefreshCw className="h-3 w-3" />
                        Thay ảnh
                      </button>
                    )}
                    {onRemoveImage && (
                      <button
                        type="button"
                        onClick={() => onRemoveImage(blk.url)}
                        className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-100"
                      >
                        <Trash2 className="h-3 w-3" />
                        Xóa ảnh
                      </button>
                    )}
                  </div>
                )}
              </figcaption>
            </figure>
          );
        }

        if (blk.kind === "table") {
          return (
            <div key={idx} className="my-2 overflow-x-auto rounded-lg border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-100">
                  <tr>
                    {blk.headers.map((h, hIdx) => (
                      <th key={hIdx} className="px-3 py-2 text-left font-semibold text-slate-700">
                        <MathText text={h} />
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {blk.rows.map((row, rIdx) => (
                    <tr key={rIdx}>
                      {blk.headers.map((_, cIdx) => (
                        <td key={cIdx} className="px-3 py-1.5 text-slate-700">
                          <MathText text={row[cIdx] ?? ""} />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }

        if (blk.kind === "code") {
          return (
            <pre
              key={idx}
              className="overflow-x-auto rounded-lg border border-slate-200 bg-slate-900 p-3 font-mono text-xs text-slate-100"
            >
              <code>{blk.code}</code>
            </pre>
          );
        }

        return <MathText key={idx} text={blk.text} />;
      })}
    </div>
  );
}
