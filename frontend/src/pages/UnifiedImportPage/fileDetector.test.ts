import { describe, expect, it } from "vitest";
import {
  detectImportFileKind,
  extractQuestionNumbers,
  extractQuestionTargets,
  insertSnippetAtCursor,
  insertSnippetAtQuestion,
  placeFigureAtTarget,
  removeImageUrlFromMarkdown,
  replaceImageUrlInMarkdown,
} from "./fileDetector";

describe("UnifiedImportPage fileDetector helpers", () => {
  it("auto-detects supported document formats", () => {
    expect(detectImportFileKind("de_toan_12.pdf")).toBe("pdf");
    expect(detectImportFileKind("chup_de.JPG")).toBe("image");
    expect(detectImportFileKind("de_thi.docx")).toBe("docx");
    expect(detectImportFileKind("ex_test_sample.tex")).toBe("tex");
    expect(detectImportFileKind("archive.zip")).toBe("unsupported");
  });

  it("extracts question numbers and inserts figures cleanly inside the target question stem", () => {
    const md = [
      "PHẦN I.",
      "Câu 1. Cho hình chóp S.ABCD.",
      "A. 1   B. 2   C. 3   D. 4",
      "Câu 2. Cho hàm số bậc ba.",
      "a) Có 2 cực trị.",
    ].join("\n");

    expect(extractQuestionNumbers(md)).toEqual([1, 2]);

    const updated = insertSnippetAtQuestion(md, 1, "![Hình 1](/media/h1.png)");
    const lines = updated.split("\n");
    expect(lines.indexOf("![Hình 1](/media/h1.png)")).toBe(lines.indexOf("Câu 1. Cho hình chóp S.ABCD.") + 1);
    expect(lines.indexOf("![Hình 1](/media/h1.png)")).toBeLessThan(
      lines.indexOf("A. 1   B. 2   C. 3   D. 4"),
    );

    const curInserted = insertSnippetAtCursor("Câu 1.", 6, "![H](/media/x.png)");
    expect(curInserted.next).toBe("Câu 1.\n![H](/media/x.png)");

    const replaced = replaceImageUrlInMarkdown(updated, "/media/h1.png", "/media/h2.png");
    expect(replaced).toContain("![Hình 1](/media/h2.png)");
    expect(removeImageUrlFromMarkdown(replaced, "/media/h2.png")).not.toContain("/media/h2.png");
  });

  it("targets multi-part questions distinctly and moves figures without duplicates", () => {
    const md = [
      "PHẦN I. Trắc nghiệm",
      "Câu 1. Câu hỏi phần I.",
      "A. 1   B. 2   C. 3   D. 4",
      "PHẦN II. Đúng sai",
      "Câu 1. Câu hỏi hình học phần II.",
      "a) Ý đúng sai a.",
    ].join("\n");

    const targets = extractQuestionTargets(md);
    expect(targets).toHaveLength(2);
    expect(targets[0]).toMatchObject({ id: "I::1::1", label: "Phần I · Câu 1" });
    expect(targets[1]).toMatchObject({ id: "II::1::1", label: "Phần II · Câu 1" });

    // Place into Phần I first
    const step1 = placeFigureAtTarget(md, "I::1::1", "Hình 1", "/media/fig1.png", true);
    expect(step1.match(/\/media\/fig1\.png/g)).toHaveLength(1);

    // Move to Phần II · Câu 1 — must remove from Phần I and appear once in Phần II before a)
    const step2 = placeFigureAtTarget(step1, "II::1::1", "Hình 1", "/media/fig1.png", true);
    expect(step2.match(/\/media\/fig1\.png/g)).toHaveLength(1);
    const lines = step2.split("\n");
    expect(lines.indexOf("![Hình 1](/media/fig1.png)")).toBe(
      lines.indexOf("Câu 1. Câu hỏi hình học phần II.") + 1,
    );
    expect(lines.indexOf("![Hình 1](/media/fig1.png)")).toBeLessThan(
      lines.indexOf("a) Ý đúng sai a."),
    );
  });
});
