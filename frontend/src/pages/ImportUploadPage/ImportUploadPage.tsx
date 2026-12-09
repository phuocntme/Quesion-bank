import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, FileUp, Loader2, ScanText, XCircle } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useBlueprints, useImportJobs, useJobRecord, useStartDocxImport } from "../../api/hooks";
import type { JobRecord } from "../../api/types";
import { PageHeader, StepProgress } from "../../components/ui";
import { IMPORT_JOB_STATUS_LABELS } from "../../utils/labels";

export function ImportUploadPage() {
  const navigate = useNavigate();
  const { data: blueprints = [] } = useBlueprints();
  const { data: history = [], refetch: refetchHistory } = useImportJobs();
  const startImport = useStartDocxImport();

  const [mode, setMode] = useState<"split_pair" | "combined">("split_pair");
  const [profileCode, setProfileCode] = useState("cv_7991_thpt");
  const [examFile, setExamFile] = useState<File | null>(null);
  const [solutionFile, setSolutionFile] = useState<File | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [activeImportJobId, setActiveImportJobId] = useState<string | null>(null);
  const [activeJobRecordId, setActiveJobRecordId] = useState<string | null>(null);
  const [progress, setProgress] = useState<JobRecord | null>(null);
  const [sseFallback, setSseFallback] = useState(false);

  const { data: polledJob } = useJobRecord(activeJobRecordId ?? undefined, {
    enabled: Boolean(activeJobRecordId) && sseFallback,
    refetchInterval: sseFallback ? 1500 : false,
  });

  useEffect(() => {
    if (!polledJob || !sseFallback) return;
    setProgress(polledJob);
    if (polledJob.status === "completed" || polledJob.status === "failed") {
      setSseFallback(false);
      void refetchHistory();
    }
  }, [polledJob, sseFallback, refetchHistory]);

  useEffect(() => {
    if (!activeJobRecordId || sseFallback) return;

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
          void refetchHistory();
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
  }, [activeJobRecordId, sseFallback, refetchHistory]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    if (!examFile) {
      setErrorMsg("Vui lòng chọn tệp Đề thi (.docx).");
      return;
    }
    if (mode === "split_pair" && !solutionFile) {
      setErrorMsg("Chế độ 2 file riêng biệt yêu cầu tệp Đáp án & Lời giải (.docx).");
      return;
    }

    const formData = new FormData();
    formData.append("mode", mode);
    formData.append("validation_profile_code", profileCode);
    formData.append("exam_file", examFile);
    if (mode === "split_pair" && solutionFile) {
      formData.append("solution_file", solutionFile);
    }

    try {
      const job = await startImport.mutateAsync(formData);
      setSseFallback(false);
      setActiveImportJobId(job.id);
      setActiveJobRecordId(job.job_record_id);
      setProgress({
        id: job.job_record_id,
        job_type: "docx_import",
        status: "queued",
        progress_pct: 5,
        stage_message: "Đã gửi tệp lên máy chủ...",
        result_json: null,
        error_message: null,
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Tải lên thất bại.");
    }
  }

  const currentImportStep =
    progress?.status === "completed" ? 2 : activeImportJobId ? 1 : 0;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        icon={<FileUp className="h-5 w-5" />}
        title="Nhập đề thi từ Word (.docx)"
        badge="3 bước tự động"
        description="Tự động chuyển công thức Word sang LaTeX, lọc ảnh trùng lặp và đưa sang màn hình duyệt câu hỏi."
      />

      <StepProgress
        currentStep={currentImportStep}
        steps={[
          { label: "Chọn tệp Word", description: "1 file gộp hoặc 2 file Đề + Giải" },
          { label: "Phân tích & Đổi công thức", description: "Tách câu hỏi, công thức và ảnh" },
          { label: "Duyệt & Lưu vào kho", description: "Kiểm tra và sửa nhanh trước khi lưu" },
        ]}
      />

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50/70 p-4">
        <div className="flex items-center gap-3">
          <ScanText className="h-5 w-5 shrink-0 text-blue-600" />
          <div className="text-sm">
            <div className="font-semibold text-slate-900">
              Có file PDF scan hoặc ảnh chụp đề thi?
            </div>
            <div className="text-xs text-slate-600">
              Dùng OCR Workbench (300-DPI Cropper + VieSVTR/Math) để trích xuất và chuyển thẳng sang Staging Review.
            </div>
          </div>
        </div>
        <Link
          to="/ocr"
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
        >
          Mở OCR PDF / Ảnh
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
      >
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-4">
          <button
            type="button"
            onClick={() => setMode("split_pair")}
            className={`rounded-lg px-4 py-2 text-sm font-medium ${
              mode === "split_pair"
                ? "bg-blue-600 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            2 file riêng biệt (Đề + Đáp án/Giải)
          </button>
          <button
            type="button"
            onClick={() => setMode("combined")}
            className={`rounded-lg px-4 py-2 text-sm font-medium ${
              mode === "combined"
                ? "bg-blue-600 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            1 file gộp (Đề + Đáp án + Lời giải)
          </button>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              {mode === "split_pair" ? "Tệp Đề thi (File A - .docx) *" : "Tệp Bộ đề gộp (.docx) *"}
            </label>
            <input
              type="file"
              accept=".docx"
              onChange={(e) => setExamFile(e.target.files?.[0] ?? null)}
              className="block w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm file:mr-3 file:rounded file:border-0 file:bg-blue-50 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-blue-700"
            />
          </div>

          {mode === "split_pair" && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-slate-700">
                Tệp Đáp án & Lời giải chi tiết (File B - .docx) *
              </label>
              <input
                type="file"
                accept=".docx"
                onChange={(e) => setSolutionFile(e.target.files?.[0] ?? null)}
                className="block w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm file:mr-3 file:rounded file:border-0 file:bg-blue-50 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-blue-700"
              />
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700">
              Chuẩn kiểm định đề thi
            </label>
            <select
              value={profileCode}
              onChange={(e) => setProfileCode(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {blueprints.length > 0 ? (
                blueprints.map((bp) => (
                  <option key={bp.code} value={bp.code}>
                    {bp.name}
                  </option>
                ))
              ) : (
                <option value="cv_7991_thpt">Chuẩn Công văn 7991 (Toán THPT 4 phần)</option>
              )}
            </select>
          </div>
        </div>

        {errorMsg && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
            {errorMsg}
          </div>
        )}

        <button
          type="submit"
          disabled={startImport.isPending}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          <FileUp className="h-4 w-4" />
          {startImport.isPending ? "Đang tải lên..." : "Bắt đầu tách câu hỏi & kiểm định"}
        </button>

        {progress && (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="mb-2 flex items-center justify-between text-sm">
              <div className="flex items-center gap-2 font-medium text-slate-800">
                {progress.status === "completed" ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : progress.status === "failed" ? (
                  <XCircle className="h-4 w-4 text-red-600" />
                ) : (
                  <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
                )}
                <span>{progress.stage_message}</span>
              </div>
              <span className="font-mono text-xs font-semibold text-slate-600">
                {progress.progress_pct}%
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
              <div
                className={`h-full transition-all ${
                  progress.status === "failed"
                    ? "bg-red-500"
                    : progress.status === "completed"
                      ? "bg-emerald-500"
                      : "bg-blue-600"
                }`}
                style={{ width: `${progress.progress_pct}%` }}
              />
            </div>
            {progress.status === "completed" && activeImportJobId && (
              <div className="mt-3 flex justify-end">
                <button
                  type="button"
                  onClick={() => navigate(`/imports/${activeImportJobId}`)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700"
                >
                  Mở màn hình duyệt câu hỏi
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            )}
            {progress.status === "failed" && progress.error_message && (
              <p className="mt-2 text-xs text-red-700">{progress.error_message}</p>
            )}
            {sseFallback && progress.status !== "completed" && progress.status !== "failed" && (
              <p className="mt-2 text-xs text-slate-500">
                Kết nối SSE tạm gián đoạn — đang tự động cập nhật tiến trình định kỳ...
              </p>
            )}
          </div>
        )}
      </form>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h3 className="mb-3 text-base font-semibold text-slate-900">Lịch sử nhập tệp gần đây</h3>
        {history.length === 0 ? (
          <p className="text-sm text-slate-500">Chưa có phiên import nào.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs text-slate-500 uppercase">
                <tr>
                  <th className="py-2 pr-4">Tệp nguồn</th>
                  <th className="py-2 pr-4">Chế độ</th>
                  <th className="py-2 pr-4">Tổng / Sạch / Cảnh báo</th>
                  <th className="py-2 pr-4">Đã duyệt</th>
                  <th className="py-2 pr-4">Trạng thái</th>
                  <th className="py-2 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((job) => (
                  <tr key={job.id}>
                    <td className="py-2.5 pr-4 font-medium text-slate-900">
                      {job.exam_filename}
                      {job.solution_filename && (
                        <div className="text-xs text-slate-500">+ {job.solution_filename}</div>
                      )}
                    </td>
                    <td className="py-2.5 pr-4 text-slate-600">
                      {job.mode === "split_pair"
                        ? "2 file"
                        : job.mode === "ocr_markdown"
                          ? "OCR Markdown"
                          : "1 file gộp"}
                    </td>
                    <td className="py-2.5 pr-4">
                      <span className="font-semibold">{job.total_items}</span> /{" "}
                      <span className="text-emerald-700">{job.clean_items}</span> /{" "}
                      <span className="text-amber-700">{job.warning_items}</span>
                    </td>
                    <td className="py-2.5 pr-4 font-medium text-blue-700">{job.approved_items}</td>
                    <td className="py-2.5 pr-4">
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                        {IMPORT_JOB_STATUS_LABELS[job.status] ?? job.status}
                      </span>
                    </td>
                    <td className="py-2.5 text-right">
                      <Link
                        to={`/imports/${job.id}`}
                        className="font-medium text-blue-600 hover:underline"
                      >
                        Duyệt câu hỏi →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
