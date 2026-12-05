import { useMemo, useState } from "react";
import {
  CheckCircle2,
  Download,
  FileText,
  RefreshCw,
  Terminal,
  X,
  XCircle,
} from "lucide-react";
import { useExportJobs, useExportLog, useToolchainStatus } from "../api/hooks";
import {
  EXPORT_FORMAT_LABELS,
  EXPORT_MODE_LABELS,
  IMPORT_JOB_STATUS_LABELS,
} from "../utils/labels";

function formatFileSize(bytes?: number | null): string {
  if (bytes == null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  return `${(kb / 1024).toFixed(2).replace(".", ",")} MB`;
}

const TOOL_LABELS: Array<{ key: string; label: string }> = [
  { key: "xelatex", label: "xelatex" },
  { key: "dvisvgm", label: "dvisvgm" },
  { key: "pandoc", label: "pandoc" },
  { key: "rsvg_convert", label: "rsvg-convert" },
];

export function ExportsPage() {
  const { data: toolchain, isFetching: isFetchingToolchain, refetch: refetchToolchain } =
    useToolchainStatus();
  const { data: exportsList = [], isLoading } = useExportJobs();

  const [statusFilter, setStatusFilter] = useState("");
  const [formatFilter, setFormatFilter] = useState("");
  const [logTargetId, setLogTargetId] = useState<string | null>(null);

  const { data: logData, isFetching: isFetchingLog } = useExportLog(
    logTargetId ?? undefined,
    Boolean(logTargetId),
  );

  const filtered = useMemo(() => {
    return exportsList.filter((job) => {
      if (statusFilter && job.status !== statusFilter) return false;
      if (formatFilter && job.format !== formatFilter) return false;
      return true;
    });
  }, [exportsList, statusFilter, formatFilter]);

  function isToolAvailable(key: string): boolean {
    if (toolchain?.tools && key in toolchain.tools) {
      return Boolean(toolchain.tools[key]?.available);
    }
    if (key === "xelatex") return Boolean(toolchain?.xelatex);
    if (key === "dvisvgm") return Boolean(toolchain?.dvisvgm);
    if (key === "pandoc") return Boolean(toolchain?.pandoc);
    if (key === "rsvg_convert") return Boolean(toolchain?.rsvg_convert);
    return false;
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Trung tâm Xuất bản (Exports)</h2>
        <p className="text-sm text-slate-500">
          Theo dõi trạng thái TeX Live / Pandoc / rsvg-convert và tải lại các tệp PDF, LaTeX, Word, Excel/CSV đã xuất.
        </p>
      </div>

      {/* Toolchain Status Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-slate-800">
            <Terminal className="h-4 w-4 text-blue-600" />
            <span>Toolchain:</span>
            <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-slate-700">
              {toolchain?.mode ?? "—"}
              {toolchain?.container ? ` (${toolchain.container})` : ""}
            </span>
          </div>

          {TOOL_LABELS.map((t) => {
            const ok = isToolAvailable(t.key);
            return (
              <span
                key={t.key}
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono font-medium ${
                  ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"
                }`}
              >
                {ok ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                {t.label}
              </span>
            );
          })}
        </div>

        <button
          type="button"
          onClick={() => void refetchToolchain()}
          disabled={isFetchingToolchain}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isFetchingToolchain ? "animate-spin" : ""}`} />
          Kiểm tra lại
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <select
          value={formatFilter}
          onChange={(e) => setFormatFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">Tất cả định dạng</option>
          {Object.entries(EXPORT_FORMAT_LABELS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">Tất cả trạng thái</option>
          {["queued", "running", "completed", "failed"].map((k) => (
            <option key={k} value={k}>
              {IMPORT_JOB_STATUS_LABELS[k] ?? k}
            </option>
          ))}
        </select>
      </div>

      {/* Export Jobs History */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        {isLoading ? (
          <p className="py-6 text-center text-sm text-slate-500">Đang tải lịch sử xuất bản...</p>
        ) : filtered.length === 0 ? (
          <p className="py-8 text-center text-sm text-slate-500">
            Chưa có tác vụ xuất bản nào khớp bộ lọc.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs text-slate-500 uppercase">
                <tr>
                  <th className="py-2 pr-4">Tên tệp</th>
                  <th className="py-2 pr-4">Đối tượng</th>
                  <th className="py-2 pr-4">Định dạng</th>
                  <th className="py-2 pr-4">Chế độ</th>
                  <th className="py-2 pr-4">Dung lượng</th>
                  <th className="py-2 pr-4">Trạng thái</th>
                  <th className="py-2 pr-4">Thời gian</th>
                  <th className="py-2 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((job) => (
                  <tr key={job.id}>
                    <td className="py-2.5 pr-4 font-medium text-slate-900">
                      <div className="flex items-center gap-1.5">
                        <FileText className="h-3.5 w-3.5 text-slate-400" />
                        <span>{job.output_filename || job.id.slice(0, 8)}</span>
                      </div>
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-600">
                      {job.target_type === "collection" ? "Tuyển tập" : "Đề thi"}
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-700">
                      {EXPORT_FORMAT_LABELS[job.format] ?? job.format}
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-600">
                      {EXPORT_MODE_LABELS[job.mode] ?? job.mode}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-xs text-slate-600">
                      {formatFileSize(job.output_byte_size)}
                    </td>
                    <td className="py-2.5 pr-4">
                      <span
                        className={`rounded px-2 py-0.5 text-xs font-medium ${
                          job.status === "completed"
                            ? "bg-emerald-50 text-emerald-700"
                            : job.status === "failed"
                              ? "bg-red-50 text-red-700"
                              : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {IMPORT_JOB_STATUS_LABELS[job.status] ?? job.status}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-500">
                      {new Date(job.created_at).toLocaleString("vi-VN")}
                    </td>
                    <td className="py-2.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        {job.status === "completed" && (
                          <a
                            href={`/api/exports/${job.id}/download`}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            <Download className="h-3 w-3" />
                            Tải xuống
                          </a>
                        )}
                        <button
                          type="button"
                          onClick={() => setLogTargetId(job.id)}
                          className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Xem log
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Log Modal */}
      {logTargetId && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
              <h3 className="text-sm font-bold text-slate-900">
                Nhật ký tác vụ xuất bản ({logTargetId.slice(0, 8)})
              </h3>
              <button
                type="button"
                onClick={() => setLogTargetId(null)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="space-y-3 overflow-y-auto p-5">
              {logData?.error_message && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {logData.error_message}
                </div>
              )}
              <pre className="max-h-96 overflow-auto rounded-lg bg-slate-900 p-3 font-mono text-xs text-slate-100">
                {isFetchingLog
                  ? "Đang tải nhật ký..."
                  : logData?.log_text || "Không có nhật ký chi tiết."}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
