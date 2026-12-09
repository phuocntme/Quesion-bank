import { useMemo, useState } from "react";
import { AlertTriangle, BookCopy, Check, CheckCheck, Copy, Edit3, Sparkles, X } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import {
  useAiStatus,
  useAiSuggestTags,
  useApproveCleanItems,
  useApproveImportItem,
  useCreateExamsFromImport,
  useImportItems,
  useImportJob,
  useRejectImportItem,
  useTaxonomyTree,
  useUpdateImportItem,
} from "../../api/hooks";
import type { ImportItem } from "../../api/types";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import {
  COGNITIVE_LEVEL_LABELS,
  flattenTaxonomyTree,
  MATCH_STATUS_LABELS,
  QUESTION_TYPE_LABELS,
} from "../../utils/labels";
import { StagingQuickEditModal } from "./StagingQuickEditModal";

export function ImportStagingPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const { data: job } = useImportJob(jobId);
  const { data: tree = [] } = useTaxonomyTree();
  const flatTax = useMemo(() => flattenTaxonomyTree(tree), [tree]);

  const [statusFilter, setStatusFilter] = useState("pending");
  const [warnFilter, setWarnFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [examFilter, setExamFilter] = useState("");
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);
  const [createdExamsBanner, setCreatedExamsBanner] = useState<{
    count: number;
    collectionId: string | null;
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: items = [], isLoading } = useImportItems(jobId, {
    status: statusFilter || undefined,
    has_warnings: warnFilter || undefined,
    question_type: typeFilter || undefined,
    exam_index: examFilter || undefined,
  });

  const approveOne = useApproveImportItem(jobId ?? "");
  const rejectOne = useRejectImportItem(jobId ?? "");
  const approveClean = useApproveCleanItems(jobId ?? "");
  const updateItem = useUpdateImportItem(jobId ?? "");
  const createExamsFromImport = useCreateExamsFromImport();
  const { data: aiStatus } = useAiStatus();
  const suggestTags = useAiSuggestTags();

  const [editing, setEditing] = useState<ImportItem | null>(null);
  const [aiBusyItemId, setAiBusyItemId] = useState<string | null>(null);

  async function handleAiSuggestTags(item: ImportItem) {
    setErrorMsg(null);
    setBannerMsg(null);
    setAiBusyItemId(item.id);
    try {
      const suggestion = await suggestTags.mutateAsync({ import_item_id: item.id });
      await updateItem.mutateAsync({
        itemId: item.id,
        body: {
          cognitive_level: suggestion.cognitive_level,
          taxonomy_node_ids: suggestion.taxonomy_node_ids,
          tag_names: suggestion.suggested_tags,
        },
      });
      setBannerMsg(
        `AI gợi ý gắn nhãn cho câu #${item.question_number}: ${suggestion.taxonomy_names.join(", ") || suggestion.cognitive_level}${suggestion.rationale ? ` (${suggestion.rationale})` : ""}`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "AI gợi ý gắn nhãn thất bại.");
    } finally {
      setAiBusyItemId(null);
    }
  }

  function openEditor(item: ImportItem) {
    setErrorMsg(null);
    setEditing(item);
  }

  async function handleSaveInlineEdit(itemId: string, body: Record<string, unknown>) {
    setErrorMsg(null);
    try {
      await updateItem.mutateAsync({ itemId, body });
      setEditing(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu chỉnh sửa câu hỏi thất bại.");
    }
  }

  async function handleApproveOne(itemId: string) {
    setErrorMsg(null);
    try {
      await approveOne.mutateAsync(itemId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Duyệt câu hỏi thất bại.");
    }
  }

  async function handleRejectOne(itemId: string) {
    setErrorMsg(null);
    try {
      await rejectOne.mutateAsync(itemId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Từ chối câu hỏi thất bại.");
    }
  }

  async function handleApproveClean() {
    setErrorMsg(null);
    try {
      const res = await approveClean.mutateAsync();
      setBannerMsg(
        `Đã duyệt nhanh ${res.approved_count} câu hỏi sạch vào kho (trạng thái draft). Bỏ qua ${res.skipped_count} câu có cảnh báo.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Duyệt nhanh câu sạch thất bại.");
    }
  }

  async function handleCreateExamsFromImport() {
    if (!jobId) return;
    setErrorMsg(null);
    setCreatedExamsBanner(null);
    try {
      const res = await createExamsFromImport.mutateAsync({
        importJobId: jobId,
        blueprint_code: job?.validation_profile_code ?? "cv_7991_thpt",
        create_collection: true,
        collection_title: job ? `Tuyển tập: ${job.exam_filename}` : undefined,
      });
      setCreatedExamsBanner({
        count: res.exams.length,
        collectionId: res.collection_id,
      });
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Không thể tạo đề và tuyển tập từ phiên import.",
      );
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/imports" className="text-xs font-medium text-blue-600 hover:underline">
            ← Quay lại Import DOCX
          </Link>
          <h2 className="mt-1 text-xl font-bold text-slate-900">
            Staging Review: {job?.exam_filename ?? "..."}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {job && job.approved_items > 0 && (
            <button
              type="button"
              onClick={() => void handleCreateExamsFromImport()}
              disabled={createExamsFromImport.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <BookCopy className="h-4 w-4" />
              {createExamsFromImport.isPending ? "Đang tạo..." : "Tạo nhanh đề & tuyển tập"}
            </button>
          )}
          <button
            type="button"
            onClick={handleApproveClean}
            disabled={approveClean.isPending || !job || job.clean_items === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            <CheckCheck className="h-4 w-4" />
            {approveClean.isPending
              ? "Đang duyệt..."
              : `Duyệt nhanh tất cả câu sạch (${job?.clean_items ?? 0})`}
          </button>
        </div>
      </div>

      {job && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-3.5">
            <div className="text-xs text-slate-500">Tổng số câu tách</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">{job.total_items}</div>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3.5">
            <div className="text-xs text-emerald-700">Câu sạch (0 cảnh báo)</div>
            <div className="mt-1 text-2xl font-bold text-emerald-700">{job.clean_items}</div>
          </div>
          <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-3.5">
            <div className="text-xs text-amber-700">Câu có cảnh báo QA</div>
            <div className="mt-1 text-2xl font-bold text-amber-700">{job.warning_items}</div>
          </div>
          <div className="rounded-xl border border-blue-200 bg-blue-50/50 p-3.5">
            <div className="text-xs text-blue-700">Đã duyệt vào kho</div>
            <div className="mt-1 text-2xl font-bold text-blue-700">{job.approved_items}</div>
          </div>
        </div>
      )}

      {bannerMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {bannerMsg}
        </div>
      )}

      {createdExamsBanner && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm text-blue-900">
          <span>
            Đã tạo {createdExamsBanner.count} đề thi
            {createdExamsBanner.collectionId ? " và 1 tuyển tập mới" : ""} từ các câu đã duyệt.
          </span>
          <Link
            to={
              createdExamsBanner.collectionId
                ? `/collections/${createdExamsBanner.collectionId}`
                : "/exams"
            }
            className="font-semibold text-blue-700 hover:underline"
          >
            {createdExamsBanner.collectionId ? "Mở tuyển tập →" : "Mở danh sách đề thi →"}
          </Link>
        </div>
      )}

      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">Tất cả trạng thái duyệt</option>
          <option value="pending">Chờ duyệt</option>
          <option value="approved">Đã duyệt</option>
          <option value="rejected">Đã từ chối</option>
        </select>
        <select
          value={warnFilter}
          onChange={(e) => setWarnFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">Tất cả cảnh báo</option>
          <option value="true">Chỉ câu có cảnh báo</option>
          <option value="false">Chỉ câu sạch</option>
        </select>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">Tất cả dạng câu</option>
          {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
        <input
          type="number"
          min={1}
          value={examFilter}
          onChange={(e) => setExamFilter(e.target.value)}
          placeholder="Đề số..."
          className="w-28 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        />
      </div>

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Đang tải danh sách câu hỏi staging...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          Không có câu hỏi nào phù hợp với bộ lọc hiện tại.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <div
              key={item.id}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">
                    {item.source_label || `Câu ${item.question_number}`}
                  </span>
                  <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">
                    {QUESTION_TYPE_LABELS[item.question_type] || item.question_type}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-700">
                    {COGNITIVE_LEVEL_LABELS[item.cognitive_level] || item.cognitive_level}
                  </span>
                  <span
                    className={`rounded px-2 py-0.5 text-xs font-medium ${
                      item.match_status === "matched"
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-amber-50 text-amber-800"
                    }`}
                  >
                    {MATCH_STATUS_LABELS[item.match_status] ?? item.match_status}
                  </span>
                </div>

                <div className="flex items-center gap-1.5">
                  {item.status === "pending" && (
                    <button
                      type="button"
                      disabled={!aiStatus?.enabled || aiBusyItemId === item.id}
                      onClick={() => void handleAiSuggestTags(item)}
                      title={
                        aiStatus?.enabled
                          ? "AI tự động phân loại mức độ, chuyên đề và thẻ"
                          : "Hãy bật 1 Provider trong Cấu hình AI để sử dụng"
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-45"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      {aiBusyItemId === item.id ? "Đang gợi ý..." : "AI gắn nhãn"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => openEditor(item)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    Sửa nhanh
                  </button>
                  {item.status === "pending" && (
                    <button
                      type="button"
                      onClick={() => handleApproveOne(item.id)}
                      disabled={approveOne.isPending}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Duyệt
                    </button>
                  )}
                  {item.status === "pending" && (
                    <button
                      type="button"
                      onClick={() => handleRejectOne(item.id)}
                      disabled={rejectOne.isPending}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-red-100 hover:text-red-700"
                    >
                      <X className="h-3.5 w-3.5" />
                      Từ chối
                    </button>
                  )}
                </div>
              </div>

              {item.warnings_json.length > 0 && (
                <div className="mb-3 space-y-1 rounded-lg border border-amber-200 bg-amber-50 p-2.5">
                  {item.warnings_json.map((w, idx) => (
                    <div key={idx} className="flex items-start gap-2 text-xs text-amber-900">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                      <span>
                        <strong>[{w.code}]</strong> {w.message}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {item.duplicate_candidates_json && item.duplicate_candidates_json.length > 0 && (
                <div className="mb-3 space-y-1 rounded-lg border border-orange-200 bg-orange-50 p-2.5">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-orange-900">
                    <Copy className="h-3.5 w-3.5 text-orange-600" />
                    Cảnh báo nghi trùng lặp ({item.duplicate_candidates_json.length})
                  </div>
                  {item.duplicate_candidates_json.map((cand, candIdx) => {
                    const isBatch = cand.source === "batch" || !cand.question_id;
                    return (
                      <div
                        key={`${cand.question_id ?? cand.peer_label ?? "dup"}-${candIdx}`}
                        className="flex flex-wrap items-center gap-2 text-xs text-orange-900"
                      >
                        <span className="rounded bg-orange-200 px-1.5 py-0.5 font-mono font-semibold">
                          {Math.round(cand.similarity * 100)}%
                        </span>
                        <span className="rounded bg-white/80 px-1.5 py-0.5 text-[11px] font-medium text-orange-800">
                          {isBatch ? "Trùng trong cùng tệp" : "Trùng trong kho"}
                        </span>
                        {cand.question_id ? (
                          <Link
                            to={`/questions/${cand.question_id}/edit`}
                            className="font-semibold text-blue-700 hover:underline"
                          >
                            {cand.code || cand.question_id.slice(0, 8)}
                          </Link>
                        ) : (
                          <span className="font-semibold text-orange-950">
                            {cand.peer_label || cand.code || "Câu khác trong lô"}
                          </span>
                        )}
                        <span className="truncate text-orange-800">{cand.stem_preview}</span>
                      </div>
                    );
                  })}
                </div>
              )}

              <QuestionCardBody
                questionType={item.question_type}
                stemBlocks={item.stem_blocks}
                payload={item.payload_json}
                solutionBlocks={item.solution_blocks}
                showSolution={true}
              />
            </div>
          ))}
        </div>
      )}

      {editing && (
        <StagingQuickEditModal
          key={editing.id}
          item={editing}
          flatTax={flatTax}
          isSaving={updateItem.isPending}
          errorMsg={errorMsg}
          onSave={(body) => handleSaveInlineEdit(editing.id, body)}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  );
}
