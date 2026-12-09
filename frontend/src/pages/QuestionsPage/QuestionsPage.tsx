import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Archive, BookOpen, Edit2, Eye, EyeOff, Plus, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { useDeleteQuestion, useQuestions, useTags, useTaxonomyTree } from "../../api/hooks";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import { EmptyState, PageHeader } from "../../components/ui";
import {
  COGNITIVE_LEVEL_LABELS,
  flattenTaxonomyTree,
  QUESTION_STATUS_LABELS,
  QUESTION_TYPE_LABELS,
} from "../../utils/labels";

export function QuestionsPage() {
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [qType, setQType] = useState("");
  const [cogLevel, setCogLevel] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [taxId, setTaxId] = useState("");
  const [tagId, setTagId] = useState("");
  const [page, setPage] = useState(1);
  const [showSolution, setShowSolution] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(search);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [search]);

  const { data: tree = [] } = useTaxonomyTree();
  const { data: tags = [] } = useTags();
  const flatTax = useMemo(() => flattenTaxonomyTree(tree), [tree]);
  const tagMap = useMemo(() => new Map(tags.map((t) => [t.id, t])), [tags]);

  const { data, isLoading } = useQuestions({
    q: debouncedSearch || undefined,
    question_type: qType || undefined,
    cognitive_level: cogLevel || undefined,
    status: statusFilter || undefined,
    taxonomy_node_id: taxId || undefined,
    tag_id: tagId || undefined,
    page,
    page_size: 15,
  });

  const archiveQuestion = useDeleteQuestion();

  async function handleArchive(questionId: string) {
    if (!window.confirm("Bạn có chắc chắn muốn lưu trữ câu hỏi này không?")) return;
    setErrorMsg(null);
    try {
      await archiveQuestion.mutateAsync(questionId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu trữ câu hỏi thất bại.");
    }
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <PageHeader
        icon={<BookOpen className="h-5 w-5" />}
        title="Kho câu hỏi"
        description="Tìm kiếm câu hỏi theo nội dung, chuyên đề hoặc mức độ và kiểm tra hiển thị lời giải."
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
              to="/questions/new"
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Plus className="h-4 w-4" />
              Tạo câu hỏi mới
            </Link>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-6">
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

        <select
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

        <select
          value={taxId}
          onChange={(e) => {
            setTaxId(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
        >
          <option value="">Tất cả chuyên đề</option>
          {flatTax.map((n) => (
            <option key={n.id} value={n.id}>
              {n.label}
            </option>
          ))}
        </select>

        {tags.length > 0 && (
          <select
            value={tagId}
            onChange={(e) => {
              setTagId(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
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

      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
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
          title="Chưa có câu hỏi nào khớp bộ lọc"
          description="Bạn có thể nhập hàng loạt từ file Word (.docx), quét đề PDF/Ảnh hoặc tự soạn câu hỏi mới với Trợ lý LaTeX."
          action={
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/imports"
                className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                Nhập từ file Word
              </Link>
              <Link
                to="/questions/new"
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                <Plus className="h-4 w-4" />
                Tạo câu hỏi mới
              </Link>
            </div>
          }
        />
      ) : (
        <div className="space-y-4">
          <div className="text-xs text-slate-500">
            Hiển thị {data.items.length} / {data.total} câu hỏi
          </div>
          {data.items.map((q) => (
            <div key={q.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex flex-wrap items-center gap-2">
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
                  <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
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
                  {q.source_label && <span className="text-xs text-slate-500">{q.source_label}</span>}
                </div>
                <div className="flex items-center gap-2">
                  <Link
                    to={`/questions/${q.id}/edit`}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <Edit2 className="h-3.5 w-3.5" />
                    Sửa / Lịch sử
                  </Link>
                  {q.status !== "archived" && (
                    <button
                      type="button"
                      onClick={() => handleArchive(q.id)}
                      disabled={archiveQuestion.isPending}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs text-slate-500 hover:bg-red-50 hover:text-red-700"
                    >
                      <Archive className="h-3.5 w-3.5" />
                      Lưu trữ
                    </button>
                  )}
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
          ))}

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
  );
}
