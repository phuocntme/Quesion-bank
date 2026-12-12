import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  FileDown,
  Loader2,
  X,
  XCircle,
} from "lucide-react";
import {
  useBrandingProfiles,
  useExportJob,
  useExportLog,
  useJobRecord,
  useStartExport,
} from "../../api/hooks";
import type { ExportJob, JobRecord } from "../../api/types";
import { CSV_PRESET_LABELS, EXPORT_FORMAT_LABELS, EXPORT_MODE_LABELS } from "../../utils/labels";

interface ExportModalProps {
  open: boolean;
  targetType: ExportJob["target_type"];
  targetId: string;
  targetTitle: string;
  defaultBrandingId?: string | null;
  defaultFormat?: ExportJob["format"];
  onClose: () => void;
}

export function ExportModal({
  open,
  targetType,
  targetId,
  targetTitle,
  defaultBrandingId = null,
  defaultFormat,
  onClose,
}: ExportModalProps) {
  const { data: brandings = [] } = useBrandingProfiles();
  const startExport = useStartExport();

  const isBundle = targetType === "exam_variants_bundle";
  const [format, setFormat] = useState<ExportJob["format"]>(
    isBundle ? "bundle_zip" : (defaultFormat ?? "pdf"),
  );
  const [mode, setMode] = useState<ExportJob["mode"]>("full_solution");
  const [brandingId, setBrandingId] = useState<string>("");
  const [bwMode, setBwMode] = useState(false);
  const [csvPreset, setCsvPreset] = useState("general");
  const [bundleFormats, setBundleFormats] = useState<string[]>(["pdf", "xlsx", "csv"]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [activeExportId, setActiveExportId] = useState<string | null>(null);
  const [activeJobRecordId, setActiveJobRecordId] = useState<string | null>(null);
  const [progress, setProgress] = useState<JobRecord | null>(null);
  const [sseFallback, setSseFallback] = useState(false);
  const [showLog, setShowLog] = useState(false);

  useEffect(() => {
    if (!open) return;
    setErrorMsg(null);
    setActiveExportId(null);
    setActiveJobRecordId(null);
    setProgress(null);
    setSseFallback(false);
    setShowLog(false);
    setBrandingId(defaultBrandingId ?? "");
    setFormat(
      targetType === "exam_variants_bundle" ? "bundle_zip" : (defaultFormat ?? "pdf"),
    );
  }, [open, targetId, targetType, defaultBrandingId, defaultFormat]);

  useEffect(() => {
    if (!open || brandingId || brandings.length === 0) return;
    const defaultProfile =
      defaultBrandingId ?? brandings.find((b) => b.is_default)?.id ?? brandings[0]?.id ?? "";
    if (defaultProfile) {
      setBrandingId(defaultProfile);
    }
  }, [open, brandingId, defaultBrandingId, brandings]);

  const { data: polledJob } = useJobRecord(activeJobRecordId ?? undefined, {
    enabled: Boolean(activeJobRecordId) && sseFallback,
    refetchInterval: sseFallback ? 1500 : false,
  });

  const isTerminal = progress?.status === "completed" || progress?.status === "failed";

  const { data: exportRecord, refetch: refetchExportRecord } = useExportJob(
    activeExportId ?? undefined,
    {
      refetchInterval: activeExportId && !isTerminal ? 2000 : false,
    },
  );

  const { data: logData, isFetching: isFetchingLog } = useExportLog(
    activeExportId ?? undefined,
    Boolean(activeExportId) && progress?.status === "failed" && showLog,
  );

  useEffect(() => {
    if (!polledJob || !sseFallback) return;
    setProgress(polledJob);
    if (polledJob.status === "completed" || polledJob.status === "failed") {
      setSseFallback(false);
      void refetchExportRecord();
    }
  }, [polledJob, sseFallback, refetchExportRecord]);

  useEffect(() => {
    if (!open || !activeJobRecordId || sseFallback) return;

    let terminal = false;
    const es = new EventSource(`/api/jobs/${activeJobRecordId}/events`, {
      withCredentials: true,
    });

    es.addEventListener("progress", (ev) => {
      try {
        const data = JSON.parse((ev as MessageEvent).data) as JobRecord;
        setProgress(data);
        if (data.status === "completed" || data.status === "failed") {
          terminal = true;
          es.close();
          void refetchExportRecord();
        }
      } catch {
        // ignore parse errors
      }
    });

    es.onerror = () => {
      es.close();
      if (!terminal) {
        setSseFallback(true);
      }
    };

    return () => {
      es.close();
    };
  }, [open, activeJobRecordId, sseFallback, refetchExportRecord]);

  if (!open) return null;

  async function handleStartExport(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setShowLog(false);
    setSseFallback(false);

    try {
      const selectedBundleFormats =
        bundleFormats.length > 0 ? bundleFormats : ["pdf", "xlsx", "csv"];
      const created = await startExport.mutateAsync({
        target_type: targetType,
        target_id: targetId,
        format,
        mode,
        options_json: {
          ...(brandingId ? { branding_profile_id: brandingId } : {}),
          bw_mode: bwMode,
          ...(format === "xlsx" || format === "csv" || format === "bundle_zip"
            ? { csv_preset: csvPreset }
            : {}),
          ...(format === "bundle_zip" ? { bundle_formats: selectedBundleFormats } : {}),
        },
      });
      setActiveExportId(created.id);
      setActiveJobRecordId(created.job_record_id);
      setProgress({
        id: created.job_record_id,
        job_type: "export",
        status: "queued",
        progress_pct: 5,
        stage_message: "Đang khởi tạo tác vụ xuất bản...",
        result_json: null,
        error_message: null,
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể bắt đầu xuất tệp.");
    }
  }

  const showSpreadsheetOptions = format === "xlsx" || format === "csv" || format === "bundle_zip";
  const formatOptions = Object.entries(EXPORT_FORMAT_LABELS).filter(([k]) =>
    isBundle ? k === "bundle_zip" : k !== "bundle_zip",
  );
  const targetTypeLabel =
    targetType === "collection"
      ? "tuyển tập"
      : targetType === "variant"
        ? "mã đề"
        : targetType === "exam_variants_bundle"
          ? "trọn bộ mã đề (.zip)"
          : "đề thi";
  const isCompleted = progress?.status === "completed" || exportRecord?.status === "completed";
  const isFailed = progress?.status === "failed" || exportRecord?.status === "failed";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="export-modal-title"
    >
      <div className="flex max-h-[90vh] w-full max-w-xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <FileDown className="h-5 w-5 text-blue-600" />
            <div>
              <h3 id="export-modal-title" className="text-base font-bold text-slate-900">
                Xuất bản {targetTypeLabel}
              </h3>
              <p className="text-xs text-slate-500">{targetTitle}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleStartExport} className="space-y-4 overflow-y-auto p-5">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Định dạng xuất</label>
              <select
                value={format}
                onChange={(e) => setFormat(e.target.value as ExportJob["format"])}
                disabled={isBundle}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
              >
                {formatOptions.map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Chế độ nội dung</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value as ExportJob["mode"])}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {Object.entries(EXPORT_MODE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Hồ sơ thương hiệu (Branding)
              </label>
              <select
                value={brandingId}
                onChange={(e) => setBrandingId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Mặc định hệ thống</option>
                {brandings.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>

            {showSpreadsheetOptions && (
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Mẫu cột Excel / CSV
                </label>
                <select
                  value={csvPreset}
                  onChange={(e) => setCsvPreset(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {Object.entries(CSV_PRESET_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {isBundle && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="mb-2 text-xs font-semibold text-slate-700">
                Thành phần đưa vào gói ZIP trọn bộ mã đề
              </div>
              <div className="flex flex-wrap gap-3 text-xs text-slate-700">
                {[
                  { key: "pdf", label: "PDF từng mã đề" },
                  { key: "tex_zip", label: "LaTeX .zip từng mã đề" },
                  { key: "docx", label: "Word .docx từng mã đề" },
                  { key: "xlsx", label: "Excel tổng hợp đáp án" },
                  { key: "csv", label: "CSV tổng hợp đáp án" },
                ].map((opt) => {
                  const checked = bundleFormats.includes(opt.key);
                  return (
                    <label key={opt.key} className="inline-flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) => {
                          setBundleFormats((prev) =>
                            e.target.checked
                              ? [...prev, opt.key]
                              : prev.filter((x) => x !== opt.key),
                          );
                        }}
                      />
                      {opt.label}
                    </label>
                  );
                })}
              </div>
            </div>
          )}

          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={bwMode}
              onChange={(e) => setBwMode(e.target.checked)}
            />
            In đen trắng / tiết kiệm mực
          </label>

          {errorMsg && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {progress && (
            <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3.5">
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2 font-medium text-slate-800">
                  {isCompleted ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : isFailed ? (
                    <XCircle className="h-4 w-4 text-red-600" />
                  ) : (
                    <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
                  )}
                  <span>{progress.stage_message}</span>
                </div>
                <span className="font-mono font-semibold text-slate-600">
                  {isCompleted ? 100 : progress.progress_pct}%
                </span>
              </div>

              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className={`h-full transition-all duration-200 ${
                    isFailed ? "bg-red-500" : isCompleted ? "bg-emerald-500" : "bg-blue-600"
                  }`}
                  style={{ width: `${isCompleted ? 100 : progress.progress_pct}%` }}
                />
              </div>

              {sseFallback && !isCompleted && !isFailed && (
                <p className="text-[11px] text-slate-500">
                  Kết nối SSE tạm gián đoạn — đang tự động cập nhật tiến trình định kỳ...
                </p>
              )}

              {isCompleted && activeExportId && (
                <div className="flex items-center justify-between pt-1">
                  <span className="text-xs text-slate-600">
                    {exportRecord?.output_filename || "Tệp đã sẵn sàng"}
                    {exportRecord?.output_byte_size != null &&
                      ` (${Math.max(1, Math.round(exportRecord.output_byte_size / 1024))} KB)`}
                  </span>
                  <a
                    href={`/api/exports/${activeExportId}/download`}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Tải tệp xuống
                  </a>
                </div>
              )}

              {isFailed && (
                <div className="space-y-2 pt-1">
                  {(progress.error_message || exportRecord?.error_message) && (
                    <p className="text-xs text-red-700">
                      {progress.error_message || exportRecord?.error_message}
                    </p>
                  )}
                  {activeExportId && (
                    <button
                      type="button"
                      onClick={() => setShowLog((v) => !v)}
                      className="inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:underline"
                    >
                      {showLog ? (
                        <ChevronUp className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" />
                      )}
                      {showLog ? "Ẩn nhật ký lỗi LaTeX" : "Xem nhật ký lỗi LaTeX"}
                    </button>
                  )}
                  {showLog && (
                    <pre className="max-h-48 overflow-auto rounded border border-slate-200 bg-slate-900 p-2.5 font-mono text-[11px] text-slate-100">
                      {isFetchingLog
                        ? "Đang tải nhật ký..."
                        : logData?.log_text ||
                          exportRecord?.log_text ||
                          "Không có nhật ký chi tiết."}
                    </pre>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
            >
              Đóng
            </button>
            <button
              type="submit"
              disabled={startExport.isPending || (Boolean(activeJobRecordId) && !isCompleted && !isFailed)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <FileDown className="h-4 w-4" />
              {startExport.isPending ? "Đang tạo..." : "Bắt đầu xuất tệp"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
