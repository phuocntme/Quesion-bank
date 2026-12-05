import type {
  ContentBlock,
  FigureRefBlock,
  FunctionPlot2DSpec,
  VariationTableSpec,
} from "../../api/types";
import { FunctionPlot2DView } from "../figures/FunctionPlot2DView";
import { VariationTableView } from "../figures/VariationTableView";
import { GenericTableView } from "../tables/GenericTableView";
import { GroupedStatsTableView } from "../tables/GroupedStatsTableView";
import { MathText } from "./MathText";

function isVariationSpec(spec: unknown): spec is VariationTableSpec {
  return (
    typeof spec === "object" &&
    spec !== null &&
    Array.isArray((spec as { points?: unknown }).points)
  );
}

function isFunctionPlotSpec(spec: unknown): spec is FunctionPlot2DSpec {
  return (
    typeof spec === "object" &&
    spec !== null &&
    Array.isArray((spec as { curves?: unknown }).curves) &&
    typeof (spec as { x_min?: unknown }).x_min === "number" &&
    typeof (spec as { x_max?: unknown }).x_max === "number"
  );
}

function FigureBlockView({ block }: { block: FigureRefBlock }) {
  if (block.asset_kind === "variation_table" && block.spec_json && isVariationSpec(block.spec_json)) {
    return (
      <figure className="my-2">
        <VariationTableView spec={block.spec_json} />
        {block.caption && (
          <figcaption className="mt-1 text-center text-xs text-slate-500">{block.caption}</figcaption>
        )}
      </figure>
    );
  }

  if (
    block.asset_kind === "function_plot_2d" &&
    block.spec_json &&
    isFunctionPlotSpec(block.spec_json)
  ) {
    return (
      <figure className="my-2">
        <FunctionPlot2DView spec={block.spec_json} />
        {block.caption && (
          <figcaption className="mt-1 text-center text-xs text-slate-500">{block.caption}</figcaption>
        )}
      </figure>
    );
  }

  const src = block.rendered_svg_url || block.url || "";
  if (!src) {
    return (
      <div className="my-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-2 text-xs text-slate-500">
        Hình minh họa ({block.asset_id ?? block.asset_sha256 ?? "chưa có tệp"})
      </div>
    );
  }
  return (
    <figure className="my-2 flex flex-col items-center">
      <img
        src={src}
        alt={block.caption || "Hình minh họa câu hỏi"}
        className="max-h-72 rounded border border-slate-200 bg-white object-contain p-1"
      />
      {block.caption && (
        <figcaption className="mt-1 text-center text-xs text-slate-500">{block.caption}</figcaption>
      )}
    </figure>
  );
}

function renderSingleBlock(block: ContentBlock, idx: number) {
  switch (block.type) {
    case "rich_text":
      return <MathText key={idx} text={block.text} />;
    case "grouped_stats_table":
      return <GroupedStatsTableView key={idx} block={block} />;
    case "generic_table":
      return <GenericTableView key={idx} block={block} />;
    case "figure_ref":
      return <FigureBlockView key={idx} block={block} />;
  }
}

export function ContentBlocksRenderer({ blocks }: { blocks: ContentBlock[] }) {
  if (!blocks || blocks.length === 0) {
    return null;
  }

  // Pair right_beside figures (<= 45% width_ratio) with surrounding text blocks like \immini
  const besideIdx = blocks.findIndex(
    (b) =>
      b.type === "figure_ref" &&
      b.placement === "right_beside" &&
      (b.width_ratio == null || b.width_ratio <= 0.45),
  );

  if (besideIdx !== -1 && blocks.length > 1) {
    const fig = blocks[besideIdx] as FigureRefBlock;
    const otherBlocks = blocks.filter((_, i) => i !== besideIdx);
    const ratioPct = Math.round((fig.width_ratio ?? 0.35) * 100);
    return (
      <div className="flex flex-col gap-4 md:flex-row md:items-start">
        <div className="min-w-0 flex-1 space-y-2">
          {otherBlocks.map((b, i) => renderSingleBlock(b, i))}
        </div>
        <div style={{ width: `${ratioPct}%` }} className="shrink-0 self-center md:self-start">
          <FigureBlockView block={fig} />
        </div>
      </div>
    );
  }

  return <div className="space-y-2">{blocks.map((b, i) => renderSingleBlock(b, i))}</div>;
}
