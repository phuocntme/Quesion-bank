import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Copy,
  Eye,
  FileUp,
  Loader2,
  Save,
  ScanText,
  Sigma,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import {
  useBlueprints,
  useCommitOcrToImport,
  useCreateOcrSession,
  useDeleteOcrSession,
  useInspectOcrUpload,
  useOcrHealth,
  useOcrSession,
  useOcrSessions,
  usePostprocessOcrSession,
  useRunOcrPage,
  useRunOcrRegion,
  useSaveOcrDraft,
} from "../../api/hooks";
import type { OcrEngineName, OcrInspectOut } from "../../api/types";
import { LatexComposerModal } from "../../components/math/LatexComposerModal";
import { MathText } from "../../components/math/MathText";
import { PageHeader, StepProgress } from "../../components/ui";
import { OCR_ENGINE_LABELS } from "../../utils/labels";
import { type NormalizedBox, RegionCropCanvas } from "../../components/ocr/RegionCropCanvas";

export function OcrWorkbenchPage() {
  const navigate = useNavigate();
  const { data: health, isLoading: loadingHealth } = useOcrHealth();
  const { data: sessions = [] } = useOcrSessions();
  const { data: blueprints = [] } = useBlueprints();

  const inspectUpload = useInspectOcrUpload();
  const createSession = useCreateOcrSession();
  const deleteSession = useDeleteOcrSession();
  const runPageOcr = useRunOcrPage();
  const runRegionOcr = useRunOcrRegion();
  const postprocessOcr = usePostprocessOcrSession();
  const saveDraft = useSaveOcrDraft();
  const commitImport = useCommitOcrToImport();

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [inspectInfo, setInspectInfo] = useState<OcrInspectOut | null>(null);
  const [pagesRange, setPagesRange] = useState("");
  const [activeSessionId, setActiveSessionId] = useState<string | undefined>(undefined);
  const [activePageNo, setActivePageNo] = useState<number>(1);
  const [engine, setEngine] = useState<OcrEngineName>("viesvtr_math");
  const [forceImageOcr, setForceImageOcr] = useState(false);
  const [showLayoutImage, setShowLayoutImage] = useState(false);

  const [markdown, setMarkdown] = useState("");
  const [showPreview, setShowPreview] = useState(true);
  const [latexModalOpen, setLatexModalOpen] = useState(false);
  const [profileCode, setProfileCode] = useState("cv_7991_thpt");
  const [sourceLabel, setSourceLabel] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [postprocessStats, setPostprocessStats] = useState<Record<string, number> | null>(null);

  const { data: session } = useOcrSession(activeSessionId);

  useEffect(() => {
    if (!session) return;
    setMarkdown(session.markdown ?? "");
    if (session.pages.length > 0 && !session.pages.some((p) => p.page_number === activePageNo)) {
      setActivePageNo(session.pages[0].page_number);
    }
  }, [session, activePageNo]);

  const currentPage = useMemo(
    () => session?.pages.find((p) => p.page_number === activePageNo) ?? session?.pages[0] ?? null,
    [session, activePageNo],
  );

  async function handleFileChange(file: File | null) {
    setSelectedFile(file);
    setInspectInfo(null);
    setErrorMsg(null);
    if (!file) return;
    try {
      const info = await inspectUpload.mutateAsync(file);
      setInspectInfo(info);
      setPagesRange(info.suggested_pages || "1-3");
      if (!sourceLabel) {
        setSourceLabel(file.name.replace(/\.[^.]+$/, ""));
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể kiểm tra tệp tải lên.");
    }
  }

  async function handleCreateSession(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedFile) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setPostprocessStats(null);
    try {
      const created = await createSession.mutateAsync({
        file: selectedFile,
        pages: pagesRange.trim(),
      });
      setActiveSessionId(created.session_id);
      setActivePageNo(created.pages[0]?.page_number ?? 1);
      setMarkdown(created.markdown ?? "");
      setStatusMsg(
        `Đã khởi tạo phiên OCR cho ${created.pages.length} trang (${created.elapsed_ms} ms).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Khởi tạo phiên OCR thất bại.");
    }
  }

  async function handleOcrSinglePage(pageNo: number) {
    if (!session) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await runPageOcr.mutateAsync({
        sessionId: session.session_id,
        pageNo,
        payload: {
          engine,
          auto_postprocess: true,
          force_image_ocr: forceImageOcr,
        },
      });
      const marker = `\n\n<!-- Trang ${pageNo} (${res.engine}) -->\n${res.text}\n`;
      setMarkdown((prev) => (prev.trim() ? `${prev.trimEnd()}${marker}` : res.text));
      setStatusMsg(`Đã OCR trang ${pageNo} bằng ${res.engine} trong ${res.elapsed_ms} ms.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : `OCR trang ${pageNo} thất bại.`);
    }
  }

  async function handleOcrAllPages() {
    if (!session || session.pages.length === 0) return;
    setErrorMsg(null);
    setStatusMsg("Đang chạy OCR lần lượt tất cả các trang đã nạp...");
    const chunks: string[] = [];
    try {
      for (const p of session.pages) {
        const res = await runPageOcr.mutateAsync({
          sessionId: session.session_id,
          pageNo: p.page_number,
          payload: {
            engine,
            auto_postprocess: true,
            force_image_ocr: forceImageOcr,
          },
        });
        chunks.push(res.text);
      }
      const combined = chunks.join("\n\n");
      setMarkdown(combined);
      await saveDraft.mutateAsync({ sessionId: session.session_id, markdown: combined });
      setStatusMsg(`Đã OCR hoàn tất ${session.pages.length} trang và lưu nháp Markdown.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Chạy OCR toàn bộ trang thất bại.");
    }
  }

  async function handleRegionAction(
    action: "crop_figure" | "ocr_formula" | "ocr_text",
    box: NormalizedBox,
  ) {
    if (!session || !currentPage) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await runRegionOcr.mutateAsync({
        sessionId: session.session_id,
        pageNo: currentPage.page_number,
        payload: {
          action,
          x1: box.x1,
          y1: box.y1,
          x2: box.x2,
          y2: box.y2,
          text_engine: engine,
          formula_display: true,
        },
      });
      setMarkdown((prev) => `${prev.trimEnd()}\n\n${res.markdown_snippet}\n`);
      setStatusMsg(
        action === "crop_figure"
          ? `Đã cắt hình 300-DPI và chèn vào Markdown (${res.elapsed_ms} ms).`
          : `Đã OCR vùng chọn (${res.elapsed_ms} ms).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Xử lý vùng chọn thất bại.");
    }
  }

  async function handlePostprocess() {
    if (!session) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await postprocessOcr.mutateAsync({
        sessionId: session.session_id,
        payload: { markdown },
      });
      setMarkdown(res.cleaned_markdown);
      setPostprocessStats(res.stats);
      setStatusMsg(
        `Đã chuẩn hóa Toán Tiếng Việt (${res.changes_applied.length} bước). Nhận diện ${res.questions.length} câu hỏi.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Hậu xử lý OCR Markdown thất bại.");
    }
  }

  async function handleSaveDraft() {
    if (!session) return;
    setErrorMsg(null);
    try {
      const res = await saveDraft.mutateAsync({
        sessionId: session.session_id,
        markdown,
      });
      setStatusMsg(`Đã lưu nháp (${res.saved_bytes} bytes).`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu nháp thất bại.");
    }
  }

  async function handleCommitToImport() {
    if (!session) return;
    if (!markdown.trim()) {
      setErrorMsg("Markdown đang trống — hãy chạy OCR ít nhất một trang trước khi chuyển sang Staging.");
      return;
    }
    setErrorMsg(null);
    try {
      const res = await commitImport.mutateAsync({
        sessionId: session.session_id,
        payload: {
          markdown,
          validation_profile_code: profileCode,
          filename: session.filename,
          source_label: sourceLabel.trim() || undefined,
        },
      });
      navigate(`/imports/${res.import_job_id}`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Chuyển sang Staging Review thất bại.");
    }
  }

  const busy =
    createSession.isPending ||
    runPageOcr.isPending ||
    runRegionOcr.isPending ||
    postprocessOcr.isPending ||
    commitImport.isPending;

  const currentOcrStep = !session ? 0 : !markdown.trim() ? 1 : 2;

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <PageHeader
        icon={<ScanText className="h-5 w-5" />}
        title="Quét PDF / Ảnh đề thi (OCR 300-DPI)"
        badge="Hỗ trợ ảnh & PDF scan"
        description="Nhận diện tiếng Việt + công thức Toán LaTeX, khoanh vùng cắt hình 300 DPI và chuyển sang duyệt câu hỏi."
        actions={
          <div className="flex items-center gap-2 text-xs">
            {loadingHealth ? (
              <span className="rounded-full bg-slate-100 px-3 py-1 text-slate-600">
                Đang kiểm tra OCR Service...
              </span>
            ) : health?.available ? (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 font-medium text-emerald-700 ring-1 ring-emerald-200">
                <CheckCircle2 className="h-3.5 w-3.5" />
                OCR sẵn sàng ({health.device.toUpperCase()} •{" "}
                {Object.entries(health.engines)
                  .filter(([, ok]) => ok)
                  .map(([k]) => k)
                  .join(", ")}
                )
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-red-50 px-3 py-1 font-medium text-red-700 ring-1 ring-red-200">
                <AlertCircle className="h-3.5 w-3.5" />
                OCR ngoại tuyến ({health?.detail || health?.status || "không kết nối"})
              </span>
            )}
          </div>
        }
      />

      <StepProgress
        currentStep={currentOcrStep}
        steps={[
          { label: "Tải PDF / Ảnh", description: "Chọn tệp và khoảng trang cần quét" },
          { label: "Quét OCR / Cắt hình", description: "Quét toàn trang hoặc khoanh từng câu" },
          { label: "Sửa công thức", description: "Làm sạch Toán & dùng Trợ lý LaTeX" },
          { label: "Đưa vào kho", description: "Chuyển sang Staging Review" },
        ]}
      />

      {/* Upload & Session Bar */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <form
          onSubmit={handleCreateSession}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs lg:col-span-2"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Chọn tệp PDF hoặc Ảnh đề thi (.pdf, .png, .jpg)
              </label>
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp"
                onChange={(e) => void handleFileChange(e.target.files?.[0] ?? null)}
                className="block w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm file:mr-3 file:rounded file:border-0 file:bg-blue-50 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-blue-700"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Khoảng trang (PDF)
              </label>
              <input
                type="text"
                value={pagesRange}
                onChange={(e) => setPagesRange(e.target.value)}
                placeholder="VD: 1-3,5"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          {inspectInfo && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
              <span>
                Tệp: <strong>{inspectInfo.filename}</strong> ({inspectInfo.file_type.toUpperCase()},{" "}
                {inspectInfo.total_pages} trang, {inspectInfo.width}×{inspectInfo.height}px)
              </span>
              <span>Gợi ý nạp trước: {inspectInfo.suggested_pages || "Trang 1"}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="submit"
              disabled={!selectedFile || createSession.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {createSession.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <FileUp className="h-4 w-4" />
              )}
              {createSession.isPending ? "Đang dựng ảnh 300-DPI..." : "Khởi tạo phiên OCR"}
            </button>
          </div>
        </form>

        {/* Saved Sessions */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="mb-2 text-xs font-bold tracking-wide text-slate-500 uppercase">
            Phiên OCR gần đây ({sessions.length})
          </div>
          {sessions.length === 0 ? (
            <p className="text-xs text-slate-400">Chưa có phiên OCR nào.</p>
          ) : (
            <div className="max-h-36 space-y-1.5 overflow-y-auto pr-1">
              {sessions.map((s) => (
                <div
                  key={s.session_id}
                  className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs ${
                    activeSessionId === s.session_id
                      ? "border-blue-400 bg-blue-50"
                      : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setActiveSessionId(s.session_id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <div className="truncate font-medium text-slate-800">{s.filename}</div>
                    <div className="text-[11px] text-slate-500">
                      Trang: {s.loaded_pages.join(", ")}
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      deleteSession.mutate(s.session_id);
                      if (activeSessionId === s.session_id) setActiveSessionId(undefined);
                    }}
                    className="rounded p-1 text-red-500 hover:bg-red-50"
                    title="Xóa phiên OCR"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {/* Main Split Workbench */}
      {session && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Left: Page Image + Region Cropper */}
          <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div className="flex flex-wrap items-center gap-1.5">
                {session.pages.map((p) => (
                  <button
                    key={p.page_number}
                    type="button"
                    onClick={() => setActivePageNo(p.page_number)}
                    className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                      currentPage?.page_number === p.page_number
                        ? "bg-slate-900 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    Trang {p.page_number}
                  </button>
                ))}
              </div>

              <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={showLayoutImage}
                  onChange={(e) => setShowLayoutImage(e.target.checked)}
                />
                Hiển thị khung layout
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-2 rounded-lg bg-slate-50 p-2.5">
              <select
                value={engine}
                onChange={(e) => setEngine(e.target.value as OcrEngineName)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              >
                {Object.entries(OCR_ENGINE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>

              <label className="inline-flex items-center gap-1.5 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={forceImageOcr}
                  onChange={(e) => setForceImageOcr(e.target.checked)}
                />
                Ép OCR ảnh (bỏ text PDF)
              </label>

              {currentPage && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleOcrSinglePage(currentPage.page_number)}
                  className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  <ScanText className="h-3.5 w-3.5" />
                  OCR trang {currentPage.page_number}
                </button>
              )}

              <button
                type="button"
                disabled={busy || session.pages.length === 0}
                onClick={() => void handleOcrAllPages()}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Sparkles className="h-3.5 w-3.5" />
                OCR tất cả ({session.pages.length})
              </button>
            </div>

            {currentPage && (
              <RegionCropCanvas
                imageUrl={
                  showLayoutImage && currentPage.layout_image_url
                    ? currentPage.layout_image_url
                    : currentPage.display_image_url
                }
                pageNumber={currentPage.page_number}
                busy={busy}
                onAction={(action, box) => void handleRegionAction(action, box)}
              />
            )}

            {session.figures.length > 0 && (
              <div className="space-y-2 border-t border-slate-100 pt-3">
                <div className="text-xs font-semibold text-slate-700">
                  Hình đã cắt trong phiên ({session.figures.length})
                </div>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {session.figures.map((fig) => (
                    <div
                      key={fig.filename}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-2 text-[11px]"
                    >
                      <img
                        src={fig.url}
                        alt={fig.filename}
                        className="mb-1.5 h-24 w-full rounded bg-white object-contain"
                      />
                      <div className="flex items-center justify-between gap-1">
                        <span className="truncate font-mono text-slate-600">{fig.filename}</span>
                        <button
                          type="button"
                          onClick={() =>
                            setMarkdown(
                              (prev) => `${prev.trimEnd()}\n\n![Hình minh họa](${fig.url})\n`,
                            )
                          }
                          className="inline-flex items-center gap-0.5 rounded bg-white px-1.5 py-0.5 text-blue-700 ring-1 ring-slate-200 hover:bg-blue-50"
                          title="Chèn ảnh vào Markdown"
                        >
                          <Copy className="h-3 w-3" />
                          Chèn
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Right: Markdown Editor + Live KaTeX Preview + Commit Staging */}
          <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handlePostprocess()}
                  className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                >
                  <Wand2 className="h-3.5 w-3.5" />
                  Làm sạch & Kiểm tra Toán
                </button>
                <button
                  type="button"
                  onClick={() => setLatexModalOpen(true)}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Sigma className="h-3.5 w-3.5" />
                  Trợ lý LaTeX
                </button>
                <button
                  type="button"
                  disabled={saveDraft.isPending}
                  onClick={() => void handleSaveDraft()}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Save className="h-3.5 w-3.5" />
                  Lưu nháp
                </button>
              </div>

              <button
                type="button"
                onClick={() => setShowPreview((v) => !v)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Eye className="h-3.5 w-3.5" />
                {showPreview ? "Ẩn xem trước KaTeX" : "Xem trước KaTeX"}
              </button>
            </div>

            {postprocessStats && (
              <div className="flex flex-wrap gap-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                {Object.entries(postprocessStats).map(([k, v]) => (
                  <span key={k}>
                    {k}: <strong className="text-slate-900">{v}</strong>
                  </span>
                ))}
              </div>
            )}

            <textarea
              value={markdown}
              onChange={(e) => setMarkdown(e.target.value)}
              rows={showPreview ? 14 : 26}
              placeholder="Nội dung Markdown + LaTeX sau OCR sẽ hiển thị tại đây. Bạn có thể sửa trực tiếp hoặc kéo chọn vùng trên ảnh trang..."
              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs leading-relaxed"
            />

            {showPreview && (
              <div className="max-h-72 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                <div className="mb-1.5 text-[11px] font-bold tracking-wide text-slate-400 uppercase">
                  Xem trước KaTeX trực tiếp
                </div>
                <MathText text={markdown || "_Chưa có nội dung Markdown._"} className="text-sm" />
              </div>
            )}

            <div className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/60 p-3.5">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Hồ sơ kiểm định
                  </label>
                  <select
                    value={profileCode}
                    onChange={(e) => setProfileCode(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    {blueprints.length > 0 ? (
                      blueprints.map((bp) => (
                        <option key={bp.code} value={bp.code}>
                          {bp.name}
                        </option>
                      ))
                    ) : (
                      <option value="cv_7991_thpt">Chuẩn Công văn 7991</option>
                    )}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Nhãn nguồn tài liệu
                  </label>
                  <input
                    type="text"
                    value={sourceLabel}
                    onChange={(e) => setSourceLabel(e.target.value)}
                    placeholder="VD: Đề ôn thi HK1 Toán 12"
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>

              <button
                type="button"
                disabled={busy || !markdown.trim()}
                onClick={() => void handleCommitToImport()}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {commitImport.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <ArrowRight className="h-4 w-4" />
                )}
                {commitImport.isPending
                  ? "Đang phân tích & chuyển sang Staging..."
                  : "Chuyển sang Staging Review (Tạo câu hỏi & Ảnh 300-DPI)"}
              </button>
            </div>
          </div>
        </div>
      )}

      <LatexComposerModal
        isOpen={latexModalOpen}
        title="Chỉnh sửa nội dung OCR bằng Trợ lý LaTeX"
        initialValue={markdown}
        onApply={setMarkdown}
        onClose={() => setLatexModalOpen(false)}
      />
    </div>
  );
}
