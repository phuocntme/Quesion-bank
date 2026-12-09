export type OcrEngineName = "viesvtr_math" | "viesvtr" | "tesseract" | "rapidocr";

export interface OcrHealthOut {
  available: boolean;
  status: string;
  service_url: string;
  device: string;
  cpu_threads: number;
  engines: Record<string, boolean>;
  ai_assist_enabled: boolean;
  ai_assist_provider: string;
  detail?: string | null;
}

export interface OcrInspectOut {
  filename: string;
  file_type: "pdf" | "image";
  total_pages: number;
  width: number;
  height: number;
  size_bytes: number;
  suggested_pages: string;
}

export interface OcrBlockOut {
  index: number;
  label: string;
  bbox?: number[] | null;
  content: string;
}

export interface OcrFigureOut {
  index: number;
  filename: string;
  url: string;
  bbox_norm: number[];
  width: number;
  height: number;
}

export interface OcrSessionPageOut {
  page_number: number;
  width: number;
  height: number;
  display_image_url: string;
  layout_image_url?: string | null;
  blocks: OcrBlockOut[];
}

export interface OcrSessionOut {
  session_id: string;
  filename: string;
  file_type: "pdf" | "image";
  total_source_pages: number;
  loaded_pages: number[];
  elapsed_ms: number;
  pages: OcrSessionPageOut[];
  figures: OcrFigureOut[];
  markdown: string;
  markdown_download_url: string;
  json_download_url: string;
}

export interface OcrSessionSummaryOut {
  session_id: string;
  filename: string;
  created_at: string;
  loaded_pages: number[];
  elapsed_ms: number;
}

export interface OcrPageRequest {
  engine: OcrEngineName;
  auto_postprocess: boolean;
  force_image_ocr: boolean;
}

export interface OcrPageOut {
  page_number: number;
  engine: string;
  elapsed_ms: number;
  text: string;
  raw_text: string;
  changes_applied: string[];
  layout_image_url: string;
  blocks: OcrBlockOut[];
  auto_cropped_figures?: OcrFigureOut[];
}

export interface OcrRegionRequest {
  action: "crop_figure" | "ocr_formula" | "ocr_text";
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  text_engine?: OcrEngineName;
  formula_display?: boolean;
}

export interface OcrRegionOut {
  action: string;
  page_number: number;
  elapsed_ms: number;
  text?: string | null;
  latex?: string | null;
  markdown_snippet: string;
  figure?: OcrFigureOut | null;
}

export interface OcrPostprocessRequest {
  markdown?: string | null;
  options?: Record<string, unknown>;
}

export interface OcrPostprocessOut {
  session_id: string;
  cleaned_markdown: string;
  changes_applied: string[];
  warnings: Record<string, unknown>[];
  questions: Record<string, unknown>[];
  stats: Record<string, number>;
  questions_download_url: string;
  markdown_download_url: string;
}

export interface OcrSaveDraftOut {
  session_id: string;
  saved_bytes: number;
  markdown_download_url: string;
  json_download_url: string;
}

export interface OcrCommitImportRequest {
  markdown: string;
  validation_profile_code?: string;
  filename?: string | null;
  source_label?: string | null;
}

export interface OcrCommitImportOut {
  import_job_id: string;
  job_record_id: string;
  total_items: number;
  clean_items: number;
  warning_items: number;
  unique_images: number;
}
