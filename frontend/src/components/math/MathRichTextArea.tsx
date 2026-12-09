import { useMemo, useRef, useState } from "react";
import { AlertTriangle, Eye, EyeOff, Sigma, Wand2 } from "lucide-react";
import {
  autoFixCommonLatex,
  insertLatexSnippet,
  QUICK_LATEX_ITEMS,
  validateLatexDraft,
} from "./latexCatalog";
import { LatexComposerModal } from "./LatexComposerModal";
import { MathText } from "./MathText";

interface MathRichTextAreaProps {
  value: string;
  onChange: (next: string) => void;
  rows?: number;
  placeholder?: string;
  label?: string;
  defaultShowPreview?: boolean;
  className?: string;
}

export function MathRichTextArea({
  value,
  onChange,
  rows = 3,
  placeholder = "Nhập nội dung văn bản + công thức toán ($...$)...",
  label,
  defaultShowPreview = false,
  className = "",
}: MathRichTextAreaProps) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [showPreview, setShowPreview] = useState(defaultShowPreview);
  const [modalOpen, setModalOpen] = useState(false);

  const diagnostics = useMemo(() => validateLatexDraft(value), [value]);
  const autoFixed = useMemo(() => autoFixCommonLatex(value), [value]);
  const canAutoFix = autoFixed !== value;

  function handleQuickInsert(snippet: string, displayMode?: boolean, rawText?: boolean) {
    const el = textareaRef.current;
    const selStart = el?.selectionStart ?? value.length;
    const selEnd = el?.selectionEnd ?? value.length;
    const res = insertLatexSnippet(value, selStart, selEnd, snippet, { displayMode, rawText });
    onChange(res.nextText);
    window.requestAnimationFrame(() => {
      const target = textareaRef.current;
      if (!target) return;
      target.focus();
      target.setSelectionRange(res.cursorStart, res.cursorEnd);
    });
  }

  return (
    <div className={`space-y-1.5 ${className}`}>
      {label && <label className="block text-xs font-medium text-slate-700">{label}</label>}

      {/* Compact Quick Math Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-1.5 rounded-t-lg border border-b-0 border-slate-300 bg-slate-50 px-2 py-1.5">
        <div className="flex flex-wrap items-center gap-1">
          {QUICK_LATEX_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => handleQuickInsert(item.snippet, item.displayMode, item.rawText)}
              title={item.hint || item.label}
              aria-label={`Chèn ${item.label}`}
              className="rounded border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5">
          {canAutoFix && (
            <button
              type="button"
              onClick={() => onChange(autoFixed)}
              className="inline-flex items-center gap-1 rounded border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-900 hover:bg-amber-100"
            >
              <Wand2 className="h-3 w-3" />
              Sửa nhanh
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowPreview((v) => !v)}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
          >
            {showPreview ? <EyeOff className="h-3 w-3" /> : <Eye className="h-3 w-3" />}
            {showPreview ? "Ẩn xem trước" : "Xem trước"}
          </button>
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1 rounded bg-indigo-600 px-2.5 py-0.5 text-[11px] font-semibold text-white hover:bg-indigo-700"
          >
            <Sigma className="h-3 w-3" />
            Trợ lý LaTeX
          </button>
        </div>
      </div>

      <textarea
        ref={textareaRef}
        rows={rows}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="-mt-1.5 block w-full rounded-b-lg border border-slate-300 bg-white p-2.5 font-mono text-xs leading-relaxed text-slate-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
      />

      {diagnostics.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs text-amber-900">
          <div className="flex items-center gap-1.5">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
            <span>{diagnostics[0].message}</span>
          </div>
          {canAutoFix && (
            <button
              type="button"
              onClick={() => onChange(autoFixed)}
              className="font-semibold text-amber-900 underline hover:text-amber-700"
            >
              Sửa lỗi thường gặp
            </button>
          )}
        </div>
      )}

      {showPreview && (
        <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-2.5">
          <div className="mb-1 text-[10px] font-bold tracking-wide text-slate-400 uppercase">
            Xem trước công thức
          </div>
          {value.trim() ? (
            <MathText text={value} className="text-sm" />
          ) : (
            <span className="text-xs text-slate-400 italic">Chưa có nội dung.</span>
          )}
        </div>
      )}

      <LatexComposerModal
        isOpen={modalOpen}
        initialValue={value}
        onApply={onChange}
        onClose={() => setModalOpen(false)}
      />
    </div>
  );
}
