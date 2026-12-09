import { describe, expect, it } from "vitest";
import {
  autoFixCommonLatex,
  insertLatexSnippet,
  isCursorInsideMath,
  validateLatexDraft,
} from "./latexCatalog";

describe("latexCatalog helpers", () => {
  it("detects whether cursor position is inside math delimiters", () => {
    const sample = String.raw`Tính $x^2 + 1$ và giá trị $$y = \frac{1}{2}$$ hoặc \$5.`;
    expect(isCursorInsideMath(sample, 2)).toBe(false);
    expect(isCursorInsideMath(sample, 8)).toBe(true);
    expect(isCursorInsideMath(sample, 16)).toBe(false);
    expect(isCursorInsideMath(sample, 35)).toBe(true);
    expect(isCursorInsideMath(sample, sample.length)).toBe(false);
  });

  it("wraps snippet in $...$ outside math and skips wrapping inside math", () => {
    const outside = insertLatexSnippet("Tính ", 5, 5, String.raw`\frac{|}{}`);
    expect(outside.nextText).toBe(String.raw`Tính $\frac{}{}$`);
    expect(outside.cursorStart).toBe(12);

    const insideText = "Tính $a + $";
    const inside = insertLatexSnippet(insideText, 10, 10, String.raw`\frac{|}{}`);
    expect(inside.nextText).toBe(String.raw`Tính $a + \frac{}{}$`);
    expect(inside.cursorStart).toBe(16);
  });

  it("wraps selected text at cursor marker and respects displayMode/rawText", () => {
    const sel = insertLatexSnippet("Căn x+1", 4, 7, String.raw`\sqrt{|}`);
    expect(sel.nextText).toBe(String.raw`Căn $\sqrt{x+1}$`);
    expect(sel.cursorStart).toBe(14);

    const block = insertLatexSnippet("Giải ", 5, 5, String.raw`\begin{cases} | \\  \end{cases}`, {
      displayMode: true,
    });
    expect(block.nextText).toBe(String.raw`Giải $$\begin{cases}  \\  \end{cases}$$`);

    const raw = insertLatexSnippet("", 0, 0, String.raw`Cho hàm số $y = x^3$. |`, {
      rawText: true,
    });
    expect(raw.nextText).toBe(String.raw`Cho hàm số $y = x^3$. `);

    const afterClose = insertLatexSnippet("Tính ", 5, 5, String.raw`\frac{1}{2}`, {
      placeCursorAfterClosing: true,
    });
    expect(afterClose.nextText).toBe(String.raw`Tính $\frac{1}{2}$`);
    expect(afterClose.cursorStart).toBe(afterClose.nextText.length);
  });

  it("diagnoses common Vietnamese LaTeX errors accurately", () => {
    expect(validateLatexDraft(String.raw`Tính $x^2 + \frac{1}{2}$`)).toEqual([]);
    expect(validateLatexDraft(String.raw`$\overrightarrow{AB} \leftarrow B$`)).toEqual([]);

    const unclosedDollar = validateLatexDraft("Cho $x^2 + 1");
    expect(unclosedDollar.some((d) => d.code === "unclosed_dollar")).toBe(true);

    const unwrapped = validateLatexDraft("Tìm x biết x <= 5");
    expect(unwrapped.some((d) => d.code === "unwrapped_math")).toBe(true);

    const unclosedDouble = validateLatexDraft("$$x = 1");
    expect(unclosedDouble.some((d) => d.code === "unclosed_double_dollar")).toBe(true);

    const unbalancedBraces = validateLatexDraft(String.raw`$\frac{1{2}$`);
    expect(unbalancedBraces.some((d) => d.code === "unbalanced_braces")).toBe(true);

    const leftRight = validateLatexDraft(String.raw`$\left( x + 1)$`);
    expect(leftRight.some((d) => d.code === "left_right_mismatch")).toBe(true);

    const envMismatch = validateLatexDraft(String.raw`$$\begin{cases} x=1$$`);
    expect(envMismatch.some((d) => d.code === "env_mismatch")).toBe(true);
  });

  it("auto-fixes common typed shorthands, unclosed $, and unwrapped operators", () => {
    const fixed = autoFixCommonLatex("Giải bất phương trình $x <= 5$, $y >= -1$, $z != 0$ với $x -> +\\infty$, $a +- b$.");
    expect(fixed).toBe(
      String.raw`Giải bất phương trình $x \le 5$, $y \ge -1$, $z \ne 0$ với $x \to +\infty$, $a \pm b$.`,
    );

    expect(autoFixCommonLatex("Tìm $x <= 5")).toBe(String.raw`Tìm $x \le 5$`);
    expect(autoFixCommonLatex("Tìm x biết x <= 5")).toBe(String.raw`Tìm x biết x $\le$ 5`);
  });
});
