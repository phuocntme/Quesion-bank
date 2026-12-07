import type { ContentBlock, McqOption, TrueFalseStatement } from "../../api/types";

export const PERSISTENT_WARNING_CODES = new Set([
  "LEGACY_OLE_EQUATION",
  "OMML_UNSUPPORTED_TAG",
  "UNSAFE_SVG_SKIPPED",
]);

export function firstRichText(blocks: ContentBlock[]): string {
  const b = blocks.find((x) => x.type === "rich_text");
  return b && b.type === "rich_text" ? b.text : "";
}

export function replaceFirstRichText(blocks: ContentBlock[], text: string): ContentBlock[] {
  const idx = blocks.findIndex((x) => x.type === "rich_text");
  if (idx === -1) {
    return text.trim() ? [{ type: "rich_text", text }, ...blocks] : blocks;
  }
  const copy = [...blocks];
  copy[idx] = { type: "rich_text", text };
  return copy;
}

export function buildFallbackMcqOptions(): McqOption[] {
  return ["A", "B", "C", "D"].map((key) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_correct: key === "A",
    lock_position: false,
  }));
}

export function buildFallbackTfStatements(): TrueFalseStatement[] {
  return ["a", "b", "c", "d"].map((key) => ({
    key,
    blocks: [{ type: "rich_text", text: "" }],
    is_true: null,
    lock_position: false,
    explanation_blocks: [],
  }));
}
