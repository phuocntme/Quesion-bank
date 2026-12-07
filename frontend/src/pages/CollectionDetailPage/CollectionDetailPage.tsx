import { useEffect, useMemo, useState } from "react";
import { AlertCircle, ArrowDown, ArrowUp, FileDown, Plus, Save, Trash2 } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import {
  useBrandingProfiles,
  useCollection,
  useExams,
  useUpdateCollection,
  useUpdateCollectionItems,
} from "../../api/hooks";
import type { ExamCollectionItem } from "../../api/types";
import { ExportModal } from "../../components/export/ExportModal";
import { SOLUTION_LAYOUT_LABELS } from "../../utils/labels";

export function CollectionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: collection, isLoading, isError, error } = useCollection(id);
  const { data: exams = [] } = useExams();
  const { data: brandings = [] } = useBrandingProfiles();
  const updateCollection = useUpdateCollection();
  const updateItems = useUpdateCollectionItems();

  const examMap = useMemo(() => new Map(exams.map((e) => [e.id, e])), [exams]);

  const [title, setTitle] = useState("");
  const [subtitle, setSubtitle] = useState("");
  const [schoolYear, setSchoolYear] = useState("");
  const [headerLine, setHeaderLine] = useState("");
  const [badgeText, setBadgeText] = useState("");
  const [footerNote, setFooterNote] = useState("");
  const [foreword, setForeword] = useState("");
  const [includeToc, setIncludeToc] = useState(true);
  const [solutionLayout, setSolutionLayout] = useState<"interleaved" | "end_of_book">(
    "interleaved",
  );
  const [brandingId, setBrandingId] = useState("");
  const [items, setItems] = useState<ExamCollectionItem[]>([]);
  const [selectedExamToAdd, setSelectedExamToAdd] = useState("");

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showExport, setShowExport] = useState(false);

  useEffect(() => {
    if (!collection) return;
    setTitle(collection.title);
    setSubtitle(collection.subtitle ?? "");
    setSchoolYear(collection.school_year ?? "");
    const cover = collection.cover_config_json ?? {};
    setHeaderLine(typeof cover.header_line === "string" ? cover.header_line : "");
    setBadgeText(typeof cover.badge_text === "string" ? cover.badge_text : "");
    setFooterNote(typeof cover.footer_note === "string" ? cover.footer_note : "");
    setForeword(collection.foreword_markdown ?? "");
    setIncludeToc(collection.include_toc);
    setSolutionLayout(collection.solution_layout);
    setBrandingId(collection.branding_profile_id ?? "");
    setItems([...(collection.items ?? [])].sort((a, b) => a.order_index - b.order_index));
  }, [collection]);

  if (isLoading) {
    return (
      <div className="mx-auto max-w-6xl rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Đang tải thông tin tuyển tập...
      </div>
    );
  }

  if (isError || !collection) {
    return (
      <div className="mx-auto max-w-3xl space-y-3 rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        <p>{error instanceof Error ? error.message : "Không tìm thấy tuyển tập."}</p>
        <Link to="/collections" className="inline-block font-medium text-blue-700 hover:underline">
          ← Quay lại Danh sách tuyển tập
        </Link>
      </div>
    );
  }

  async function handleSaveMeta(e: React.FormEvent) {
    e.preventDefault();
    if (!collection) return;
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await updateCollection.mutateAsync({
        id: collection.id,
        title: title.trim() || collection.title,
        subtitle: subtitle.trim() || null,
        school_year: schoolYear.trim() || null,
        cover_config_json: {
          ...(headerLine.trim() ? { header_line: headerLine.trim() } : {}),
          ...(badgeText.trim() ? { badge_text: badgeText.trim() } : {}),
          ...(footerNote.trim() ? { footer_note: footerNote.trim() } : {}),
        },
        foreword_markdown: foreword.trim() || null,
        include_toc: includeToc,
        solution_layout: solutionLayout,
        branding_profile_id: brandingId || null,
      });
      setStatusMsg("Đã lưu thông tin và cấu hình bìa tuyển tập.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu tuyển tập thất bại.");
    }
  }

  async function handleSaveItems() {
    if (!collection) return;
    setStatusMsg(null);
    setErrorMsg(null);
    const payload: ExamCollectionItem[] = items.map((it, idx) => ({
      exam_id: it.exam_id,
      order_index: idx,
      display_title_override: it.display_title_override?.trim() || null,
    }));
    try {
      await updateItems.mutateAsync({ id: collection.id, items: payload });
      setStatusMsg("Đã lưu danh sách và thứ tự đề thi trong tuyển tập.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu danh sách đề thi thất bại.");
    }
  }

  function addExam() {
    if (!selectedExamToAdd) return;
    setItems((prev) => [
      ...prev,
      {
        exam_id: selectedExamToAdd,
        order_index: prev.length,
        display_title_override: null,
      },
    ]);
    setSelectedExamToAdd("");
  }

  function moveItem(idx: number, delta: -1 | 1) {
    const target = idx + delta;
    if (target < 0 || target >= items.length) return;
    const copy = [...items];
    const [moved] = copy.splice(idx, 1);
    copy.splice(target, 0, moved);
    setItems(copy);
  }

  const addedExamIds = new Set(items.map((i) => i.exam_id));

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/collections" className="text-xs font-medium text-blue-600 hover:underline">
            ← Quay lại Danh sách tuyển tập
          </Link>
          <h2 className="mt-1 text-xl font-bold text-slate-900">{collection.title}</h2>
        </div>

        <button
          type="button"
          onClick={() => setShowExport(true)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <FileDown className="h-4 w-4" />
          Xuất Tuyển tập (Booklet)
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {statusMsg}
        </div>
      )}

      {errorMsg && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Metadata & Cover */}
        <form
          onSubmit={handleSaveMeta}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-6"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
            <h3 className="text-sm font-bold text-slate-800 uppercase">Thông tin & Trang bìa</h3>
            <button
              type="submit"
              disabled={updateCollection.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              {updateCollection.isPending ? "Đang lưu..." : "Lưu thông tin"}
            </button>
          </div>

          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Tên tuyển tập</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Phụ đề</label>
              <input
                type="text"
                value={subtitle}
                onChange={(e) => setSubtitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Năm học</label>
                <input
                  type="text"
                  value={schoolYear}
                  onChange={(e) => setSchoolYear(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Thương hiệu</label>
                <select
                  value={brandingId}
                  onChange={(e) => setBrandingId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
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
              <label className="mb-1 block text-xs font-medium text-slate-700">Bố cục lời giải</label>
              <select
                value={solutionLayout}
                onChange={(e) =>
                  setSolutionLayout(e.target.value as "interleaved" | "end_of_book")
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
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
              In mục lục tự động (2-pass XeLaTeX)
            </label>

            <div className="space-y-2 border-t border-slate-100 pt-3">
              <span className="text-xs font-semibold text-slate-600 uppercase">
                Cấu hình trang bìa (cover_config_json)
              </span>
              <input
                type="text"
                value={headerLine}
                onChange={(e) => setHeaderLine(e.target.value)}
                placeholder="Dòng tiêu đề trên (VD: TÀI LIỆU LƯU HÀNH NỘI BỘ)"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              />
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  value={badgeText}
                  onChange={(e) => setBadgeText(e.target.value)}
                  placeholder="Nhãn nổi bật (VD: CHƯƠNG TRÌNH GDPT 2018)"
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
                <input
                  type="text"
                  value={footerNote}
                  onChange={(e) => setFooterNote(e.target.value)}
                  placeholder="Ghi chú chân bìa"
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Lời ngỏ</label>
              <textarea
                rows={4}
                value={foreword}
                onChange={(e) => setForeword(e.target.value)}
                placeholder="Nhập lời nói đầu / hướng dẫn sử dụng bộ đề..."
                className="w-full rounded-lg border border-slate-300 p-2.5 text-xs"
              />
            </div>
          </div>
        </form>

        {/* Right: Ordered Exams */}
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-6">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
            <h3 className="text-sm font-bold text-slate-800 uppercase">
              Danh sách đề thi ({items.length})
            </h3>
            <button
              type="button"
              onClick={() => void handleSaveItems()}
              disabled={updateItems.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              {updateItems.isPending ? "Đang lưu..." : "Lưu thứ tự đề"}
            </button>
          </div>

          <div className="flex gap-2">
            <select
              value={selectedExamToAdd}
              onChange={(e) => setSelectedExamToAdd(e.target.value)}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            >
              <option value="">— Chọn đề thi để thêm vào tuyển tập —</option>
              {exams.map((ex) => (
                <option key={ex.id} value={ex.id} disabled={addedExamIds.has(ex.id)}>
                  {ex.title} {addedExamIds.has(ex.id) ? "(đã có)" : ""}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={!selectedExamToAdd}
              onClick={addExam}
              className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" />
              Thêm
            </button>
          </div>

          {items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-xs text-slate-500">
              Chưa có đề thi nào trong tuyển tập. Hãy chọn đề ở trên rồi bấm <strong>Thêm</strong>.
            </div>
          ) : (
            <div className="space-y-2.5">
              {items.map((it, idx) => {
                const examObj = examMap.get(it.exam_id);
                return (
                  <div
                    key={`${it.exam_id}-${idx}`}
                    className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <span className="mr-2 rounded bg-slate-900 px-1.5 py-0.5 font-semibold text-white">
                          #{idx + 1}
                        </span>
                        <Link
                          to={`/exams/${it.exam_id}`}
                          className="font-semibold text-slate-900 hover:text-blue-700 hover:underline"
                        >
                          {examObj?.title || it.exam_id}
                        </Link>
                      </div>

                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          disabled={idx === 0}
                          onClick={() => moveItem(idx, -1)}
                          className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                        >
                          <ArrowUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          disabled={idx >= items.length - 1}
                          onClick={() => moveItem(idx, 1)}
                          className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                        >
                          <ArrowDown className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setItems((prev) => prev.filter((_, i) => i !== idx))}
                          className="rounded border border-slate-200 bg-white p-1 text-red-500 hover:bg-red-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    <input
                      type="text"
                      value={it.display_title_override ?? ""}
                      onChange={(e) =>
                        setItems((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, display_title_override: e.target.value } : row,
                          ),
                        )
                      }
                      placeholder={`Tiêu đề hiển thị trong mục lục (mặc định: ${examObj?.title ?? "tên đề"})`}
                      className="w-full rounded border border-slate-300 bg-white px-2.5 py-1 text-xs"
                    />
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <ExportModal
        open={showExport}
        targetType="collection"
        targetId={collection.id}
        targetTitle={collection.title}
        defaultBrandingId={brandingId || collection.branding_profile_id}
        onClose={() => setShowExport(false)}
      />
    </div>
  );
}
