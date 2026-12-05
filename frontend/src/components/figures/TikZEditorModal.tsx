import { useEffect, useState } from "react";
import { AlertCircle, Code2, Loader2, Play, Save, X } from "lucide-react";
import {
  useCreateVectorAsset,
  usePreviewTikz,
  useTikzTemplates,
  useUpdateVectorAsset,
} from "../../api/hooks";
import type { VectorAsset } from "../../api/types";

interface TikZEditorModalProps {
  open: boolean;
  initialAssetId?: string | null;
  initialKind?: "tikz" | "svg";
  initialCode?: string;
  initialCaption?: string;
  initialWidthCm?: number | null;
  onSave: (asset: VectorAsset) => void;
  onClose: () => void;
}

const DEFAULT_TIKZ_SAMPLE = String.raw`\begin{tikzpicture}[scale=1]
  \draw[->] (-2,0) -- (2.5,0) node[right] {$x$};
  \draw[->] (0,-1.5) -- (0,2.5) node[above] {$y$};
  \draw[thick,blue] (-1.5,-1) -- (2,2);
\end{tikzpicture}`;

const DEFAULT_SVG_SAMPLE = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140">
  <rect x="20" y="20" width="200" height="100" fill="none" stroke="#1E3A8A" stroke-width="2" />
  <circle cx="120" cy="70" r="32" fill="none" stroke="#C62828" stroke-width="2" />
</svg>`;

export function TikZEditorModal({
  open,
  initialAssetId = null,
  initialKind = "tikz",
  initialCode,
  initialCaption = "",
  initialWidthCm = null,
  onSave,
  onClose,
}: TikZEditorModalProps) {
  const { data: templates = [] } = useTikzTemplates();
  const previewTikz = usePreviewTikz();
  const createVector = useCreateVectorAsset();
  const updateVector = useUpdateVectorAsset();

  const [kind, setKind] = useState<"tikz" | "svg">(initialKind);
  const [sourceCode, setSourceCode] = useState(
    initialCode ?? (initialKind === "svg" ? DEFAULT_SVG_SAMPLE : DEFAULT_TIKZ_SAMPLE),
  );
  const [caption, setCaption] = useState(initialCaption);
  const [widthCm, setWidthCm] = useState(initialWidthCm != null ? String(initialWidthCm) : "7");
  const [selectedTemplate, setSelectedTemplate] = useState("");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [logText, setLogText] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setKind(initialKind);
    setSourceCode(
      initialCode && initialCode.trim()
        ? initialCode
        : initialKind === "svg"
          ? DEFAULT_SVG_SAMPLE
          : DEFAULT_TIKZ_SAMPLE,
    );
    setCaption(initialCaption);
    setWidthCm(initialWidthCm != null ? String(initialWidthCm) : "7");
    setSelectedTemplate("");
    setPreviewUrl(null);
    setLogText(null);
    setErrorMsg(null);
  }, [open, initialKind, initialCode, initialCaption, initialWidthCm]);

  useEffect(() => {
    return () => {
      if (blobUrl) {
        URL.revokeObjectURL(blobUrl);
      }
    };
  }, [blobUrl]);

  if (!open) return null;

  function setBlobPreview(svgContent: string) {
    if (blobUrl) {
      URL.revokeObjectURL(blobUrl);
    }
    const nextBlob = URL.createObjectURL(new Blob([svgContent], { type: "image/svg+xml" }));
    setBlobUrl(nextBlob);
    setPreviewUrl(nextBlob);
  }

  function handleSwitchKind(nextKind: "tikz" | "svg") {
    setKind(nextKind);
    setErrorMsg(null);
    setLogText(null);
    setPreviewUrl(null);
    if (!sourceCode.trim() || sourceCode === DEFAULT_TIKZ_SAMPLE || sourceCode === DEFAULT_SVG_SAMPLE) {
      setSourceCode(nextKind === "svg" ? DEFAULT_SVG_SAMPLE : DEFAULT_TIKZ_SAMPLE);
    }
  }

  function handleSelectTemplate(code: string) {
    setSelectedTemplate(code);
    const tpl = templates.find((t) => t.code === code);
    if (tpl) {
      setKind("tikz");
      setSourceCode(tpl.source_code);
      setErrorMsg(null);
      setLogText(null);
      setPreviewUrl(null);
    }
  }

  async function handlePreview() {
    setErrorMsg(null);
    setLogText(null);
    if (!sourceCode.trim()) {
      setErrorMsg("Vui lòng nhập mã TikZ hoặc SVG trước khi xem trước.");
      return;
    }

    if (kind === "svg") {
      setBlobPreview(sourceCode);
      return;
    }

    try {
      const res = await previewTikz.mutateAsync({ source_code: sourceCode });
      if (!res.success) {
        setPreviewUrl(null);
        setErrorMsg(res.error_message || "Biên dịch TikZ thất bại.");
        setLogText(res.log_text || null);
        return;
      }
      if (res.svg_url) {
        setPreviewUrl(res.svg_url);
      } else if (res.svg_content) {
        setBlobPreview(res.svg_content);
      }
      setLogText(res.log_text || null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể biên dịch Preview TikZ.");
    }
  }

  async function handleSave() {
    setErrorMsg(null);
    if (!sourceCode.trim()) {
      setErrorMsg("Nội dung mã nguồn vector không được để trống.");
      return;
    }
    const parsedWidth = widthCm.trim() ? Number(widthCm) : null;
    if (parsedWidth !== null && (!(parsedWidth > 0) || parsedWidth > 30)) {
      setErrorMsg("Chiều rộng (cm) phải nằm trong khoảng 0 đến 30 cm.");
      return;
    }

    try {
      let saved: VectorAsset;
      if (initialAssetId && kind === initialKind) {
        saved = await updateVector.mutateAsync({
          id: initialAssetId,
          source_code: sourceCode,
          width_cm: parsedWidth,
          caption: caption.trim() || null,
        });
      } else {
        saved = await createVector.mutateAsync({
          kind,
          source_code: sourceCode,
          width_cm: parsedWidth,
          caption: caption.trim() || null,
        });
      }
      onSave(saved);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu hình vector thất bại.");
    }
  }

  const isSaving = createVector.isPending || updateVector.isPending;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tikz-editor-title"
    >
      <div className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Code2 className="h-5 w-5 text-blue-600" />
            <h3 id="tikz-editor-title" className="text-base font-bold text-slate-900">
              Trình soạn hình vector TikZ / SVG
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid flex-1 grid-cols-1 gap-5 overflow-y-auto p-5 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => handleSwitchKind("tikz")}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                    kind === "tikz"
                      ? "bg-blue-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  TikZ (3D / 2D)
                </button>
                <button
                  type="button"
                  onClick={() => handleSwitchKind("svg")}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                    kind === "svg"
                      ? "bg-blue-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  SVG trực tiếp
                </button>
              </div>

              {templates.length > 0 && (
                <select
                  value={selectedTemplate}
                  onChange={(e) => handleSelectTemplate(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="">— Chọn mẫu TikZ 3D có sẵn —</option>
                  {templates.map((t) => (
                    <option key={t.code} value={t.code}>
                      {t.name}
                    </option>
                  ))}
                </select>
              )}
            </div>

            {selectedTemplate && (
              <p className="rounded bg-blue-50 px-3 py-1.5 text-xs text-blue-800">
                {templates.find((t) => t.code === selectedTemplate)?.description}
              </p>
            )}

            <textarea
              rows={12}
              value={sourceCode}
              onChange={(e) => setSourceCode(e.target.value)}
              placeholder={
                kind === "tikz"
                  ? "Nhập mã \\begin{tikzpicture}...\\end{tikzpicture}"
                  : "Nhập mã <svg>...</svg>"
              }
              className="w-full rounded-lg border border-slate-300 bg-slate-50 p-3 font-mono text-xs focus:border-blue-500 focus:bg-white focus:outline-none"
            />

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Chiều rộng in (cm)
                </label>
                <input
                  type="number"
                  step="0.5"
                  min={0.5}
                  max={30}
                  value={widthCm}
                  onChange={(e) => setWidthCm(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Chú thích hình (tùy chọn)
                </label>
                <input
                  type="text"
                  value={caption}
                  onChange={(e) => setCaption(e.target.value)}
                  placeholder="VD: Hình chóp S.ABCD"
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void handlePreview()}
                disabled={previewTikz.isPending}
                className="inline-flex items-center gap-1.5 rounded-lg border border-blue-600 bg-blue-50 px-3.5 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-100 disabled:opacity-50"
              >
                {previewTikz.isPending ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
                {previewTikz.isPending ? "Đang biên dịch..." : "Biên dịch Preview"}
              </button>
            </div>
          </div>

          <div className="flex flex-col space-y-3 lg:col-span-5">
            <div className="text-xs font-semibold tracking-wide text-slate-600 uppercase">
              Xem trước SVG
            </div>
            <div className="flex min-h-56 flex-1 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 p-3">
              {previewUrl ? (
                <img
                  src={previewUrl}
                  alt={caption || "Preview hình vector"}
                  className="max-h-72 max-w-full rounded bg-white object-contain p-1 shadow-xs"
                />
              ) : (
                <p className="text-center text-xs text-slate-400">
                  Bấm <strong>Biên dịch Preview</strong> để kiểm tra hiển thị vector.
                </p>
              )}
            </div>

            {errorMsg && (
              <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{errorMsg}</span>
              </div>
            )}

            {logText && (
              <div className="space-y-1">
                <div className="text-[11px] font-semibold text-slate-500 uppercase">
                  Nhật ký biên dịch LaTeX
                </div>
                <pre className="max-h-40 overflow-auto rounded-lg border border-slate-200 bg-slate-900 p-2.5 font-mono text-[11px] text-slate-100">
                  {logText}
                </pre>
              </div>
            )}
          </div>
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 bg-slate-50 px-5 py-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700 hover:bg-slate-100"
          >
            Hủy
          </button>
          <button
            type="button"
            onClick={() => void handleSave()}
            disabled={isSaving}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Save className="h-4 w-4" />
            {isSaving ? "Đang lưu..." : "Lưu hình vector"}
          </button>
        </div>
      </div>
    </div>
  );
}
