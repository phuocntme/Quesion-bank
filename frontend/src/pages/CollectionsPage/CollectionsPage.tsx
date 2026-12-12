import { useState } from "react";
import { AlertCircle, BookCopy, Edit2, FileDown, Plus, Trash2, X } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import {
  useBrandingProfiles,
  useCollections,
  useCreateCollection,
  useDeleteCollection,
} from "../../api/hooks";
import type { ExamCollection } from "../../api/types";
import { ExportModal } from "../../components/export/ExportModal";
import { SOLUTION_LAYOUT_LABELS } from "../../utils/labels";

export function CollectionsPage() {
  const navigate = useNavigate();
  const { data: collections = [], isLoading } = useCollections();
  const { data: brandings = [] } = useBrandingProfiles();
  const createCollection = useCreateCollection();
  const deleteCollection = useDeleteCollection();

  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState("");
  const [subtitle, setSubtitle] = useState("");
  const [schoolYear, setSchoolYear] = useState("2025-2026");
  const [includeToc, setIncludeToc] = useState(true);
  const [solutionLayout, setSolutionLayout] = useState<"interleaved" | "end_of_book">(
    "interleaved",
  );
  const [brandingId, setBrandingId] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [exportTarget, setExportTarget] = useState<ExamCollection | null>(null);

  function openCreate() {
    setErrorMsg(null);
    setTitle("");
    setSubtitle("");
    setSchoolYear("2025-2026");
    setIncludeToc(true);
    setSolutionLayout("interleaved");
    setBrandingId(brandings.find((b) => b.is_default)?.id ?? brandings[0]?.id ?? "");
    setShowCreate(true);
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setErrorMsg(null);
    try {
      const created = await createCollection.mutateAsync({
        title: title.trim(),
        subtitle: subtitle.trim() || null,
        school_year: schoolYear.trim() || null,
        include_toc: includeToc,
        solution_layout: solutionLayout,
        branding_profile_id: brandingId || null,
      });
      setShowCreate(false);
      navigate(`/collections/${created.id}`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể tạo tuyển tập.");
    }
  }

  async function handleDelete(col: ExamCollection) {
    if (!window.confirm(`Bạn có chắc chắn muốn xóa tuyển tập "${col.title}"?`)) return;
    setErrorMsg(null);
    try {
      await deleteCollection.mutateAsync(col.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Xóa tuyển tập thất bại.");
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Tuyển tập đề thi (Booklet)</h2>
          <p className="text-sm text-slate-500">
            Ghép nhiều đề thi thành tuyển tập có trang bìa, lời ngỏ, mục lục tự động và xuất PDF / DOCX.
          </p>
        </div>

        <button
          type="button"
          onClick={openCreate}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          Tạo tuyển tập mới
        </button>
      </div>

      {errorMsg && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Đang tải danh sách tuyển tập...
        </div>
      ) : collections.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          Chưa có tuyển tập nào. Bấm <strong>Tạo tuyển tập mới</strong> hoặc tạo nhanh từ{" "}
          <Link to="/import" className="font-medium text-blue-600 hover:underline">
            Nhập tài liệu 3 cột
          </Link>
          .
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {collections.map((col) => (
            <div
              key={col.id}
              className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="space-y-2">
                <div className="flex items-center gap-2">
                  <BookCopy className="h-4 w-4 text-blue-600" />
                  <Link
                    to={`/collections/${col.id}`}
                    className="text-base font-bold text-slate-900 hover:text-blue-700"
                  >
                    {col.title}
                  </Link>
                </div>
                {col.subtitle && <p className="text-xs text-slate-600">{col.subtitle}</p>}
                <div className="flex flex-wrap gap-2 text-xs text-slate-500">
                  {col.school_year && <span>Năm học {col.school_year}</span>}
                  <span>• {col.include_toc ? "Có mục lục tự động" : "Không mục lục"}</span>
                  <span>
                    • {SOLUTION_LAYOUT_LABELS[col.solution_layout] ?? col.solution_layout}
                  </span>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-end gap-2 border-t border-slate-100 pt-3">
                <Link
                  to={`/collections/${col.id}`}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Edit2 className="h-3.5 w-3.5" />
                  Biên soạn / Sắp xếp
                </Link>
                <button
                  type="button"
                  onClick={() => setExportTarget(col)}
                  className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
                >
                  <FileDown className="h-3.5 w-3.5" />
                  Xuất tuyển tập
                </button>
                <button
                  type="button"
                  onClick={() => void handleDelete(col)}
                  disabled={deleteCollection.isPending}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-500 hover:bg-red-50 hover:text-red-700"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Xóa
                </button>
              </div>
            </div>
          ))}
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
            className="w-full max-w-lg space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-slate-900">Tạo tuyển tập đề thi mới</h3>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Tên tuyển tập *
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="VD: Bộ đề ôn tập cuối kỳ 1 - Toán 12"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Phụ đề (tùy chọn)
                </label>
                <input
                  type="text"
                  value={subtitle}
                  onChange={(e) => setSubtitle(e.target.value)}
                  placeholder="VD: Biên soạn theo cấu trúc Công văn 7991"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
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

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Bố cục lời giải
                </label>
                <select
                  value={solutionLayout}
                  onChange={(e) =>
                    setSolutionLayout(e.target.value as "interleaved" | "end_of_book")
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {Object.entries(SOLUTION_LAYOUT_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>

              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={includeToc}
                  onChange={(e) => setIncludeToc(e.target.checked)}
                />
                Tạo mục lục tự động (2-pass XeLaTeX)
              </label>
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
                disabled={createCollection.isPending}
                className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {createCollection.isPending ? "Đang tạo..." : "Tạo tuyển tập"}
              </button>
            </div>
          </form>
        </div>
      )}

      <ExportModal
        open={Boolean(exportTarget)}
        targetType="collection"
        targetId={exportTarget?.id ?? ""}
        targetTitle={exportTarget?.title ?? ""}
        defaultBrandingId={exportTarget?.branding_profile_id}
        onClose={() => setExportTarget(null)}
      />
    </div>
  );
}
