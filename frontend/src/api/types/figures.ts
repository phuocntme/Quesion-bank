import type { Asset } from "./common";

export interface VariationPoint {
  x: string;
  deriv_mark: "" | "0" | "d";
  y_pos: "top" | "mid" | "bot" | "d_both";
  y_text: string;
  y_left?: string | null;
  y_left_pos?: "top" | "bot" | null;
  y_right?: string | null;
  y_right_pos?: "top" | "bot" | null;
}

export interface VariationTableSpec {
  x_label: string;
  deriv_label: string;
  func_label: string;
  show_deriv_row: boolean;
  points: VariationPoint[];
  interval_signs: Array<"+" | "-" | "" | "h">;
  interval_arrows?: Array<"up" | "down" | "flat" | "none"> | null;
  width_px?: number;
  title?: string | null;
}

export interface PlotCurve {
  expr: string;
  color?: string;
  label?: string | null;
  label_x?: number | null;
  domain_min?: number | null;
  domain_max?: number | null;
  dashed?: boolean;
  stroke_width?: number;
}

export interface PlotAsymptote {
  kind: "vertical" | "horizontal" | "oblique";
  value?: number | null;
  slope?: number | null;
  intercept?: number | null;
  label?: string | null;
  color?: string;
}

export interface PlotPoint {
  x: number;
  y: number;
  label?: string | null;
  x_tick_label?: string | null;
  y_tick_label?: string | null;
  project_axes?: boolean;
  filled?: boolean;
  color?: string;
}

export interface PlotHorizontalLine {
  y: number;
  label?: string | null;
  color?: string;
  dashed?: boolean;
}

export interface FunctionPlot2DSpec {
  x_min: number;
  x_max: number;
  y_min: number;
  y_max: number;
  x_step?: number;
  y_step?: number;
  x_label?: string;
  y_label?: string;
  show_grid?: boolean;
  show_ticks?: boolean;
  curves: PlotCurve[];
  asymptotes?: PlotAsymptote[];
  points?: PlotPoint[];
  horizontal_lines?: PlotHorizontalLine[];
  width_px?: number;
  height_px?: number;
}

export interface VectorAsset extends Asset {
  asset_kind?: "variation_table" | "function_plot_2d" | "tikz" | "svg" | "image" | null;
  spec_json?: Record<string, unknown> | null;
  source_code?: string | null;
  rendered_svg_path?: string | null;
  rendered_svg_url?: string | null;
  width_cm?: number | null;
  caption?: string | null;
  created_at?: string;
}

export interface TikzTemplate {
  code: string;
  name: string;
  description?: string | null;
  source_code: string;
  category?: string | null;
}

export interface TikzPreviewResponse {
  success: boolean;
  svg_url?: string | null;
  svg_content?: string | null;
  asset_id?: string | null;
  log_text: string;
  error_message?: string | null;
}
