import { useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Link2,
  Plus,
  Search,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type {
  SourceDocumentNode,
  SourcePage,
  SourceParagraphNode,
  SourceRun,
} from "../../api/types";
import { MathText } from "../../components/math/MathText";

interface SourceDocumentViewerProps {
  pages: SourcePage[];
  activeAnchor: { partLabel: string; questionNumber: number } | null;
  onSelectAnchor?: (partLabel: string | null, questionNumber: number) => void;
  onAttachImageUrl?: (url: string) => void;
  activeQuestionLabel?: string;
}

const ZOOM_STEPS = [80, 90, 100, 115, 130] as const;

function getAlignClass(align: SourceParagraphNode["align"]): string {
  switch (align) {
    case "center":
      return "text-center";
    case "right":
      return "text-right";
    case "justify":
      return "text-justify";
    default:
      return "text-left";
  }
}

function getAnchorKey(partLabel: string | null | undefined, num: number): string {
  return `${partLabel ?? "*"}::${num}`;
}

function extractParagraphPlain(p: SourceParagraphNode): string {
  return p.runs
    .map((r) => {
      if (r.kind === "text") return r.text ?? "";
      if (r.kind === "math") return r.latex ?? "";
      if (r.kind === "tab") return " ";
      return "";
    })
    .join("");
}

function extractNodePlain(node: SourceDocumentNode): string {
  if (node.kind === "paragraph") return extractParagraphPlain(node);
  return node.rows
    .flatMap((row) => row.flatMap((cell) => cell.paragraphs.map(extractParagraphPlain)))
    .join(" ");
}

function renderHighlightedText(text: string, query: string) {
  if (!query) return text;
  const lower = text.toLowerCase();
  const qLower = query.toLowerCase();
  const parts: Array<{ str: string; match: boolean }> = [];
  let cursor = 0;
  while (cursor < text.length) {
    const idx = lower.indexOf(qLower, cursor);
    if (idx < 0) {
      parts.push({ str: text.slice(cursor), match: false });
      break;
    }
    if (idx > cursor) {
      parts.push({ str: text.slice(cursor, idx), match: false });
    }
    parts.push({ str: text.slice(idx, idx + query.length), match: true });
    cursor = idx + query.length;
  }
  return parts.map((p, i) =>
    p.match ? (
      <mark key={i} className="rounded bg-yellow-200 px-0.5 text-slate-900">
        {p.str}
      </mark>
    ) : (
      <span key={i}>{p.str}</span>
    ),
  );
}

export function SourceDocumentViewer({
  pages,
  activeAnchor,
  onSelectAnchor,
  onAttachImageUrl,
  activeQuestionLabel = "câu đang sửa",
}: SourceDocumentViewerProps) {
  const [pageNo, setPageNo] = useState<number>(pages[0]?.page_number ?? 1);
  const [viewMode, setViewMode] = useState<"paged" | "all">("paged");
  const [zoomIdx, setZoomIdx] = useState<number>(2); // 100%
  const [syncActive, setSyncActive] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchCursor, setSearchCursor] = useState(0);

  const nodeRefs = useRef<Map<string, HTMLDivElement>>(new Map());
  const anchorRefs = useRef<Map<string, HTMLDivElement>>(new Map());

  // Reset to page 1 whenever a new document's pages arrive
  useEffect(() => {
    setPageNo(pages[0]?.page_number ?? 1);
    setSearchCursor(0);
  }, [pages]);

  const matchedAnchorLocation = useMemo(() => {
    if (!activeAnchor || pages.length === 0) return null;
    let fallback: { pageNumber: number; key: string } | null = null;
    for (const pg of pages) {
      for (const node of pg.nodes) {
        if (node.kind !== "paragraph" || node.anchor_number !== activeAnchor.questionNumber) {
          continue;
        }
        const key = getAnchorKey(node.anchor_part, node.anchor_number);
        if (node.anchor_part && node.anchor_part === activeAnchor.partLabel) {
          return { pageNumber: pg.page_number, key };
        }
        if (!fallback) {
          fallback = { pageNumber: pg.page_number, key };
        }
      }
    }
    return fallback;
  }, [pages, activeAnchor]);

  // Bidirectional sync: when activeAnchor changes and sync is enabled, turn to its page & scroll into view
  useEffect(() => {
    if (!syncActive || !matchedAnchorLocation) return;
    if (viewMode === "paged" && pageNo !== matchedAnchorLocation.pageNumber) {
      setPageNo(matchedAnchorLocation.pageNumber);
      return;
    }
    const el = anchorRefs.current.get(matchedAnchorLocation.key);
    el?.scrollIntoView?.({ behavior: "smooth", block: "center" });
  }, [syncActive, matchedAnchorLocation, viewMode, pageNo]);

  const trimmedQuery = searchQuery.trim();
  const searchMatches = useMemo(() => {
    if (!trimmedQuery) return [];
    const qLower = trimmedQuery.toLowerCase();
    const hits: Array<{ pageNumber: number; nodeKey: string }> = [];
    for (const pg of pages) {
      pg.nodes.forEach((node, nIdx) => {
        if (extractNodePlain(node).toLowerCase().includes(qLower)) {
          hits.push({ pageNumber: pg.page_number, nodeKey: `${pg.page_number}-${nIdx}` });
        }
      });
    }
    return hits;
  }, [pages, trimmedQuery]);

  function handleJumpToSearchHit(nextIndex: number) {
    if (searchMatches.length === 0) return;
    const bounded = ((nextIndex % searchMatches.length) + searchMatches.length) % searchMatches.length;
    setSearchCursor(bounded);
    const hit = searchMatches[bounded];
    if (viewMode === "paged" && pageNo !== hit.pageNumber) {
      setPageNo(hit.pageNumber);
    }
    window.requestAnimationFrame(() => {
      const el = nodeRefs.current.get(hit.nodeKey);
      el?.scrollIntoView?.({ behavior: "smooth", block: "center" });
    });
  }

  if (pages.length === 0) {
    return null;
  }

  const currentPageIdx = Math.max(
    0,
    pages.findIndex((p) => p.page_number === pageNo),
  );
  const currentPage = pages[currentPageIdx] ?? pages[0];
  const visiblePages = viewMode === "all" ? pages : [currentPage];
  const zoomPct = ZOOM_STEPS[zoomIdx] ?? 100;
  const fontSizePx = Math.round(13 * (zoomPct / 100));

  function renderRun(run: SourceRun, rIdx: number) {
    if (run.kind === "tab") {
      return <span key={rIdx} className="inline-block min-w-[1.75rem]" />;
    }
    if (run.kind === "math") {
      const latex = run.latex ?? "";
      if (!latex) return null;
      return (
        <span
          key={rIdx}
          title={latex}
          className={run.display_math ? "my-1 block text-center" : "inline-block align-baseline"}
        >
          <MathText text={run.display_math ? `$$${latex}$$` : `$${latex}$`} />
        </span>
      );
    }
    if (run.kind === "image" && run.url) {
      const imgUrl = run.url;
      return (
        <span
          key={rIdx}
          className="group relative my-1.5 inline-flex max-w-full flex-col items-start gap-1 align-middle"
        >
          <img
            src={imgUrl}
            alt="Hình trong tài liệu gốc"
            className="max-h-56 max-w-full rounded border border-slate-200 bg-white object-contain"
          />
          {onAttachImageUrl && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onAttachImageUrl(imgUrl);
              }}
              className="inline-flex items-center gap-1 rounded border border-emerald-300 bg-emerald-50 px-1.5 py-0.5 font-sans text-[10px] font-semibold text-emerald-800 hover:bg-emerald-100"
            >
              <Plus className="h-3 w-3" />
              Gắn vào {activeQuestionLabel}
            </button>
          )}
        </span>
      );
    }
    if (run.kind === "ole") {
      return (
        <span
          key={rIdx}
          className="mx-0.5 inline-block rounded border border-amber-300 bg-amber-50 px-1 py-0.5 font-sans text-[10px] text-amber-800"
        >
          {run.text || "[Đối tượng nhúng Word]"}
        </span>
      );
    }
    const text = run.text ?? "";
    if (!text) return null;
    return (
      <span
        key={rIdx}
        className={`whitespace-pre-wrap ${run.bold ? "font-bold" : ""} ${
          run.italic ? "italic" : ""
        } ${run.underline ? "underline" : ""}`}
        style={{
          color: run.color ?? undefined,
          backgroundColor: run.highlight ?? undefined,
        }}
      >
        {renderHighlightedText(text, trimmedQuery)}
      </span>
    );
  }

  function renderParagraph(p: SourceParagraphNode, key: string, clickableAnchor: boolean) {
    const isMatchedAnchor =
      Boolean(activeAnchor) &&
      p.anchor_number === activeAnchor?.questionNumber &&
      (!p.anchor_part || !activeAnchor?.partLabel || p.anchor_part === activeAnchor.partLabel);

    if (p.runs.length === 0) {
      return <div key={key} className="h-2.5" />;
    }

    return (
      <div
        key={key}
        ref={(el) => {
          if (clickableAnchor && p.anchor_number != null) {
            const aKey = getAnchorKey(p.anchor_part, p.anchor_number);
            if (el) anchorRefs.current.set(aKey, el);
            else anchorRefs.current.delete(aKey);
          }
        }}
        role={clickableAnchor && p.anchor_number != null ? "button" : undefined}
        tabIndex={clickableAnchor && p.anchor_number != null ? 0 : undefined}
        onClick={() => {
          if (clickableAnchor && p.anchor_number != null) {
            onSelectAnchor?.(p.anchor_part ?? null, p.anchor_number);
          }
        }}
        onKeyDown={(e) => {
          if (
            clickableAnchor &&
            p.anchor_number != null &&
            (e.key === "Enter" || e.key === " ")
          ) {
            e.preventDefault();
            onSelectAnchor?.(p.anchor_part ?? null, p.anchor_number);
          }
        }}
        title={
          clickableAnchor && p.anchor_number != null
            ? `Bấm để mở ${p.anchor_label ?? `Câu ${p.anchor_number}`} ở cột sửa`
            : undefined
        }
        className={`leading-relaxed transition ${getAlignClass(p.align)} ${
          clickableAnchor && p.anchor_number != null
            ? "cursor-pointer rounded px-1.5 py-0.5 hover:bg-indigo-50/70"
            : ""
        } ${
          isMatchedAnchor
            ? "-ml-1.5 rounded-r border-l-4 border-indigo-500 bg-indigo-50/85 pl-2"
            : ""
        }`}
      >
        {p.runs.map((r, rIdx) => renderRun(r, rIdx))}
      </div>
    );
  }

  return (
    <div className="space-y-2" data-testid="source-document-viewer">
      {/* Toolbar (mirrors PDF viewer controls) */}
      <div className="flex flex-wrap items-center justify-between gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs">
        <div className="flex items-center gap-1">
          {viewMode === "paged" ? (
            <>
              <button
                type="button"
                disabled={currentPageIdx <= 0}
                onClick={() => setPageNo(pages[Math.max(0, currentPageIdx - 1)].page_number)}
                className="rounded border border-slate-300 bg-white p-1 text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                title="Trang trước"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </button>
              {pages.length > 1 ? (
                <select
                  aria-label="Chọn trang tài liệu"
                  value={currentPage.page_number}
                  onChange={(e) => setPageNo(Number.parseInt(e.target.value, 10))}
                  className="rounded border border-slate-300 bg-white px-2 py-1 font-semibold text-slate-700"
                >
                  {pages.map((p) => (
                    <option key={p.page_number} value={p.page_number}>
                      Trang {p.page_number} / {pages.length}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="px-1.5 font-semibold text-slate-700">Trang 1 / 1</span>
              )}
              <button
                type="button"
                disabled={currentPageIdx >= pages.length - 1}
                onClick={() =>
                  setPageNo(pages[Math.min(pages.length - 1, currentPageIdx + 1)].page_number)
                }
                className="rounded border border-slate-300 bg-white p-1 text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                title="Trang sau"
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </>
          ) : (
            <span className="px-1.5 font-semibold text-slate-700">
              Hiển thị cả {pages.length} trang
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1">
          {pages.length > 1 && (
            <div className="inline-flex overflow-hidden rounded-lg border border-slate-300 bg-white text-[11px] font-semibold">
              <button
                type="button"
                onClick={() => setViewMode("paged")}
                className={`px-2 py-1 ${
                  viewMode === "paged"
                    ? "bg-indigo-600 text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Theo trang
              </button>
              <button
                type="button"
                onClick={() => setViewMode("all")}
                className={`px-2 py-1 ${
                  viewMode === "all"
                    ? "bg-indigo-600 text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Tất cả
              </button>
            </div>
          )}

          <div className="inline-flex items-center rounded-lg border border-slate-300 bg-white">
            <button
              type="button"
              disabled={zoomIdx <= 0}
              onClick={() => setZoomIdx((z) => Math.max(0, z - 1))}
              className="p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40"
              title="Thu nhỏ"
            >
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <span className="min-w-[2.5rem] text-center text-[11px] font-semibold text-slate-700">
              {zoomPct}%
            </span>
            <button
              type="button"
              disabled={zoomIdx >= ZOOM_STEPS.length - 1}
              onClick={() => setZoomIdx((z) => Math.min(ZOOM_STEPS.length - 1, z + 1))}
              className="p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40"
              title="Phóng to"
            >
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
          </div>

          <button
            type="button"
            onClick={() => setSyncActive((s) => !s)}
            aria-pressed={syncActive}
            title="Tự động cuộn tới câu đang sửa ở cột giữa"
            className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-semibold transition ${
              syncActive
                ? "border-indigo-300 bg-indigo-50 text-indigo-700"
                : "border-slate-300 bg-white text-slate-600 hover:bg-slate-100"
            }`}
          >
            <Link2 className="h-3 w-3" />
            Đồng bộ câu
          </button>
        </div>
      </div>

      {/* Quick Search inside original document */}
      <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs">
        <Search className="h-3.5 w-3.5 shrink-0 text-slate-400" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            setSearchCursor(0);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && searchMatches.length > 0) {
              e.preventDefault();
              handleJumpToSearchHit(searchCursor);
            }
          }}
          placeholder="Tìm từ khóa hoặc số câu trong tài liệu gốc..."
          className="min-w-0 flex-1 bg-transparent text-xs text-slate-800 outline-none placeholder:text-slate-400"
        />
        {trimmedQuery && (
          <div className="flex shrink-0 items-center gap-1 text-[11px] text-slate-600">
            <span>
              {searchMatches.length > 0
                ? `${searchCursor + 1}/${searchMatches.length}`
                : "0 kết quả"}
            </span>
            {searchMatches.length > 0 && (
              <button
                type="button"
                onClick={() => handleJumpToSearchHit(searchCursor + 1)}
                className="rounded border border-slate-300 bg-slate-50 px-1.5 py-0.5 font-semibold text-slate-700 hover:bg-slate-100"
                title="Tới kết quả tiếp theo"
              >
                Tiếp ↓
              </button>
            )}
          </div>
        )}
      </div>

      {/* A4 Paper Viewport */}
      <div className="max-h-[66vh] space-y-4 overflow-y-auto rounded-xl border border-slate-300 bg-slate-200/75 p-3">
        {visiblePages.map((pg) => (
          <div
            key={pg.page_number}
            className="mx-auto rounded-sm border border-slate-300 bg-white px-5 py-4 font-serif text-slate-900 shadow-sm"
            style={{ fontSize: `${fontSizePx}px` }}
          >
            <div className="space-y-1.5">
              {pg.nodes.map((node, nIdx) => {
                const nKey = `${pg.page_number}-${nIdx}`;
                return (
                  <div
                    key={nKey}
                    ref={(el) => {
                      if (el) nodeRefs.current.set(nKey, el);
                      else nodeRefs.current.delete(nKey);
                    }}
                  >
                    {node.kind === "paragraph" ? (
                      renderParagraph(node, `${nKey}-p`, true)
                    ) : (
                      <div className="my-2 overflow-x-auto">
                        <table className="w-full border-collapse border border-slate-400 text-[0.92em]">
                          <tbody>
                            {node.rows.map((row, rIdx) => (
                              <tr key={rIdx}>
                                {row.map((cell, cIdx) => (
                                  <td
                                    key={cIdx}
                                    className="border border-slate-300 px-2 py-1 align-top"
                                  >
                                    <div className="space-y-1">
                                      {cell.paragraphs.map((cp, cpIdx) =>
                                        renderParagraph(
                                          cp,
                                          `${nKey}-r${rIdx}-c${cIdx}-p${cpIdx}`,
                                          true,
                                        ),
                                      )}
                                    </div>
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            <div className="mt-4 border-t border-slate-200 pt-1.5 text-center font-sans text-[10px] text-slate-400">
              Trang {pg.page_number} / {pages.length}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
