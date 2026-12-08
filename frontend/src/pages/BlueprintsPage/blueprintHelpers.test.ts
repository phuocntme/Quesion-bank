import { describe, expect, it } from "vitest";
import type { ExamBlueprint } from "../../api/types";
import {
  cloneBlueprintAsDraft,
  computeDraftTotalPoints,
  normalizeBlueprintCode,
} from "./blueprintHelpers";

describe("blueprintHelpers", () => {
  it("normalizes arbitrary strings into safe snake_case blueprint codes", () => {
    expect(normalizeBlueprintCode("  KT 15 Phút - Lớp 12!! ")).toBe("kt_15_ph_t_l_p_12");
    expect(normalizeBlueprintCode("cv_7991_thpt")).toBe("cv_7991_thpt");
    expect(normalizeBlueprintCode("   ")).toBe("custom_blueprint");
  });

  it("computes draft total points accurately across sections", () => {
    expect(
      computeDraftTotalPoints([
        { part_label: "I", title: "MCQ", question_type: "mcq", count: 12, points_each: 0.25 },
        { part_label: "II", title: "Đúng/Sai", question_type: "true_false", count: 4, points_each: 1.0 },
        { part_label: "III", title: "Ngắn", question_type: "short_answer", count: 6, points_each: 0.5 },
      ]),
    ).toBe(10);
  });

  it("clones a system blueprint cleanly with _copy suffix", () => {
    const bp: ExamBlueprint = {
      id: "bp-1",
      code: "cv_7991_thpt",
      name: "Chuẩn CV 7991",
      description: "Mô tả",
      duration_minutes: 90,
      total_points: 10,
      sections_json: [{ part_label: "I", title: "Phần I", question_type: "mcq", count: 12, points_each: 0.25 }],
      scoring_policy_json: { mcq: 0.25 },
      validation_profile_json: { max_short_answer_cells: 4 },
      is_system: true,
    };
    const draft = cloneBlueprintAsDraft(bp);
    expect(draft.code).toBe("cv_7991_thpt_copy");
    expect(draft.name).toContain("(Bản sao)");
    expect(draft.sections).toHaveLength(1);
    expect(draft.sections[0].count).toBe(12);
  });
});
