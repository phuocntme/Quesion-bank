import { useMemo, useState } from "react";
import {
  AlertCircle,
  Edit2,
  FileDown,
  FileText,
  Plus,
  Search,
  Shuffle,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import {
  useBlueprints,
  useBrandingProfiles,
  useCreateExam,
  useDeleteExam,
  useExams,
} from "../../api/hooks";
import type { Exam } from "../../api/types";
import { ExportModal } from "../../components/export/ExportModal";
import { EXAM_STATUS_LABELS } from "../../utils/labels";
import { MatrixGeneratorModal } from "./MatrixGeneratorModal";

export function ExamsPage() {
  const navigate = useNavigate();
  const { data: exams = [], isLoading } = useExams();
  const { data: blueprints = [] } = useBlueprints();
  const { data: brandings = [] } = useBrandingProfiles();
  const createExam = useCreateExam();
  const deleteExam = useDeleteExam();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [showMatrixGen, setShowMatrixGen] = useState(false);
  const [exportTarget, setExportTarget] = useState<Exam | null>(null);

  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [schoolYear, setSchoolYear] = useState("2025-2026");
  const [subjectLabel, setSubjectLabel] = useState("Toán");
  const [gradeLabel, setGradeLabel] = useState("Lớp 12");
  const [durationMinutes, setDurationMinutes] = useState("90");
  const [totalPoints, setTotalPoints] = useState("10");
  const [blueprintId, setBlueprintId] = useState("");
  const [brandingId, setBrandingId] = useState("");

  const filteredExams = useMemo(() => {
    const q = search.trim().toLowerCase();
    return exams.filter((e) => {
      if (statusFilter && e.status !== statusFilter) return false;
      if (!q) return true;
      return (
        e.title.toLowerCase().includes(q) ||
        (e.code ?? "").toLowerCase().includes(q) ||
        (e.subject_label ?? "").toLowerCase().includes(q) ||
        (e.grade_label ?? "").toLowerCase().includes(q)
      );
    });
  }, [exams, search, statusFilter]);

  function openCreateModal() {
    setErrorMsg(null);
    setTitle("");
    setCode("");
    setSchoolYear("2025-2026");
    setSubjectLabel("Toán");
    setGradeLabel("Lớp 12");
    const defaultBp = blueprints[0];
    setDurationMinutes(String(defaultBp?.duration_minutes ?? 90));
    setTotalPoints(String(defaultBp?.total_points ?? 10));
    setBlueprintId(defaultBp?.id ?? "");
    setBrandingId(brandings.find((b) => b.is_default)?.id ?? brandings[0]?.id ?? "");
    setShowCreate(true);
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setErrorMsg(null);
    try {
      const created = await createExam.mutateAsync({
        title: title.trim(),
        code: code.trim() || null,
        school_year: schoolYear.trim() || null,
        subject_label: subjectLabel.trim() || "Toán",
        grade_label: gradeLabel.trim() || null,
        duration_minutes: Number(durationMinutes) || 90,
        total_points: Number(totalPoints) || 10,
        blueprint_id: blueprintId || null,
        branding_profile_id: brandingId || null,
        status: "draft",
      });
      setShowCreate(false);
      navigate(`/exams/${created.id}`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể tạo đề thi mới.");
    }
  }

  async function handleDelete(exam: Exam) {
    if (!window.confirm(`Bạn có chắc chắn muốn xóa đề thi "${exam.title}"?`)) return;
    setErrorMsg(null);
    try {
      await deleteExam.mutateAsync(exam.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Xóa đề thi thất bại.");
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Quản lý đề thi</h2>
          <p className="text-sm text-slate-500">
            Tạo đề thi thủ công hoặc từ phiên import, sắp xếp phần/câu hỏi và xuất PDF, DOCX, Excel/CSV.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setShowMatrixGen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-sm font-medium text-blue-700 hover:bg-blue-100"
          >
            <Sparkles className="h-4 w-4" />
            Sinh đề theo ma trận
          </button>
          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            Tạo đề thi mới
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tìm theo tiêu đề, mã đề, môn học..."
            className="w-full rounded-lg border border-slate-300 py-1.5 pr-3 pl-9 text-sm"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">Tất cả trạng thái</option>
          {Object.entries(EXAM_STATUS_LABELS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
      </div>

      {errorMsg && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Đang tải danh sách đề thi...
        </div>
      ) : filteredExams.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          Chưa có đề thi nào phù hợp. Bấm <strong>Tạo đề thi mới</strong> hoặc tạo nhanh khi{" "}
          <Link to="/imports" className="font-medium text-blue-600 hover:underline">
            Nhập từ file Word
          </Link>
          .
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {filteredExams.map((exam) => {
            const qCount = (exam.sections ?? []).reduce(
              (sum, sec) => sum + (sec.items?.length ?? 0),
              0,
            );
            return (
              <div
                key={exam.id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-blue-600" />
                      <Link
                        to={`/exams/${exam.id}`}
                        className="text-base font-bold text-slate-900 hover:text-blue-700"
                      >
                        {exam.title}
                      </Link>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`rounded px-2 py-0.5 text-xs font-medium ${
                          qCount > 0
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {qCount > 0 ? `${qCount} câu` : "⚠ Chưa có câu hỏi"}
                      </span>
                      <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
                        {EXAM_STATUS_LABELS[exam.status] ?? exam.status}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2 text-xs text-slate-600">
                    {exam.code && (
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono font-semibold text-slate-800">
                        {exam.code}
                      </span>
                    )}
                    <span>{exam.subject_label || "Toán"}</span>
                    {exam.grade_label && <span>• {exam.grade_label}</span>}
                    {exam.school_year && <span>• Năm học {exam.school_year}</span>}
                    <span>• {exam.duration_minutes} phút</span>
                    <span>• {String(exam.total_points).replace(".", ",")} điểm</span>
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-end gap-2 border-t border-slate-100 pt-3">
                  <Link
                    to={`/exams/${exam.id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Edit2 className="h-3.5 w-3.5" />
                    Chi tiết / Cấu trúc
                  </Link>
                  <Link
                    to={`/exams/${exam.id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                  >
                    <Shuffle className="h-3.5 w-3.5" />
                    Trộn mã đề
                  </Link>
                  <button
                    type="button"
                    disabled={qCount === 0}
                    title={
                      qCount === 0
                        ? "Đề thi chưa có câu hỏi — hãy mở Chi tiết để thêm câu hỏi trước khi xuất"
                        : "Xuất đề thi"
                    }
                    onClick={() => setExportTarget(exam)}
                    className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    Xuất đề
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDelete(exam)}
                    disabled={deleteExam.isPending}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-500 hover:bg-red-50 hover:text-red-700"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Xóa
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {showCreate && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={handleCreate}
            className="w-full max-w-xl space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-slate-900">Tạo đề thi mới</h3>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Tên đề thi *
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="VD: Đề kiểm tra cuối kỳ 1 - Toán 12"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Mã đề</label>
                <input
                  type="text"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="VD: DE-101"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Năm học</label>
                <input
                  type="text"
                  value={schoolYear}
                  onChange={(e) => setSchoolYear(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Môn học</label>
                <input
                  type="text"
                  value={subjectLabel}
                  onChange={(e) => setSubjectLabel(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Khối lớp</label>
                <input
                  type="text"
                  value={gradeLabel}
                  onChange={(e) => setGradeLabel(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Thời gian (phút)
                </label>
                <input
                  type="number"
                  min={1}
                  max={600}
                  value={durationMinutes}
                  onChange={(e) => setDurationMinutes(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Tổng điểm</label>
                <input
                  type="number"
                  step="0.5"
                  min={0.5}
                  value={totalPoints}
                  onChange={(e) => setTotalPoints(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Khung đề (Blueprint)
                </label>
                <select
                  value={blueprintId}
                  onChange={(e) => {
                    const nextId = e.target.value;
                    setBlueprintId(nextId);
                    const bp = blueprints.find((b) => b.id === nextId);
                    if (bp) {
                      setDurationMinutes(String(bp.duration_minutes));
                      setTotalPoints(String(bp.total_points));
                    }
                  }}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Không gắn blueprint</option>
                  {blueprints.map((bp) => (
                    <option key={bp.id} value={bp.id}>
                      {bp.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Hồ sơ thương hiệu
                </label>
                <select
                  value={brandingId}
                  onChange={(e) => setBrandingId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Mặc định</option>
                  {brandings.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-900">
              <strong>Lưu ý:</strong> Tạo thủ công sẽ tạo khung đề trống (theo các phần của Khung đề đã chọn) để bạn tự chọn từng câu. Nếu muốn hệ thống <strong>tự động bốc câu hỏi từ kho</strong>, hãy dùng nút <strong>Sinh đề theo ma trận</strong>.
            </div>

            <div className="flex justify-end gap-2 border-t border-slate-200 pt-3">
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={createExam.isPending}
                className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {createExam.isPending ? "Đang tạo..." : "Tạo đề thi"}
              </button>
            </div>
          </form>
        </div>
      )}

      <MatrixGeneratorModal
        open={showMatrixGen}
        onClose={() => setShowMatrixGen(false)}
        onOpenExam={(examId) => {
          setShowMatrixGen(false);
          navigate(`/exams/${examId}`);
        }}
      />

      <ExportModal
        open={Boolean(exportTarget)}
        targetType="exam"
        targetId={exportTarget?.id ?? ""}
        targetTitle={exportTarget?.title ?? ""}
        defaultBrandingId={exportTarget?.branding_profile_id}
        onClose={() => setExportTarget(null)}
      />
    </div>
  );
}
