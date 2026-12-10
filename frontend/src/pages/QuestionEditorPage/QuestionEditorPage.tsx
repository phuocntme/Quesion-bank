import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Copy, Plus, Save, Sigma, Sparkles, Trash2, Wand2, X } from "lucide-react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { apiFetch } from "../../api/client";
import {
  uploadAssetFile,
  useAiDraftTemplate,
  useAiGenerateVariant,
  useAiSolveQuestion,
  useAiStatus,
  useCheckTextDuplicates,
  useCreateQuestion,
  useCreateTag,
  useCreateTemplate,
  useCreateVectorAsset,
  useQuestion,
  useQuestionVersions,
  useRestoreQuestionVersion,
  useTags,
  useTaxonomyTree,
  useUpdateQuestion,
  useUpdateVectorAsset,
} from "../../api/hooks";
import type {
  CognitiveLevel,
  ContentBlock,
  DuplicateCandidateOut,
  EssaySubQuestion,
  FigureRefBlock,
  FunctionPlot2DSpec,
  McqOption,
  QuestionStatus,
  QuestionType,
  TrueFalseStatement,
  VariationTableSpec,
  VectorAsset,
} from "../../api/types";
import { FunctionPlot2DBuilder } from "../../components/figures/FunctionPlot2DBuilder";
import { TikZEditorModal } from "../../components/figures/TikZEditorModal";
import { VariationTableBuilder } from "../../components/figures/VariationTableBuilder";
import { LatexComposerModal } from "../../components/math/LatexComposerModal";
import { QuestionCardBody } from "../../components/questions/QuestionCardView";
import {
  COGNITIVE_LEVEL_LABELS,
  flattenTaxonomyTree,
  QUESTION_STATUS_LABELS,
  QUESTION_TYPE_LABELS,
} from "../../utils/labels";
import { BlockListEditor } from "./BlockListEditor";
import {
  type BuilderModalState,
  defaultEssaySubs,
  defaultMcqOptions,
  defaultTfStatements,
  getFirstRichText,
  hasExtraNonTextBlocks,
  updateFirstRichText,
} from "./defaults";
import { VersionHistoryPanel } from "./VersionHistoryPanel";

export function QuestionEditorPage() {
  const { id } = useParams<{ id: string }>();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const initialFolderId = searchParams.get("folder");
  const initialStemFromStudio = useMemo(() => {
    const state = location.state as { initialStemText?: unknown } | null;
    return typeof state?.initialStemText === "string" ? state.initialStemText : "";
  }, [location.state]);

  const {
    data: existing,
    isLoading: isLoadingQuestion,
    isError: isLoadError,
    error: loadError,
  } = useQuestion(id);
  const { data: versions = [] } = useQuestionVersions(id);
  const { data: tree = [] } = useTaxonomyTree();
  const { data: tags = [] } = useTags();
  const flatTax = useMemo(() => flattenTaxonomyTree(tree), [tree]);

  const createQ = useCreateQuestion();
  const updateQ = useUpdateQuestion(id ?? "");
  const restoreVer = useRestoreQuestionVersion(id ?? "");
  const createTag = useCreateTag();
  const createVectorAsset = useCreateVectorAsset();
  const updateVectorAsset = useUpdateVectorAsset();
  const checkDup = useCheckTextDuplicates();
  const { data: aiStatus } = useAiStatus();
  const aiSolve = useAiSolveQuestion();
  const aiVariant = useAiGenerateVariant();
  const aiDraftTpl = useAiDraftTemplate();
  const createTemplate = useCreateTemplate();

  const [builderModal, setBuilderModal] = useState<BuilderModalState | null>(null);
  const [latexModalTarget, setLatexModalTarget] = useState<
    null | { kind: "mcq"; idx: number } | { kind: "tf"; idx: number } | { kind: "short_answer" }
  >(null);
  const [dupCandidates, setDupCandidates] = useState<DuplicateCandidateOut[] | null>(null);
  const [createdVariantId, setCreatedVariantId] = useState<string | null>(null);

  const [code, setCode] = useState("");
  const [questionType, setQuestionType] = useState<QuestionType>("mcq");
  const [cognitiveLevel, setCognitiveLevel] = useState<CognitiveLevel>("th");
  const [status, setStatus] = useState<QuestionStatus>("draft");
  const [sourceLabel, setSourceLabel] = useState("");
  const [shuffleLocked, setShuffleLocked] = useState(false);
  const [defaultPoints, setDefaultPoints] = useState("");
  const [taxIds, setTaxIds] = useState<string[]>([]);
  const [tagIds, setTagIds] = useState<string[]>([]);
  const [newTagName, setNewTagName] = useState("");
  const [stemBlocks, setStemBlocks] = useState<ContentBlock[]>([{ type: "rich_text", text: "" }]);
  const [solutionBlocks, setSolutionBlocks] = useState<ContentBlock[]>([
    { type: "rich_text", text: "" },
  ]);

  const [mcqOptions, setMcqOptions] = useState<McqOption[]>(defaultMcqOptions);
  const [tfStatements, setTfStatements] = useState<TrueFalseStatement[]>(defaultTfStatements);
  const [shortAnswerDisplay, setShortAnswerDisplay] = useState("");
  const [shortAnswerDecimalSep, setShortAnswerDecimalSep] = useState("");
  const [shortAnswerMaxCells, setShortAnswerMaxCells] = useState("");
  const [essaySubs, setEssaySubs] = useState<EssaySubQuestion[]>(defaultEssaySubs);
  const [changeNote, setChangeNote] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!id) {
      setCode("");
      setQuestionType("mcq");
      setCognitiveLevel("th");
      setStatus("draft");
      setSourceLabel("");
      setShuffleLocked(false);
      setDefaultPoints("");
      setTaxIds(initialFolderId ? [initialFolderId] : []);
      setTagIds([]);
      setStemBlocks([{ type: "rich_text", text: initialStemFromStudio }]);
      setSolutionBlocks([{ type: "rich_text", text: "" }]);
      setMcqOptions(defaultMcqOptions());
      setTfStatements(defaultTfStatements());
      setShortAnswerDisplay("");
      setShortAnswerDecimalSep("");
      setShortAnswerMaxCells("");
      setEssaySubs(defaultEssaySubs());
      setChangeNote("");
      return;
    }
    if (!existing) return;
    setCode(existing.code ?? "");
    setQuestionType(existing.question_type);
    setCognitiveLevel(existing.cognitive_level);
    setStatus(existing.status);
    setSourceLabel(existing.source_label ?? "");
    setShuffleLocked(existing.shuffle_options_locked);
    setDefaultPoints(existing.default_points != null ? String(existing.default_points) : "");
    setTaxIds(existing.taxonomy_node_ids ?? []);
    setTagIds(existing.tag_ids ?? []);
    setStemBlocks(
      existing.stem_blocks.length ? existing.stem_blocks : [{ type: "rich_text", text: "" }],
    );
    setSolutionBlocks(
      existing.solution_blocks.length
        ? existing.solution_blocks
        : [{ type: "rich_text", text: "" }],
    );

    const p = existing.payload_json as Record<string, unknown>;
    if (existing.question_type === "mcq" && Array.isArray(p.options)) {
      setMcqOptions(p.options as McqOption[]);
    } else if (existing.question_type === "true_false" && Array.isArray(p.statements)) {
      setTfStatements(p.statements as TrueFalseStatement[]);
    } else if (existing.question_type === "short_answer") {
      setShortAnswerDisplay(String(p.answer_display ?? ""));
      setShortAnswerDecimalSep(p.decimal_separator ? String(p.decimal_separator) : "");
      setShortAnswerMaxCells(p.max_cells_override != null ? String(p.max_cells_override) : "");
    } else if (existing.question_type === "essay" && Array.isArray(p.sub_questions)) {
      setEssaySubs(p.sub_questions as EssaySubQuestion[]);
    }
  }, [id, existing, initialStemFromStudio, initialFolderId]);

  const currentPayload = useMemo<Record<string, unknown>>(() => {
    if (questionType === "mcq") return { options: mcqOptions };
    if (questionType === "true_false") return { statements: tfStatements };
    if (questionType === "short_answer") {
      return {
        answer_display: shortAnswerDisplay.trim(),
        accepted_values: shortAnswerDisplay.trim() ? [shortAnswerDisplay.trim()] : [],
        decimal_separator: shortAnswerDecimalSep || null,
        max_cells_override: shortAnswerMaxCells ? Number(shortAnswerMaxCells) : null,
      };
    }
    return { sub_questions: essaySubs };
  }, [
    questionType,
    mcqOptions,
    tfStatements,
    shortAnswerDisplay,
    shortAnswerDecimalSep,
    shortAnswerMaxCells,
    essaySubs,
  ]);

  async function handleImageUpload(target: "stem" | "solution", input: HTMLInputElement) {
    const file = input.files?.[0];
    if (!file) return;
    setErrorMessage(null);
    try {
      const asset = await uploadAssetFile(file);
      const isSvg = asset.kind === "svg";
      const fig: FigureRefBlock = {
        type: "figure_ref",
        asset_id: asset.id,
        asset_sha256: asset.sha256 ?? null,
        asset_kind: isSvg ? "svg" : "image",
        url: asset.url,
        rendered_svg_url: isSvg ? asset.url : null,
        placement: "center",
        width_ratio: 0.4,
        caption: "",
      };
      if (target === "stem") {
        setStemBlocks((prev) => [...prev, fig]);
      } else {
        setSolutionBlocks((prev) => [...prev, fig]);
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Tải ảnh lên thất bại.");
    } finally {
      input.value = "";
    }
  }

  async function handleCreateTag() {
    const clean = newTagName.trim();
    if (!clean) return;
    setErrorMessage(null);
    try {
      const created = await createTag.mutateAsync({ name: clean });
      setTagIds((prev) => (prev.includes(created.id) ? prev : [...prev, created.id]));
      setNewTagName("");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Không thể tạo nhãn mới.");
    }
  }

  async function handleRestoreVersion(versionId: string) {
    setStatusMessage(null);
    setErrorMessage(null);
    try {
      await restoreVer.mutateAsync(versionId);
      setStatusMessage("Đã khôi phục câu hỏi về phiên bản đã chọn.");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Khôi phục phiên bản thất bại.");
    }
  }

  function applyFigureBlock(
    section: "stem" | "solution",
    blockIdx: number | null,
    fig: FigureRefBlock,
  ) {
    const updater = (prev: ContentBlock[]) => {
      if (blockIdx === null) return [...prev, fig];
      return prev.map((b, i) => (i === blockIdx ? fig : b));
    };
    if (section === "stem") {
      setStemBlocks(updater);
    } else {
      setSolutionBlocks(updater);
    }
  }

  async function handleSaveBuilderSpec(
    kind: "variation_table" | "function_plot_2d",
    spec: VariationTableSpec | FunctionPlot2DSpec,
  ) {
    if (!builderModal) return;
    setErrorMessage(null);
    try {
      const specRecord = spec as unknown as Record<string, unknown>;
      const asset = builderModal.existingAssetId
        ? await updateVectorAsset.mutateAsync({
            id: builderModal.existingAssetId,
            spec_json: specRecord,
          })
        : await createVectorAsset.mutateAsync({
            kind,
            spec_json: specRecord,
          });
      const fig: FigureRefBlock = {
        type: "figure_ref",
        asset_id: asset.id,
        asset_sha256: asset.sha256 ?? null,
        asset_kind: kind,
        spec_json: asset.spec_json ?? specRecord,
        rendered_svg_url: asset.rendered_svg_url ?? asset.url ?? null,
        url: asset.rendered_svg_url ?? asset.url ?? null,
        placement: builderModal.preserveMeta?.placement ?? "center",
        width_ratio: builderModal.preserveMeta?.width_ratio ?? 0.4,
        caption: builderModal.preserveMeta?.caption ?? asset.caption ?? "",
      };
      applyFigureBlock(builderModal.section, builderModal.blockIdx, fig);
      setBuilderModal(null);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Lưu hình vector thất bại.");
    }
  }

  function handleSaveTikzAsset(asset: VectorAsset) {
    if (!builderModal) return;
    const fig: FigureRefBlock = {
      type: "figure_ref",
      asset_id: asset.id,
      asset_sha256: asset.sha256 ?? null,
      asset_kind: (asset.kind as FigureRefBlock["asset_kind"]) ?? "tikz",
      spec_json: asset.spec_json ?? null,
      rendered_svg_url: asset.rendered_svg_url ?? asset.url ?? null,
      url: asset.rendered_svg_url ?? asset.url ?? null,
      placement: builderModal.preserveMeta?.placement ?? "center",
      width_ratio: builderModal.preserveMeta?.width_ratio ?? 0.4,
      caption: asset.caption ?? builderModal.preserveMeta?.caption ?? "",
    };
    applyFigureBlock(builderModal.section, builderModal.blockIdx, fig);
    setBuilderModal(null);
  }

  async function handleEditVectorBlock(
    section: "stem" | "solution",
    idx: number,
    block: FigureRefBlock,
  ) {
    const preserveMeta: Pick<FigureRefBlock, "placement" | "width_ratio" | "caption"> = {
      placement: block.placement,
      width_ratio: block.width_ratio,
      caption: block.caption,
    };
    if (block.asset_kind === "variation_table") {
      setBuilderModal({
        kind: "variation_table",
        section,
        blockIdx: idx,
        existingAssetId: block.asset_id,
        initialSpec: block.spec_json as unknown as VariationTableSpec | undefined,
        preserveMeta,
      });
      return;
    }
    if (block.asset_kind === "function_plot_2d") {
      setBuilderModal({
        kind: "function_plot_2d",
        section,
        blockIdx: idx,
        existingAssetId: block.asset_id,
        initialSpec: block.spec_json as unknown as FunctionPlot2DSpec | undefined,
        preserveMeta,
      });
      return;
    }

    let initialCode = "";
    let initialWidthCm: number | null = null;
    if (block.asset_id) {
      try {
        const asset = await apiFetch<VectorAsset>(`/api/assets/${block.asset_id}`);
        initialCode = asset.source_code ?? "";
        initialWidthCm = asset.width_cm ?? null;
      } catch {
        // fallback to empty editor if asset detail unavailable
      }
    }
    setBuilderModal({
      kind: block.asset_kind === "svg" ? "svg" : "tikz",
      section,
      blockIdx: idx,
      existingAssetId: block.asset_id,
      initialCode,
      initialCaption: block.caption ?? "",
      initialWidthCm,
      preserveMeta,
    });
  }

  function handleUpgradeImageBlock(
    section: "stem" | "solution",
    idx: number,
    block: FigureRefBlock,
    targetKind: "variation_table" | "function_plot_2d" | "tikz",
  ) {
    setBuilderModal({
      kind: targetKind,
      section,
      blockIdx: idx,
      existingAssetId: null,
      initialCaption: block.caption ?? "",
      preserveMeta: {
        placement: block.placement,
        width_ratio: block.width_ratio,
        caption: block.caption,
      },
    });
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setStatusMessage(null);
    setErrorMessage(null);

    const body: Record<string, unknown> = {
      code: code.trim() || null,
      question_type: questionType,
      cognitive_level: cognitiveLevel,
      status,
      stem_blocks: stemBlocks,
      payload_json: currentPayload,
      solution_blocks: solutionBlocks.filter(
        (b) => b.type !== "rich_text" || b.text.trim() !== "",
      ),
      default_points: defaultPoints ? Number(defaultPoints) : null,
      shuffle_options_locked: shuffleLocked,
      source_label: sourceLabel || null,
      taxonomy_node_ids: taxIds,
      tag_ids: tagIds,
    };

    try {
      if (isEdit) {
        if (changeNote.trim()) body.change_note = changeNote.trim();
        await updateQ.mutateAsync(body);
        setChangeNote("");
        setStatusMessage("Đã lưu thay đổi và tạo phiên bản mới.");
      } else {
        const created = await createQ.mutateAsync(body);
        navigate(`/questions/${created.id}/edit`);
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Lưu câu hỏi thất bại.");
    }
  }

  if (isEdit && isLoadingQuestion) {
    return (
      <div className="mx-auto max-w-7xl rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Đang tải dữ liệu câu hỏi...
      </div>
    );
  }

  if (isEdit && isLoadError) {
    return (
      <div className="mx-auto max-w-3xl space-y-3 rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        <p>{loadError instanceof Error ? loadError.message : "Không thể tải câu hỏi."}</p>
        <Link to="/questions" className="inline-block font-medium text-blue-700 hover:underline">
          ← Quay lại Kho câu hỏi
        </Link>
      </div>
    );
  }

  async function handleCheckDuplicates() {
    setErrorMessage(null);
    setStatusMessage(null);
    const stemText = getFirstRichText(stemBlocks).trim();
    if (stemText.length < 3) {
      setErrorMessage("Vui lòng nhập ít nhất 3 ký tự ở đề bài để kiểm tra trùng lặp.");
      return;
    }
    try {
      const res = await checkDup.mutateAsync({
        text: stemText,
        question_type: questionType,
        exclude_question_id: id ?? null,
      });
      setDupCandidates(res.candidates);
      if (res.candidates.length === 0) {
        setStatusMessage("Không phát hiện câu hỏi trùng lặp hoặc gần giống trong kho.");
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Kiểm tra trùng lặp thất bại.");
    }
  }

  async function handleAiSolve() {
    if (!id) return;
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const res = await aiSolve.mutateAsync({ question_id: id, apply_to_question: true });
      setSolutionBlocks(
        (res.solution_blocks as unknown as ContentBlock[]).length > 0
          ? (res.solution_blocks as unknown as ContentBlock[])
          : solutionBlocks,
      );
      setStatusMessage("AI đã tự giải và cập nhật lời giải / đáp án vào câu hỏi.");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "AI tự giải thất bại.");
    }
  }

  async function handleAiVariant() {
    if (!id) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setCreatedVariantId(null);
    try {
      const res = await aiVariant.mutateAsync({ question_id: id, save_to_bank: true });
      if (res.question?.id) {
        setCreatedVariantId(res.question.id);
        setStatusMessage("AI đã sinh 1 biến thể mới (trạng thái draft) vào Kho câu hỏi.");
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "AI sinh biến thể thất bại.");
    }
  }

  async function handleAiDraftTemplate() {
    if (!id) return;
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const drafted = await aiDraftTpl.mutateAsync({ question_id: id });
      await createTemplate.mutateAsync(drafted.template);
      setStatusMessage(
        `AI đã tạo nháp template SymPy "${drafted.template.name}". Mở mục Template SymPy để chỉnh sửa và sinh hàng loạt.`,
      );
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "AI tạo nháp template thất bại.");
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/questions" className="text-xs font-medium text-blue-600 hover:underline">
            ← Quay lại Kho câu hỏi
          </Link>
          <h2 className="mt-1 text-xl font-bold text-slate-900">
            {isEdit ? "Chỉnh sửa câu hỏi" : "Tạo câu hỏi mới"}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={checkDup.isPending}
            onClick={() => void handleCheckDuplicates()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-orange-200 bg-orange-50 px-3 py-1.5 text-xs font-medium text-orange-800 hover:bg-orange-100"
          >
            <Copy className="h-3.5 w-3.5" />
            {checkDup.isPending ? "Đang rà soát..." : "Kiểm tra trùng lặp"}
          </button>

          {isEdit && id && (
            <>
              <button
                type="button"
                disabled={!aiStatus?.enabled || aiSolve.isPending}
                onClick={() => void handleAiSolve()}
                title={
                  aiStatus?.enabled
                    ? "AI tự động giải & đề xuất lời giải"
                    : "Bật Provider trong Cấu hình AI để dùng"
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-45"
              >
                <Wand2 className="h-3.5 w-3.5" />
                {aiSolve.isPending ? "Đang giải..." : "AI tự giải"}
              </button>
              <button
                type="button"
                disabled={!aiStatus?.enabled || aiVariant.isPending}
                onClick={() => void handleAiVariant()}
                title={
                  aiStatus?.enabled
                    ? "AI sinh 1 câu biến thể mới (lưu draft)"
                    : "Bật Provider trong Cấu hình AI để dùng"
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-45"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {aiVariant.isPending ? "Đang sinh..." : "AI sinh biến thể"}
              </button>
              <button
                type="button"
                disabled={!aiStatus?.enabled || aiDraftTpl.isPending || createTemplate.isPending}
                onClick={() => void handleAiDraftTemplate()}
                title={
                  aiStatus?.enabled
                    ? "AI chuyển câu hỏi thành Template SymPy tham số hóa"
                    : "Bật Provider trong Cấu hình AI để dùng"
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-45"
              >
                <Sigma className="h-3.5 w-3.5" />
                AI tạo Template
              </button>
            </>
          )}
        </div>
      </div>

      {statusMessage && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          <span>{statusMessage}</span>
          {createdVariantId && (
            <Link
              to={`/questions/${createdVariantId}/edit`}
              className="font-semibold text-blue-700 hover:underline"
            >
              Mở biến thể vừa tạo →
            </Link>
          )}
        </div>
      )}

      {dupCandidates && dupCandidates.length > 0 && (
        <div className="space-y-1.5 rounded-lg border border-orange-200 bg-orange-50 p-3">
          <div className="flex items-center justify-between text-xs font-bold text-orange-900">
            <span>Phát hiện {dupCandidates.length} câu hỏi tương tự trong kho</span>
            <button
              type="button"
              onClick={() => setDupCandidates(null)}
              className="text-orange-700 hover:underline"
            >
              Đóng
            </button>
          </div>
          {dupCandidates.map((cand, idx) => (
            <div
              key={`${cand.question_id ?? cand.peer_label ?? "dup"}-${idx}`}
              className="flex flex-wrap items-center gap-2 text-xs text-orange-900"
            >
              <span className="rounded bg-orange-200 px-1.5 py-0.5 font-mono font-semibold">
                {Math.round(cand.similarity * 100)}% ({cand.match_kind})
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
                  {cand.peer_label || cand.code || "Nghi trùng"}
                </span>
              )}
              <span className="truncate">{cand.stem_preview}</span>
            </div>
          ))}
        </div>
      )}

      {errorMessage && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {errorMessage}
        </div>
      )}

      {isEdit && existing && existing.qa_warnings.length > 0 && (
        <div className="space-y-1 rounded-lg border border-amber-200 bg-amber-50 p-3">
          <div className="text-xs font-semibold text-amber-900">
            Cảnh báo kiểm định QA ({existing.qa_warnings.length})
          </div>
          {existing.qa_warnings.map((w, idx) => (
            <div key={idx} className="flex items-start gap-2 text-xs text-amber-900">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              <span>
                <strong>[{w.code}]</strong> {w.message}
              </span>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 lg:col-span-7"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Dạng câu hỏi</label>
              <select
                value={questionType}
                onChange={(e) => setQuestionType(e.target.value as QuestionType)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Mức độ</label>
              <select
                value={cognitiveLevel}
                onChange={(e) => setCognitiveLevel(e.target.value as CognitiveLevel)}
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
              <label className="mb-1 block text-xs font-medium text-slate-700">Trạng thái</label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value as QuestionStatus)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {Object.entries(QUESTION_STATUS_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Mã câu hỏi (tùy chọn)
              </label>
              <input
                type="text"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="VD: C12-HAMSO-01"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Nguồn / Ghi chú</label>
              <input
                type="text"
                value={sourceLabel}
                onChange={(e) => setSourceLabel(e.target.value)}
                placeholder="VD: Đề thi thử Sở 2026"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Điểm mặc định (tùy chọn)
              </label>
              <input
                type="number"
                step="0.05"
                value={defaultPoints}
                onChange={(e) => setDefaultPoints(e.target.value)}
                placeholder="Theo khung đề"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Thư mục / Chuyên đề</label>
              {flatTax.length === 0 ? (
                <div className="flex h-24 flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 text-center text-xs text-slate-500">
                  <span>Chưa có thư mục nào.</span>
                  <Link
                    to="/taxonomy"
                    className="mt-1 font-semibold text-indigo-600 hover:underline"
                  >
                    Tạo ở Quản lý thư mục →
                  </Link>
                </div>
              ) : (
                <select
                  multiple
                  value={taxIds}
                  onChange={(e) => setTaxIds(Array.from(e.target.selectedOptions, (o) => o.value))}
                  className="h-24 w-full rounded-lg border border-slate-300 px-2 py-1 text-xs"
                >
                  {flatTax.map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.label} ({n.total_question_count})
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-medium text-slate-700">Nhãn phân loại</label>
              <div className="flex flex-wrap gap-1.5">
                {tags.length === 0 ? (
                  <span className="text-xs text-slate-400">Chưa có nhãn nào.</span>
                ) : (
                  tags.map((tag) => {
                    const selected = tagIds.includes(tag.id);
                    return (
                      <button
                        key={tag.id}
                        type="button"
                        onClick={() =>
                          setTagIds((prev) =>
                            prev.includes(tag.id)
                              ? prev.filter((x) => x !== tag.id)
                              : [...prev, tag.id],
                          )
                        }
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors ${
                          selected
                            ? "border-blue-600 bg-blue-600 text-white"
                            : "border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100"
                        }`}
                      >
                        #{tag.name}
                      </button>
                    );
                  })
                )}
              </div>
              <div className="flex gap-1.5">
                <input
                  type="text"
                  value={newTagName}
                  onChange={(e) => setNewTagName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      void handleCreateTag();
                    }
                  }}
                  placeholder="Tên nhãn mới..."
                  className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
                />
                <button
                  type="button"
                  onClick={() => void handleCreateTag()}
                  disabled={!newTagName.trim() || createTag.isPending}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Thêm nhãn
                </button>
              </div>
            </div>
          </div>

          <BlockListEditor
            section="stem"
            title="Nội dung đề bài"
            blocks={stemBlocks}
            richTextRows={3}
            richTextPlaceholder="Nhập đề bài + $LaTeX$..."
            onChange={setStemBlocks}
            onUploadImage={(input) => void handleImageUpload("stem", input)}
            onOpenNewBuilder={(kind) =>
              setBuilderModal({ kind, section: "stem", blockIdx: null })
            }
            onEditVector={(idx, block) => void handleEditVectorBlock("stem", idx, block)}
            onUpgradeImage={(idx, block, targetKind) =>
              handleUpgradeImageBlock("stem", idx, block, targetKind)
            }
          />

          {/* Question-type specific payload */}
          {questionType === "mcq" && (
            <div className="space-y-2 border-t border-slate-100 pt-3">
              <div className="text-xs font-bold text-slate-700 uppercase">Phương án lựa chọn</div>
              {mcqOptions.map((opt, idx) => (
                <div key={opt.key} className="flex items-start gap-2 rounded-lg border border-slate-200 p-2">
                  <input
                    type="radio"
                    name="mcq-ans"
                    checked={opt.is_correct}
                    onChange={() =>
                      setMcqOptions((prev) =>
                        prev.map((o, i) => ({ ...o, is_correct: i === idx })),
                      )
                    }
                    className="mt-2"
                    title="Đáp án đúng"
                  />
                  <span className="mt-1.5 w-5 font-bold">{opt.key}.</span>
                  <input
                    type="text"
                    value={getFirstRichText(opt.blocks)}
                    onChange={(e) =>
                      setMcqOptions((prev) =>
                        prev.map((o, i) =>
                          i === idx
                            ? { ...o, blocks: updateFirstRichText(o.blocks, e.target.value) }
                            : o,
                        ),
                      )
                    }
                    className="flex-1 rounded border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => setLatexModalTarget({ kind: "mcq", idx })}
                    title="Mở trợ lý gõ công thức LaTeX"
                    className="inline-flex shrink-0 items-center gap-1 rounded border border-indigo-200 bg-indigo-50 px-2 py-1.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                  >
                    <Sigma className="h-3.5 w-3.5" />
                    LaTeX
                  </button>
                  {hasExtraNonTextBlocks(opt.blocks) && (
                    <span className="mt-1.5 rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-800">
                      +Hình/bảng
                    </span>
                  )}
                  <label
                    title="Giữ cố định vị trí phương án này khi trộn mã đề"
                    className="mt-1.5 inline-flex items-center gap-1 text-xs text-slate-600"
                  >
                    <input
                      type="checkbox"
                      checked={opt.lock_position}
                      onChange={(e) =>
                        setMcqOptions((prev) =>
                          prev.map((o, i) =>
                            i === idx ? { ...o, lock_position: e.target.checked } : o,
                          ),
                        )
                      }
                    />
                    Khóa vị trí
                  </label>
                </div>
              ))}
            </div>
          )}

          {questionType === "true_false" && (
            <div className="space-y-2 border-t border-slate-100 pt-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-700 uppercase">Mệnh đề Đúng / Sai</span>
                <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={shuffleLocked}
                    onChange={(e) => setShuffleLocked(e.target.checked)}
                  />
                  Khóa đảo thứ tự các ý
                </label>
              </div>
              {tfStatements.map((stmt, idx) => (
                <div key={stmt.key} className="flex items-start gap-2 rounded-lg border border-slate-200 p-2">
                  <span className="mt-1.5 font-bold text-blue-800">{stmt.key})</span>
                  <input
                    type="text"
                    value={getFirstRichText(stmt.blocks)}
                    onChange={(e) =>
                      setTfStatements((prev) =>
                        prev.map((s, i) =>
                          i === idx
                            ? { ...s, blocks: updateFirstRichText(s.blocks, e.target.value) }
                            : s,
                        ),
                      )
                    }
                    className="flex-1 rounded border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => setLatexModalTarget({ kind: "tf", idx })}
                    title="Mở trợ lý gõ công thức LaTeX"
                    className="inline-flex shrink-0 items-center gap-1 rounded border border-indigo-200 bg-indigo-50 px-2 py-1.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                  >
                    <Sigma className="h-3.5 w-3.5" />
                    LaTeX
                  </button>
                  {hasExtraNonTextBlocks(stmt.blocks) && (
                    <span className="mt-1.5 rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-800">
                      +Hình/bảng
                    </span>
                  )}
                  <select
                    value={stmt.is_true === true ? "true" : stmt.is_true === false ? "false" : ""}
                    onChange={(e) =>
                      setTfStatements((prev) =>
                        prev.map((s, i) =>
                          i === idx
                            ? {
                                ...s,
                                is_true:
                                  e.target.value === "true"
                                    ? true
                                    : e.target.value === "false"
                                      ? false
                                      : null,
                              }
                            : s,
                        ),
                      )
                    }
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  >
                    <option value="true">Đúng</option>
                    <option value="false">Sai</option>
                    <option value="">Chưa rõ</option>
                  </select>
                </div>
              ))}
            </div>
          )}

          {questionType === "short_answer" && (
            <div className="grid grid-cols-1 gap-3 border-t border-slate-100 pt-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Đáp số *</label>
                <div className="flex gap-1.5">
                  <input
                    type="text"
                    value={shortAnswerDisplay}
                    onChange={(e) => setShortAnswerDisplay(e.target.value)}
                    placeholder="VD: -1,2"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setLatexModalTarget({ kind: "short_answer" })}
                    title="Mở trợ lý công thức LaTeX"
                    className="inline-flex shrink-0 items-center justify-center rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 text-indigo-700 hover:bg-indigo-100"
                  >
                    <Sigma className="h-4 w-4" />
                  </button>
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Dấu thập phân (override)
                </label>
                <select
                  value={shortAnswerDecimalSep}
                  onChange={(e) => setShortAnswerDecimalSep(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Theo blueprint</option>
                  <option value=",">Dấu phẩy (,)</option>
                  <option value=".">Dấu chấm (.)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Số ô tối đa (override)
                </label>
                <input
                  type="number"
                  min={1}
                  value={shortAnswerMaxCells}
                  onChange={(e) => setShortAnswerMaxCells(e.target.value)}
                  placeholder="Mặc định 4"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
          )}

          {questionType === "essay" && (
            <div className="space-y-2 border-t border-slate-100 pt-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-700 uppercase">Các ý nhỏ & Barem điểm</span>
                <button
                  type="button"
                  onClick={() =>
                    setEssaySubs((prev) => [
                      ...prev,
                      {
                        key: String.fromCharCode(97 + prev.length),
                        prompt_blocks: [{ type: "rich_text", text: "" }],
                        points: 0.25,
                        solution_blocks: [],
                        rubric_notes: "",
                      },
                    ])
                  }
                  className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs"
                >
                  <Plus className="h-3 w-3" /> Thêm ý
                </button>
              </div>
              {essaySubs.map((sub, idx) => (
                <div key={idx} className="space-y-1.5 rounded-lg border border-slate-200 p-2.5">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-blue-800">{sub.key})</span>
                    <input
                      type="text"
                      value={getFirstRichText(sub.prompt_blocks)}
                      onChange={(e) =>
                        setEssaySubs((prev) =>
                          prev.map((s, i) =>
                            i === idx
                              ? {
                                  ...s,
                                  prompt_blocks: updateFirstRichText(s.prompt_blocks, e.target.value),
                                }
                              : s,
                          ),
                        )
                      }
                      placeholder="Nội dung ý hỏi..."
                      className="flex-1 rounded border border-slate-300 px-2.5 py-1 font-mono text-xs"
                    />
                    {hasExtraNonTextBlocks(sub.prompt_blocks) && (
                      <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-800">
                        +Hình/bảng
                      </span>
                    )}
                    <input
                      type="number"
                      step="0.25"
                      value={sub.points ?? ""}
                      onChange={(e) =>
                        setEssaySubs((prev) =>
                          prev.map((s, i) =>
                            i === idx
                              ? { ...s, points: e.target.value ? Number(e.target.value) : null }
                              : s,
                          ),
                        )
                      }
                      className="w-20 rounded border border-slate-300 px-2 py-1 text-xs"
                      title="Điểm ý"
                    />
                    <button
                      type="button"
                      onClick={() => setEssaySubs((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-red-500 hover:text-red-700"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          <BlockListEditor
            section="solution"
            title="Lời giải chi tiết"
            blocks={solutionBlocks}
            allowEmpty={true}
            richTextRows={4}
            richTextPlaceholder="Nhập lời giải chi tiết + $LaTeX$..."
            onChange={setSolutionBlocks}
            onUploadImage={(input) => void handleImageUpload("solution", input)}
            onOpenNewBuilder={(kind) =>
              setBuilderModal({ kind, section: "solution", blockIdx: null })
            }
            onEditVector={(idx, block) => void handleEditVectorBlock("solution", idx, block)}
            onUpgradeImage={(idx, block, targetKind) =>
              handleUpgradeImageBlock("solution", idx, block, targetKind)
            }
          />

          {isEdit && (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Ghi chú phiên bản (tùy chọn)
              </label>
              <input
                type="text"
                value={changeNote}
                onChange={(e) => setChangeNote(e.target.value)}
                placeholder="VD: Sửa lại đáp án câu 2"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          <button
            type="submit"
            disabled={createQ.isPending || updateQ.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            <Save className="h-4 w-4" />
            {isEdit ? "Lưu thay đổi" : "Tạo câu hỏi"}
          </button>
        </form>

        {/* Right column: Live Preview + Version History */}
        <div className="space-y-5 lg:col-span-5">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h3 className="mb-3 text-sm font-bold tracking-wide text-slate-700 uppercase">
              Xem trước bản in trực tiếp
            </h3>
            <QuestionCardBody
              questionType={questionType}
              stemBlocks={stemBlocks}
              payload={currentPayload}
              solutionBlocks={solutionBlocks}
              showSolution={true}
            />
          </div>

          {isEdit && (
            <VersionHistoryPanel
              versions={versions}
              isRestoring={restoreVer.isPending}
              onRestore={(verId) => void handleRestoreVersion(verId)}
            />
          )}
        </div>
      </div>

      {builderModal?.kind === "variation_table" && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-5 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-slate-900">
                {builderModal.existingAssetId ? "Chỉnh sửa bảng biến thiên" : "Tạo bảng biến thiên"}
              </h3>
              <button
                type="button"
                onClick={() => setBuilderModal(null)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <VariationTableBuilder
              initialSpec={builderModal.initialSpec}
              onSave={(spec) => void handleSaveBuilderSpec("variation_table", spec)}
              onCancel={() => setBuilderModal(null)}
            />
          </div>
        </div>
      )}

      {builderModal?.kind === "function_plot_2d" && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-5 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-slate-900">
                {builderModal.existingAssetId ? "Chỉnh sửa đồ thị 2D" : "Tạo đồ thị hàm số 2D"}
              </h3>
              <button
                type="button"
                onClick={() => setBuilderModal(null)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <FunctionPlot2DBuilder
              initialSpec={builderModal.initialSpec}
              onSave={(spec) => void handleSaveBuilderSpec("function_plot_2d", spec)}
              onCancel={() => setBuilderModal(null)}
            />
          </div>
        </div>
      )}

      <TikZEditorModal
        open={builderModal?.kind === "tikz" || builderModal?.kind === "svg"}
        initialAssetId={
          builderModal?.kind === "tikz" || builderModal?.kind === "svg"
            ? builderModal.existingAssetId
            : null
        }
        initialKind={builderModal?.kind === "svg" ? "svg" : "tikz"}
        initialCode={
          builderModal?.kind === "tikz" || builderModal?.kind === "svg"
            ? builderModal.initialCode
            : undefined
        }
        initialCaption={
          builderModal?.kind === "tikz" || builderModal?.kind === "svg"
            ? builderModal.initialCaption
            : ""
        }
        initialWidthCm={
          builderModal?.kind === "tikz" || builderModal?.kind === "svg"
            ? builderModal.initialWidthCm
            : null
        }
        onSave={handleSaveTikzAsset}
        onClose={() => setBuilderModal(null)}
      />

      <LatexComposerModal
        isOpen={latexModalTarget !== null}
        title={
          latexModalTarget?.kind === "mcq"
            ? `Soạn công thức cho Phương án ${mcqOptions[latexModalTarget.idx]?.key ?? ""}`
            : latexModalTarget?.kind === "tf"
              ? `Soạn công thức cho Ý ${tfStatements[latexModalTarget.idx]?.key ?? ""}`
              : "Soạn công thức cho Đáp số trả lời ngắn"
        }
        initialValue={
          latexModalTarget?.kind === "mcq"
            ? getFirstRichText(mcqOptions[latexModalTarget.idx]?.blocks ?? [])
            : latexModalTarget?.kind === "tf"
              ? getFirstRichText(tfStatements[latexModalTarget.idx]?.blocks ?? [])
              : shortAnswerDisplay
        }
        onApply={(nextValue) => {
          if (!latexModalTarget) return;
          if (latexModalTarget.kind === "mcq") {
            const targetIdx = latexModalTarget.idx;
            setMcqOptions((prev) =>
              prev.map((o, i) =>
                i === targetIdx ? { ...o, blocks: updateFirstRichText(o.blocks, nextValue) } : o,
              ),
            );
          } else if (latexModalTarget.kind === "tf") {
            const targetIdx = latexModalTarget.idx;
            setTfStatements((prev) =>
              prev.map((s, i) =>
                i === targetIdx ? { ...s, blocks: updateFirstRichText(s.blocks, nextValue) } : s,
              ),
            );
          } else {
            setShortAnswerDisplay(nextValue);
          }
        }}
        onClose={() => setLatexModalTarget(null)}
      />
    </div>
  );
}
