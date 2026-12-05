import { useMemo, useState } from "react";
import { AlertTriangle, BookCopy, Check, CheckCheck, Edit3, X } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import {
  useApproveCleanItems,
  useApproveImportItem,
  useCreateExamsFromImport,
  useImportItems,
  useImportJob,
  useRejectImportItem,
  useTaxonomyTree,
  useUpdateImportItem,
} from "../api/hooks";
import type {
  ContentBlock,
  ImportItem,
  McqOption,
  McqPayload,
  ShortAnswerPayload,
  TrueFalsePayload,
  TrueFalseStatement,
} from "../api/types";
import { QuestionCardBody } from "../components/questions/QuestionCardView";
import {
  COGNITIVE_LEVEL_LABELS,
  flattenTaxonomyTree,
  MATCH_STATUS_LABELS,
  QUESTION_TYPE_LABELS,
} from "../utils/labels";

const PERSISTENT_WARNING_CODES = new Set([
  "LEGACY_OLE_EQUATION",
  "OMML_UNSUPPORTED_TAG",
  "UNSAFE_SVG_SKIPPED",
]);

function firstRichText(blocks: ContentBlock[]): string {
  const b = blocks.find((x) => x.type === "rich_text");
  return b && b.type === "rich_text" ? b.text : "";
}

function replaceFirstRichText(blocks: ContentBlock[], text: string): ContentBlock[] {
  const idx = blocks.findIndex((x) => x.type === "rich_text");
  if (idx === -1) {
    return text.trim() ? [{ type: "rich_text", text }, ...blocks] : blocks;
  }
  const copy = [...blocks];
  copy[idx] = { type: "rich_text", text };
  return copy;
}

function buildFallbackMcqOptions(): McqOption[] {
  return ["A", "B", "C", "D"].map((key) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_correct: key === "A",
    lock_position: false,
  }));
}

function buildFallbackTfStatements(): TrueFalseStatement[] {
  return ["a", "b", "c", "d"].map((key) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_true: null,
    lock_position: false,
    explanation_blocks: [],
  }));
}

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

  const [editing, setEditing] = useState<ImportItem | null>(null);
  const [editStemText, setEditStemText] = useState("");
  const [editSolText, setEditSolText] = useState("");
  const [editCogLevel, setEditCogLevel] = useState("th");
  const [editTaxIds, setEditTaxIds] = useState<string[]>([]);
  const [editTagNamesInput, setEditTagNamesInput] = useState("");
  const [editMcqOptions, setEditMcqOptions] = useState<McqOption[]>([]);
  const [editMcqCorrect, setEditMcqCorrect] = useState("A");
  const [editTfStatements, setEditTfStatements] = useState<TrueFalseStatement[]>([]);
  const [editTfTruths, setEditTfTruths] = useState<Record<string, boolean | null>>({});
  const [editShortAns, setEditShortAns] = useState("");
  const [dismissWarningCodes, setDismissWarningCodes] = useState<string[]>([]);

  function openEditor(item: ImportItem) {
    setErrorMsg(null);
    setEditing(item);
    setEditStemText(firstRichText(item.stem_blocks));
    setEditSolText(firstRichText(item.solution_blocks));
    setEditCogLevel(item.cognitive_level);
    setEditTaxIds(item.taxonomy_node_ids ?? []);
    setEditTagNamesInput((item.tag_names ?? []).join(", "));
    setDismissWarningCodes([]);
    if (item.question_type === "mcq") {
      const mcq = item.payload_json as unknown as McqPayload;
      const opts = mcq.options?.length ? mcq.options : buildFallbackMcqOptions();
      setEditMcqOptions(opts);
      const found = opts.find((o) => o.is_correct);
      setEditMcqCorrect(found?.key ?? opts[0]?.key ?? "A");
    } else if (item.question_type === "true_false") {
      const tf = item.payload_json as unknown as TrueFalsePayload;
      const stmts = tf.statements?.length ? tf.statements : buildFallbackTfStatements();
      setEditTfStatements(stmts);
      const map: Record<string, boolean | null> = {};
      stmts.forEach((s) => {
        map[s.key] = s.is_true;
      });
      setEditTfTruths(map);
    } else if (item.question_type === "short_answer") {
      const sa = item.payload_json as unknown as ShortAnswerPayload;
      setEditShortAns(sa.answer_display ?? "");
    }
  }

  async function saveInlineEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!editing) return;
    setErrorMsg(null);

    let nextPayload = { ...editing.payload_json };
    if (editing.question_type === "mcq") {
      const mcq = editing.payload_json as unknown as McqPayload;
      nextPayload = {
        ...mcq,
        options: editMcqOptions.map((o) => ({
          ...o,
          blocks: replaceFirstRichText(o.blocks ?? [], firstRichText(o.blocks ?? [])),
          is_correct: o.key === editMcqCorrect,
        })),
      };
    } else if (editing.question_type === "true_false") {
      const tf = editing.payload_json as unknown as TrueFalsePayload;
      nextPayload = {
        ...tf,
        statements: editTfStatements.map((s) => ({
          ...s,
          blocks: replaceFirstRichText(s.blocks ?? [], firstRichText(s.blocks ?? [])),
          is_true: s.key in editTfTruths ? editTfTruths[s.key] : s.is_true,
        })),
      };
    } else if (editing.question_type === "short_answer") {
      const sa = editing.payload_json as unknown as ShortAnswerPayload;
      nextPayload = {
        ...sa,
        answer_display: editShortAns.trim(),
        accepted_values: editShortAns.trim() ? [editShortAns.trim()] : [],
      };
    }

    const parsedTagNames = editTagNamesInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      await updateItem.mutateAsync({
        itemId: editing.id,
        body: {
          cognitive_level: editCogLevel,
          stem_blocks: replaceFirstRichText(editing.stem_blocks, editStemText),
          payload_json: nextPayload,
          solution_blocks: replaceFirstRichText(editing.solution_blocks, editSolText),
          taxonomy_node_ids: editTaxIds,
          tag_names: parsedTagNames,
          ...(dismissWarningCodes.length > 0 ? { dismiss_warning_codes: dismissWarningCodes } : {}),
        },
      });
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
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/50">
          <form
            onSubmit={saveInlineEdit}
            className="flex h-full w-full max-w-2xl flex-col overflow-y-auto bg-white p-6 shadow-2xl"
          >
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-lg font-bold text-slate-900">
                Sửa nhanh: {editing.source_label}
              </h3>
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Mức độ nhận thức
                  </label>
                  <select
                    value={editCogLevel}
                    onChange={(e) => setEditCogLevel(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, label]) => (
                      <option key={k} value={k}>
                        {label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Gắn nhánh phân loại (Taxonomy)
                  </label>
                  <select
                    multiple
                    value={editTaxIds}
                    onChange={(e) =>
                      setEditTaxIds(Array.from(e.target.selectedOptions, (o) => o.value))
                    }
                    className="h-24 w-full rounded-lg border border-slate-300 px-2 py-1 text-xs"
                  >
                    {flatTax.map((n) => (
                      <option key={n.id} value={n.id}>
                        {n.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Nhãn / Tag (phân cách bằng dấu phẩy)
                </label>
                <input
                  type="text"
                  value={editTagNamesInput}
                  onChange={(e) => setEditTagNamesInput(e.target.value)}
                  placeholder="VD: Hàm số, Cực trị, Đề minh họa"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Nội dung đề bài (Văn bản + LaTeX)
                </label>
                <textarea
                  rows={4}
                  value={editStemText}
                  onChange={(e) => setEditStemText(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
                />
              </div>

              {editing.question_type === "mcq" && (
                <div className="space-y-2">
                  <label className="block text-xs font-medium text-slate-700">
                    Phương án & Đáp án đúng (MCQ)
                  </label>
                  <div className="space-y-2">
                    {editMcqOptions.map((opt, idx) => (
                      <div
                        key={opt.key}
                        className="flex items-start gap-2 rounded-lg border border-slate-200 p-2"
                      >
                        <input
                          type="radio"
                          name="mcq-correct"
                          checked={editMcqCorrect === opt.key}
                          onChange={() => setEditMcqCorrect(opt.key)}
                          className="mt-2"
                          title="Đáp án đúng"
                        />
                        <span className="mt-1.5 w-5 text-sm font-bold">{opt.key}.</span>
                        <input
                          type="text"
                          value={firstRichText(opt.blocks ?? [])}
                          onChange={(e) =>
                            setEditMcqOptions((prev) =>
                              prev.map((o, i) =>
                                i === idx
                                  ? {
                                      ...o,
                                      blocks: replaceFirstRichText(o.blocks ?? [], e.target.value),
                                    }
                                  : o,
                              ),
                            )
                          }
                          className="flex-1 rounded border border-slate-300 px-2.5 py-1 font-mono text-xs"
                        />
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {editing.question_type === "true_false" && (
                <div className="space-y-2">
                  <label className="block text-xs font-medium text-slate-700">
                    Mệnh đề & Đáp án Đúng / Sai
                  </label>
                  <div className="space-y-2">
                    {editTfStatements.map((stmt, idx) => (
                      <div
                        key={stmt.key}
                        className="flex items-start gap-2 rounded-lg border border-slate-200 p-2"
                      >
                        <span className="mt-1.5 text-sm font-semibold text-blue-800">
                          {stmt.key})
                        </span>
                        <input
                          type="text"
                          value={firstRichText(stmt.blocks ?? [])}
                          onChange={(e) =>
                            setEditTfStatements((prev) =>
                              prev.map((s, i) =>
                                i === idx
                                  ? {
                                      ...s,
                                      blocks: replaceFirstRichText(s.blocks ?? [], e.target.value),
                                    }
                                  : s,
                              ),
                            )
                          }
                          className="flex-1 rounded border border-slate-300 px-2.5 py-1 font-mono text-xs"
                        />
                        <select
                          value={
                            editTfTruths[stmt.key] === true
                              ? "true"
                              : editTfTruths[stmt.key] === false
                                ? "false"
                                : ""
                          }
                          onChange={(e) =>
                            setEditTfTruths({
                              ...editTfTruths,
                              [stmt.key]:
                                e.target.value === "true"
                                  ? true
                                  : e.target.value === "false"
                                    ? false
                                    : null,
                            })
                          }
                          className="rounded border border-slate-300 px-2 py-1 text-xs"
                        >
                          <option value="">--</option>
                          <option value="true">Đúng</option>
                          <option value="false">Sai</option>
                        </select>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {editing.question_type === "short_answer" && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Đáp số trả lời ngắn
                  </label>
                  <input
                    type="text"
                    value={editShortAns}
                    onChange={(e) => setEditShortAns(e.target.value)}
                    className="w-48 rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
                  />
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Lời giải chi tiết (Văn bản + LaTeX)
                </label>
                <textarea
                  rows={5}
                  value={editSolText}
                  onChange={(e) => setEditSolText(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
                />
              </div>

              {editing.warnings_json.some((w) => PERSISTENT_WARNING_CODES.has(w.code)) && (
                <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3">
                  <div className="text-xs font-semibold text-amber-900">
                    Xác nhận bỏ qua cảnh báo kỹ thuật (tùy chọn)
                  </div>
                  {Array.from(
                    new Map(
                      editing.warnings_json
                        .filter((w) => PERSISTENT_WARNING_CODES.has(w.code))
                        .map((w) => [w.code, w]),
                    ).values(),
                  ).map((w) => (
                    <label
                      key={w.code}
                      className="flex items-start gap-2 text-xs text-amber-900"
                    >
                      <input
                        type="checkbox"
                        checked={dismissWarningCodes.includes(w.code)}
                        onChange={(e) =>
                          setDismissWarningCodes((prev) =>
                            e.target.checked
                              ? [...prev, w.code]
                              : prev.filter((c) => c !== w.code),
                          )
                        }
                        className="mt-0.5"
                      />
                      <span>
                        Đã kiểm tra và bỏ qua <strong>[{w.code}]</strong>: {w.message}
                      </span>
                    </label>
                  ))}
                </div>
              )}

              {errorMsg && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {errorMsg}
                </div>
              )}
            </div>

            <div className="mt-6 flex justify-end gap-2 border-t border-slate-200 pt-4">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={updateItem.isPending}
                className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                {updateItem.isPending ? "Đang lưu..." : "Lưu & Kiểm định lại"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
