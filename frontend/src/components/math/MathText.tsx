import { Fragment, useMemo } from "react";
import katex from "katex";

interface Segment {
  kind: "text" | "inline" | "display";
  value: string;
  raw?: string;
}

function isEscaped(input: string, idx: number): boolean {
  let backslashes = 0;
  let j = idx - 1;
  while (j >= 0 && input[j] === "\\") {
    backslashes += 1;
    j -= 1;
  }
  return backslashes % 2 === 1;
}

function findClosingDelimiter(input: string, delim: string, fromIndex: number): number {
  let searchFrom = fromIndex;
  while (searchFrom < input.length) {
    const idx = input.indexOf(delim, searchFrom);
    if (idx === -1) return -1;
    if (!isEscaped(input, idx)) {
      return idx;
    }
    searchFrom = idx + 1;
  }
  return -1;
}

function splitMathSegments(input: string): Segment[] {
  const segments: Segment[] = [];
  let buf = "";
  let i = 0;
  const n = input.length;

  while (i < n) {
    if (input[i] === "\\" && i + 1 < n && !isEscaped(input, i)) {
      const next = input[i + 1];
      if (next === "$") {
        buf += "$";
        i += 2;
        continue;
      }
      if (next === "(" || next === "[") {
        const closeDelim = next === "(" ? "\\)" : "\\]";
        const closeIdx = findClosingDelimiter(input, closeDelim, i + 2);
        if (closeIdx !== -1) {
          if (buf) {
            segments.push({ kind: "text", value: buf });
            buf = "";
          }
          segments.push({
            kind: next === "[" ? "display" : "inline",
            value: input.slice(i + 2, closeIdx),
            raw: input.slice(i, closeIdx + 2),
          });
          i = closeIdx + 2;
          continue;
        }
      }
    }

    if (input[i] === "$" && !isEscaped(input, i)) {
      const isDisplay = i + 1 < n && input[i + 1] === "$";
      const delim = isDisplay ? "$$" : "$";
      const step = delim.length;
      const closeIdx = findClosingDelimiter(input, delim, i + step);
      if (closeIdx !== -1) {
        if (buf) {
          segments.push({ kind: "text", value: buf });
          buf = "";
        }
        segments.push({
          kind: isDisplay ? "display" : "inline",
          value: input.slice(i + step, closeIdx),
          raw: input.slice(i, closeIdx + step),
        });
        i = closeIdx + step;
        continue;
      }
    }

    buf += input[i];
    i += 1;
  }

  if (buf) {
    segments.push({ kind: "text", value: buf });
  }
  return segments;
}

function escapeUnescapedPercent(tex: string): string {
  let out = "";
  let i = 0;
  while (i < tex.length) {
    if (tex[i] === "%" && !isEscaped(tex, i)) {
      out += "\\%";
    } else {
      out += tex[i];
    }
    i += 1;
  }
  return out;
}

function renderKatexSafe(tex: string, displayMode: boolean): { html: string; error: boolean } {
  try {
    return {
      html: katex.renderToString(escapeUnescapedPercent(tex), {
        displayMode,
        throwOnError: true,
        strict: false,
      }),
      error: false,
    };
  } catch {
    return { html: "", error: true };
  }
}

export function MathText({ text, className = "" }: { text: string; className?: string }) {
  const segments = useMemo(() => splitMathSegments(text ?? ""), [text]);

  return (
    <div className={`whitespace-pre-wrap leading-relaxed text-slate-800 ${className}`}>
      {segments.map((seg, idx) => {
        if (seg.kind === "text") {
          return <Fragment key={idx}>{seg.value}</Fragment>;
        }
        const rendered = renderKatexSafe(seg.value, seg.kind === "display");
        if (rendered.error) {
          return (
            <code
              key={idx}
              className="mx-0.5 rounded bg-amber-100 px-1.5 py-0.5 font-mono text-xs text-amber-900"
              title="Lỗi cú pháp LaTeX"
            >
              {seg.raw ?? (seg.kind === "display" ? `$$${seg.value}$$` : `$${seg.value}$`)}
            </code>
          );
        }
        if (seg.kind === "display") {
          return (
            <div
              key={idx}
              className="my-2 overflow-x-auto text-center"
              dangerouslySetInnerHTML={{ __html: rendered.html }}
            />
          );
        }
        return (
          <span
            key={idx}
            className="inline-block align-baseline"
            dangerouslySetInnerHTML={{ __html: rendered.html }}
          />
        );
      })}
    </div>
  );
}
