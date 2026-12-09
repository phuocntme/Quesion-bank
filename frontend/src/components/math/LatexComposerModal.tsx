import { useEffect, useState } from "react";
import { Sigma, X } from "lucide-react";
import { LatexComposerPanel } from "./LatexComposerPanel";

interface LatexComposerModalProps {
  isOpen: boolean;
  initialValue: string;
  title?: string;
  onApply: (nextValue: string) => void;
  onClose: () => void;
}

export function LatexComposerModal({
  isOpen,
  initialValue,
  title = "Trợ lý viết công thức LaTeX trực quan",
  onApply,
  onClose,
}: LatexComposerModalProps) {
  const [draft, setDraft] = useState(initialValue);

  useEffect(() => {
    if (isOpen) {
      setDraft(initialValue);
    }
  }, [isOpen, initialValue]);

  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/55 p-4 backdrop-blur-[1px]"
    >
      <div className="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50/70 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sigma className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900">{title}</h3>
              <p className="text-xs text-slate-500">
                Chọn ký hiệu hoặc điền ô tạo công thức rồi bấm Áp dụng.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng trợ lý LaTeX"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-200/70 hover:text-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="overflow-y-auto p-5">
          <LatexComposerPanel
            value={draft}
            onChange={setDraft}
            compact
            showCopyButton
            onInsertAndClose={(finalValue) => {
              onApply(finalValue);
              onClose();
            }}
          />
        </div>
      </div>
    </div>
  );
}
