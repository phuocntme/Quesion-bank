import { describe, expect, it } from "vitest";
import {
  absorbDraftAsEssaySubQuestion,
  createEmptyDraftQuestion,
  getEssayTotalPoints,
  mergeDraftIntoPrevious,
  moveBlockInList,
  stitchPageTexts,
  toDraftQuestionItem,
} from "./draftHelpers";

describe("draftHelpers cross-page stitching and frame editing", () => {
  it("stitches multi-page OCR markdown in ascending numeric page order", () => {
    const stitched = stitchPageTexts({
      10: "Câu 3. Kết thúc.",
      2: "A. 1   B. 2   C. 3   D. 4",
      1: "PHẦN I.\nCâu 1. Đề bài trang 1.",
    });

    const p1Idx = stitched.indexOf("Câu 1.");
    const p2Idx = stitched.indexOf("A. 1");
    const p10Idx = stitched.indexOf("Câu 3.");
    expect(p1Idx).toBeGreaterThanOrEqual(0);
    expect(p2Idx).toBeGreaterThan(p1Idx);
    expect(p10Idx).toBeGreaterThan(p2Idx);
  });

  it("merges a cross-page split question into the previous question cleanly", () => {
    const q1 = createEmptyDraftQuestion(1, "mcq");
    q1.stem_blocks = [{ type: "rich_text", text: "Đề bài ở cuối trang 1" }];

    const q2 = createEmptyDraftQuestion(2, "mcq");
    q2.stem_blocks = [
      { type: "rich_text", text: "phần tiếp theo ở đầu trang 2." },
      { type: "figure_ref", url: "/media/fig.png", placement: "center", caption: "Hình 1" },
    ];
    q2.payload_json = {
      options: [
        { key: "A", blocks: [{ type: "rich_text", text: "1" }], is_correct: false, lock_position: false },
        { key: "B", blocks: [{ type: "rich_text", text: "2" }], is_correct: true, lock_position: false },
      ],
    };
    q2.solution_blocks = [{ type: "rich_text", text: "Chọn B." }];

    const merged = mergeDraftIntoPrevious(q1, q2);
    expect(merged.stem_blocks).toHaveLength(3);
    expect(merged.solution_blocks).toHaveLength(1);
    const opts = merged.payload_json.options as Array<{ key: string; is_correct: boolean }>;
    expect(opts[1].is_correct).toBe(true);
  });

  it("reorders frames cleanly within a block list", () => {
    expect(moveBlockInList(["a", "b", "c"], 0, 2)).toEqual(["b", "c", "a"]);
    expect(moveBlockInList(["a", "b", "c"], 2, 1)).toEqual(["a", "c", "b"]);
  });

  it("absorbs a split child draft as a multi-part Essay sub-question without importing points", () => {
    const parent = createEmptyDraftQuestion(1, "essay");
    parent.stem_blocks = [{ type: "rich_text", text: "Cho hình chóp S.ABCD." }];

    const child = createEmptyDraftQuestion(2, "mcq");
    child.stem_blocks = [{ type: "rich_text", text: "Tính thể tích khối chóp S.ABCD." }];
    child.solution_blocks = [{ type: "rich_text", text: "V = 1/3 S.h." }];

    const combined = absorbDraftAsEssaySubQuestion(parent, child);
    expect(combined.question_type).toBe("essay");
    const subs = combined.payload_json.sub_questions as Array<{ key: string; points?: number | null }>;
    expect(subs.map((s) => s.key)).toEqual(["a", "b", "c"]);
    expect(subs.every((s) => s.points === null)).toBe(true);
    expect(getEssayTotalPoints(combined)).toBeNull();

    const importedDraft = toDraftQuestionItem(
      {
        item_index: 0,
        exam_index: 1,
        part_label: "IV",
        question_number: 1,
        question_type: "essay",
        cognitive_level: "vd",
        stem_blocks: [{ type: "rich_text", text: "Đề bài" }],
        payload_json: {
          sub_questions: [
            { key: "a", prompt_blocks: [{ type: "rich_text", text: "Ý a" }], points: 1.5, solution_blocks: [] },
          ],
        },
        solution_blocks: [],
        match_status: "matched",
        warnings_json: [],
      },
      0,
    );
    const impSubs = importedDraft.payload_json.sub_questions as Array<{ points?: number | null }>;
    expect(impSubs[0].points).toBeNull();
  });
});
