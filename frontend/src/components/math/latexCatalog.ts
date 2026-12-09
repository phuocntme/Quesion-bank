export interface LatexSnippetItem {
  id: string;
  label: string;
  previewTex: string;
  snippet: string;
  displayMode?: boolean;
  rawText?: boolean;
  hint?: string;
}

export interface LatexCategory {
  id: string;
  label: string;
  description: string;
  items: LatexSnippetItem[];
}

export interface LatexDiagnostic {
  severity: "error" | "warning";
  code: string;
  message: string;
}

export interface InsertLatexResult {
  nextText: string;
  cursorStart: number;
  cursorEnd: number;
}

export const QUICK_LATEX_ITEMS: LatexSnippetItem[] = [
  {
    id: "q-frac",
    label: "Phân số",
    previewTex: String.raw`\frac{a}{b}`,
    snippet: String.raw`\frac{|}{}`,
    hint: "Chèn phân số a/b",
  },
  {
    id: "q-sqrt",
    label: "Căn bậc 2",
    previewTex: String.raw`\sqrt{x}`,
    snippet: String.raw`\sqrt{|}`,
    hint: "Chèn căn thức bậc hai",
  },
  {
    id: "q-pow",
    label: "Lũy thừa",
    previewTex: String.raw`x^{n}`,
    snippet: String.raw`^{|}`,
    hint: "Viết số mũ / lũy thừa",
  },
  {
    id: "q-sub",
    label: "Chỉ số dưới",
    previewTex: String.raw`u_{n}`,
    snippet: String.raw`_{|}`,
    hint: "Viết chỉ số dưới (dãy số, điểm)",
  },
  {
    id: "q-int",
    label: "Tích phân",
    previewTex: String.raw`\int_{a}^{b}`,
    snippet: String.raw`\int_{|}^{}  \, dx`,
    hint: "Chèn tích phân có cận",
  },
  {
    id: "q-cases",
    label: "Hệ PT",
    previewTex: String.raw`\begin{cases} a \\ b \end{cases}`,
    snippet: String.raw`\begin{cases} | \\  \end{cases}`,
    displayMode: true,
    hint: "Chèn hệ phương trình dấu ngoặc nhọn",
  },
  {
    id: "q-vec",
    label: "Vectơ",
    previewTex: String.raw`\overrightarrow{AB}`,
    snippet: String.raw`\overrightarrow{|}`,
    hint: "Chèn ký hiệu vectơ trên đoạn thẳng",
  },
  {
    id: "q-wrap",
    label: "Vùng toán $",
    previewTex: String.raw`\$x\$`,
    snippet: String.raw`$| $`,
    rawText: true,
    hint: "Tạo cặp dấu $ ... $ để gõ công thức toán",
  },
];

export const LATEX_CATEGORIES: LatexCategory[] = [
  {
    id: "basic",
    label: "Phân số & Căn",
    description: "Các phép toán cơ bản, căn thức, lũy thừa, trị tuyệt đối.",
    items: [
      { id: "b-frac", label: "Phân số", previewTex: String.raw`\frac{a}{b}`, snippet: String.raw`\frac{|}{}` },
      { id: "b-sqrt", label: "Căn bậc 2", previewTex: String.raw`\sqrt{x}`, snippet: String.raw`\sqrt{|}` },
      { id: "b-sqrtn", label: "Căn bậc n", previewTex: String.raw`\sqrt[n]{x}`, snippet: String.raw`\sqrt[n]{|}` },
      { id: "b-pow", label: "Số mũ", previewTex: String.raw`x^{2}`, snippet: String.raw`x^{|}` },
      { id: "b-sub", label: "Chỉ số", previewTex: String.raw`x_{1}`, snippet: String.raw`x_{|}` },
      { id: "b-abs", label: "Trị tuyệt đối", previewTex: String.raw`|x|`, snippet: String.raw`\left| | \right|` },
      { id: "b-pm", label: "Cộng trừ", previewTex: String.raw`\pm`, snippet: String.raw`\pm |` },
      { id: "b-cdot", label: "Dấu nhân chấm", previewTex: String.raw`a \cdot b`, snippet: String.raw`\cdot |` },
      { id: "b-times", label: "Dấu nhân ×", previewTex: String.raw`a \times b`, snippet: String.raw`\times |` },
    ],
  },
  {
    id: "calculus",
    label: "Giải tích",
    description: "Giới hạn, đạo hàm, nguyên hàm, tích phân và vô cực.",
    items: [
      { id: "c-lim", label: "Giới hạn", previewTex: String.raw`\lim_{x \to 0}`, snippet: String.raw`\lim_{x \to |}` },
      { id: "c-int", label: "Tích phân", previewTex: String.raw`\int_a^b f(x)\,dx`, snippet: String.raw`\int_{|}^{}  \, dx` },
      { id: "c-int0", label: "Nguyên hàm", previewTex: String.raw`\int f(x)\,dx`, snippet: String.raw`\int | \, dx` },
      { id: "c-bar", label: "Thế cận", previewTex: String.raw`\left. F(x) \right|_a^b`, snippet: String.raw`\left. | \right|_{a}^{b}` },
      { id: "c-deriv", label: "Đạo hàm", previewTex: String.raw`f'(x)`, snippet: String.raw`f'(|)` },
      { id: "c-sum", label: "Tổng Sigma", previewTex: String.raw`\sum_{k=1}^n`, snippet: String.raw`\sum_{k=1}^{n} |` },
      { id: "c-pinf", label: "Dương vô cực", previewTex: String.raw`+\infty`, snippet: String.raw`+\infty|` },
      { id: "c-minf", label: "Âm vô cực", previewTex: String.raw`-\infty`, snippet: String.raw`-\infty|` },
    ],
  },
  {
    id: "trig_log",
    label: "Lượng giác & Log",
    description: "Hàm lượng giác, logarit và số e, pi.",
    items: [
      { id: "t-sin", label: "sin", previewTex: String.raw`\sin x`, snippet: String.raw`\sin |` },
      { id: "t-cos", label: "cos", previewTex: String.raw`\cos x`, snippet: String.raw`\cos |` },
      { id: "t-tan", label: "tan", previewTex: String.raw`\tan x`, snippet: String.raw`\tan |` },
      { id: "t-cot", label: "cot", previewTex: String.raw`\cot x`, snippet: String.raw`\cot |` },
      { id: "t-log", label: "Log cơ số a", previewTex: String.raw`\log_{a} b`, snippet: String.raw`\log_{|}{}` },
      { id: "t-ln", label: "Log tự nhiên", previewTex: String.raw`\ln x`, snippet: String.raw`\ln |` },
      { id: "t-exp", label: "Hàm mũ e", previewTex: String.raw`e^{x}`, snippet: String.raw`e^{|}` },
      { id: "t-pi", label: "Số Pi", previewTex: String.raw`\pi`, snippet: String.raw`\pi|` },
    ],
  },
  {
    id: "sets",
    label: "Tập hợp & BĐT",
    description: "Ký hiệu tập hợp, quan hệ so sánh và suy luận logic.",
    items: [
      { id: "s-in", label: "Thuộc", previewTex: String.raw`\in`, snippet: String.raw`\in |` },
      { id: "s-notin", label: "Không thuộc", previewTex: String.raw`\notin`, snippet: String.raw`\notin |` },
      { id: "s-sub", label: "Tập con", previewTex: String.raw`\subset`, snippet: String.raw`\subset |` },
      { id: "s-cup", label: "Hợp", previewTex: String.raw`\cup`, snippet: String.raw`\cup |` },
      { id: "s-cap", label: "Giao", previewTex: String.raw`\cap`, snippet: String.raw`\cap |` },
      { id: "s-empty", label: "Tập rỗng", previewTex: String.raw`\varnothing`, snippet: String.raw`\varnothing|` },
      { id: "s-R", label: "Số thực R", previewTex: String.raw`\mathbb{R}`, snippet: String.raw`\mathbb{R}|` },
      { id: "s-le", label: "Nhỏ hơn bằng", previewTex: String.raw`\le`, snippet: String.raw`\le |` },
      { id: "s-ge", label: "Lớn hơn bằng", previewTex: String.raw`\ge`, snippet: String.raw`\ge |` },
      { id: "s-ne", label: "Khác", previewTex: String.raw`\ne`, snippet: String.raw`\ne |` },
      { id: "s-iff", label: "Tương đương", previewTex: String.raw`\Leftrightarrow`, snippet: String.raw`\Leftrightarrow |` },
      { id: "s-imp", label: "Suy ra", previewTex: String.raw`\Rightarrow`, snippet: String.raw`\Rightarrow |` },
      { id: "s-forall", label: "Với mọi", previewTex: String.raw`\forall`, snippet: String.raw`\forall |` },
      { id: "s-exists", label: "Tồn tại", previewTex: String.raw`\exists`, snippet: String.raw`\exists |` },
    ],
  },
  {
    id: "geometry",
    label: "Hình học & Oxyz",
    description: "Vectơ, góc, vuông góc, song song và độ.",
    items: [
      { id: "g-vecAB", label: "Vectơ AB", previewTex: String.raw`\overrightarrow{AB}`, snippet: String.raw`\overrightarrow{|}` },
      { id: "g-vecu", label: "Tọa độ vectơ", previewTex: String.raw`\vec{u}=(a;b;c)`, snippet: String.raw`\vec{u} = (|; ; )` },
      { id: "g-angle", label: "Góc ABC", previewTex: String.raw`\widehat{ABC}`, snippet: String.raw`\widehat{|}` },
      { id: "g-perp", label: "Vuông góc", previewTex: String.raw`\perp`, snippet: String.raw`\perp |` },
      { id: "g-para", label: "Song song", previewTex: String.raw`\parallel`, snippet: String.raw`\parallel |` },
      { id: "g-tri", label: "Tam giác", previewTex: String.raw`\triangle ABC`, snippet: String.raw`\triangle |` },
      { id: "g-deg", label: "Độ", previewTex: String.raw`60^\circ`, snippet: String.raw`^\circ|` },
      { id: "g-alpha", label: "Góc alpha", previewTex: String.raw`\alpha`, snippet: String.raw`\alpha|` },
      { id: "g-beta", label: "Góc beta", previewTex: String.raw`\beta`, snippet: String.raw`\beta|` },
    ],
  },
  {
    id: "systems",
    label: "Hệ PT & Ngoặc",
    description: "Hệ phương trình, dấu ngoặc co giãn theo phân số và ma trận.",
    items: [
      {
        id: "y-cases",
        label: "Hệ 2 dòng",
        previewTex: String.raw`\begin{cases} x=1 \\ y=2 \end{cases}`,
        snippet: String.raw`\begin{cases} | \\  \end{cases}`,
        displayMode: true,
      },
      { id: "y-paren", label: "Ngoặc tròn lớn", previewTex: String.raw`\left( \frac{a}{b} \right)`, snippet: String.raw`\left( | \right)` },
      { id: "y-brack", label: "Ngoặc vuông lớn", previewTex: String.raw`\left[ a; b \right]`, snippet: String.raw`\left[ | \right]` },
      { id: "y-brace", label: "Ngoặc nhọn tập", previewTex: String.raw`\left\{ 1; 2 \right\}`, snippet: String.raw`\left\{ | \right\}` },
      {
        id: "y-mat",
        label: "Ma trận 2x2",
        previewTex: String.raw`\begin{bmatrix} a & b \\ c & d \end{bmatrix}`,
        snippet: String.raw`\begin{bmatrix} | &  \\  &  \end{bmatrix}`,
        displayMode: true,
      },
    ],
  },
  {
    id: "prob_stats",
    label: "Xác suất & TK",
    description: "Tổ hợp, chỉnh hợp, xác suất, trung bình và độ lệch chuẩn.",
    items: [
      { id: "p-comb", label: "Tổ hợp C", previewTex: String.raw`C_{n}^{k}`, snippet: String.raw`C_{n}^{k}|` },
      { id: "p-perm", label: "Chỉnh hợp A", previewTex: String.raw`A_{n}^{k}`, snippet: String.raw`A_{n}^{k}|` },
      { id: "p-prob", label: "Xác suất P(A)", previewTex: String.raw`P(A)`, snippet: String.raw`P(|)` },
      { id: "p-mean", label: "Trung bình", previewTex: String.raw`\overline{x}`, snippet: String.raw`\overline{x}|` },
      { id: "p-sigma", label: "Độ lệch chuẩn", previewTex: String.raw`\sigma`, snippet: String.raw`\sigma|` },
      { id: "p-var", label: "Phương sai", previewTex: String.raw`s^{2}`, snippet: String.raw`s^{2}|` },
      { id: "p-fact", label: "Giai thừa", previewTex: String.raw`n!`, snippet: String.raw`n!|` },
    ],
  },
  {
    id: "templates",
    label: "Mẫu câu nhanh",
    description: "Chèn nhanh khung câu hỏi Toán THPT hoàn chỉnh rồi sửa số.",
    items: [
      {
        id: "tpl-cubic",
        label: "Hàm bậc ba",
        previewTex: String.raw`y = x^3 - 3x^2 + 2`,
        snippet: String.raw`Cho hàm số $y = x^3 - 3x^2 + 2$. |`,
        rawText: true,
      },
      {
        id: "tpl-int",
        label: "Bài tích phân",
        previewTex: String.raw`I = \int_0^1 f(x)\,dx`,
        snippet: String.raw`Tính tích phân $I = \int_{0}^{1} (|) \, dx$.`,
        rawText: true,
      },
      {
        id: "tpl-oxyz",
        label: "Mặt phẳng Oxyz",
        previewTex: String.raw`(P): 2x-y+2z-3=0`,
        snippet: String.raw`Trong không gian $Oxyz$, cho mặt phẳng $(P): 2x - y + 2z - 3 = 0$. |`,
        rawText: true,
      },
      {
        id: "tpl-sys",
        label: "Hệ phương trình",
        previewTex: String.raw`\begin{cases} x+y=3 \\ 2x-y=0 \end{cases}`,
        snippet: String.raw`Giải hệ phương trình $$\begin{cases} x + y = 3 \\ 2x - y = 0 \end{cases}$$|`,
        rawText: true,
      },
    ],
  },
];

type MathDelimMode = "inline_dollar" | "display_dollar" | "inline_paren" | "display_bracket" | null;

export function isCursorInsideMath(text: string, pos: number): boolean {
  const limit = Math.max(0, Math.min(pos, text.length));
  let mode: MathDelimMode = null;
  let i = 0;

  while (i < limit) {
    const ch = text[i];
    if (ch === "\\" && i + 1 < text.length) {
      const next = text[i + 1];
      if (next === "\\" || next === "$" || next === "{" || next === "}") {
        i += 2;
        continue;
      }
      if (mode === null && next === "(") {
        mode = "inline_paren";
        i += 2;
        continue;
      }
      if (mode === null && next === "[") {
        mode = "display_bracket";
        i += 2;
        continue;
      }
      if (mode === "inline_paren" && next === ")") {
        mode = null;
        i += 2;
        continue;
      }
      if (mode === "display_bracket" && next === "]") {
        mode = null;
        i += 2;
        continue;
      }
      i += 2;
      continue;
    }

    if (ch === "$") {
      const isDouble = i + 1 < text.length && text[i + 1] === "$";
      if (mode === null) {
        if (isDouble) {
          mode = "display_dollar";
          i += 2;
        } else {
          mode = "inline_dollar";
          i += 1;
        }
        continue;
      }
      if (mode === "display_dollar" && isDouble) {
        mode = null;
        i += 2;
        continue;
      }
      if (mode === "inline_dollar") {
        mode = null;
        i += 1;
        continue;
      }
    }

    i += 1;
  }

  return mode !== null;
}

const HAS_UNWRAPPED_MATH_RE =
  /<=|>=|!=|->|\+-|\\(?:frac|sqrt|int|lim|sum|vec|overrightarrow|begin|le|ge|ne|cdot|times|pm|infty)\b/;

export function insertLatexSnippet(
  text: string,
  selStart: number,
  selEnd: number,
  snippet: string,
  options?: { displayMode?: boolean; rawText?: boolean; placeCursorAfterClosing?: boolean },
): InsertLatexResult {
  const start = Math.max(0, Math.min(selStart, text.length));
  const end = Math.max(start, Math.min(selEnd, text.length));
  const selected = text.slice(start, end);

  const markerIdx = snippet.indexOf("|");
  let core = snippet;
  let coreCursorOffset = snippet.length;

  if (markerIdx !== -1) {
    core = snippet.slice(0, markerIdx) + selected + snippet.slice(markerIdx + 1);
    coreCursorOffset = markerIdx + selected.length;
  } else if (selected) {
    core = `${snippet}${selected}`;
    coreCursorOffset = core.length;
  }

  const alreadyMath =
    Boolean(options?.rawText) ||
    core.trimStart().startsWith("$") ||
    isCursorInsideMath(text, start);

  let inserted = core;
  let cursorOffset = coreCursorOffset;

  if (!alreadyMath) {
    const delim = options?.displayMode ? "$$" : "$";
    inserted = `${delim}${core}${delim}`;
    cursorOffset = options?.placeCursorAfterClosing
      ? inserted.length
      : delim.length + coreCursorOffset;
  }

  const nextText = text.slice(0, start) + inserted + text.slice(end);
  const nextCursor = start + cursorOffset;
  return {
    nextText,
    cursorStart: nextCursor,
    cursorEnd: nextCursor,
  };
}

export function validateLatexDraft(text: string): LatexDiagnostic[] {
  if (!text.trim()) return [];
  const diagnostics: LatexDiagnostic[] = [];

  let singleDollars = 0;
  let doubleDollars = 0;
  let braceDepth = 0;
  let braceUnbalanced = false;

  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (ch === "\\" && i + 1 < text.length) {
      i += 2;
      continue;
    }
    if (ch === "$") {
      if (i + 1 < text.length && text[i + 1] === "$") {
        doubleDollars += 1;
        i += 2;
      } else {
        singleDollars += 1;
        i += 1;
      }
      continue;
    }
    if (ch === "{") {
      braceDepth += 1;
    } else if (ch === "}") {
      braceDepth -= 1;
      if (braceDepth < 0) {
        braceUnbalanced = true;
      }
    }
    i += 1;
  }

  if (doubleDollars % 2 !== 0) {
    diagnostics.push({
      severity: "error",
      code: "unclosed_double_dollar",
      message: "Thiếu dấu $$ đóng công thức khối (số cặp $$ đang bị lẻ).",
    });
  }

  if (singleDollars % 2 !== 0) {
    diagnostics.push({
      severity: "error",
      code: "unclosed_dollar",
      message: "Thiếu dấu $ đóng công thức (số dấu $ đang bị lẻ).",
    });
  }

  if (braceUnbalanced || braceDepth !== 0) {
    diagnostics.push({
      severity: "error",
      code: "unbalanced_braces",
      message: "Ngoặc nhọn { } chưa đóng mở đủ cặp.",
    });
  }

  const leftMatches = text.match(/\\left(?![a-zA-Z])/g) ?? [];
  const rightMatches = text.match(/\\right(?![a-zA-Z])/g) ?? [];
  if (leftMatches.length !== rightMatches.length) {
    diagnostics.push({
      severity: "warning",
      code: "left_right_mismatch",
      message: "Lệnh \\left và \\right chưa khớp số lượng.",
    });
  }

  const envStack: string[] = [];
  let envMismatch = false;
  const envRegex = /\\(begin|end)\{([a-zA-Z0-9*]+)\}/g;
  let match: RegExpExecArray | null = envRegex.exec(text);
  while (match !== null) {
    const kind = match[1];
    const envName = match[2];
    if (kind === "begin") {
      envStack.push(envName);
    } else {
      const top = envStack.pop();
      if (top !== envName) {
        envMismatch = true;
        break;
      }
    }
    match = envRegex.exec(text);
  }
  if (envMismatch || envStack.length > 0) {
    diagnostics.push({
      severity: "error",
      code: "env_mismatch",
      message: "Khối \\begin{...} chưa được đóng đúng bằng \\end{...}.",
    });
  }

  if (singleDollars === 0 && doubleDollars === 0 && HAS_UNWRAPPED_MATH_RE.test(text)) {
    diagnostics.push({
      severity: "warning",
      code: "unwrapped_math",
      message:
        "Có ký hiệu toán chưa nằm trong cặp dấu $ ... $ (bấm 'Sửa nhanh' hoặc bọc trong $ để hiển thị đẹp).",
    });
  }

  return diagnostics;
}

function fixMathChunk(chunk: string): string {
  return chunk
    .replace(/<=\s*/g, "\\le ")
    .replace(/>=\s*/g, "\\ge ")
    .replace(/!=\s*/g, "\\ne ")
    .replace(/->\s*/g, "\\to ")
    .replace(/\+-\s*/g, "\\pm ");
}

function fixUnwrappedText(raw: string): string {
  return raw
    .replace(/<=/g, "$\\le$")
    .replace(/>=/g, "$\\ge$")
    .replace(/!=/g, "$\\ne$")
    .replace(/->/g, "$\\to$")
    .replace(/\+-/g, "$\\pm$");
}

export function autoFixCommonLatex(text: string): string {
  if (!text) return text;

  let foundMathChunk = false;
  let closedTrailingUnclosed = false;
  let result = "";
  let i = 0;
  while (i < text.length) {
    if (text[i] === "\\" && i + 1 < text.length) {
      const next = text[i + 1];
      if (next === "(" || next === "[") {
        const closeDelim = next === "(" ? "\\)" : "\\]";
        const closeIdx = text.indexOf(closeDelim, i + 2);
        if (closeIdx !== -1) {
          foundMathChunk = true;
          const inner = text.slice(i + 2, closeIdx);
          result += `${text.slice(i, i + 2)}${fixMathChunk(inner)}${closeDelim}`;
          i = closeIdx + 2;
          continue;
        }
      }
      result += text.slice(i, i + 2);
      i += 2;
      continue;
    }

    if (text[i] === "$") {
      const isDouble = i + 1 < text.length && text[i + 1] === "$";
      const delim = isDouble ? "$$" : "$";
      const startInner = i + delim.length;
      let searchFrom = startInner;
      let closeIdx = -1;
      while (searchFrom < text.length) {
        const found = text.indexOf(delim, searchFrom);
        if (found === -1) break;
        let backslashes = 0;
        let j = found - 1;
        while (j >= 0 && text[j] === "\\") {
          backslashes += 1;
          j -= 1;
        }
        if (backslashes % 2 === 0) {
          closeIdx = found;
          break;
        }
        searchFrom = found + 1;
      }

      if (closeIdx !== -1) {
        foundMathChunk = true;
        const inner = text.slice(startInner, closeIdx);
        result += `${delim}${fixMathChunk(inner)}${delim}`;
        i = closeIdx + delim.length;
        continue;
      }

      if (!isDouble) {
        const tail = text.slice(startInner);
        if (!tail.includes("$$")) {
          foundMathChunk = true;
          closedTrailingUnclosed = true;
          result += `$${fixMathChunk(tail).trimEnd()}$`;
          break;
        }
      }
    }

    result += text[i];
    i += 1;
  }

  return foundMathChunk || closedTrailingUnclosed ? result : fixUnwrappedText(text);
}
