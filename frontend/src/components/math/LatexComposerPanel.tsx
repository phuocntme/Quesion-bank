import { useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Plus,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";
import {
  autoFixCommonLatex,
  insertLatexSnippet,
  LATEX_CATEGORIES,
  validateLatexDraft,
} from "./latexCatalog";
import { MathText } from "./MathText";

interface LatexComposerPanelProps {
  value: string;
  onChange: (next: string) => void;
  onInsertAndClose?: (finalValue: string) => void;
  primaryActionLabel?: string;
  placeholder?: string;
  showCopyButton?: boolean;
  compact?: boolean;
}

type ComposerMode = "palette" | "builder";
type BuilderKind = "fraction" | "calculus" | "system" | "oxyz";

export function LatexComposerPanel({
  value,
  onChange,
  onInsertAndClose,
  primaryActionLabel = "Áp dụng vào ô đang soạn",
  placeholder = "Nhập văn bản tiếng Việt kết hợp công thức Toán, ví dụ: Giải phương trình $\\frac{x-1}{2} = 3$.",
  showCopyButton = true,
  compact = false,
}: LatexComposerPanelProps) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [mode, setMode] = useState<ComposerMode>("palette");
  const [activeCatId, setActiveCatId] = useState<string>(LATEX_CATEGORIES[0].id);
  const [activeBuilder, setActiveBuilder] = useState<BuilderKind>("fraction");
  const [copied, setCopied] = useState(false);

  // Builder 1: Fraction
  const [fracNum, setFracNum] = useState("2x - 1");
  const [fracDen, setFracDen] = useState("x + 3");

  // Builder 2: Calculus (Integral / Limit)
  const [calcType, setCalcType] = useState<"integral" | "limit">("integral");
  const [calcLower, setCalcLower] = useState("0");
  const [calcUpper, setCalcUpper] = useState("1");
  const [calcExpr, setCalcExpr] = useState("x^2 + 1");
  const [calcVar, setCalcVar] = useState("x");

  // Builder 3: System of equations
  const [sysLines, setSysLines] = useState<string[]>(["x + y = 3", "2x - y = 0"]);

  // Builder 4: Oxyz Point / Vector
  const [oxyzKind, setOxyzKind] = useState<"point" | "vector">("point");
  const [oxyzName, setOxyzName] = useState("A");
  const [oxyzX, setOxyzX] = useState("1");
  const [oxyzY, setOxyzY] = useState("-2");
  const [oxyzZ, setOxyzZ] = useState("3");

  const activeCategory = useMemo(
    () => LATEX_CATEGORIES.find((c) => c.id === activeCatId) ?? LATEX_CATEGORIES[0],
    [activeCatId],
  );

  const diagnostics = useMemo(() => validateLatexDraft(value), [value]);
  const autoFixed = useMemo(() => autoFixCommonLatex(value), [value]);
  const hasAutoFixDiff = autoFixed !== value;

  const builtFormula = useMemo(() => {
    if (activeBuilder === "fraction") {
      return {
        tex: `\\frac{${fracNum || "a"}}{${fracDen || "b"}}`,
        displayMode: false,
      };
    }
    if (activeBuilder === "calculus") {
      const v = calcVar.trim() || "x";
      if (calcType === "integral") {
        return {
          tex: `\\int_{${calcLower || "a"}}^{${calcUpper || "b"}} (${calcExpr || "f(x)"}) \\, d${v}`,
          displayMode: false,
        };
      }
      return {
        tex: `\\lim_{${v} \\to ${calcLower || "0"}} ${calcExpr || "f(x)"}`,
        displayMode: false,
      };
    }
    if (activeBuilder === "system") {
      const cleanLines = sysLines.map((l) => l.trim()).filter(Boolean);
      const body = cleanLines.length > 0 ? cleanLines.join(" \\\\ ") : "x = 0 \\\\ y = 0";
      return {
        tex: `\\begin{cases} ${body} \\end{cases}`,
        displayMode: true,
      };
    }
    const label = oxyzName.trim() || (oxyzKind === "point" ? "A" : "u");
    const coords = `${oxyzX || "0"}; ${oxyzY || "0"}; ${oxyzZ || "0"}`;
    if (oxyzKind === "point") {
      return { tex: `${label}(${coords})`, displayMode: false };
    }
    return { tex: `\\vec{${label}} = (${coords})`, displayMode: false };
  }, [
    activeBuilder,
    fracNum,
    fracDen,
    calcType,
    calcLower,
    calcUpper,
    calcExpr,
    calcVar,
    sysLines,
    oxyzKind,
    oxyzName,
    oxyzX,
    oxyzY,
    oxyzZ,
  ]);

  function applySnippetAtCursor(
    snippet: string,
    options?: { displayMode?: boolean; rawText?: boolean; placeCursorAfterClosing?: boolean },
  ) {
    const el = textareaRef.current;
    const selStart = el?.selectionStart ?? value.length;
    const selEnd = el?.selectionEnd ?? value.length;
    const result = insertLatexSnippet(value, selStart, selEnd, snippet, options);
    onChange(result.nextText);
    window.requestAnimationFrame(() => {
      const target = textareaRef.current;
      if (!target) return;
      target.focus();
      target.setSelectionRange(result.cursorStart, result.cursorEnd);
    });
  }

  async function handleCopy() {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable in restricted headless contexts
    }
  }

  return (
    <div className="space-y-4">
      {/* Mode Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50/90 p-2">
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            aria-pressed={mode === "palette"}
            onClick={() => setMode("palette")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              mode === "palette"
                ? "bg-indigo-600 text-white shadow-xs"
                : "bg-white text-slate-600 ring-1 ring-slate-300 hover:bg-slate-100"
            }`}
          >
            Bảng phím ký hiệu (8 nhóm)
          </button>
          <button
            type="button"
            aria-pressed={mode === "builder"}
            onClick={() => setMode("builder")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              mode === "builder"
                ? "bg-indigo-600 text-white shadow-xs"
                : "bg-white text-slate-600 ring-1 ring-slate-300 hover:bg-slate-100"
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            Điền ô tạo công thức nhanh (Không cần nhớ mã)
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {hasAutoFixDiff && (
            <button
              type="button"
              onClick={() => onChange(autoFixed)}
              className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100"
            >
              <Wand2 className="h-3.5 w-3.5" />
              Sửa lỗi thường gặp (1 chạm)
            </button>
          )}
          {showCopyButton && (
            <button
              type="button"
              onClick={() => void handleCopy()}
              disabled={!value.trim()}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5 text-emerald-600" />
                  Đã chép
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" />
                  Sao chép
                </>
              )}
            </button>
          )}
        </div>
      </div>

      {/* Mode 1: Symbol Palette */}
      {mode === "palette" && (
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-3.5">
          <div className="flex flex-wrap gap-1.5">
            {LATEX_CATEGORIES.map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setActiveCatId(cat.id)}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                  activeCategory.id === cat.id
                    ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-300"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          <p className="text-xs text-slate-500">{activeCategory.description}</p>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
            {activeCategory.items.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() =>
                  applySnippetAtCursor(item.snippet, {
                    displayMode: item.displayMode,
                    rawText: item.rawText,
                  })
                }
                title={item.hint || item.snippet}
                className="flex flex-col items-center justify-center gap-1 rounded-xl border border-slate-200 bg-slate-50/70 px-2 py-2.5 text-center transition hover:border-indigo-300 hover:bg-indigo-50/60"
              >
                <div className="pointer-events-none text-sm text-slate-900">
                  <MathText text={`$${item.previewTex}$`} />
                </div>
                <span className="text-[11px] font-medium text-slate-600">{item.label}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Mode 2: Zero-code Form Builders */}
      {mode === "builder" && (
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap gap-1.5">
            {[
              { id: "fraction" as const, label: "Phân số (a/b)" },
              { id: "calculus" as const, label: "Tích phân & Giới hạn" },
              { id: "system" as const, label: "Hệ phương trình" },
              { id: "oxyz" as const, label: "Điểm & Vectơ Oxyz" },
            ].map((b) => (
              <button
                key={b.id}
                type="button"
                onClick={() => setActiveBuilder(b.id)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  activeBuilder === b.id
                    ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-300"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {b.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {/* Builder Form */}
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/60 p-3.5">
              {activeBuilder === "fraction" && (
                <>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Tử số</label>
                    <input
                      type="text"
                      value={fracNum}
                      onChange={(e) => setFracNum(e.target.value)}
                      placeholder="VD: 2x - 1"
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Mẫu số</label>
                    <input
                      type="text"
                      value={fracDen}
                      onChange={(e) => setFracDen(e.target.value)}
                      placeholder="VD: x + 3"
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs"
                    />
                  </div>
                </>
              )}

              {activeBuilder === "calculus" && (
                <>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => setCalcType("integral")}
                      className={`flex-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                        calcType === "integral"
                          ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                          : "border-slate-300 bg-white text-slate-700"
                      }`}
                    >
                      Tích phân
                    </button>
                    <button
                      type="button"
                      onClick={() => setCalcType("limit")}
                      className={`flex-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                        calcType === "limit"
                          ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                          : "border-slate-300 bg-white text-slate-700"
                      }`}
                    >
                      Giới hạn (lim)
                    </button>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        {calcType === "integral" ? "Cận dưới" : "Tiến tới"}
                      </label>
                      <input
                        type="text"
                        value={calcLower}
                        onChange={(e) => setCalcLower(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                      />
                    </div>
                    {calcType === "integral" ? (
                      <div>
                        <label className="mb-1 block text-xs font-medium text-slate-700">
                          Cận trên
                        </label>
                        <input
                          type="text"
                          value={calcUpper}
                          onChange={(e) => setCalcUpper(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                        />
                      </div>
                    ) : (
                      <div>
                        <label className="mb-1 block text-xs font-medium text-slate-700">Biến</label>
                        <input
                          type="text"
                          value={calcVar}
                          onChange={(e) => setCalcVar(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                        />
                      </div>
                    )}
                  </div>
                  <div className="grid grid-cols-4 gap-2">
                    <div className={calcType === "integral" ? "col-span-3" : "col-span-4"}>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Biểu thức hàm
                      </label>
                      <input
                        type="text"
                        value={calcExpr}
                        onChange={(e) => setCalcExpr(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                      />
                    </div>
                    {calcType === "integral" && (
                      <div>
                        <label className="mb-1 block text-xs font-medium text-slate-700">Biến</label>
                        <input
                          type="text"
                          value={calcVar}
                          onChange={(e) => setCalcVar(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                        />
                      </div>
                    )}
                  </div>
                </>
              )}

              {activeBuilder === "system" && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-slate-700">
                      Các dòng phương trình / bất phương trình
                    </span>
                    <button
                      type="button"
                      onClick={() => setSysLines((prev) => [...prev, ""])}
                      className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                    >
                      <Plus className="h-3 w-3" /> Thêm dòng
                    </button>
                  </div>
                  {sysLines.map((line, idx) => (
                    <div key={idx} className="flex items-center gap-1.5">
                      <input
                        type="text"
                        value={line}
                        onChange={(e) =>
                          setSysLines((prev) =>
                            prev.map((x, i) => (i === idx ? e.target.value : x)),
                          )
                        }
                        placeholder={`Dòng ${idx + 1}...`}
                        className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                      />
                      {sysLines.length > 1 && (
                        <button
                          type="button"
                          onClick={() =>
                            setSysLines((prev) => prev.filter((_, i) => i !== idx))
                          }
                          className="rounded p-1.5 text-red-500 hover:bg-red-50"
                          title="Xóa dòng"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {activeBuilder === "oxyz" && (
                <>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setOxyzKind("point");
                        if (oxyzName === "u") setOxyzName("A");
                      }}
                      className={`flex-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                        oxyzKind === "point"
                          ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                          : "border-slate-300 bg-white text-slate-700"
                      }`}
                    >
                      Điểm A(x; y; z)
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setOxyzKind("vector");
                        if (oxyzName === "A") setOxyzName("u");
                      }}
                      className={`flex-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                        oxyzKind === "vector"
                          ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                          : "border-slate-300 bg-white text-slate-700"
                      }`}
                    >
                      Vectơ u = (x; y; z)
                    </button>
                  </div>
                  <div className="grid grid-cols-4 gap-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">Tên</label>
                      <input
                        type="text"
                        value={oxyzName}
                        onChange={(e) => setOxyzName(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">x</label>
                      <input
                        type="text"
                        value={oxyzX}
                        onChange={(e) => setOxyzX(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">y</label>
                      <input
                        type="text"
                        value={oxyzY}
                        onChange={(e) => setOxyzY(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">z</label>
                      <input
                        type="text"
                        value={oxyzZ}
                        onChange={(e) => setOxyzZ(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 font-mono text-xs"
                      />
                    </div>
                  </div>
                </>
              )}
            </div>

            {/* Builder Preview & Insert */}
            <div className="flex flex-col justify-between rounded-xl border border-indigo-100 bg-indigo-50/40 p-3.5">
              <div>
                <div className="text-[11px] font-bold tracking-wide text-indigo-700 uppercase">
                  Xem trước công thức sẽ chèn
                </div>
                <div className="mt-2 flex min-h-20 items-center justify-center rounded-lg border border-white bg-white p-3 shadow-xs">
                  <MathText
                    text={
                      builtFormula.displayMode
                        ? `$$${builtFormula.tex}$$`
                        : `$${builtFormula.tex}$`
                    }
                    className="text-base"
                  />
                </div>
                <div className="mt-2 truncate rounded bg-white/80 px-2 py-1 font-mono text-[11px] text-slate-600">
                  {builtFormula.displayMode ? `$$${builtFormula.tex}$$` : `$${builtFormula.tex}$`}
                </div>
              </div>

              <button
                type="button"
                onClick={() =>
                  applySnippetAtCursor(builtFormula.tex, {
                    displayMode: builtFormula.displayMode,
                    placeCursorAfterClosing: true,
                  })
                }
                className="mt-3 w-full rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                Chèn công thức này vào vùng soạn thảo
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Editor + Live Preview */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="space-y-1.5">
          <label className="block text-xs font-semibold text-slate-700">
            Nội dung văn bản + LaTeX (đặt công thức giữa cặp dấu $ ... $)
          </label>
          <textarea
            ref={textareaRef}
            rows={compact ? 5 : 7}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder={placeholder}
            className="w-full rounded-xl border border-slate-300 bg-white p-3 font-mono text-xs leading-relaxed text-slate-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-700">
              Xem trước hiển thị như bản in
            </span>
            {value.trim() && diagnostics.length === 0 && (
              <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Cú pháp hợp lệ
              </span>
            )}
          </div>
          <div className="min-h-[120px] rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
            {value.trim() ? (
              <MathText text={value} className="text-sm" />
            ) : (
              <p className="text-xs text-slate-400 italic">
                Công thức sẽ hiện đẹp như sách giáo khoa tại đây ngay khi bạn gõ hoặc bấm phím ký hiệu...
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Syntax Checker */}
      {diagnostics.length > 0 && (
        <div className="space-y-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5">
          {diagnostics.map((d) => (
            <div key={d.code} className="flex items-center gap-2 text-xs text-amber-900">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
              <span>{d.message}</span>
            </div>
          ))}
        </div>
      )}

      {onInsertAndClose && (
        <div className="flex justify-end border-t border-slate-200 pt-3">
          <button
            type="button"
            onClick={() => onInsertAndClose(value)}
            className="rounded-xl bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            {primaryActionLabel}
          </button>
        </div>
      )}
    </div>
  );
}
