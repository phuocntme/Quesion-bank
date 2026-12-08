import type { QuestionTemplateBase } from "../../api/types";

export const STARTER_GROUPED_STATS_TEMPLATE: QuestionTemplateBase = {
  name: "Thống kê ghép nhóm — Khoảng tứ phân vị & Độ lệch chuẩn",
  description: "Mẫu CV 7991 Trả lời ngắn tính khoảng tứ phân vị ΔQ từ bảng ghép nhóm",
  question_type: "short_answer",
  cognitive_level: "th",
  taxonomy_node_ids: [],
  tag_names: ["thong-ke-ghep-nhom", "sympy-template"],
  params_schema_json: [
    { name: "freqs", kind: "grouped_freq_list", low: 2, high: 14, length: 4 },
  ],
  expressions_json: [
    { name: "bounds", expr: "[10, 20, 30, 40, 50]" },
    { name: "mean_s", expr: "round_vn(grouped_mean(bounds, freqs), 2)" },
    { name: "iqr_s", expr: "round_vn(grouped_iqr(bounds, freqs), 1)" },
    { name: "std_s", expr: "round_vn(grouped_std(bounds, freqs), 2)" },
    { name: "total_n", expr: "sum(freqs)" },
  ],
  constraints_json: ["total_n >= 16", "len(str(iqr_s)) <= 4"],
  stem_template: [
    {
      type: "rich_text",
      text: "Cho mẫu số liệu ghép nhóm gồm $n={{total_n}}$ quan sát như bảng dưới đây. Tính khoảng tứ phân vị $\\Delta_Q$ (làm tròn đến hàng phần mười).",
    },
    {
      type: "grouped_stats_table",
      orientation: "horizontal",
      group_header: "Nhóm giá trị",
      groups: [
        { label: "[10; 20)", lower: 10, upper: 20, lower_closed: true, upper_closed: false },
        { label: "[20; 30)", lower: 20, upper: 30, lower_closed: true, upper_closed: false },
        { label: "[30; 40)", lower: 30, upper: 40, lower_closed: true, upper_closed: false },
        { label: "[40; 50]", lower: 40, upper: 50, lower_closed: true, upper_closed: true },
      ],
      value_kind: "frequency",
      unit_suffix: "",
      series: [{ label: "Tần số", values: "{{freqs}}", summary_label: "n = {{total_n}}" }],
    },
  ],
  payload_template: {
    answer_display: "{{iqr_s}}",
    accepted_values: ["{{iqr_s}}"],
  },
  solution_template: [
    {
      type: "rich_text",
      text: "Số trung bình $\\overline{x} \\approx {{mean_s}}$, độ lệch chuẩn $s \\approx {{std_s}}$. Khoảng tứ phân vị của mẫu số liệu ghép nhóm là $\\Delta_Q = Q_3 - Q_1 \\approx {{iqr_s}}$.",
    },
  ],
  figure_templates_json: [],
  validation_profile_code: "cv_7991_thpt",
};

export const STARTER_OXYZ_TEMPLATE: QuestionTemplateBase = {
  name: "Hình học Oxyz — Tích vô hướng hai vectơ",
  description: "Mẫu CV 7991 Trả lời ngắn tính tích vô hướng trong không gian Oxyz",
  question_type: "short_answer",
  cognitive_level: "nb",
  taxonomy_node_ids: [],
  tag_names: ["oxyz", "sympy-template"],
  params_schema_json: [
    { name: "x1", kind: "nonzero_int", low: -5, high: 5 },
    { name: "y1", kind: "randint", low: -4, high: 4 },
    { name: "z1", kind: "randint", low: 1, high: 6 },
    { name: "x2", kind: "randint", low: -3, high: 6 },
  ],
  expressions_json: [
    { name: "dot_val", expr: "vec_dot([x1, y1, z1], [x2, 2, -1])" },
    { name: "norm_a_sq", expr: "vec_norm_sq([x1, y1, z1])" },
  ],
  constraints_json: ["abs(dot_val) <= 99", "len(str(dot_val)) <= 3"],
  stem_template: [
    {
      type: "rich_text",
      text: "Trong không gian $Oxyz$, cho $\\vec{u}=({{x1}};{{y1}};{{z1}})$ và $\\vec{v}=({{x2}};2;-1)$. Tính giá trị của $\\vec{u}\\cdot\\vec{v}$.",
    },
  ],
  payload_template: {
    answer_display: "{{dot_val}}",
    accepted_values: ["{{dot_val}}"],
  },
  solution_template: [
    {
      type: "rich_text",
      text: "Ta có $\\vec{u}\\cdot\\vec{v} = ({{x1}})\\cdot({{x2}}) + ({{y1}})\\cdot 2 + ({{z1}})\\cdot(-1) = {{dot_val}}$ (với $|\\vec{u}|^2 = {{norm_a_sq}}$).",
    },
  ],
  figure_templates_json: [],
  validation_profile_code: "cv_7991_thpt",
};

export const STARTER_TEMPLATES: Array<{ id: string; label: string; template: QuestionTemplateBase }> = [
  {
    id: "grouped_stats",
    label: "Mẫu Thống kê ghép nhóm",
    template: STARTER_GROUPED_STATS_TEMPLATE,
  },
  {
    id: "oxyz_vector",
    label: "Mẫu Tọa độ Oxyz",
    template: STARTER_OXYZ_TEMPLATE,
  },
];
