export type DetectedFileKind = "pdf" | "image" | "docx" | "tex" | "unsupported";

export interface TrayFigureItem {
  id: string;
  url: string;
  label: string;
  source: "auto_ocr" | "manual_crop" | "docx" | "pasted";
  assetId?: string | null;
  width?: number | null;
  height?: number | null;
}

export interface QuestionTarget {
  id: string;
  partLabel: string;
  questionNumber: number;
  occurrence: number;
  label: string;
}

const IMAGE_EXTS = new Set(["png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"]);
const PART_LINE_RE = /^\s*(?:#{1,4}\s*)?PHẦN\s+([IVX]+|\d+)\b/i;
const QUESTION_LINE_RE = /^\s*(?:Câu|Bài)\s+(\d+)\s*[.:]/i;
const QUESTION_BOUNDARY_RE =
  /^\s*(?:A\.|[a-d]\)|Đáp\s*số\s*:|Lời\s*giải[.:]?|(?:Câu|Bài)\s+\d+[.:]|PHẦN\s+|ĐÁP\s*ÁN\b|LỜI\s*GIẢI\s+CHI\s*TIẾT\b)/i;

export function detectImportFileKind(filename: string): DetectedFileKind {
  const ext = filename.trim().toLowerCase().split(".").pop() ?? "";
  if (ext === "pdf") return "pdf";
  if (IMAGE_EXTS.has(ext)) return "image";
  if (ext === "docx") return "docx";
  if (ext === "tex") return "tex";
  return "unsupported";
}

function normalizePartToken(raw: string): string {
  const map: Record<string, string> = { "1": "I", "2": "II", "3": "III", "4": "IV" };
  const up = raw.trim().toUpperCase();
  return map[up] ?? up;
}

export function extractQuestionTargets(markdown: string): QuestionTarget[] {
  const lines = (markdown || "").replace(/\r\n/g, "\n").split("\n");
  const rawEntries: Array<{ partLabel: string; questionNumber: number; occurrence: number }> = [];
  const seenCounts = new Map<string, number>();
  let currentPart = "";

  for (const ln of lines) {
    const pm = PART_LINE_RE.exec(ln);
    if (pm) {
      currentPart = normalizePartToken(pm[1]);
      continue;
    }
    if (/^\s*(?:ĐÁP\s*ÁN(?:\s+VÀ\s+LỜI\s*GIẢI)?|LỜI\s*GIẢI\s+CHI\s*TIẾT)\b/i.test(ln)) {
      break;
    }
    const qm = QUESTION_LINE_RE.exec(ln);
    if (qm) {
      const qNum = Number.parseInt(qm[1], 10);
      if (Number.isNaN(qNum)) continue;
      const baseKey = `${currentPart || "P"}::${qNum}`;
      const occ = (seenCounts.get(baseKey) ?? 0) + 1;
      seenCounts.set(baseKey, occ);
      rawEntries.push({ partLabel: currentPart, questionNumber: qNum, occurrence: occ });
    }
  }

  const distinctParts = new Set(rawEntries.map((e) => e.partLabel).filter(Boolean));
  const showPartPrefix = distinctParts.size > 1;

  return rawEntries.map((e) => {
    const id = `${e.partLabel || "P"}::${e.questionNumber}::${e.occurrence}`;
    const partText = e.partLabel && showPartPrefix ? `Phần ${e.partLabel} · ` : "";
    const occText = e.occurrence > 1 ? ` (#${e.occurrence})` : "";
    return {
      id,
      partLabel: e.partLabel,
      questionNumber: e.questionNumber,
      occurrence: e.occurrence,
      label: `${partText}Câu ${e.questionNumber}${occText}`,
    };
  });
}

export function extractQuestionNumbers(markdown: string): number[] {
  const seen = new Set<number>();
  const nums: number[] = [];
  const re = /(?:^|\n)\s*(?:Câu|Bài)\s+(\d+)\s*[.:]/gi;
  let m: RegExpExecArray | null;
  while ((m = re.exec(markdown)) !== null) {
    const num = Number.parseInt(m[1], 10);
    if (!Number.isNaN(num) && !seen.has(num)) {
      seen.add(num);
      nums.push(num);
    }
  }
  return nums;
}

export function insertSnippetAtCursor(
  markdown: string,
  cursorPos: number | null,
  snippet: string,
): { next: string; nextCursor: number } {
  const cleanSnippet = snippet.trim();
  if (!cleanSnippet) {
    return { next: markdown, nextCursor: cursorPos ?? markdown.length };
  }
  const pos =
    cursorPos !== null && cursorPos >= 0 && cursorPos <= markdown.length
      ? cursorPos
      : markdown.length;
  const before = markdown.slice(0, pos);
  const after = markdown.slice(pos);
  const needLeadingNl = before.length > 0 && !before.endsWith("\n");
  const needTrailingNl = after.length > 0 && !after.startsWith("\n");
  const piece = `${needLeadingNl ? "\n" : ""}${cleanSnippet}${needTrailingNl ? "\n" : ""}`;
  return {
    next: before + piece + after,
    nextCursor: before.length + piece.length,
  };
}

/**
 * Insert an image/LaTeX snippet cleanly inside a specific `Câu N.` right after its stem
 * (just before MCQ options `A.`, TF sub-items `a)`, solution `Lời giải.`, or next question).
 */
export function insertSnippetAtQuestion(
  markdown: string,
  questionNumber: number,
  snippet: string,
): string {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  const qHeaderRe = new RegExp(`^\\s*(?:Câu|Bài)\\s+${questionNumber}\\s*[.:]`, "i");
  const qStartIdx = lines.findIndex((ln) => qHeaderRe.test(ln));
  if (qStartIdx === -1) {
    return insertSnippetAtCursor(markdown, null, snippet).next;
  }

  let insertAt = qStartIdx + 1;
  while (insertAt < lines.length) {
    if (QUESTION_BOUNDARY_RE.test(lines[insertAt])) {
      break;
    }
    insertAt += 1;
  }
  lines.splice(insertAt, 0, snippet.trim());
  return lines.join("\n");
}

function escapeRegExp(val: string): string {
  return val.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export function removeImageUrlFromMarkdown(markdown: string, url: string): string {
  const re = new RegExp(`!\\[[^\\]]*\\]\\(${escapeRegExp(url)}(?:\\s+"[^"]*")?\\)\\n?`, "g");
  return markdown.replace(re, "").replace(/\n{3,}/g, "\n\n").trim();
}

export function replaceImageUrlInMarkdown(
  markdown: string,
  oldUrl: string,
  newUrl: string,
): string {
  const re = new RegExp(`(!\\[[^\\]]*\\]\\()${escapeRegExp(oldUrl)}(\\s+"[^"]*")?(\\))`, "g");
  return markdown.replace(re, (_m, p1, p2, p3) => `${p1}${newUrl}${p2 ?? ""}${p3}`);
}

/**
 * Place (or move, without duplicates) a figure `![alt](url)` cleanly inside a target question
 * identified by `targetId` (`"${partLabel || 'P'}::${questionNumber}::${occurrence}"`).
 */
export function placeFigureAtTarget(
  markdown: string,
  targetId: string,
  alt: string,
  url: string,
  moveIfExists = true,
): string {
  const working = moveIfExists ? removeImageUrlFromMarkdown(markdown, url) : markdown;
  const lines = working.replace(/\r\n/g, "\n").split("\n");
  const seenCounts = new Map<string, number>();
  let currentPart = "";
  let qLineIdx = -1;

  for (let i = 0; i < lines.length; i += 1) {
    const ln = lines[i];
    const pm = PART_LINE_RE.exec(ln);
    if (pm) {
      currentPart = normalizePartToken(pm[1]);
      continue;
    }
    if (/^\s*(?:ĐÁP\s*ÁN(?:\s+VÀ\s+LỜI\s*GIẢI)?|LỜI\s*GIẢI\s+CHI\s*TIẾT)\b/i.test(ln)) {
      break;
    }
    const qm = QUESTION_LINE_RE.exec(ln);
    if (qm) {
      const qNum = Number.parseInt(qm[1], 10);
      const baseKey = `${currentPart || "P"}::${qNum}`;
      const occ = (seenCounts.get(baseKey) ?? 0) + 1;
      seenCounts.set(baseKey, occ);
      const candId = `${currentPart || "P"}::${qNum}::${occ}`;
      if (candId === targetId) {
        qLineIdx = i;
        break;
      }
    }
  }

  const snippet = `![${alt || "Hình minh họa"}](${url})`;
  if (qLineIdx === -1) {
    return insertSnippetAtCursor(working, null, snippet).next;
  }

  let insertAt = qLineIdx + 1;
  while (insertAt < lines.length) {
    if (QUESTION_BOUNDARY_RE.test(lines[insertAt])) {
      break;
    }
    insertAt += 1;
  }
  lines.splice(insertAt, 0, snippet);
  return lines.join("\n");
}
