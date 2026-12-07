import type {
  ContentBlock,
  EssaySubQuestion,
  FigureRefBlock,
  FunctionPlot2DSpec,
  GroupedStatsTableBlock,
  McqOption,
  TrueFalseStatement,
  VariationTableSpec,
} from "../../api/types";

export function getFirstRichText(blocks: ContentBlock[]): string {
  const found = blocks.find((b) => b.type === "rich_text");
  return found && found.type === "rich_text" ? found.text : "";
}

export function updateFirstRichText(blocks: ContentBlock[], text: string): ContentBlock[] {
  const idx = blocks.findIndex((b) => b.type === "rich_text");
  if (idx === -1) {
    return text ? [{ type: "rich_text", text }, ...blocks] : blocks;
  }
  const next = [...blocks];
  next[idx] = { type: "rich_text", text };
  return next;
}

export function hasExtraNonTextBlocks(blocks: ContentBlock[]): boolean {
  return blocks.some((b) => b.type !== "rich_text");
}

export function defaultMcqOptions(): McqOption[] {
  return ["A", "B", "C", "D"].map((key, idx) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_correct: idx === 0,
    lock_position: false,
  }));
}

export function defaultTfStatements(): TrueFalseStatement[] {
  return ["a", "b", "c", "d"].map((key) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_true: true,
    lock_position: false,
    explanation_blocks: [],
  }));
}

export function defaultGroupedStatsTable(): GroupedStatsTableBlock {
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

export function defaultEssaySubs(): EssaySubQuestion[] {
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

export type BuilderModalState =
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
