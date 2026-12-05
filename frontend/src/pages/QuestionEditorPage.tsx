import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  History,
  ImagePlus,
  Plus,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiFetch } from "../api/client";
import {
  uploadAssetFile,
  useCreateQuestion,
  useCreateTag,
  useCreateVectorAsset,
  useQuestion,
  useQuestionVersions,
  useRestoreQuestionVersion,
  useTags,
  useTaxonomyTree,
  useUpdateQuestion,
  useUpdateVectorAsset,
} from "../api/hooks";
import type {
  CognitiveLevel,
  ContentBlock,
  EssaySubQuestion,
  FigureRefBlock,
  FunctionPlot2DSpec,
  GroupedStatsTableBlock,
  McqOption,
  QuestionStatus,
  QuestionType,
  TrueFalseStatement,
  VariationTableSpec,
  VectorAsset,
} from "../api/types";
import { FunctionPlot2DBuilder } from "../components/figures/FunctionPlot2DBuilder";
import { TikZEditorModal } from "../components/figures/TikZEditorModal";
import { VariationTableBuilder } from "../components/figures/VariationTableBuilder";
import { QuestionCardBody } from "../components/questions/QuestionCardView";
import { GroupedStatsTableEditor } from "../components/tables/GroupedStatsTableEditor";
import {
  ASSET_KIND_LABELS,
  COGNITIVE_LEVEL_LABELS,
  CONTENT_BLOCK_LABELS,
  flattenTaxonomyTree,
  QUESTION_STATUS_LABELS,
  QUESTION_TYPE_LABELS,
} from "../utils/labels";

function getFirstRichText(blocks: ContentBlock[]): string {
  const found = blocks.find((b) => b.type === "rich_text");
  return found && found.type === "rich_text" ? found.text : "";
}

function updateFirstRichText(blocks: ContentBlock[], text: string): ContentBlock[] {
  const idx = blocks.findIndex((b) => b.type === "rich_text");
  if (idx === -1) {
    return text ? [{ type: "rich_text", text }, ...blocks] : blocks;
  }
  const next = [...blocks];
  next[idx] = { type: "rich_text", text };
  return next;
}

function hasExtraNonTextBlocks(blocks: ContentBlock[]): boolean {
  return blocks.some((b) => b.type !== "rich_text");
}

function defaultMcqOptions(): McqOption[] {
  return ["A", "B", "C", "D"].map((key, idx) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_correct: idx === 0,
    lock_position: false,
  }));
}

function defaultTfStatements(): TrueFalseStatement[] {
  return ["a", "b", "c", "d"].map((key) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_true: true,
    lock_position: false,
    explanation_blocks: [],
  }));
}

function defaultGroupedStatsTable(): GroupedStatsTableBlock {
  return {
    type: "grouped_stats_table",
    orientation: "horizontal",
    group_header: "Nhóm",
    groups: [
      { label: "[0; 2)", lower: 0, upper: 2, lower_closed: true, upper_closed: false },
      { label: "[2; 4]", lower: 2, upper: 4, lower_closed: true, upper_closed: true },
    ],
    value_kind: "frequency",
    unit_suffix: "",
    series: [{ label: "Tần số", values: [5, 7], summary_label: "n = 12" }],
    summary_col_header: "",
    show_midpoints: false,
    show_cumulative: false,
  };
}

type BuilderModalState =
  | {
      kind: "variation_table";
      section: "stem" | "solution";
      blockIdx: number | null;
      existingAssetId?: string | null;
      initialSpec?: VariationTableSpec;
      preserveMeta?: Pick<FigureRefBlock, "placement" | "width_ratio" | "caption">;
    }
  | {
      kind: "function_plot_2d";
      section: "stem" | "solution";
      blockIdx: number | null;
      existingAssetId?: string | null;
      initialSpec?: FunctionPlot2DSpec;
      preserveMeta?: Pick<FigureRefBlock, "placement" | "width_ratio" | "caption">;
    }
  | {
      kind: "tikz" | "svg";
      section: "stem" | "solution";
      blockIdx: number | null;
      existingAssetId?: string | null;
      initialCode?: string;
      initialCaption?: string;
      initialWidthCm?: number | null;
      preserveMeta?: Pick<FigureRefBlock, "placement" | "width_ratio" | "caption">;
    };

interface BlockListEditorProps {
  section: "stem" | "solution";
  title: string;
  blocks: ContentBlock[];
  allowEmpty?: boolean;
  richTextRows?: number;
  richTextPlaceholder: string;
  onChange: (next: ContentBlock[]) => void;
  onUploadImage: (input: HTMLInputElement) => void;
  onOpenNewBuilder: (kind: "variation_table" | "function_plot_2d" | "tikz") => void;
  onEditVector: (idx: number, block: FigureRefBlock) => void;
  onUpgradeImage: (
    idx: number,
    block: FigureRefBlock,
    targetKind: "variation_table" | "function_plot_2d" | "tikz",
  ) => void;
}

function BlockListEditor({
  section,
  title,
  blocks,
  allowEmpty = false,
  richTextRows = 3,
  richTextPlaceholder,
  onChange,
  onUploadImage,
  onOpenNewBuilder,
  onEditVector,
  onUpgradeImage,
}: BlockListEditorProps) {
  const [collapsedTables, setCollapsedTables] = useState<Record<number, boolean>>({});

  function updateBlock(idx: number, nextBlock: ContentBlock) {
    const copy = [...blocks];
    copy[idx] = nextBlock;
    onChange(copy);
  }

  return (
    <div className="space-y-2 border-t border-slate-100 pt-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold tracking-wide text-slate-700 uppercase">{title}</span>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => onChange([...blocks, { type: "rich_text", text: "" }])}
            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"
          >
            <Plus className="h-3 w-3" /> Khối chữ
          </button>
          <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50">
            <ImagePlus className="h-3 w-3" /> Tải ảnh
            <input
              type="file"
              accept="image/*,.svg"
              className="hidden"
              onChange={(e) => onUploadImage(e.currentTarget)}
            />
          </label>
          <button
            type="button"
            onClick={() => onChange([...blocks, defaultGroupedStatsTable()])}
            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"
          >
            + Bảng thống kê
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("variation_table")}
            className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100"
          >
            + Bảng biến thiên
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("function_plot_2d")}
            className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100"
          >
            + Đồ thị 2D
          </button>
          <button
            type="button"
            onClick={() => onOpenNewBuilder("tikz")}
            className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100"
          >
            + TikZ / SVG
          </button>
        </div>
      </div>

      {blocks.map((b, idx) => (
        <div key={`${section}-${idx}`} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
          <div className="mb-1.5 flex items-center justify-between text-xs text-slate-500">
            <span>
              Khối #{idx + 1}: {CONTENT_BLOCK_LABELS[b.type] ?? b.type}
              {b.type === "figure_ref" && b.asset_kind
                ? ` (${ASSET_KIND_LABELS[b.asset_kind] ?? b.asset_kind})`
                : ""}
            </span>
            <div className="flex items-center gap-2">
              {b.type === "grouped_stats_table" && (
                <button
                  type="button"
                  onClick={() =>
                    setCollapsedTables((prev) => ({ ...prev, [idx]: !prev[idx] }))
                  }
                  className="text-blue-600 hover:underline"
                >
                  {collapsedTables[idx] ? "Mở trình soạn bảng" : "Thu gọn"}
                </button>
              )}
              {(allowEmpty || blocks.length > 1) && (
                <button
                  type="button"
                  onClick={() => onChange(blocks.filter((_, i) => i !== idx))}
                  className="text-red-600 hover:underline"
                >
                  Xóa
                </button>
              )}
            </div>
          </div>

          {b.type === "rich_text" ? (
            <textarea
              rows={richTextRows}
              value={b.text}
              onChange={(e) => updateBlock(idx, { type: "rich_text", text: e.target.value })}
              placeholder={richTextPlaceholder}
              className="w-full rounded border border-slate-300 bg-white p-2 font-mono text-xs"
            />
          ) : b.type === "grouped_stats_table" ? (
            collapsedTables[idx] ? (
              <div className="text-xs text-slate-600">
                Bảng thống kê ({b.groups.length} nhóm, {b.series.length} chuỗi)
              </div>
            ) : (
              <GroupedStatsTableEditor
                value={b}
                onChange={(nextTable) => updateBlock(idx, nextTable)}
              />
            )
          ) : b.type === "figure_ref" ? (
            <div className="space-y-2 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={b.placement}
                  onChange={(e) =>
                    updateBlock(idx, {
                      ...b,
                      placement: e.target.value as "center" | "right_beside",
                    })
                  }
                  className="rounded border border-slate-300 bg-white px-2 py-1"
                >
                  <option value="center">Căn giữa dưới chữ</option>
                  <option value="right_beside">Đặt cạnh chữ bên phải (\immini)</option>
                </select>

                <label className="inline-flex items-center gap-1">
                  <span>Tỷ lệ rộng:</span>
                  <input
                    type="number"
                    min={0.2}
                    max={0.95}
                    step={0.05}
                    value={b.width_ratio ?? 0.4}
                    onChange={(e) =>
                      updateBlock(idx, {
                        ...b,
                        width_ratio: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                    className="w-16 rounded border border-slate-300 bg-white px-1.5 py-1"
                  />
                </label>

                {b.placement === "right_beside" && (b.width_ratio ?? 0.35) > 0.45 && (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] text-amber-800">
                    &gt; 0,45 sẽ tự căn giữa khi in
                  </span>
                )}

                {b.asset_kind && b.asset_kind !== "image" ? (
                  <button
                    type="button"
                    onClick={() => onEditVector(idx, b)}
                    className="ml-auto rounded border border-blue-300 bg-white px-2.5 py-1 font-medium text-blue-700 hover:bg-blue-50"
                  >
                    Sửa vector
                  </button>
                ) : (
                  <div className="ml-auto inline-flex items-center gap-1">
                    <Sparkles className="h-3.5 w-3.5 text-amber-600" />
                    <select
                      value=""
                      onChange={(e) => {
                        const target = e.target.value as
                          | "variation_table"
                          | "function_plot_2d"
                          | "tikz";
                        if (target) onUpgradeImage(idx, b, target);
                      }}
                      className="rounded border border-amber-300 bg-amber-50 px-2 py-1 font-medium text-amber-900"
                    >
                      <option value="">Nâng cấp → vector...</option>
                      <option value="variation_table">Bảng biến thiên</option>
                      <option value="function_plot_2d">Đồ thị 2D</option>
                      <option value="tikz">TikZ / SVG</option>
                    </select>
                  </div>
                )}
              </div>

              <input
                type="text"
                value={b.caption ?? ""}
                onChange={(e) => updateBlock(idx, { ...b, caption: e.target.value })}
                placeholder="Chú thích hình (tùy chọn)"
                className="w-full rounded border border-slate-300 bg-white px-2.5 py-1"
              />
            </div>
          ) : (
            <pre className="overflow-x-auto text-xs text-slate-600">
              {JSON.stringify(b, null, 2)}
            </pre>
          )}
        </div>
      ))}
    </div>
  );
}

function defaultEssaySubs(): EssaySubQuestion[] {
  return [
    {
      key: "a",
      prompt_blocks: [{ type: "rich_text", text: "" }],
      points: 0.5,
      solution_blocks: [],
      rubric_notes: "",
    },
  ];
}

export function QuestionEditorPage() {
  const { id } = useParams<{ id: string }>();
  const isEdit = Boolean(id);
  const navigate = useNavigate();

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

  const [builderModal, setBuilderModal] = useState<BuilderModalState | null>(null);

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
      setTaxIds([]);
      setTagIds([]);
      setStemBlocks([{ type: "rich_text", text: "" }]);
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
  }, [id, existing]);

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

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/questions" className="text-xs font-medium text-blue-600 hover:underline">
            ← Quay lại Kho câu hỏi
          </Link>
          <h2 className="mt-1 text-xl font-bold text-slate-900">
            {isEdit ? "Chỉnh sửa câu hỏi" : "Tạo câu hỏi mới"}
          </h2>
        </div>
      </div>

      {statusMessage && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {statusMessage}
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
                placeholder="Để trống theo blueprint"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Phân loại chuyên đề</label>
              <select
                multiple
                value={taxIds}
                onChange={(e) => setTaxIds(Array.from(e.target.selectedOptions, (o) => o.value))}
                className="h-24 w-full rounded-lg border border-slate-300 px-2 py-1 text-xs"
              >
                {flatTax.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-medium text-slate-700">Nhãn (Tag)</label>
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
            title="Nội dung đề bài (ContentBlock[])"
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
                  {hasExtraNonTextBlocks(opt.blocks) && (
                    <span className="mt-1.5 rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-800">
                      +Hình/bảng
                    </span>
                  )}
                  <label className="mt-1.5 inline-flex items-center gap-1 text-xs text-slate-600">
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
                <input
                  type="text"
                  value={shortAnswerDisplay}
                  onChange={(e) => setShortAnswerDisplay(e.target.value)}
                  placeholder="VD: -1,2"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
                />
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
              Xem trước KaTeX trực tiếp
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
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-3 flex items-center gap-2">
                <History className="h-4 w-4 text-slate-600" />
                <h3 className="text-sm font-bold tracking-wide text-slate-700 uppercase">
                  Lịch sử phiên bản ({versions.length})
                </h3>
              </div>
              {versions.length === 0 ? (
                <p className="text-xs text-slate-500">Chưa có lịch sử phiên bản.</p>
              ) : (
                <div className="space-y-2">
                  {versions.map((ver) => (
                    <div
                      key={ver.id}
                      className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                    >
                      <div>
                        <span className="font-bold text-slate-900">v{ver.version_number}</span>
                        {ver.change_note && (
                          <span className="ml-2 text-slate-600">{ver.change_note}</span>
                        )}
                        <div className="text-[11px] text-slate-400">
                          {new Date(ver.created_at).toLocaleString("vi-VN")}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => void handleRestoreVersion(ver.id)}
                        disabled={restoreVer.isPending}
                        className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                      >
                        <RotateCcw className="h-3 w-3" />
                        Khôi phục
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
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
    </div>
  );
}
