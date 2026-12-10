import { useState } from "react";
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  FileDown,
  Loader2,
  Package,
  Shuffle,
  Trash2,
} from "lucide-react";
import {
  useDeleteExamVariant,
  useExamVariants,
  useGenerateExamVariants,
} from "../../api/hooks";
import type { ExamVariantOut, ExportJob } from "../../api/types";

interface ExamVariantsPanelProps {
  examId: string;
  examTitle: string;
  questionCount?: number;
  onExportVariant: (variant: ExamVariantOut) => void;
  onExportBundle: (defaultFormat: ExportJob["format"]) => void;
}

export function ExamVariantsPanel({
  examId,
  examTitle,
  questionCount,
  onExportVariant,
  onExportBundle,
}: ExamVariantsPanelProps) {
  const { data: variants = [], isLoading } = useExamVariants(examId);
  const generateVariants = useGenerateExamVariants();
  const deleteVariant = useDeleteExamVariant();

  const [codesInput, setCodesInput] = useState("101, 102, 103, 104");
  const [baseSeed, setBaseSeed] = useState("1000");
  const [shuffleQuestions, setShuffleQuestions] = useState(true);
  const [shuffleOptions, setShuffleOptions] = useState(true);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    const codes = codesInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (codes.length === 0) {
      setErrorMsg("Vui lòng nhập ít nhất 1 mã đề (VD: 101, 102).");
      return;
    }
    try {
      const created = await generateVariants.mutateAsync({
        examId,
        payload: {
          variant_codes: codes,
          base_seed: Number(baseSeed) || 1000,
          shuffle_questions: shuffleQuestions,
          shuffle_options: shuffleOptions,
          replace_existing: true,
        },
      });
      setStatusMsg(`Đã trộn thành công ${created.length} mã đề cho "${examTitle}".`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Trộn mã đề thất bại.");
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={handleGenerate}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase">
              Trộn nhiều mã đề chuẩn hóa (Giữ nguyên các vị trí/ý đã khóa)
            </h3>
            <p className="text-xs text-slate-500">
              Hoán vị xác định theo Seed, giữ nguyên câu hỏi hoặc phương án đã đánh dấu Khóa vị trí / Khóa đảo ý.
            </p>
          </div>
          {variants.length > 0 && (
            <button
              type="button"
              onClick={() => onExportBundle("bundle_zip")}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              <Package className="h-4 w-4" />
              Xuất trọn bộ mã đề (.zip)
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Danh sách mã đề (cách nhau bằng dấu phẩy)
            </label>
            <input
              type="text"
              value={codesInput}
              onChange={(e) => setCodesInput(e.target.value)}
              placeholder="101, 102, 103, 104"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Base Seed</label>
            <input
              type="number"
              value={baseSeed}
              onChange={(e) => setBaseSeed(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-sm"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-4 text-xs font-medium text-slate-700">
            <label className="inline-flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={shuffleQuestions}
                onChange={(e) => setShuffleQuestions(e.target.checked)}
              />
              Đảo thứ tự câu hỏi trong mỗi phần
            </label>
            <label className="inline-flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={shuffleOptions}
                onChange={(e) => setShuffleOptions(e.target.checked)}
              />
              Đảo phương án A/B/C/D &amp; ý Đúng/Sai
            </label>
          </div>

          <button
            type="submit"
            disabled={generateVariants.isPending || questionCount === 0}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {generateVariants.isPending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Shuffle className="h-3.5 w-3.5" />
            )}
            {generateVariants.isPending ? "Đang trộn đề..." : "Tạo / Trộn lại các mã đề"}
          </button>
        </div>

        {questionCount === 0 && (
          <div className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <span>
              Đề thi chưa có câu hỏi nào được lưu. Hãy quay lại tab{" "}
              <strong>Cấu trúc &amp; Câu hỏi</strong> để thêm câu hỏi và lưu cấu trúc trước khi
              trộn mã đề.
            </span>
          </div>
        )}

        {statusMsg && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {errorMsg}
          </div>
        )}
      </form>

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-500">
          Đang tải danh sách mã đề...
        </div>
      ) : variants.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          Chưa có mã đề trộn nào. Nhập danh sách mã (VD: 101, 102, 103, 104) và bấm{" "}
          <strong>Tạo / Trộn lại các mã đề</strong>.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {variants.map((v) => {
            const isOpen = expandedId === v.id;
            const flat = v.answer_key_json?.flat ?? [];
            return (
              <div key={v.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-slate-900 px-2.5 py-0.5 font-mono text-xs font-bold text-white">
                        Mã đề {v.variant_code}
                      </span>
                      <span className="font-mono text-[11px] text-slate-500">Seed {v.seed}</span>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {flat.length} câu hỏi có đáp án
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setExpandedId(isOpen ? null : v.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50"
                    >
                      {isOpen ? (
                        <ChevronUp className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" />
                      )}
                      Đáp án
                    </button>
                    <button
                      type="button"
                      onClick={() => onExportVariant(v)}
                      className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-blue-700"
                    >
                      <FileDown className="h-3.5 w-3.5" />
                      Xuất mã đề
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteVariant.mutate({ examId, variantId: v.id })}
                      className="rounded-lg border border-red-200 p-1.5 text-red-500 hover:bg-red-50"
                      title="Xóa mã đề"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {isOpen && flat.length > 0 && (
                  <div className="mt-3 max-h-56 overflow-y-auto rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                    <div className="grid grid-cols-3 gap-1.5 font-mono text-[11px] sm:grid-cols-4">
                      {flat.map((row, idx) => (
                        <div key={idx} className="rounded bg-white px-2 py-1 text-slate-700">
                          <span className="font-semibold text-slate-500">
                            {row.part}.{row.number}:{" "}
                          </span>
                          <span className="font-bold text-blue-700">{row.answer || "TL"}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
