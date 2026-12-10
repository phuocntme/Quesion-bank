import type { CognitiveLevel, QuestionStatus, QuestionType, TaxonomyNode } from "../api/types";

export const QUESTION_TYPE_LABELS: Record<QuestionType, string> = {
  mcq: "Trắc nghiệm (MCQ)",
  true_false: "Đúng / Sai",
  short_answer: "Trả lời ngắn",
  essay: "Tự luận",
};

export const COGNITIVE_LEVEL_LABELS: Record<CognitiveLevel, string> = {
  nb: "Nhận biết",
  th: "Thông hiểu",
  vd: "Vận dụng",
  vdc: "Vận dụng cao",
};

export const QUESTION_STATUS_LABELS: Record<QuestionStatus, string> = {
  draft: "Bản nháp",
  reviewed: "Đã rà soát",
  approved: "Đã xuất bản",
  archived: "Lưu trữ",
};

export const LEVEL_KIND_LABELS: Record<string, string> = {
  grade: "Khối lớp",
  subject: "Môn học",
  chapter: "Chương",
  lesson: "Bài học",
  topic: "Dạng toán / Chủ đề",
};

export const IMPORT_JOB_STATUS_LABELS: Record<string, string> = {
  queued: "Đang chờ",
  running: "Đang xử lý",
  processing: "Đang xử lý",
  ready_for_review: "Chờ rà soát",
  completed: "Hoàn tất",
  failed: "Thất bại",
};

export const MATCH_STATUS_LABELS: Record<string, string> = {
  matched: "Khớp đầy đủ",
  answer_conflict: "Lệch đáp án",
  missing_answer: "Thiếu đáp án",
  missing_solution: "Thiếu lời giải",
  orphan_solution: "Lời giải lẻ",
};

export const CONTENT_BLOCK_LABELS: Record<string, string> = {
  rich_text: "Văn bản + LaTeX",
  grouped_stats_table: "Bảng thống kê ghép nhóm",
  generic_table: "Bảng dữ liệu",
  figure_ref: "Hình minh họa",
};

export const FONT_FAMILY_LABELS: Record<string, string> = {
  tex_gyre_termes: "TeX Gyre Termes (chuẩn đề VN)",
  stix_two: "STIX Two Text",
  libertine: "Linux Libertine O",
  new_cm: "New Computer Modern",
};

export const EXPORT_FORMAT_LABELS: Record<string, string> = {
  pdf: "PDF (XeLaTeX)",
  tex_zip: "Mã nguồn LaTeX (.zip)",
  docx: "Word (.docx OMML)",
  xlsx: "Bảng tính Excel (.xlsx)",
  csv: "CSV đáp án (.csv)",
  bundle_zip: "Gói trọn bộ mã đề (.zip)",
};

export const AI_PROVIDER_LABELS: Record<string, string> = {
  gemini: "Google Gemini",
  openai: "OpenAI",
  anthropic: "Anthropic Claude",
  openai_compatible: "Ollama / OpenAI-Compatible",
};

export const OCR_ENGINE_LABELS: Record<string, string> = {
  viesvtr_math: "VieSVTR + Công thức Toán (Khuyến nghị)",
  viesvtr: "VieSVTR Văn bản Việt",
  tesseract: "Tesseract (vie+eng)",
  rapidocr: "RapidOCR (Nhanh)",
};

export const EXPORT_MODE_LABELS: Record<string, string> = {
  exam_only: "Chỉ đề thi",
  answer_key: "Đề + Bảng đáp án nhanh",
  full_solution: "Đề + Đáp án & Lời giải chi tiết",
};

export const CSV_PRESET_LABELS: Record<string, string> = {
  general: "Chuẩn chung",
  azota: "Azota",
  zipgrade: "ZipGrade",
  qm: "Question Mark (QM)",
};

export const EXAM_STATUS_LABELS: Record<string, string> = {
  draft: "Bản nháp",
  ready: "Sẵn sàng xuất",
  archived: "Lưu trữ",
};

export const SOLUTION_LAYOUT_LABELS: Record<string, string> = {
  interleaved: "Xen kẽ (Đề k → Đáp án & Giải k)",
  end_of_book: "Cuối sách (Toàn bộ đề → Toàn bộ giải)",
};

export const ASSET_KIND_LABELS: Record<string, string> = {
  variation_table: "Bảng biến thiên",
  function_plot_2d: "Đồ thị hàm số 2D",
  tikz: "Hình vẽ TikZ",
  svg: "Hình vector SVG",
  image: "Ảnh tĩnh",
};

export interface FlatTaxonomyOption {
  id: string;
  name: string;
  label: string;
  path: string;
  depth: number;
  direct_question_count: number;
  total_question_count: number;
}

export function flattenTaxonomyTree(
  nodes: TaxonomyNode[],
  depth = 0,
  parentPath = "",
): FlatTaxonomyOption[] {
  const out: FlatTaxonomyOption[] = [];
  for (const node of nodes) {
    const prefix = depth > 0 ? `${"— ".repeat(depth)}` : "";
    const currentPath = parentPath ? `${parentPath} / ${node.name}` : node.name;
    out.push({
      id: node.id,
      name: node.name,
      label: `${prefix}${node.name}`,
      path: currentPath,
      depth,
      direct_question_count: node.direct_question_count ?? 0,
      total_question_count: node.total_question_count ?? 0,
    });
    if (node.children?.length) {
      out.push(...flattenTaxonomyTree(node.children, depth + 1, currentPath));
    }
  }
  return out;
}
