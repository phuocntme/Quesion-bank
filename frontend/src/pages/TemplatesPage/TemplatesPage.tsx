import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  Loader2,
  Play,
  Plus,
  Save,
  Sigma,
  Sparkles,
  Trash2,
} from "lucide-react";
import { PageHeader } from "../../components/ui";
import { Link } from "react-router-dom";
import {
  useCreateTemplate,
  useDeleteTemplate,
  useGenerateQuestionsFromTemplate,
  usePreviewTemplateDraft,
  useTemplates,
  useUpdateTemplate,
} from "../../api/hooks";
import type {
  CognitiveLevel,
  ContentBlock,
  ParamKind,
  QuestionTemplateBase,
  QuestionType,
  TemplateExprSpec,
  TemplateParamSpec,
  TemplatePreviewOut,
} from "../../api/types";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import { COGNITIVE_LEVEL_LABELS, QUESTION_TYPE_LABELS } from "../../utils/labels";
import { STARTER_GROUPED_STATS_TEMPLATE, STARTER_TEMPLATES } from "./starterTemplates";

const PARAM_KINDS: Array<{ value: ParamKind; label: string }> = [
  { value: "randint", label: "Số nguyên ngẫu nhiên" },
  { value: "nonzero_int", label: "Số nguyên khác 0" },
  { value: "choice", label: "Chọn từ danh sách" },
  { value: "rational", label: "Số hữu tỉ" },
  { value: "grouped_freq_list", label: "Dãy tần số ghép nhóm" },
  { value: "uniform_round", label: "Số thực làm tròn" },
];

export function TemplatesPage() {
  const { data: templates = [], isLoading } = useTemplates();
  const createTpl = useCreateTemplate();
  const updateTpl = useUpdateTemplate();
  const deleteTpl = useDeleteTemplate();
  const previewDraft = usePreviewTemplateDraft();
  const generateQuestions = useGenerateQuestionsFromTemplate();

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [name, setName] = useState(STARTER_GROUPED_STATS_TEMPLATE.name);
  const [description, setDescription] = useState(STARTER_GROUPED_STATS_TEMPLATE.description ?? "");
  const [questionType, setQuestionType] = useState<QuestionType>(
    STARTER_GROUPED_STATS_TEMPLATE.question_type,
  );
  const [cognitiveLevel, setCognitiveLevel] = useState<CognitiveLevel>(
    STARTER_GROUPED_STATS_TEMPLATE.cognitive_level,
  );
  const [params, setParams] = useState<TemplateParamSpec[]>(
    STARTER_GROUPED_STATS_TEMPLATE.params_schema_json,
  );
  const [expressions, setExpressions] = useState<TemplateExprSpec[]>(
    STARTER_GROUPED_STATS_TEMPLATE.expressions_json,
  );
  const [constraintsText, setConstraintsText] = useState(
    STARTER_GROUPED_STATS_TEMPLATE.constraints_json.join("\n"),
  );
  const [stemJson, setStemJson] = useState(
    JSON.stringify(STARTER_GROUPED_STATS_TEMPLATE.stem_template, null, 2),
  );
  const [payloadJson, setPayloadJson] = useState(
    JSON.stringify(STARTER_GROUPED_STATS_TEMPLATE.payload_template, null, 2),
  );
  const [solutionJson, setSolutionJson] = useState(
    JSON.stringify(STARTER_GROUPED_STATS_TEMPLATE.solution_template, null, 2),
  );

  const [previewCount, setPreviewCount] = useState("5");
  const [seed, setSeed] = useState("42");
  const [showAdvancedJson, setShowAdvancedJson] = useState(false);
  const [previewResult, setPreviewResult] = useState<TemplatePreviewOut | null>(null);
  const [generatedCountMsg, setGeneratedCountMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  function loadTemplateIntoEditor(tpl: QuestionTemplateBase, id: string | null) {
    setSelectedId(id);
    setName(tpl.name);
    setDescription(tpl.description ?? "");
    setQuestionType(tpl.question_type);
    setCognitiveLevel(tpl.cognitive_level);
    setParams(tpl.params_schema_json ?? []);
    setExpressions(tpl.expressions_json ?? []);
    setConstraintsText((tpl.constraints_json ?? []).join("\n"));
    setStemJson(JSON.stringify(tpl.stem_template ?? [], null, 2));
    setPayloadJson(JSON.stringify(tpl.payload_template ?? {}, null, 2));
    setSolutionJson(JSON.stringify(tpl.solution_template ?? [], null, 2));
    setPreviewResult(null);
    setGeneratedCountMsg(null);
    setErrorMsg(null);
    setStatusMsg(null);
  }

  useEffect(() => {
    if (!selectedId && templates.length > 0) {
      const first = templates[0];
      loadTemplateIntoEditor(first, first.id);
    }
  }, [templates, selectedId]);

  function buildTemplatePayload(): QuestionTemplateBase | null {
    try {
      const parsedStem = JSON.parse(stemJson) as Record<string, unknown>[];
      const parsedPayload = JSON.parse(payloadJson) as Record<string, unknown>;
      const parsedSolution = JSON.parse(solutionJson) as Record<string, unknown>[];
      return {
        name: name.trim() || "Template chưa đặt tên",
        description: description.trim() || null,
        question_type: questionType,
        cognitive_level: cognitiveLevel,
        taxonomy_node_ids: [],
        tag_names: ["sympy-template"],
        params_schema_json: params,
        expressions_json: expressions,
        constraints_json: constraintsText
          .split("\n")
          .map((s) => s.trim())
          .filter(Boolean),
        stem_template: parsedStem,
        payload_template: parsedPayload,
        solution_template: parsedSolution,
        figure_templates_json: [],
        validation_profile_code: "cv_7991_thpt",
      };
    } catch {
      setErrorMsg("Cú pháp JSON ở Đề bài / Đáp án / Lời giải không hợp lệ.");
      return null;
    }
  }

  async function handleSave(): Promise<string | null> {
    setErrorMsg(null);
    setStatusMsg(null);
    const tpl = buildTemplatePayload();
    if (!tpl) return null;

    try {
      if (selectedId) {
        await updateTpl.mutateAsync({ id: selectedId, ...tpl });
        setStatusMsg("Đã cập nhật template SymPy.");
        return selectedId;
      }
      const created = await createTpl.mutateAsync(tpl);
      setSelectedId(created.id);
      setStatusMsg("Đã lưu template mới vào thư viện.");
      return created.id;
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu template thất bại.");
      return null;
    }
  }

  async function handlePreview() {
    setErrorMsg(null);
    setStatusMsg(null);
    const tpl = buildTemplatePayload();
    if (!tpl) return;
    try {
      const res = await previewDraft.mutateAsync({
        template: tpl,
        count: Math.max(1, Math.min(25, Number(previewCount) || 5)),
        seed: Number(seed) || 42,
      });
      setPreviewResult(res);
      setStatusMsg(
        `Đã sinh thử ${res.samples.length} biến thể trong Sandbox AST (${res.attempts_used} lượt thử).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Chạy thử SymPy thất bại.");
    }
  }

  async function handleGenerateToBank() {
    setErrorMsg(null);
    setGeneratedCountMsg(null);
    const targetId = selectedId ?? (await handleSave());
    if (!targetId) return;
    try {
      const res = await generateQuestions.mutateAsync({
        id: targetId,
        count: Math.max(1, Math.min(50, Number(previewCount) || 5)),
        seed: Number(seed) || 42,
      });
      setGeneratedCountMsg(
        `Đã sinh và lưu ${res.created_count} câu hỏi mới (trạng thái draft) vào Kho câu hỏi.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Sinh câu hỏi từ template thất bại.");
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <PageHeader
        icon={<Sigma className="h-5 w-5" />}
        title="Mẫu câu tự sinh (Tạo hàng loạt đề tương tự)"
        badge="Tự động đổi số"
        description="Chọn mẫu bài toán có sẵn, điều chỉnh khoảng giá trị tham số và sinh hàng loạt câu hỏi mới đưa vào kho."
        actions={
          <div className="flex flex-wrap gap-2">
            {STARTER_TEMPLATES.map((st) => (
              <button
                key={st.id}
                type="button"
                onClick={() => loadTemplateIntoEditor(st.template, null)}
                className="inline-flex items-center gap-1 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {st.label}
              </button>
            ))}
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Sidebar: Saved Templates */}
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs lg:col-span-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold tracking-wide text-slate-500 uppercase">
              Thư viện mẫu đã lưu ({templates.length})
            </h3>
            <button
              type="button"
              onClick={() => loadTemplateIntoEditor(STARTER_GROUPED_STATS_TEMPLATE, null)}
              className="inline-flex items-center gap-1 rounded bg-slate-900 px-2 py-1 text-xs font-medium text-white hover:bg-slate-800"
            >
              <Plus className="h-3 w-3" />
              Mới
            </button>
          </div>

          {isLoading ? (
            <p className="text-xs text-slate-400">Đang tải...</p>
          ) : templates.length === 0 ? (
            <p className="text-xs text-slate-500">
              Chưa có mẫu nào được lưu. Chọn 1 mẫu khởi tạo phía trên rồi bấm Lưu mẫu.
            </p>
          ) : (
            <div className="space-y-1.5">
              {templates.map((t) => (
                <div
                  key={t.id}
                  className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-xs ${
                    selectedId === t.id
                      ? "border-blue-500 bg-blue-50"
                      : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => loadTemplateIntoEditor(t, t.id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <div className="truncate font-semibold text-slate-800">{t.name}</div>
                    <div className="text-[11px] text-slate-500">
                      {QUESTION_TYPE_LABELS[t.question_type]}
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      if (window.confirm(`Xóa template "${t.name}"?`)) {
                        deleteTpl.mutate(t.id);
                        if (selectedId === t.id) setSelectedId(null);
                      }
                    }}
                    className="rounded p-1 text-red-500 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Main Editor & Live Samples */}
        <div className="space-y-4 lg:col-span-9">
          <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-700">Tên mẫu câu hỏi</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Loại câu hỏi</label>
                <select
                  value={questionType}
                  onChange={(e) => setQuestionType(e.target.value as QuestionType)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Mức độ nhận thức</label>
                <select
                  value={cognitiveLevel}
                  onChange={(e) => setCognitiveLevel(e.target.value as CognitiveLevel)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Params & Expressions */}
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-700">Tham số ngẫu nhiên</span>
                  <button
                    type="button"
                    onClick={() =>
                      setParams((prev) => [
                        ...prev,
                        { name: `p${prev.length + 1}`, kind: "randint", low: 1, high: 9 },
                      ])
                    }
                    className="rounded border border-slate-300 bg-white px-2 py-0.5 text-xs text-blue-700"
                  >
                    + Tham số
                  </button>
                </div>
                {params.map((p, idx) => (
                  <div key={idx} className="grid grid-cols-12 items-center gap-1.5 text-xs">
                    <input
                      type="text"
                      value={p.name}
                      onChange={(e) =>
                        setParams((prev) =>
                          prev.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x)),
                        )
                      }
                      className="col-span-2 rounded border border-slate-300 bg-white px-2 py-1 font-mono"
                    />
                    <select
                      value={p.kind}
                      onChange={(e) =>
                        setParams((prev) =>
                          prev.map((x, i) =>
                            i === idx ? { ...x, kind: e.target.value as ParamKind } : x,
                          ),
                        )
                      }
                      className="col-span-5 rounded border border-slate-300 bg-white px-2 py-1"
                    >
                      {PARAM_KINDS.map((k) => (
                        <option key={k.value} value={k.value}>
                          {k.label}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      value={p.low ?? 1}
                      onChange={(e) =>
                        setParams((prev) =>
                          prev.map((x, i) => (i === idx ? { ...x, low: Number(e.target.value) } : x)),
                        )
                      }
                      className="col-span-2 rounded border border-slate-300 bg-white px-2 py-1"
                      title="Giá trị nhỏ nhất"
                    />
                    <input
                      type="number"
                      value={p.high ?? 10}
                      onChange={(e) =>
                        setParams((prev) =>
                          prev.map((x, i) => (i === idx ? { ...x, high: Number(e.target.value) } : x)),
                        )
                      }
                      className="col-span-2 rounded border border-slate-300 bg-white px-2 py-1"
                      title="Giá trị lớn nhất"
                    />
                    <button
                      type="button"
                      onClick={() => setParams((prev) => prev.filter((_, i) => i !== idx))}
                      className="col-span-1 text-red-500 hover:bg-red-50"
                    >
                      <Trash2 className="mx-auto h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>

              <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-700">Biểu thức tự tính toán</span>
                  <button
                    type="button"
                    onClick={() =>
                      setExpressions((prev) => [...prev, { name: `v${prev.length + 1}`, expr: "a + b" }])
                    }
                    className="rounded border border-slate-300 bg-white px-2 py-0.5 text-xs text-blue-700"
                  >
                    + Biểu thức
                  </button>
                </div>
                {expressions.map((ex, idx) => (
                  <div key={idx} className="grid grid-cols-12 gap-1.5 text-xs">
                    <input
                      type="text"
                      value={ex.name}
                      onChange={(e) =>
                        setExpressions((prev) =>
                          prev.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x)),
                        )
                      }
                      className="col-span-4 rounded border border-slate-300 bg-white px-1.5 py-1 font-mono"
                    />
                    <input
                      type="text"
                      value={ex.expr}
                      onChange={(e) =>
                        setExpressions((prev) =>
                          prev.map((x, i) => (i === idx ? { ...x, expr: e.target.value } : x)),
                        )
                      }
                      className="col-span-7 rounded border border-slate-300 bg-white px-1.5 py-1 font-mono"
                    />
                    <button
                      type="button"
                      onClick={() => setExpressions((prev) => prev.filter((_, i) => i !== idx))}
                      className="col-span-1 text-red-500 hover:bg-red-50"
                    >
                      <Trash2 className="mx-auto h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50/70">
              <button
                type="button"
                aria-expanded={showAdvancedJson}
                onClick={() => setShowAdvancedJson((v) => !v)}
                className="flex w-full items-center justify-between px-3.5 py-2.5 text-left text-xs font-semibold text-slate-700 hover:bg-slate-100/70"
              >
                <span>
                  Tùy chỉnh nâng cao (Cấu trúc JSON & Ràng buộc — mặc định đã cấu hình sẵn)
                </span>
                <ChevronDown
                  className={`h-4 w-4 text-slate-500 transition-transform ${
                    showAdvancedJson ? "rotate-180" : ""
                  }`}
                />
              </button>

              {showAdvancedJson && (
                <div className="space-y-3 border-t border-slate-200 bg-white p-3.5">
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Ràng buộc (mỗi dòng 1 biểu thức Python an toàn)
                      </label>
                      <textarea
                        rows={3}
                        value={constraintsText}
                        onChange={(e) => setConstraintsText(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Mẫu payload JSON (đáp án)
                      </label>
                      <textarea
                        rows={3}
                        value={payloadJson}
                        onChange={(e) => setPayloadJson(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Mẫu Đề bài JSON (ContentBlock[])
                      </label>
                      <textarea
                        rows={6}
                        value={stemJson}
                        onChange={(e) => setStemJson(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Mẫu Lời giải JSON (ContentBlock[])
                      </label>
                      <textarea
                        rows={6}
                        value={solutionJson}
                        onChange={(e) => setSolutionJson(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Action Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-3">
              <div className="flex items-center gap-2 text-xs">
                <label className="flex items-center gap-1">
                  Số mẫu:
                  <input
                    type="number"
                    min={1}
                    max={50}
                    value={previewCount}
                    onChange={(e) => setPreviewCount(e.target.value)}
                    className="w-14 rounded border border-slate-300 px-2 py-1"
                  />
                </label>
                <label className="flex items-center gap-1">
                  Mã ngẫu nhiên:
                  <input
                    type="number"
                    value={seed}
                    onChange={(e) => setSeed(e.target.value)}
                    className="w-20 rounded border border-slate-300 px-2 py-1"
                  />
                </label>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void handleSave()}
                  disabled={createTpl.isPending || updateTpl.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Save className="h-3.5 w-3.5" />
                  Lưu mẫu
                </button>
                <button
                  type="button"
                  onClick={() => void handlePreview()}
                  disabled={previewDraft.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {previewDraft.isPending ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Play className="h-3.5 w-3.5" />
                  )}
                  Xem thử câu sinh ra
                </button>
                <button
                  type="button"
                  onClick={() => void handleGenerateToBank()}
                  disabled={generateQuestions.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  <Sigma className="h-3.5 w-3.5" />
                  Lưu vào Kho câu hỏi (Nháp)
                </button>
              </div>
            </div>
          </div>

          {statusMsg && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
              {statusMsg}
            </div>
          )}
          {generatedCountMsg && (
            <div className="flex items-center justify-between rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
              <span className="inline-flex items-center gap-2 font-medium">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                {generatedCountMsg}
              </span>
              <Link to="/questions" className="font-semibold text-blue-700 hover:underline">
                Mở Kho câu hỏi →
              </Link>
            </div>
          )}
          {errorMsg && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
              {errorMsg}
            </div>
          )}

          {/* Live Samples */}
          {previewResult && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold text-slate-800">
                Kết quả chạy thử ({previewResult.samples.length} biến thể)
              </h3>
              {previewResult.samples.map((s) => (
                <div
                  key={s.sample_index}
                  className="space-y-2 rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2 text-xs">
                    <span className="font-bold text-slate-900">Biến thể #{s.sample_index + 1}</span>
                    <code className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700">
                      {JSON.stringify(s.variables)}
                    </code>
                  </div>
                  <QuestionCardBody
                    questionType={questionType}
                    stemBlocks={s.stem_blocks as unknown as ContentBlock[]}
                    payload={s.payload_json}
                    solutionBlocks={s.solution_blocks as unknown as ContentBlock[]}
                    showSolution={true}
                  />
                  {s.warnings.length > 0 && (
                    <div className="flex items-center gap-1.5 rounded bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                      {s.warnings.map((w) => String(w.message ?? w.code ?? "")).join("; ")}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
