import type { ExamBlueprint } from "../../api/types";

export interface BlueprintSectionDraft {
  part_label: string;
  title: string;
  question_type: string;
  count: number;
  points_each: number;
}

export function normalizeBlueprintCode(input: string): string {
  const slug = input
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return slug || "custom_blueprint";
}

export function parseSectionsDraft(sections: Record<string, unknown>[]): BlueprintSectionDraft[] {
  return sections.map((sec, idx) => ({
    part_label: String(sec.part_label ?? ["I", "II", "III", "IV"][idx] ?? idx + 1),
    title: String(sec.title ?? `Phần ${idx + 1}`),
    question_type: String(sec.question_type ?? "mcq"),
    count: Number(sec.count ?? sec.question_count ?? 4) || 4,
    points_each: Number(sec.points_each ?? 0.25) || 0.25,
  }));
}

export function computeDraftTotalPoints(sections: BlueprintSectionDraft[]): number {
  const sum = sections.reduce((acc, s) => acc + s.count * s.points_each, 0);
  return Math.round(sum * 100) / 100;
}

export function cloneBlueprintAsDraft(bp: ExamBlueprint): {
  code: string;
  name: string;
  description: string;
  duration_minutes: number;
  total_points: number;
  sections: BlueprintSectionDraft[];
  scoringPolicyJson: string;
  validationProfileJson: string;
} {
  return {
    code: normalizeBlueprintCode(`${bp.code}_copy`),
    name: `${bp.name} (Bản sao)`,
    description: bp.description ?? "",
    duration_minutes: bp.duration_minutes,
    total_points: bp.total_points,
    sections: parseSectionsDraft(bp.sections_json),
    scoringPolicyJson: JSON.stringify(bp.scoring_policy_json ?? {}, null, 2),
    validationProfileJson: JSON.stringify(bp.validation_profile_json ?? {}, null, 2),
  };
}
