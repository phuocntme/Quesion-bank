import type {
  ContentBlock,
  EssayPayload,
  EssaySubQuestion,
  FigureRefBlock,
  GenericTableBlock,
  McqOption,
  QuestionType,
  RichTextBlock,
  TrueFalseStatement,
  UnifiedPreviewItem,
} from "../../api/types";

export interface DraftQuestionItem extends UnifiedPreviewItem {
  uid: string;
  selected: boolean;
  sourcePage?: number;
}

export function createEmptyEssaySubQuestion(
  key: string,
  points: number | null = null,
): EssaySubQuestion {
  return {
    key,
    prompt_blocks: [{ type: "rich_text", text: "" }],
    points,
    solution_blocks: [],
    rubric_notes: "",
  };
}

export function makeDefaultPayloadForType(questionType: QuestionType): Record<string, unknown> {
  if (questionType === "mcq") {
    const options: McqOption[] = ["A", "B", "C", "D"].map((k) => ({
      key: k,
      blocks: [{ type: "rich_text", text: "" }],
      is_correct: false,
      lock_position: false,
    }));
    return { options };
  }
  if (questionType === "true_false") {
    const statements: TrueFalseStatement[] = ["a", "b", "c", "d"].map((k) => ({
      key: k,
      blocks: [{ type: "rich_text", text: "" }],
      is_true: null,
      lock_position: false,
      explanation_blocks: [],
    }));
    return { statements };
  }
  if (questionType === "short_answer") {
    return { answer_display: "", accepted_values: [] };
  }
  return {
    sub_questions: [
      createEmptyEssaySubQuestion("a", null),
      createEmptyEssaySubQuestion("b", null),
    ],
  };
}

export function ensurePayloadForType(
  questionType: QuestionType,
  currentPayload: Record<string, unknown>,
): Record<string, unknown> {
  if (questionType === "mcq") {
    if (Array.isArray(currentPayload.options) && currentPayload.options.length > 0) {
      return currentPayload;
    }
    return makeDefaultPayloadForType("mcq");
  }
  if (questionType === "true_false") {
    if (Array.isArray(currentPayload.statements) && currentPayload.statements.length > 0) {
      return currentPayload;
    }
    return makeDefaultPayloadForType("true_false");
  }
  if (questionType === "short_answer") {
    return {
      answer_display: String(currentPayload.answer_display ?? ""),
      accepted_values: Array.isArray(currentPayload.accepted_values)
        ? currentPayload.accepted_values
        : [],
    };
  }
  const existingSubs = Array.isArray(currentPayload.sub_questions)
    ? currentPayload.sub_questions
    : [];
  return {
    sub_questions: existingSubs.length > 0 ? existingSubs : [createEmptyEssaySubQuestion("a", null)],
  };
}

export function createEmptyDraftQuestion(
  questionNumber: number,
  questionType: QuestionType = "mcq",
): DraftQuestionItem {
  return {
    uid: `draft-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    item_index: questionNumber - 1,
    exam_index: 1,
    part_label:
      questionType === "mcq"
        ? "I"
        : questionType === "true_false"
          ? "II"
          : questionType === "short_answer"
            ? "III"
            : "IV",
    question_number: questionNumber,
    question_type: questionType,
    cognitive_level: "th",
    stem_blocks: [{ type: "rich_text", text: "" }],
    payload_json: makeDefaultPayloadForType(questionType),
    solution_blocks: [],
    source_label: null,
    match_status: "matched",
    warnings_json: [],
    duplicate_candidates_json: [],
    selected: true,
  };
}

export function toDraftQuestionItem(
  item: UnifiedPreviewItem,
  idx: number,
  sourcePage?: number,
): DraftQuestionItem {
  const normalizedPayload = ensurePayloadForType(item.question_type, item.payload_json ?? {});
  if (item.question_type === "essay" && Array.isArray(normalizedPayload.sub_questions)) {
    normalizedPayload.sub_questions = (normalizedPayload.sub_questions as EssaySubQuestion[]).map(
      (s) => ({ ...s, points: null }),
    );
  }
  return {
    ...item,
    uid: `parsed-${sourcePage ?? 0}-${idx}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    payload_json: normalizedPayload,
    selected: true,
    sourcePage,
  };
}

export function createFallbackDraftFromText(
  text: string,
  autoFigs: Array<{ url: string; index: number }>,
  questionNumber: number,
  sourcePage?: number,
): DraftQuestionItem {
  const cleaned = text.replace(/!\[[^\]]*\]\([^)]+\)/g, "").trim();
  const stemBlocks: ContentBlock[] = [{ type: "rich_text", text: cleaned }];
  for (const fig of autoFigs) {
    stemBlocks.push({
      type: "figure_ref",
      url: fig.url,
      asset_kind: "image",
      placement: "center",
      caption: `Hình ${fig.index}`,
    });
  }
  return {
    ...createEmptyDraftQuestion(questionNumber, "mcq"),
    stem_blocks: stemBlocks,
    sourcePage,
    warnings_json: [
      {
        code: "MANUAL_CHECK",
        severity: "warning",
        message: "Chưa nhận diện rõ tiêu đề Câu / Đáp án — vui lòng rà soát trong cột giữa.",
      },
    ],
  };
}

export function createEmptyGenericTable(): GenericTableBlock {
  return {
    type: "generic_table",
    headers: ["Cột 1", "Cột 2", "Cột 3"],
    rows: [
      ["", "", ""],
      ["", "", ""],
    ],
  };
}

export function moveBlockInList<T>(list: T[], fromIdx: number, toIdx: number): T[] {
  if (
    fromIdx < 0 ||
    toIdx < 0 ||
    fromIdx >= list.length ||
    toIdx >= list.length ||
    fromIdx === toIdx
  ) {
    return list;
  }
  const copy = [...list];
  const [moved] = copy.splice(fromIdx, 1);
  copy.splice(toIdx, 0, moved);
  return copy;
}

export function getFirstRichText(blocks: ContentBlock[]): string {
  const found = blocks.find((b): b is RichTextBlock => b.type === "rich_text");
  return found?.text ?? "";
}

export function setFirstRichText(blocks: ContentBlock[], text: string): ContentBlock[] {
  const idx = blocks.findIndex((b) => b.type === "rich_text");
  if (idx === -1) {
    return [{ type: "rich_text", text }, ...blocks];
  }
  return blocks.map((b, i) => (i === idx ? { type: "rich_text", text } : b));
}

export function getOptionOrStmtCombinedText(blocks: ContentBlock[]): string {
  return blocks
    .filter((b): b is RichTextBlock => b.type === "rich_text")
    .map((b) => b.text)
    .join("\n")
    .trim();
}

export function setOptionOrStmtText(blocks: ContentBlock[], text: string): ContentBlock[] {
  const nonText = blocks.filter((b) => b.type !== "rich_text");
  return [{ type: "rich_text", text }, ...nonText];
}

export function appendRichTextFrame(blocks: ContentBlock[], snippet: string): ContentBlock[] {
  const clean = snippet.trim();
  if (!clean) return blocks;
  // If there's only 1 empty rich_text block, fill it directly instead of leaving an empty frame #1
  if (
    blocks.length === 1 &&
    blocks[0].type === "rich_text" &&
    !blocks[0].text.trim()
  ) {
    return [{ type: "rich_text", text: clean }];
  }
  return [...blocks, { type: "rich_text", text: clean }];
}

export function appendRichTextSnippet(blocks: ContentBlock[], snippet: string): ContentBlock[] {
  return appendRichTextFrame(blocks, snippet);
}

export function appendFigureBlock(
  blocks: ContentBlock[],
  fig: { assetId?: string | null; url: string; caption?: string },
): ContentBlock[] {
  const nextFig: FigureRefBlock = {
    type: "figure_ref",
    asset_id: fig.assetId ?? null,
    url: fig.url,
    asset_kind: "image",
    placement: "center",
    caption: fig.caption ?? "Hình minh họa",
  };
  return [...blocks, nextFig];
}

export function stitchPageTexts(pageTexts: Record<number, string>): string {
  return Object.keys(pageTexts)
    .map((k) => Number.parseInt(k, 10))
    .filter((n) => !Number.isNaN(n))
    .sort((a, b) => a - b)
    .map((p) => (pageTexts[p] ?? "").trim())
    .filter(Boolean)
    .join("\n\n");
}

function isBlockNonEmpty(blk: ContentBlock): boolean {
  if (blk.type === "rich_text") return blk.text.trim().length > 0;
  return true;
}

function optionsHaveContent(opts: McqOption[]): boolean {
  return opts.some((o) => getOptionOrStmtCombinedText(o.blocks).length > 0 || o.is_correct);
}

function statementsHaveContent(stmts: TrueFalseStatement[]): boolean {
  return stmts.some(
    (s) => getOptionOrStmtCombinedText(s.blocks).length > 0 || s.is_true !== null,
  );
}

export function mergeDraftIntoPrevious(
  prev: DraftQuestionItem,
  next: DraftQuestionItem,
): DraftQuestionItem {
  const mergedStem = [
    ...prev.stem_blocks.filter(isBlockNonEmpty),
    ...next.stem_blocks.filter(isBlockNonEmpty),
  ];
  const mergedSol = [
    ...prev.solution_blocks.filter(isBlockNonEmpty),
    ...next.solution_blocks.filter(isBlockNonEmpty),
  ];

  let nextType = prev.question_type;
  let mergedPayload: Record<string, unknown> = { ...prev.payload_json };

  if (next.question_type === "mcq") {
    const prevOpts = (mergedPayload.options as McqOption[] | undefined) ?? [];
    const nextOpts = (next.payload_json.options as McqOption[] | undefined) ?? [];
    if (optionsHaveContent(nextOpts) && (!optionsHaveContent(prevOpts) || prev.question_type === "mcq")) {
      if (!optionsHaveContent(prevOpts)) {
        nextType = "mcq";
        mergedPayload = { ...mergedPayload, options: nextOpts };
      } else {
        // Merge any missing option correctness from next onto prev
        mergedPayload = {
          ...mergedPayload,
          options: prevOpts.map((po, idx) => {
            const no = nextOpts[idx];
            if (!no) return po;
            return {
              ...po,
              is_correct: po.is_correct || no.is_correct,
              blocks: getOptionOrStmtCombinedText(po.blocks) ? po.blocks : no.blocks,
            };
          }),
        };
      }
    }
  }

  if (next.question_type === "true_false") {
    const prevStmts = (mergedPayload.statements as TrueFalseStatement[] | undefined) ?? [];
    const nextStmts = (next.payload_json.statements as TrueFalseStatement[] | undefined) ?? [];
    if (statementsHaveContent(nextStmts) && !statementsHaveContent(prevStmts)) {
      nextType = "true_false";
      mergedPayload = { ...mergedPayload, statements: nextStmts };
    }
  }

  if (next.question_type === "short_answer") {
    const prevSa = String(mergedPayload.answer_display ?? "").trim();
    const nextSa = String(next.payload_json.answer_display ?? "").trim();
    if (!prevSa && nextSa) {
      mergedPayload = { ...next.payload_json };
    }
  }

  if (next.question_type === "essay") {
    const prevSubs = ((mergedPayload as unknown as EssayPayload).sub_questions as EssaySubQuestion[] | undefined) ?? [];
    const nextSubs = ((next.payload_json as unknown as EssayPayload).sub_questions as EssaySubQuestion[] | undefined) ?? [];
    if (nextSubs.length > 0) {
      mergedPayload = { ...mergedPayload, sub_questions: [...prevSubs, ...nextSubs] };
    }
  }

  const normalizedPayload = ensurePayloadForType(nextType, mergedPayload);
  const candidate: DraftQuestionItem = {
    ...prev,
    question_type: nextType,
    stem_blocks: mergedStem.length > 0 ? mergedStem : [{ type: "rich_text", text: "" }],
    payload_json: normalizedPayload,
    solution_blocks: mergedSol,
  };
  const readiness = getDraftReadiness(candidate);
  return {
    ...candidate,
    warnings_json: readiness.ok
      ? prev.warnings_json.filter(
          (w) => !w.code.startsWith("MISSING_") && w.code !== "MANUAL_CHECK",
        )
      : prev.warnings_json,
  };
}

export function absorbDraftAsEssaySubQuestion(
  parent: DraftQuestionItem,
  child: DraftQuestionItem,
): DraftQuestionItem {
  const existingSubs =
    parent.question_type === "essay"
      ? (((parent.payload_json as unknown as EssayPayload).sub_questions as
          | EssaySubQuestion[]
          | undefined) ?? [])
      : [];
  const nextKey = String.fromCharCode(97 + existingSubs.length);
  const promptBlocks = child.stem_blocks.filter(isBlockNonEmpty);
  const solBlocks = child.solution_blocks.filter(isBlockNonEmpty);
  const newSub: EssaySubQuestion = {
    key: nextKey,
    prompt_blocks: promptBlocks.length > 0 ? promptBlocks : [{ type: "rich_text", text: "" }],
    points: null,
    solution_blocks: solBlocks,
    rubric_notes: "",
  };
  return {
    ...parent,
    question_type: "essay",
    part_label: "IV",
    payload_json: {
      sub_questions: [...existingSubs, newSub],
    },
    warnings_json: [],
  };
}

export function getEssayTotalPoints(item: DraftQuestionItem): number | null {
  if (item.question_type !== "essay") return null;
  const subs = ((item.payload_json as unknown as EssayPayload).sub_questions ?? []) as EssaySubQuestion[];
  const pts = subs.map((s) => s.points).filter((p): p is number => typeof p === "number" && Number.isFinite(p));
  if (pts.length === 0) return null;
  return Math.round(pts.reduce((acc, v) => acc + v, 0) * 100) / 100;
}

export function getDraftReadiness(item: DraftQuestionItem): { ok: boolean; hint: string | null } {
  const stemOk =
    getFirstRichText(item.stem_blocks).trim().length > 0 ||
    item.stem_blocks.some(
      (b) => b.type === "figure_ref" || b.type === "generic_table" || b.type === "grouped_stats_table",
    );

  if (item.question_type === "essay") {
    const subs =
      ((item.payload_json as unknown as EssayPayload).sub_questions as
        | EssaySubQuestion[]
        | undefined) ?? [];
    const anySubOk = subs.some(
      (s) =>
        s.prompt_blocks.some(isBlockNonEmpty) ||
        s.solution_blocks.some(isBlockNonEmpty),
    );
    if (!stemOk && !anySubOk) return { ok: false, hint: "Chưa có đề bài hoặc ý tự luận" };
    return { ok: true, hint: null };
  }

  if (!stemOk) return { ok: false, hint: "Chưa có đề bài" };

  if (item.question_type === "mcq") {
    const opts = (item.payload_json.options as McqOption[] | undefined) ?? [];
    if (!opts.some((o) => o.is_correct)) return { ok: false, hint: "Chưa chọn đáp án đúng" };
  } else if (item.question_type === "true_false") {
    const stmts = (item.payload_json.statements as TrueFalseStatement[] | undefined) ?? [];
    if (stmts.some((s) => s.is_true === null)) {
      return { ok: false, hint: "Còn ý chưa chọn Đúng/Sai" };
    }
  } else if (item.question_type === "short_answer") {
    if (!String(item.payload_json.answer_display ?? "").trim()) {
      return { ok: false, hint: "Chưa nhập đáp số" };
    }
  }
  return { ok: true, hint: null };
}

function isEscapedChar(text: string, idx: number): boolean {
  let backslashes = 0;
  let j = idx - 1;
  while (j >= 0 && text[j] === "\\") {
    backslashes += 1;
    j -= 1;
  }
  return backslashes % 2 === 1;
}

export function hasUnbalancedMathDelimiters(text: string): boolean {
  let i = 0;
  let doubleCount = 0;
  let stripped = "";
  while (i < text.length) {
    if (text[i] === "$" && text[i + 1] === "$" && !isEscapedChar(text, i)) {
      doubleCount += 1;
      i += 2;
      continue;
    }
    stripped += text[i];
    i += 1;
  }
  if (doubleCount % 2 === 1) return true;

  let singleCount = 0;
  for (let k = 0; k < stripped.length; k += 1) {
    if (stripped[k] === "$" && !isEscapedChar(stripped, k)) {
      singleCount += 1;
    }
  }
  return singleCount % 2 === 1;
}

export interface DraftQuestionIssue {
  kind: "latex" | "readiness";
  location: string;
  message: string;
}

export function formatQuestionShortLabel(item: DraftQuestionItem): string {
  if (item.question_type === "essay") {
    const subCount =
      ((item.payload_json?.sub_questions as EssaySubQuestion[] | undefined)?.length ?? 0);
    return `Bài ${item.question_number}${subCount > 0 ? ` (${subCount} ý)` : ""}`;
  }
  return `P${item.part_label}·C${item.question_number}`;
}

export function getDraftQuestionIssues(item: DraftQuestionItem): DraftQuestionIssue[] {
  const issues: DraftQuestionIssue[] = [];
  const checkBlocks = (blocks: ContentBlock[] | undefined, location: string) => {
    for (const b of blocks ?? []) {
      if (b.type === "rich_text" && b.text && hasUnbalancedMathDelimiters(b.text)) {
        issues.push({
          kind: "latex",
          location,
          message: "Lệch hoặc thiếu dấu $ / $$ (cần đóng mở đủ cặp)",
        });
        break;
      }
    }
  };

  checkBlocks(item.stem_blocks, "Đề bài");

  const payload = item.payload_json ?? {};
  for (const opt of (payload.options as McqOption[] | undefined) ?? []) {
    checkBlocks(opt.blocks, `Đáp án ${opt.key}`);
  }
  for (const stmt of (payload.statements as TrueFalseStatement[] | undefined) ?? []) {
    checkBlocks(stmt.blocks, `Ý ${stmt.key})`);
    checkBlocks(stmt.explanation_blocks, `Giải thích ý ${stmt.key})`);
  }
  const subLetters = ["a", "b", "c", "d", "e", "f"];
  const subs = (payload.sub_questions as EssaySubQuestion[] | undefined) ?? [];
  subs.forEach((sub, idx) => {
    const label = sub.key?.trim() || subLetters[idx] || String(idx + 1);
    checkBlocks(sub.prompt_blocks, `Ý ${label})`);
    checkBlocks(sub.solution_blocks, `Lời giải ý ${label})`);
  });

  checkBlocks(item.solution_blocks, "Lời giải");

  const readiness = getDraftReadiness(item);
  if (!readiness.ok && readiness.hint) {
    issues.push({
      kind: "readiness",
      location: "Trạng thái câu",
      message: readiness.hint,
    });
  }

  return issues;
}

export function countLatexSyntaxIssues(items: DraftQuestionItem[]): number {
  let count = 0;
  for (const item of items) {
    if (getDraftQuestionIssues(item).some((issue) => issue.kind === "latex")) {
      count += 1;
    }
  }
  return count;
}

export function getNextQuestionNumberForType(
  items: DraftQuestionItem[],
  qType: QuestionType,
): number {
  const targetPart =
    qType === "mcq"
      ? "I"
      : qType === "true_false"
        ? "II"
        : qType === "short_answer"
          ? "III"
          : "IV";
  const samePart = items.filter((q) => q.part_label === targetPart);
  return samePart.reduce((max, q) => Math.max(max, q.question_number), 0) + 1;
}
