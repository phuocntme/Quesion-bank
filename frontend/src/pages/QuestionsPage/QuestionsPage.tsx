import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Archive,
  BookOpen,
  CheckCircle2,
  Edit2,
  Eye,
  EyeOff,
  FileUp,
  Folder,
  Plus,
  RotateCcw,
  Search,
  Trash2,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import {
  useBulkQuestionAction,
  useDeleteQuestion,
  usePatchQuestionStatus,
  useQuestions,
  useTags,
  useTaxonomyStats,
  useTaxonomyTree,
} from "../../api/hooks";
import type { QuestionStatus } from "../../api/types";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import { EmptyState, PageHeader } from "../../components/ui";
import {
  COGNITIVE_LEVEL_LABELS,
  flattenTaxonomyTree,
  QUESTION_STATUS_LABELS,
  QUESTION_TYPE_LABELS,
} from "../../utils/labels";
import { BulkActionBar } from "./BulkActionBar";
import { FolderSidebar, type FolderView } from "./FolderSidebar";

function parseViewFromParam(folderParam: string | null): FolderView {
  if (folderParam === "unassigned") return { kind: "unassigned" };
  if (folderParam === "archived") return { kind: "archived" };
  if (folderParam) return { kind: "folder", folderId: folderParam };
  return { kind: "all" };
}

function statusBadgeClasses(status: QuestionStatus): string {
  switch (status) {
    case "approved":
      return "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200";
    case "reviewed":
      return "bg-sky-50 text-sky-700 ring-1 ring-sky-200";
    case "archived":
      return "bg-slate-200 text-slate-700";
    default:
      return "bg-amber-50 text-amber-800 ring-1 ring-amber-200";
  }
}

export function QuestionsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeView = useMemo(
    () => parseViewFromParam(searchParams.get("folder")),
    [searchParams],
  );

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [qType, setQType] = useState("");
  const [cogLevel, setCogLevel] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [tagId, setTagId] = useState("");
  const [includeSubfolders, setIncludeSubfolders] = useState(true);
  const [page, setPage] = useState(1);
  const [showSolution, setShowSolution] = useState(true);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(() => new Set());

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(search);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [search]);

  // Clear selection whenever folder view, filters, or page changes so users never bulk-act on unseen items.
  useEffect(() => {
    setSelectedIds(new Set());
  }, [activeView, debouncedSearch, qType, cogLevel, statusFilter, tagId, includeSubfolders, page]);

  const { data: tree = [] } = useTaxonomyTree();
  const { data: stats } = useTaxonomyStats();
  const { data: tags = [] } = useTags();
  const flatTax = useMemo(() => flattenTaxonomyTree(tree), [tree]);
  const folderMap = useMemo(() => new Map(flatTax.map((n) => [n.id, n])), [flatTax]);
  const tagMap = useMemo(() => new Map(tags.map((t) => [t.id, t])), [tags]);

  const activeFolderId = activeView.kind === "folder" ? activeView.folderId : undefined;
  const activeFolderInfo = activeFolderId ? folderMap.get(activeFolderId) : undefined;
  const effectiveStatus = activeView.kind === "archived" ? "archived" : statusFilter || undefined;

  const { data, isLoading } = useQuestions({
    q: debouncedSearch || undefined,
    question_type: qType || undefined,
    cognitive_level: cogLevel || undefined,
    status: effectiveStatus,
    taxonomy_node_id: activeFolderId,
    include_subfolders: activeFolderId ? includeSubfolders : undefined,
    unassigned: activeView.kind === "unassigned" ? true : undefined,
    tag_id: tagId || undefined,
    page,
    page_size: 15,
  });

  const patchStatus = usePatchQuestionStatus();
  const deleteQuestion = useDeleteQuestion();
  const bulkAction = useBulkQuestionAction();

  function selectView(view: FolderView) {
    setPage(1);
    setStatusMsg(null);
    setErrorMsg(null);
    const next = new URLSearchParams(searchParams);
    if (view.kind === "all") {
      next.delete("folder");
    } else if (view.kind === "unassigned") {
      next.set("folder", "unassigned");
    } else if (view.kind === "archived") {
      next.set("folder", "archived");
    } else {
      next.set("folder", view.folderId);
    }
    setSearchParams(next, { replace: true });
  }

  const visibleItems = data?.items ?? [];
  const allVisibleSelected =
    visibleItems.length > 0 && visibleItems.every((q) => selectedIds.has(q.id));

  function toggleSelectOne(id: string) {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function toggleSelectAllVisible() {
    if (allVisibleSelected) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(visibleItems.map((q) => q.id)));
    }
  }

  async function handleStatusChange(questionId: string, nextStatus: QuestionStatus) {
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await patchStatus.mutateAsync({
        id: questionId,
        status: nextStatus,
        changeNote: `Đổi trạng thái sang ${QUESTION_STATUS_LABELS[nextStatus]}`,
      });
      setStatusMsg(`Đã cập nhật trạng thái câu hỏi thành "${QUESTION_STATUS_LABELS[nextStatus]}".`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Cập nhật trạng thái thất bại.");
    }
  }

  async function handleHardDeleteOne(questionId: string) {
    const ok = window.confirm(
      "Xóa vĩnh viễn câu hỏi này khỏi hệ thống? Hành động này không thể hoàn tác.",
    );
    if (!ok) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await deleteQuestion.mutateAsync({ id: questionId, hard: true });
      setSelectedIds((prev) => {
        const next = new Set(prev);
        next.delete(questionId);
        return next;
      });
      setStatusMsg("Đã xóa vĩnh viễn câu hỏi.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Xóa câu hỏi thất bại.");
    }
  }

  async function handleBulkStatus(nextStatus: QuestionStatus) {
    const ids = Array.from(selectedIds);
    if (ids.length === 0) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await bulkAction.mutateAsync({
        question_ids: ids,
        action: "set_status",
        status: nextStatus,
      });
      setSelectedIds(new Set());
      setStatusMsg(
        `Đã chuyển ${res.affected_count} câu hỏi sang trạng thái "${QUESTION_STATUS_LABELS[nextStatus]}".`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Cập nhật hàng loạt thất bại.");
    }
  }

  async function handleBulkMoveFolder(folderId: string | null) {
    const ids = Array.from(selectedIds);
    if (ids.length === 0) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await bulkAction.mutateAsync({
        question_ids: ids,
        action: "move_to_folder",
        folder_id: folderId,
      });
      setSelectedIds(new Set());
      const targetName = folderId ? folderMap.get(folderId)?.name ?? "thư mục đích" : "Chưa phân thư mục";
      setStatusMsg(`Đã chuyển ${res.affected_count} câu hỏi vào "${targetName}".`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Chuyển thư mục thất bại.");
    }
  }

  async function handleBulkHardDelete() {
    const ids = Array.from(selectedIds);
    if (ids.length === 0) return;
    const ok = window.confirm(
      `Xóa vĩnh viễn ${ids.length} câu hỏi đã chọn?\nLưu ý: Các câu hỏi đang nằm trong đề thi sẽ được giữ lại an toàn và báo riêng.`,
    );
    if (!ok) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await bulkAction.mutateAsync({
        question_ids: ids,
        action: "delete",
        hard: true,
      });
      setSelectedIds(new Set());
      if (res.affected_count > 0) {
        setStatusMsg(`Đã xóa vĩnh viễn ${res.affected_count} câu hỏi.`);
      }
      if (res.skipped_reasons.length > 0) {
        setErrorMsg(
          `Đã bỏ qua ${res.skipped_reasons.length} câu đang gắn vào đề thi: ${res.skipped_reasons.join("; ")}`,
        );
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Xóa hàng loạt thất bại.");
    }
  }

  const importHref = activeFolderId ? `/import?folder=${activeFolderId}` : "/import";
  const newQuestionHref = activeFolderId ? `/questions/new?folder=${activeFolderId}` : "/questions/new";
  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="mx-auto max-w-[1440px] space-y-4">
      <PageHeader
        icon={<BookOpen className="h-5 w-5" />}
        title="Kho câu hỏi"
        description="Quản lý câu hỏi theo thư mục, xuất bản/lưu trữ nhanh hoặc thao tác hàng loạt."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowSolution((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              {showSolution ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              {showSolution ? "Chỉ xem đề" : "Xem Đề + Lời giải"}
            </button>
            <Link
              to={importHref}
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
            >
              <FileUp className="h-4 w-4" />
              {activeFolderInfo ? "Nhập vào thư mục này" : "Nhập tài liệu"}
            </Link>
            <Link
              to={newQuestionHref}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Plus className="h-4 w-4" />
              Tạo câu hỏi mới
            </Link>
          </div>
        }
      />

      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
        <div className="lg:col-span-3">
          <FolderSidebar
            tree={tree}
            stats={stats}
            activeView={activeView}
            onSelectView={selectView}
            onNotify={(m) => setStatusMsg(m || null)}
            onError={(m) => setErrorMsg(m || null)}
          />
        </div>

        <div className="space-y-4 lg:col-span-9">
          {/* Active folder breadcrumb */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs">
            <div className="flex flex-wrap items-center gap-1.5 text-slate-600">
              <button
                type="button"
                onClick={() => selectView({ kind: "all" })}
                className="font-semibold text-slate-700 hover:text-indigo-600"
              >
                Kho câu hỏi
              </button>
              <span>/</span>
              <span className="font-bold text-indigo-700">
                {activeView.kind === "all" && "Tất cả câu hỏi"}
                {activeView.kind === "unassigned" && "Chưa phân thư mục"}
                {activeView.kind === "archived" && "Kho lưu trữ"}
                {activeView.kind === "folder" && (activeFolderInfo?.path ?? "Thư mục đã chọn")}
              </span>
            </div>

            {activeView.kind === "folder" && (
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={includeSubfolders}
                  onChange={(e) => {
                    setIncludeSubfolders(e.target.checked);
                    setPage(1);
                  }}
                  className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600"
                />
                Gồm cả thư mục con
              </label>
            )}
          </div>

          {/* Search & filter controls */}
          <div className="grid grid-cols-1 gap-2.5 rounded-xl border border-slate-200 bg-white p-3.5 sm:grid-cols-2 lg:grid-cols-5">
            <div className="relative lg:col-span-2">
              <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Tìm nội dung hoặc công thức..."
                className="w-full rounded-lg border border-slate-300 py-1.5 pr-3 pl-9 text-sm"
              />
            </div>

            <select
              aria-label="Lọc dạng câu hỏi"
              value={qType}
              onChange={(e) => {
                setQType(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
            >
              <option value="">Tất cả dạng</option>
              {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>

            <select
              aria-label="Lọc mức độ nhận thức"
              value={cogLevel}
              onChange={(e) => {
                setCogLevel(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
            >
              <option value="">Tất cả mức độ</option>
              {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>

            {activeView.kind !== "archived" ? (
              <select
                aria-label="Lọc trạng thái câu hỏi"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="">Trạng thái (trừ lưu trữ)</option>
                {Object.entries(QUESTION_STATUS_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            ) : (
              <div className="flex items-center rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-600">
                Đang xem: Kho lưu trữ
              </div>
            )}

            {tags.length > 0 && (
              <select
                aria-label="Lọc theo nhãn"
                value={tagId}
                onChange={(e) => {
                  setTagId(e.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm lg:col-span-2"
              >
                <option value="">Tất cả nhãn (Tag)</option>
                {tags.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            )}
          </div>

          <BulkActionBar
            selectedCount={selectedIds.size}
            tree={tree}
            busy={bulkAction.isPending}
            onClearSelection={() => setSelectedIds(new Set())}
            onBulkPublish={() => void handleBulkStatus("approved")}
            onBulkArchive={() => void handleBulkStatus("archived")}
            onBulkDraft={() => void handleBulkStatus("draft")}
            onBulkMoveToFolder={(fid) => void handleBulkMoveFolder(fid)}
            onBulkDelete={() => void handleBulkHardDelete()}
          />

          {statusMsg && (
            <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs font-medium text-emerald-800">
              <span>{statusMsg}</span>
              <button
                type="button"
                onClick={() => setStatusMsg(null)}
                className="text-emerald-700 hover:underline"
              >
                Đóng
              </button>
            </div>
          )}

          {errorMsg && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-medium text-rose-700">
              {errorMsg}
            </div>
          )}

          {isLoading ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              Đang tải kho câu hỏi...
            </div>
          ) : !data || data.items.length === 0 ? (
            <EmptyState
              icon={<BookOpen className="h-6 w-6" />}
              title="Chưa có câu hỏi nào trong mục này"
              description="Bạn có thể nhập hàng loạt từ PDF/Ảnh/Word/LaTeX vào đúng thư mục hoặc soạn câu hỏi mới."
              action={
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    to={importHref}
                    className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    {activeFolderInfo ? "Nhập vào thư mục này" : "Nhập tài liệu"}
                  </Link>
                  <Link
                    to={newQuestionHref}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                  >
                    <Plus className="h-4 w-4" />
                    Tạo câu hỏi mới
                  </Link>
                </div>
              }
            />
          ) : (
            <div className="space-y-3">
              {/* List master selection header */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs">
                <label className="inline-flex cursor-pointer items-center gap-2 font-semibold text-slate-700">
                  <input
                    type="checkbox"
                    checked={allVisibleSelected}
                    onChange={toggleSelectAllVisible}
                    className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                  />
                  Chọn tất cả trang này ({visibleItems.length} câu)
                </label>
                <span className="text-slate-500">
                  Hiển thị {data.items.length} / {data.total} câu hỏi
                </span>
              </div>

              {data.items.map((q) => {
                const isSelected = selectedIds.has(q.id);
                const statusBusy = patchStatus.isPending || deleteQuestion.isPending;
                return (
                  <div
                    key={q.id}
                    className={`rounded-xl border bg-white p-4 shadow-2xs transition-colors ${
                      isSelected ? "border-indigo-400 ring-2 ring-indigo-100" : "border-slate-200"
                    }`}
                  >
                    <div className="mb-3 flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <input
                          type="checkbox"
                          aria-label={`Chọn câu hỏi ${q.code ?? q.id}`}
                          checked={isSelected}
                          onChange={() => toggleSelectOne(q.id)}
                          className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                        />
                        {q.code && (
                          <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs font-semibold text-white">
                            {q.code}
                          </span>
                        )}
                        <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">
                          {QUESTION_TYPE_LABELS[q.question_type] || q.question_type}
                        </span>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-700">
                          {COGNITIVE_LEVEL_LABELS[q.cognitive_level] || q.cognitive_level}
                        </span>
                        <span
                          className={`rounded px-2 py-0.5 text-xs font-semibold ${statusBadgeClasses(
                            q.status,
                          )}`}
                        >
                          {QUESTION_STATUS_LABELS[q.status] || q.status}
                        </span>
                        {q.qa_warnings.length > 0 && (
                          <span
                            title={q.qa_warnings.map((w) => `[${w.code}] ${w.message}`).join("\n")}
                            className="inline-flex items-center gap-1 rounded bg-orange-50 px-2 py-0.5 text-xs font-medium text-orange-800"
                          >
                            <AlertTriangle className="h-3 w-3" />
                            {q.qa_warnings.length} cảnh báo QA
                          </span>
                        )}
                        {(q.taxonomy_node_ids ?? []).map((fid) => {
                          const folder = folderMap.get(fid);
                          if (!folder) return null;
                          return (
                            <button
                              key={fid}
                              type="button"
                              onClick={() => selectView({ kind: "folder", folderId: fid })}
                              title={`Lọc theo thư mục ${folder.path}`}
                              className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50/70 px-2 py-0.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                            >
                              <Folder className="h-3 w-3 text-amber-500" />
                              {folder.name}
                            </button>
                          );
                        })}
                        {(q.tag_ids ?? []).map((tid) => {
                          const tag = tagMap.get(tid);
                          if (!tag) return null;
                          return (
                            <span
                              key={tid}
                              className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700"
                            >
                              #{tag.name}
                            </span>
                          );
                        })}
                        {q.source_label && (
                          <span className="text-xs text-slate-500">{q.source_label}</span>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        {q.status !== "approved" ? (
                          <button
                            type="button"
                            disabled={statusBusy}
                            onClick={() => void handleStatusChange(q.id, "approved")}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Xuất bản
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={statusBusy}
                            onClick={() => void handleStatusChange(q.id, "draft")}
                            className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-100 disabled:opacity-50"
                          >
                            Bỏ xuất bản
                          </button>
                        )}

                        {q.status !== "archived" ? (
                          <button
                            type="button"
                            disabled={statusBusy}
                            onClick={() => void handleStatusChange(q.id, "archived")}
                            className="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                          >
                            <Archive className="h-3.5 w-3.5" />
                            Lưu trữ
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={statusBusy}
                            onClick={() => void handleStatusChange(q.id, "draft")}
                            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                          >
                            <RotateCcw className="h-3.5 w-3.5" />
                            Khôi phục
                          </button>
                        )}

                        <Link
                          to={`/questions/${q.id}/edit`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          <Edit2 className="h-3.5 w-3.5" />
                          Sửa
                        </Link>

                        <button
                          type="button"
                          disabled={statusBusy}
                          onClick={() => void handleHardDeleteOne(q.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Xóa
                        </button>
                      </div>
                    </div>

                    <QuestionCardBody
                      questionType={q.question_type}
                      stemBlocks={q.stem_blocks}
                      payload={q.payload_json}
                      solutionBlocks={q.solution_blocks}
                      showSolution={showSolution}
                    />
                  </div>
                );
              })}

              {totalPages > 1 && (
                <div className="flex items-center justify-center gap-2 pt-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => p - 1)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm disabled:opacity-40"
                  >
                    Trước
                  </button>
                  <span className="text-sm text-slate-600">
                    Trang {page} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => p + 1)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm disabled:opacity-40"
                  >
                    Sau
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
