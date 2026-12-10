import { useRef, useState } from "react";
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  FileCode2,
  FileText,
  FileUp,
  Layers,
  Loader2,
  Plus,
  ScanText,
  UploadCloud,
} from "lucide-react";
import type {
  OcrBlockOut,
  OcrHealthOut,
  OcrInspectOut,
  OcrSessionOut,
  SourcePage,
  UnifiedAsset,
} from "../../api/types";
import { type NormalizedBox, RegionCropCanvas } from "../../components/ocr/RegionCropCanvas";
import type { DetectedFileKind } from "./fileDetector";
import { SourceDocumentViewer } from "./SourceDocumentViewer";

interface OcrSourceColumnProps {
  detectedKind: DetectedFileKind | null;
  primaryFile: File | null;
  solutionFile: File | null;
  busyConverting: boolean;
  onSelectPrimaryFile: (file: File) => void;
  onSelectSolutionFile: (file: File | null) => void;
  onReconvertWithSolution: () => void;

  // DOCX / TEX compact metadata & rendered pages
  docxAssets: UnifiedAsset[];
  onAttachAssetToActive: (asset: UnifiedAsset) => void;
  rawTexSource: string | null;
  sourcePages?: SourcePage[];
  solutionSourcePages?: SourcePage[];
  activeQuestionAnchor?: { partLabel: string; questionNumber: number } | null;
  onJumpToQuestionAnchor?: (partLabel: string | null, questionNumber: number) => void;
  onAttachImageUrlToActive?: (url: string) => void;

  // OCR workspace
  ocrHealth?: OcrHealthOut;
  inspectMeta: OcrInspectOut | null;
  session: OcrSessionOut | null;
  activePageNo: number;
  onActivePageNoChange: (pageNo: number) => void;
  busyOcrPage: boolean;
  busyOcrAll: boolean;
  ocrProgressText?: string | null;
  busyRegion: boolean;
  onRunPageOcr: () => void;
  onRunPageRangeOcr: (fromPage: number, toPage: number) => void;
  onRunAllPagesOcr: () => void;
  onRegionAction: (action: "crop_figure" | "ocr_formula" | "ocr_text", box: NormalizedBox) => void;
  onCropFigure: (box: NormalizedBox, targetId: string | null) => void;
  activeQuestionLabel: string;
  activePageBlocks: OcrBlockOut[];
  onPushOcrBlockToActive: (block: OcrBlockOut, target: "stem" | "solution") => void;
}

const BLOCK_LABEL_META: Record<string, { text: string; badge: string }> = {
  text: { text: "Văn bản", badge: "bg-slate-100 text-slate-700" },
  line: { text: "Dòng chữ", badge: "bg-slate-100 text-slate-700" },
  formula: { text: "Công thức", badge: "bg-blue-100 text-blue-800" },
  table: { text: "Bảng", badge: "bg-amber-100 text-amber-800" },
  figure: { text: "Hình vẽ", badge: "bg-emerald-100 text-emerald-800" },
};

export function OcrSourceColumn({
  detectedKind,
  primaryFile,
  solutionFile,
  busyConverting,
  onSelectPrimaryFile,
  onSelectSolutionFile,
  onReconvertWithSolution,
  docxAssets,
  onAttachAssetToActive,
  rawTexSource,
  sourcePages = [],
  solutionSourcePages = [],
  activeQuestionAnchor = null,
  onJumpToQuestionAnchor,
  onAttachImageUrlToActive,
  ocrHealth,
  inspectMeta,
  session,
  activePageNo,
  onActivePageNoChange,
  busyOcrPage,
  busyOcrAll,
  ocrProgressText,
  busyRegion,
  onRunPageOcr,
  onRunPageRangeOcr,
  onRunAllPagesOcr,
  onRegionAction,
  onCropFigure,
  activeQuestionLabel,
  activePageBlocks,
  onPushOcrBlockToActive,
}: OcrSourceColumnProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const solInputRef = useRef<HTMLInputElement | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [blocksOpen, setBlocksOpen] = useState(false);
  const [assetsOpen, setAssetsOpen] = useState(false);
  const [docxTab, setDocxTab] = useState<"exam" | "solution">("exam");
  const [texViewMode, setTexViewMode] = useState<"rendered" | "source">("rendered");
  const totalPages = Math.max(1, inspectMeta?.total_pages ?? session?.pages.length ?? 1);
  const [rangeFrom, setRangeFrom] = useState(1);
  const [rangeTo, setRangeTo] = useState(4);

  const activePage =
    session?.pages.find((p) => p.page_number === activePageNo) ?? session?.pages[0] ?? null;
  const pageIdx = session?.pages.findIndex((p) => p.page_number === activePage?.page_number) ?? -1;

  return (
    <section className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-2xs">
      {/* Column Header */}
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900">1. Trang OCR</h3>
          <p className="text-[11px] text-slate-500">
            {primaryFile ? primaryFile.name : "Tải PDF, Ảnh, Word (.docx) hoặc .tex"}
          </p>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff,.docx,.tex"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f) onSelectPrimaryFile(f);
          }}
        />
        <button
          type="button"
          disabled={busyConverting}
          onClick={() => fileInputRef.current?.click()}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          {busyConverting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <FileUp className="h-3.5 w-3.5" />
          )}
          {primaryFile ? "Đổi tệp" : "Chọn tệp"}
        </button>
      </div>

      {/* Column Body */}
      <div className="p-3">
        {!primaryFile && (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              const f = e.dataTransfer.files?.[0];
              if (f) onSelectPrimaryFile(f);
            }}
            onClick={() => fileInputRef.current?.click()}
            className={`flex min-h-[340px] cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 text-center transition ${
              dragOver
                ? "border-indigo-500 bg-indigo-50/70"
                : "border-slate-300 bg-slate-50/70 hover:border-indigo-400"
            }`}
          >
            <UploadCloud className="mb-3 h-9 w-9 text-indigo-500" />
            <div className="text-sm font-bold text-slate-800">
              Kéo thả hoặc bấm để chọn tài liệu
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Hỗ trợ PDF, Ảnh chụp, Word (.docx) và LaTeX (.tex)
            </p>
          </div>
        )}

        {/* PDF / Image Mode */}
        {primaryFile && (detectedKind === "pdf" || detectedKind === "image") && (
          <div className="space-y-3">
            {ocrHealth && !ocrHealth.available && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                Dịch vụ OCR đang ngoại tuyến — vui lòng bật container OCR để quét.
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2">
              <div className="flex items-center gap-1 text-xs">
                <button
                  type="button"
                  disabled={!session || pageIdx <= 0}
                  onClick={() =>
                    session &&
                    onActivePageNoChange(session.pages[Math.max(0, pageIdx - 1)].page_number)
                  }
                  className="rounded border border-slate-300 bg-white p-1 text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                  title="Trang trước"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                </button>
                {session && session.pages.length > 1 ? (
                  <select
                    aria-label="Chọn trang"
                    value={activePage?.page_number ?? 1}
                    onChange={(e) => onActivePageNoChange(Number.parseInt(e.target.value, 10))}
                    className="rounded border border-slate-300 bg-white px-2 py-1 font-semibold text-slate-700"
                  >
                    {session.pages.map((p) => (
                      <option key={p.page_number} value={p.page_number}>
                        Trang {p.page_number} / {inspectMeta?.total_pages ?? session.pages.length}
                      </option>
                    ))}
                  </select>
                ) : (
                  <span className="px-1 font-semibold text-slate-700">
                    Trang {activePage?.page_number ?? 1} / {inspectMeta?.total_pages ?? session?.pages.length ?? 1}
                  </span>
                )}
                <button
                  type="button"
                  disabled={!session || pageIdx < 0 || pageIdx >= session.pages.length - 1}
                  onClick={() =>
                    session &&
                    onActivePageNoChange(
                      session.pages[Math.min(session.pages.length - 1, pageIdx + 1)].page_number,
                    )
                  }
                  className="rounded border border-slate-300 bg-white p-1 text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                  title="Trang sau"
                >
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={!session || !activePage || busyOcrPage || busyOcrAll}
                  onClick={onRunPageOcr}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {busyOcrPage ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <ScanText className="h-3.5 w-3.5" />
                  )}
                  OCR trang này
                </button>

                {session && session.pages.length > 1 && (
                  <button
                    type="button"
                    disabled={busyOcrPage || busyOcrAll}
                    onClick={onRunAllPagesOcr}
                    className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                  >
                    {busyOcrAll ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Layers className="h-3.5 w-3.5" />
                    )}
                    OCR tất cả
                  </button>
                )}
              </div>
            </div>

            {session && session.pages.length > 1 && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-100 bg-indigo-50/50 px-2.5 py-2 text-xs">
                <div className="flex items-center gap-1.5">
                  <span className="font-medium text-slate-700">Từ trang</span>
                  <input
                    type="number"
                    aria-label="Từ trang"
                    min={1}
                    max={totalPages}
                    value={Math.min(Math.max(1, rangeFrom), totalPages)}
                    onChange={(e) => {
                      const val = Number.parseInt(e.target.value, 10);
                      setRangeFrom(Number.isFinite(val) ? val : 1);
                    }}
                    className="w-14 rounded border border-slate-300 bg-white px-1.5 py-1 text-center font-semibold text-slate-800"
                  />
                  <span className="font-medium text-slate-700">đến</span>
                  <input
                    type="number"
                    aria-label="Đến trang"
                    min={1}
                    max={totalPages}
                    value={Math.min(Math.max(1, rangeTo), totalPages)}
                    onChange={(e) => {
                      const val = Number.parseInt(e.target.value, 10);
                      setRangeTo(Number.isFinite(val) ? val : totalPages);
                    }}
                    className="w-14 rounded border border-slate-300 bg-white px-1.5 py-1 text-center font-semibold text-slate-800"
                  />
                </div>
                <button
                  type="button"
                  disabled={busyOcrPage || busyOcrAll}
                  onClick={() => {
                    const f = Math.min(Math.max(1, rangeFrom), totalPages);
                    const t = Math.min(Math.max(f, rangeTo), totalPages);
                    onRunPageRangeOcr(f, t);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                >
                  {busyOcrAll && ocrProgressText ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      {ocrProgressText}
                    </>
                  ) : (
                    <>
                      <Layers className="h-3.5 w-3.5" />
                      OCR khoảng này
                    </>
                  )}
                </button>
              </div>
            )}

            {session && activePage ? (
              <div className="space-y-3">
                <div className="max-h-[66vh] overflow-y-auto pr-1">
                  <RegionCropCanvas
                    imageUrl={activePage.display_image_url}
                    pageNumber={activePage.page_number}
                    busy={busyRegion || busyOcrPage || busyOcrAll}
                    quickTargetLabel={activeQuestionLabel}
                    onAction={onRegionAction}
                    onCropFigure={onCropFigure}
                  />
                </div>

                {activePageBlocks.length > 0 && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70">
                    <button
                      type="button"
                      onClick={() => setBlocksOpen((prev) => !prev)}
                      className="flex w-full items-center justify-between px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100/70"
                    >
                      <span>
                        Khung OCR đã quét trên Trang {activePage.page_number} ({activePageBlocks.length} khung)
                      </span>
                      {blocksOpen ? (
                        <ChevronUp className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" />
                      )}
                    </button>

                    {blocksOpen && (
                      <div className="max-h-56 space-y-1.5 overflow-y-auto border-t border-slate-200 p-2">
                        {activePageBlocks.map((blk) => {
                          const meta = BLOCK_LABEL_META[blk.label] ?? {
                            text: blk.label,
                            badge: "bg-slate-100 text-slate-700",
                          };
                          return (
                            <div
                              key={`${blk.index}-${blk.label}`}
                              className="flex items-start justify-between gap-2 rounded-lg border border-slate-200 bg-white p-2 text-[11px]"
                            >
                              <div className="min-w-0 flex-1 space-y-1">
                                <span className={`inline-block rounded px-1.5 py-0.5 font-semibold ${meta.badge}`}>
                                  Khung #{blk.index} · {meta.text}
                                </span>
                                <p className="line-clamp-2 break-words font-mono text-slate-700">
                                  {blk.content || "(Vùng hình vẽ trên trang)"}
                                </p>
                              </div>
                              <div className="flex shrink-0 flex-col gap-1">
                                <button
                                  type="button"
                                  onClick={() => onPushOcrBlockToActive(blk, "stem")}
                                  className="inline-flex items-center gap-0.5 rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0.5 font-semibold text-indigo-700 hover:bg-indigo-100"
                                >
                                  <Plus className="h-3 w-3" />
                                  Đề bài
                                </button>
                                <button
                                  type="button"
                                  onClick={() => onPushOcrBlockToActive(blk, "solution")}
                                  className="inline-flex items-center gap-0.5 rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-700 hover:bg-emerald-100"
                                >
                                  <Plus className="h-3 w-3" />
                                  Lời giải
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ) : (
              <div className="flex min-h-[300px] items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-xs text-slate-500">
                <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-600" />
                Đang nạp trang tài liệu...
              </div>
            )}
          </div>
        )}

        {/* DOCX Mode */}
        {primaryFile && detectedKind === "docx" && (
          <div className="space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-blue-200 bg-blue-50/60 p-2.5">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 shrink-0 text-blue-600" />
                <span className="font-bold text-slate-900">Tài liệu Word gốc</span>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                {solutionSourcePages.length > 0 && (
                  <div className="inline-flex overflow-hidden rounded-lg border border-blue-300 bg-white text-[11px] font-semibold">
                    <button
                      type="button"
                      onClick={() => setDocxTab("exam")}
                      className={`px-2 py-1 ${
                        docxTab === "exam"
                          ? "bg-blue-600 text-white"
                          : "text-blue-800 hover:bg-blue-50"
                      }`}
                    >
                      Đề gốc
                    </button>
                    <button
                      type="button"
                      onClick={() => setDocxTab("solution")}
                      className={`px-2 py-1 ${
                        docxTab === "solution"
                          ? "bg-blue-600 text-white"
                          : "text-blue-800 hover:bg-blue-50"
                      }`}
                    >
                      Đáp án gốc
                    </button>
                  </div>
                )}

                <input
                  ref={solInputRef}
                  type="file"
                  accept=".docx"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0] ?? null;
                    e.target.value = "";
                    onSelectSolutionFile(f);
                  }}
                />
                <button
                  type="button"
                  onClick={() => solInputRef.current?.click()}
                  className="rounded-lg border border-blue-300 bg-white px-2.5 py-1 text-[11px] font-medium text-blue-800 hover:bg-blue-50"
                >
                  {solutionFile ? `Đáp án: ${solutionFile.name}` : "+ Ghép file Đáp án riêng"}
                </button>
                {solutionFile && (
                  <button
                    type="button"
                    disabled={busyConverting}
                    onClick={onReconvertWithSolution}
                    className="rounded-lg bg-blue-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                  >
                    Ghép lại
                  </button>
                )}
              </div>
            </div>

            {(() => {
              const activeDocPages =
                docxTab === "solution" && solutionSourcePages.length > 0
                  ? solutionSourcePages
                  : sourcePages;
              if (busyConverting && activeDocPages.length === 0) {
                return (
                  <div className="flex min-h-[300px] items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-xs text-slate-500">
                    <Loader2 className="mr-2 h-4 w-4 animate-spin text-blue-600" />
                    Đang dựng bản xem tài liệu Word gốc...
                  </div>
                );
              }
              if (activeDocPages.length > 0) {
                return (
                  <SourceDocumentViewer
                    pages={activeDocPages}
                    activeAnchor={activeQuestionAnchor}
                    onSelectAnchor={onJumpToQuestionAnchor}
                    onAttachImageUrl={onAttachImageUrlToActive}
                    activeQuestionLabel={activeQuestionLabel}
                  />
                );
              }
              return (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-slate-600">
                  Đã tách câu hỏi từ Word (.docx). Chỉnh sửa từng câu ở cột giữa và xem kết quả cuối ở cột bên phải.
                </div>
              );
            })()}

            {docxAssets.length > 0 && (
              <div className="rounded-xl border border-slate-200 bg-slate-50/70">
                <button
                  type="button"
                  onClick={() => setAssetsOpen((prev) => !prev)}
                  className="flex w-full items-center justify-between px-3 py-2 font-semibold text-slate-700 hover:bg-slate-100/70"
                >
                  <span>
                    Ảnh trích xuất từ Word ({docxAssets.length}) — bấm để gắn vào {activeQuestionLabel}
                  </span>
                  {sourcePages.length === 0 || assetsOpen ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                </button>
                {(sourcePages.length === 0 || assetsOpen) && (
                  <div className="grid grid-cols-2 gap-2 border-t border-slate-200 p-2.5">
                    {docxAssets.map((a) => (
                      <button
                        key={a.asset_id}
                        type="button"
                        onClick={() => onAttachAssetToActive(a)}
                        className="flex flex-col items-center gap-1 rounded-lg border border-slate-200 bg-white p-1.5 text-[11px] hover:border-emerald-400 hover:bg-emerald-50"
                      >
                        <img src={a.url} alt={a.filename} className="h-14 w-full object-contain" />
                        <span className="font-medium text-emerald-700">+ Gắn vào {activeQuestionLabel}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* .TEX Mode */}
        {primaryFile && detectedKind === "tex" && (
          <div className="space-y-2.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-violet-200 bg-violet-50/60 p-2.5 text-violet-900">
              <div className="flex items-center gap-2">
                <FileCode2 className="h-4 w-4 shrink-0 text-violet-600" />
                <span className="font-semibold">Tài liệu LaTeX (.tex) gốc</span>
              </div>
              {sourcePages.length > 0 && (
                <div className="inline-flex overflow-hidden rounded-lg border border-violet-300 bg-white text-[11px] font-semibold">
                  <button
                    type="button"
                    onClick={() => setTexViewMode("rendered")}
                    className={`px-2 py-1 ${
                      texViewMode === "rendered"
                        ? "bg-violet-600 text-white"
                        : "text-violet-800 hover:bg-violet-50"
                    }`}
                  >
                    Bản xem tài liệu
                  </button>
                  <button
                    type="button"
                    onClick={() => setTexViewMode("source")}
                    className={`px-2 py-1 ${
                      texViewMode === "source"
                        ? "bg-violet-600 text-white"
                        : "text-violet-800 hover:bg-violet-50"
                    }`}
                  >
                    Mã .tex gốc
                  </button>
                </div>
              )}
            </div>

            {sourcePages.length > 0 && texViewMode === "rendered" ? (
              <SourceDocumentViewer
                pages={sourcePages}
                activeAnchor={activeQuestionAnchor}
                onSelectAnchor={onJumpToQuestionAnchor}
                activeQuestionLabel={activeQuestionLabel}
              />
            ) : (
              rawTexSource && (
                <pre className="max-h-[68vh] overflow-auto rounded-xl border border-slate-200 bg-slate-950 p-3 font-mono text-[11px] leading-relaxed text-slate-100">
                  {rawTexSource}
                </pre>
              )
            )}
          </div>
        )}
      </div>
    </section>
  );
}
