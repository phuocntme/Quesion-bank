import { useMemo, useState } from "react";
import { AlertCircle, AlertTriangle, BookOpen, CheckCircle2, Loader2, RotateCcw } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import {
  useConvertDocument,
  useCreateOcrSession,
  useDirectCommitImport,
  useInspectOcrUpload,
  useOcrHealth,
  useOcrSession,
  usePreviewMarkdown,
  useRunOcrPage,
  useRunOcrRegion,
  useTaxonomyTree,
} from "../../api/hooks";
import type {
  ContentBlock,
  DirectCommitResponse,
  EssayPayload,
  EssaySubQuestion,
  OcrBlockOut,
  OcrInspectOut,
  OcrSessionOut,
  QuestionType,
  SourcePage,
  UnifiedAsset,
} from "../../api/types";
import { QuickFolderSelector } from "../../components/folders/QuickFolderSelector";
import type { NormalizedBox } from "../../components/ocr/RegionCropCanvas";
import { flattenTaxonomyTree } from "../../utils/labels";
import {
  absorbDraftAsEssaySubQuestion,
  appendFigureBlock,
  appendRichTextFrame,
  countLatexSyntaxIssues,
  createEmptyDraftQuestion,
  createFallbackDraftFromText,
  type DraftQuestionItem,
  formatQuestionShortLabel,
  getDraftQuestionIssues,
  getNextQuestionNumberForType,
  mergeDraftIntoPrevious,
  stitchPageTexts,
  toDraftQuestionItem,
} from "./draftHelpers";
import { type DetectedFileKind, detectImportFileKind } from "./fileDetector";
import { OcrSourceColumn } from "./OcrSourceColumn";
import { QuestionFinalPreviewColumn } from "./QuestionFinalPreviewColumn";
import { QuestionTemplateEditorColumn } from "./QuestionTemplateEditorColumn";

export function UnifiedImportPage() {
  const [searchParams] = useSearchParams();
  const { data: ocrHealth } = useOcrHealth();
  const { data: folderTree = [] } = useTaxonomyTree();
  const flatFolders = useMemo(() => flattenTaxonomyTree(folderTree), [folderTree]);

  const convertDocument = useConvertDocument();
  const previewMarkdown = usePreviewMarkdown();
  const directCommit = useDirectCommitImport();

  const inspectUpload = useInspectOcrUpload();
  const createOcrSession = useCreateOcrSession();
  const runPageOcr = useRunOcrPage();
  const runRegionAction = useRunOcrRegion();

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  // Source file state
  const [primaryFile, setPrimaryFile] = useState<File | null>(null);
  const [solutionFile, setSolutionFile] = useState<File | null>(null);
  const [detectedKind, setDetectedKind] = useState<DetectedFileKind | null>(null);
  const [docxAssets, setDocxAssets] = useState<UnifiedAsset[]>([]);
  const [rawTexSource, setRawTexSource] = useState<string | null>(null);
  const [sourcePages, setSourcePages] = useState<SourcePage[]>([]);
  const [solutionSourcePages, setSolutionSourcePages] = useState<SourcePage[]>([]);

  // OCR workspace state
  const [inspectMeta, setInspectMeta] = useState<OcrInspectOut | null>(null);
  const [ocrSessionId, setOcrSessionId] = useState<string | null>(null);
  const [localSessionSnapshot, setLocalSessionSnapshot] = useState<OcrSessionOut | null>(null);
  const { data: queriedSession } = useOcrSession(ocrSessionId ?? undefined);
  const session = useMemo(() => {
    if (!queriedSession) return localSessionSnapshot;
    if (!localSessionSnapshot || queriedSession.session_id !== localSessionSnapshot.session_id) {
      return queriedSession;
    }
    return {
      ...queriedSession,
      pages:
        queriedSession.pages.length >= localSessionSnapshot.pages.length
          ? queriedSession.pages
          : localSessionSnapshot.pages,
    };
  }, [queriedSession, localSessionSnapshot]);

  const [activePageNo, setActivePageNo] = useState(1);
  const [busyOcrAll, setBusyOcrAll] = useState(false);
  const [ocrProgressText, setOcrProgressText] = useState<string | null>(null);
  const [pageOcrTexts, setPageOcrTexts] = useState<Record<number, string>>({});
  const [pageOcrBlocks, setPageOcrBlocks] = useState<Record<number, OcrBlockOut[]>>({});

  // Column 2 & 3 shared draft questions state
  const [rawMarkdown, setRawMarkdown] = useState("");
  const [questions, setQuestions] = useState<DraftQuestionItem[]>([]);
  const [activeIdx, setActiveIdx] = useState(0);
  const [activeSubIdx, setActiveSubIdx] = useState<number | null>(null);

  // Commit options & result
  const [targetFolderId, setTargetFolderId] = useState<string>(
    () => searchParams.get("folder") ?? "",
  );
  const [createExam, setCreateExam] = useState(false);
  const [examTitle, setExamTitle] = useState("");
  const [confirmSyntaxWarning, setConfirmSyntaxWarning] = useState(false);
  const [commitResult, setCommitResult] = useState<DirectCommitResponse | null>(null);

  const activeQuestion = questions[activeIdx] ?? null;
  const activeQuestionLabel = useMemo(() => {
    if (!activeQuestion) return "Câu 1";
    if (activeQuestion.question_type === "essay") {
      const subs =
        ((activeQuestion.payload_json as unknown as EssayPayload).sub_questions as
          | EssaySubQuestion[]
          | undefined) ?? [];
      if (activeSubIdx !== null && subs[activeSubIdx]) {
        return `Bài ${activeQuestion.question_number} · Ý ${subs[activeSubIdx].key})`;
      }
      return `Bài ${activeQuestion.question_number} (Đề chung)`;
    }
    return `Câu ${activeQuestion.question_number}`;
  }, [activeQuestion, activeSubIdx]);

  const selectedQuestions = useMemo(() => questions.filter((q) => q.selected), [questions]);
  const latexIssueCount = useMemo(
    () => countLatexSyntaxIssues(selectedQuestions),
    [selectedQuestions],
  );
  const issueEntries = useMemo(
    () =>
      questions
        .map((q, idx) => ({
          idx,
          uid: q.uid,
          label: formatQuestionShortLabel(q),
          selected: q.selected,
          issues: getDraftQuestionIssues(q),
        }))
        .filter((entry) => entry.issues.length > 0),
    [questions],
  );
  const latexIssueEntries = useMemo(
    () =>
      issueEntries.filter(
        (entry) => entry.selected && entry.issues.some((issue) => issue.kind === "latex"),
      ),
    [issueEntries],
  );
  const showSyntaxConfirm = confirmSyntaxWarning && latexIssueCount > 0;

  const activePageBlocks = useMemo(() => {
    const cached = pageOcrBlocks[activePageNo];
    if (cached && cached.length > 0) return cached;
    return session?.pages.find((p) => p.page_number === activePageNo)?.blocks ?? [];
  }, [pageOcrBlocks, session, activePageNo]);

  function selectQuestionIdx(idx: number) {
    setActiveIdx(idx);
    setActiveSubIdx(null);
  }

  function handleJumpToNextIssue(onlyLatex = false) {
    const pool = onlyLatex && latexIssueEntries.length > 0 ? latexIssueEntries : issueEntries;
    if (pool.length === 0) return;
    const next = pool.find((entry) => entry.idx > activeIdx) ?? pool[0];
    selectQuestionIdx(next.idx);
  }

  function applyBlockTransformToActive(
    target: "stem" | "solution",
    transform: (blocks: ContentBlock[]) => ContentBlock[],
    fallbackType: QuestionType = "mcq",
  ) {
    setQuestions((prev) => {
      if (prev.length === 0) {
        const fresh = createEmptyDraftQuestion(1, fallbackType);
        if (target === "stem") fresh.stem_blocks = transform(fresh.stem_blocks);
        else fresh.solution_blocks = transform(fresh.solution_blocks);
        setActiveIdx(0);
        return [fresh];
      }
      const idx = Math.min(activeIdx, prev.length - 1);
      return prev.map((q, i) => {
        if (i !== idx) return q;
        if (q.question_type === "essay" && activeSubIdx !== null) {
          const subs =
            ((q.payload_json as unknown as EssayPayload).sub_questions as
              | EssaySubQuestion[]
              | undefined) ?? [];
          if (subs[activeSubIdx]) {
            return {
              ...q,
              payload_json: {
                ...q.payload_json,
                sub_questions: subs.map((sq, si) => {
                  if (si !== activeSubIdx) return sq;
                  return target === "stem"
                    ? { ...sq, prompt_blocks: transform(sq.prompt_blocks) }
                    : { ...sq, solution_blocks: transform(sq.solution_blocks ?? []) };
                }),
              },
            };
          }
        }
        return target === "stem"
          ? { ...q, stem_blocks: transform(q.stem_blocks) }
          : { ...q, solution_blocks: transform(q.solution_blocks) };
      });
    });
  }

  function resetAllForFile(file: File, kind: DetectedFileKind) {
    setPrimaryFile(file);
    setSolutionFile(null);
    setDetectedKind(kind);
    setErrorMsg(null);
    setStatusNotice(null);
    setCommitResult(null);
    setDocxAssets([]);
    setRawTexSource(null);
    setSourcePages([]);
    setSolutionSourcePages([]);
    setInspectMeta(null);
    setOcrSessionId(null);
    setLocalSessionSnapshot(null);
    setActivePageNo(1);
    setPageOcrTexts({});
    setPageOcrBlocks({});
    setRawMarkdown("");
    setQuestions([]);
    setActiveIdx(0);
    setActiveSubIdx(null);
  }

  async function parseCombinedTextToQuestions(
    text: string,
    opts?: {
      sessionId?: string | null;
      sourcePage?: number;
      autoFigs?: Array<{ url: string; index: number }>;
      focusDeltaFromCount?: number;
    },
  ): Promise<number> {
    if (!text.trim()) return 0;
    const res = await previewMarkdown.mutateAsync({
      markdown: text,
      ocr_session_id: opts?.sessionId ?? ocrSessionId,
      validation_profile_code: "cv_7991_thpt",
      source_label: primaryFile?.name ?? null,
    });

    let nextList: DraftQuestionItem[];
    if (res.items.length > 0) {
      nextList = res.items.map((it, idx) => toDraftQuestionItem(it, idx, opts?.sourcePage));
    } else {
      nextList = [
        createFallbackDraftFromText(text, opts?.autoFigs ?? [], 1, opts?.sourcePage),
      ];
    }

    setQuestions(nextList);
    setActiveSubIdx(null);
    setActiveIdx((cur) => {
      if (
        opts?.focusDeltaFromCount != null &&
        nextList.length > opts.focusDeltaFromCount
      ) {
        return Math.min(opts.focusDeltaFromCount, nextList.length - 1);
      }
      return Math.max(0, Math.min(cur, nextList.length - 1));
    });
    return nextList.length;
  }

  async function handleDocxOrTexConvert(file: File, solFile: File | null, kind: "docx" | "tex") {
    const fd = new FormData();
    fd.append("file", file);
    if (solFile && kind === "docx") {
      fd.append("solution_file", solFile);
    }
    fd.append("validation_profile_code", "cv_7991_thpt");

    const res = await convertDocument.mutateAsync(fd);
    setRawMarkdown(res.markdown);
    setRawTexSource(res.raw_source ?? null);
    setDocxAssets(res.assets ?? []);
    setSourcePages(res.source_pages ?? []);
    setSolutionSourcePages(res.solution_source_pages ?? []);
    if (!res.markdown.trim()) {
      setQuestions([]);
      setStatusNotice(null);
      setErrorMsg(
        `Không trích xuất được nội dung câu hỏi từ "${res.filename}". Hãy kiểm tra lại định dạng file Word hoặc chuyển sang PDF để quét OCR.`,
      );
      return;
    }
    const count = await parseCombinedTextToQuestions(res.markdown, { sessionId: null });
    setStatusNotice(`Đã nạp ${res.filename} (${count} câu hỏi) sang Template từng câu ở cột giữa.`);
  }

  async function startOcrForFile(file: File) {
    const insp = await inspectUpload.mutateAsync(file);
    setInspectMeta(insp);
    const totalToLoad = Math.min(Math.max(1, insp.total_pages || 1), 120);
    const range = totalToLoad > 1 ? `1-${totalToLoad}` : "1";
    const created = await createOcrSession.mutateAsync({ file, pages: range });
    setOcrSessionId(created.session_id);
    setLocalSessionSnapshot(created);
    setActivePageNo(created.pages[0]?.page_number ?? 1);
    setStatusNotice(
      `Đã nạp đủ ${created.pages.length}/${insp.total_pages} trang. Nên bấm "OCR tất cả" để nối liền câu hỏi vắt qua nhiều trang.`,
    );
  }

  async function handleSelectPrimaryFile(file: File) {
    const kind = detectImportFileKind(file.name);
    if (kind === "unsupported") {
      setErrorMsg(
        `Tệp "${file.name}" chưa hỗ trợ. Vui lòng chọn PDF, Ảnh (PNG/JPG), Word (.docx) hoặc .tex.`,
      );
      return;
    }

    resetAllForFile(file, kind);
    try {
      if (kind === "docx" || kind === "tex") {
        await handleDocxOrTexConvert(file, null, kind);
      } else {
        await startOcrForFile(file);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể xử lý tệp tải lên.");
    }
  }

  async function handleReconvertWithSolution() {
    if (!primaryFile || detectedKind !== "docx") return;
    setErrorMsg(null);
    try {
      await handleDocxOrTexConvert(primaryFile, solutionFile, "docx");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lỗi ghép file Đáp án.");
    }
  }

  async function handleRunPageOcr() {
    if (!ocrSessionId) return;
    setErrorMsg(null);
    const prevCount = questions.length;
    try {
      const res = await runPageOcr.mutateAsync({
        sessionId: ocrSessionId,
        pageNo: activePageNo,
        payload: {
          engine: "viesvtr_math",
          auto_postprocess: true,
          force_image_ocr: false,
        },
      });

      const nextTexts = { ...pageOcrTexts, [activePageNo]: res.text };
      setPageOcrTexts(nextTexts);
      setPageOcrBlocks((prev) => ({ ...prev, [activePageNo]: res.blocks ?? [] }));

      const stitched = stitchPageTexts(nextTexts);
      setRawMarkdown(stitched);
      await parseCombinedTextToQuestions(stitched, {
        sessionId: ocrSessionId,
        sourcePage: activePageNo,
        autoFigs: (res.auto_cropped_figures ?? []).map((f) => ({
          url: f.url,
          index: f.index,
        })),
        focusDeltaFromCount: prevCount,
      });
      setStatusNotice(
        `Đã OCR xong Trang ${activePageNo} và ghép liền mạch với các trang đã quét.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lỗi chạy OCR trang này.");
    }
  }

  async function handleRunPageRangeOcr(fromPage: number, toPage: number) {
    if (!ocrSessionId || !session) return;
    setErrorMsg(null);
    setBusyOcrAll(true);
    try {
      const targetPages = session.pages
        .map((p) => p.page_number)
        .filter((num) => num >= fromPage && num <= toPage);
      const nextTexts: Record<number, string> = { ...pageOcrTexts };
      const nextBlocks: Record<number, OcrBlockOut[]> = { ...pageOcrBlocks };
      for (const pageNo of targetPages) {
        setOcrProgressText(`Đang OCR trang ${pageNo}/${toPage}...`);
        const res = await runPageOcr.mutateAsync({
          sessionId: ocrSessionId,
          pageNo,
          payload: {
            engine: "viesvtr_math",
            auto_postprocess: true,
            force_image_ocr: false,
          },
        });
        nextTexts[pageNo] = res.text;
        nextBlocks[pageNo] = res.blocks ?? [];
        setActivePageNo(pageNo);
      }
      setPageOcrTexts(nextTexts);
      setPageOcrBlocks(nextBlocks);
      const stitched = stitchPageTexts(nextTexts);
      setRawMarkdown(stitched);
      await parseCombinedTextToQuestions(stitched, {
        sessionId: ocrSessionId,
        sourcePage: targetPages[0],
      });
      setStatusNotice(
        `Đã OCR xong từ Trang ${fromPage} đến Trang ${toPage} (${targetPages.length} trang) và nối liền mạch.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lỗi OCR khoảng trang vừa chọn.");
    } finally {
      setBusyOcrAll(false);
      setOcrProgressText(null);
    }
  }

  async function handleRunAllPagesOcr() {
    if (!ocrSessionId || !session) return;
    setErrorMsg(null);
    setBusyOcrAll(true);
    try {
      const nextTexts: Record<number, string> = {};
      const nextBlocks: Record<number, OcrBlockOut[]> = {};
      const total = session.pages.length;
      for (let idx = 0; idx < total; idx += 1) {
        const p = session.pages[idx];
        setOcrProgressText(`Đang OCR ${idx + 1}/${total}...`);
        const res = await runPageOcr.mutateAsync({
          sessionId: ocrSessionId,
          pageNo: p.page_number,
          payload: {
            engine: "viesvtr_math",
            auto_postprocess: true,
            force_image_ocr: false,
          },
        });
        nextTexts[p.page_number] = res.text;
        nextBlocks[p.page_number] = res.blocks ?? [];
      }
      setPageOcrTexts(nextTexts);
      setPageOcrBlocks(nextBlocks);
      const stitched = stitchPageTexts(nextTexts);
      setRawMarkdown(stitched);
      await parseCombinedTextToQuestions(stitched, { sessionId: ocrSessionId });
      setStatusNotice(
        `Đã OCR và nối liền mạch toàn bộ ${session.pages.length} trang vào cột Template.`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lỗi OCR toàn bộ trang.");
    } finally {
      setBusyOcrAll(false);
      setOcrProgressText(null);
    }
  }

  async function handleCropFigure(box: NormalizedBox) {
    if (!ocrSessionId) return;
    setErrorMsg(null);
    try {
      const res = await runRegionAction.mutateAsync({
        sessionId: ocrSessionId,
        pageNo: activePageNo,
        payload: {
          action: "crop_figure",
          x1: box.x1,
          y1: box.y1,
          x2: box.x2,
          y2: box.y2,
          text_engine: "viesvtr_math",
          formula_display: false,
        },
      });
      if (!res.figure) return;

      const figData = {
        url: res.figure.url,
        caption: `Hình ${res.figure.index}`,
      };
      applyBlockTransformToActive("stem", (blks) => appendFigureBlock(blks, figData));
      setStatusNotice(`Đã cắt hình 300-DPI và gắn thẳng vào ${activeQuestionLabel}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không cắt được hình vừa chọn.");
    }
  }

  async function handleRegionAction(
    action: "crop_figure" | "ocr_formula" | "ocr_text",
    box: NormalizedBox,
  ) {
    if (action === "crop_figure") {
      await handleCropFigure(box);
      return;
    }
    if (!ocrSessionId) return;
    setErrorMsg(null);
    try {
      const res = await runRegionAction.mutateAsync({
        sessionId: ocrSessionId,
        pageNo: activePageNo,
        payload: {
          action,
          x1: box.x1,
          y1: box.y1,
          x2: box.x2,
          y2: box.y2,
          text_engine: "viesvtr_math",
          formula_display: action === "ocr_formula",
        },
      });
      if (!res.markdown_snippet) return;
      applyBlockTransformToActive("stem", (blks) =>
        appendRichTextFrame(blks, res.markdown_snippet),
      );
      setStatusNotice(`Đã thêm khung quét mới vào ${activeQuestionLabel}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không quét được vùng vừa chọn.");
    }
  }

  async function handlePushOcrBlockToActive(block: OcrBlockOut, target: "stem" | "solution") {
    if (block.label === "figure" && block.bbox && block.bbox.length === 4 && ocrSessionId) {
      const activePage =
        session?.pages.find((p) => p.page_number === activePageNo) ?? session?.pages[0];
      const w = activePage?.width || 1;
      const h = activePage?.height || 1;
      const scaleW = w < 1400 ? w * 2 : w;
      const scaleH = h < 1800 ? h * 2 : h;
      const x1 = Math.max(0, Math.min(0.98, block.bbox[0] / scaleW));
      const y1 = Math.max(0, Math.min(0.98, block.bbox[1] / scaleH));
      const x2 = Math.max(x1 + 0.02, Math.min(1, block.bbox[2] / scaleW));
      const y2 = Math.max(y1 + 0.02, Math.min(1, block.bbox[3] / scaleH));
      await handleCropFigure({ x1, y1, x2, y2 });
      return;
    }

    const txt = (block.content || "").trim();
    if (!txt) return;
    applyBlockTransformToActive(target, (blks) => appendRichTextFrame(blks, txt));
    setStatusNotice(
      `Đã đưa Khung #${block.index} vào ${target === "stem" ? "Đề bài" : "Lời giải"} của ${activeQuestionLabel}.`,
    );
  }

  function handleAttachAssetToActive(asset: UnifiedAsset) {
    applyBlockTransformToActive("stem", (blks) =>
      appendFigureBlock(blks, {
        assetId: asset.asset_id,
        url: asset.url,
        caption: asset.filename,
      }),
    );
    setStatusNotice(`Đã gắn ảnh vào ${activeQuestionLabel}.`);
  }

  const activeQuestionAnchor = useMemo(
    () =>
      activeQuestion
        ? {
            partLabel: activeQuestion.part_label,
            questionNumber: activeQuestion.question_number,
          }
        : null,
    [activeQuestion],
  );

  function handleJumpToQuestionAnchor(partLabel: string | null, questionNumber: number) {
    let idx = -1;
    if (partLabel) {
      idx = questions.findIndex(
        (q) => q.part_label === partLabel && q.question_number === questionNumber,
      );
    }
    if (idx < 0) {
      idx = questions.findIndex((q) => q.question_number === questionNumber);
    }
    if (idx >= 0) {
      selectQuestionIdx(idx);
    }
  }

  function handleAttachImageUrlToActive(url: string) {
    const matched = docxAssets.find((a) => a.url === url);
    if (matched) {
      handleAttachAssetToActive(matched);
      return;
    }
    applyBlockTransformToActive("stem", (blocks) =>
      appendFigureBlock(blocks, {
        url,
        caption: "Hình từ tài liệu gốc",
      }),
    );
    setStatusNotice(`Đã gắn hình vào ${activeQuestionLabel}.`);
  }

  function handleMergeWithPrevious(idx: number) {
    if (idx <= 0 || idx >= questions.length) return;
    const merged = mergeDraftIntoPrevious(questions[idx - 1], questions[idx]);
    setQuestions((prev) =>
      prev.filter((_, i) => i !== idx).map((q, i) => (i === idx - 1 ? merged : q)),
    );
    selectQuestionIdx(idx - 1);
    setStatusNotice(
      `Đã gộp nội dung vào Câu ${merged.question_number} (Phần ${merged.part_label}).`,
    );
  }

  function handleAbsorbIntoPreviousEssay(idx: number) {
    if (idx <= 0 || idx >= questions.length) return;
    const updatedParent = absorbDraftAsEssaySubQuestion(questions[idx - 1], questions[idx]);
    const subs =
      ((updatedParent.payload_json as unknown as EssayPayload).sub_questions as
        | EssaySubQuestion[]
        | undefined) ?? [];
    setQuestions((prev) =>
      prev.filter((_, i) => i !== idx).map((q, i) => (i === idx - 1 ? updatedParent : q)),
    );
    setActiveIdx(idx - 1);
    setActiveSubIdx(Math.max(0, subs.length - 1));
    setStatusNotice(
      `Đã đưa thành ý ${subs[subs.length - 1]?.key ?? ""}) của Bài ${updatedParent.question_number} (Tự luận).`,
    );
  }

  async function handleConfirmCommit(forceWithSyntaxIssues = false) {
    if (selectedQuestions.length === 0) return;
    if (latexIssueCount > 0 && !forceWithSyntaxIssues) {
      setConfirmSyntaxWarning(true);
      return;
    }
    setConfirmSyntaxWarning(false);
    setErrorMsg(null);
    const mode: "docx" | "tex" | "ocr_markdown" | "unified_markdown" =
      detectedKind === "docx"
        ? "docx"
        : detectedKind === "tex"
          ? "tex"
          : ocrSessionId
            ? "ocr_markdown"
            : "unified_markdown";

    try {
      const res = await directCommit.mutateAsync({
        filename: primaryFile?.name ?? "nhap_thu_cong.md",
        mode,
        validation_profile_code: "cv_7991_thpt",
        markdown: rawMarkdown,
        ocr_session_id: ocrSessionId,
        create_exam: createExam,
        exam_title: examTitle.trim() || null,
        items: selectedQuestions.map((q, idx) => ({
          item_index: idx,
          exam_index: q.exam_index,
          part_label: q.part_label,
          question_number: q.question_number,
          question_type: q.question_type,
          cognitive_level: q.cognitive_level,
          stem_blocks: q.stem_blocks,
          payload_json: q.payload_json,
          solution_blocks: q.solution_blocks,
          source_label: q.source_label ?? primaryFile?.name ?? null,
          match_status: q.match_status,
          warnings_json: q.warnings_json,
          taxonomy_node_ids: targetFolderId ? [targetFolderId] : [],
          tag_names: [],
        })),
      });
      setCommitResult(res);
      setStatusNotice(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lỗi khi nhập câu hỏi vào Kho.");
    }
  }

  const busyConverting =
    convertDocument.isPending ||
    inspectUpload.isPending ||
    createOcrSession.isPending ||
    previewMarkdown.isPending;

  return (
    <div className="mx-auto max-w-[1680px] space-y-4">
      {/* Minimal Single-Bar Header + Final Commit CTA */}
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-5 py-3.5 shadow-2xs">
        <div>
          <h2 className="text-lg font-bold tracking-tight text-slate-900">Nhập tài liệu</h2>
          <p className="text-xs text-slate-500">
            1. Quét OCR bên trái → 2. Sửa Template (Trắc nghiệm / Tự luận nhiều ý) ở giữa → 3. Xem Final bên phải → Xác nhận nhập kho
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <QuickFolderSelector
            label="Thư mục lưu:"
            value={targetFolderId}
            onChange={setTargetFolderId}
            tree={folderTree}
            emptyLabel="(Chưa phân thư mục)"
            allowCreate
            compact
          />

          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={createExam}
              onChange={(e) => setCreateExam(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-emerald-600"
            />
            Tạo luôn Đề thi
          </label>

          {createExam && (
            <input
              type="text"
              value={examTitle}
              onChange={(e) => setExamTitle(e.target.value)}
              placeholder="Tên đề thi..."
              className="w-44 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          )}

          {latexIssueCount > 0 && (
            <button
              type="button"
              onClick={() => handleJumpToNextIssue(true)}
              title="Bấm để nhảy tới câu đang bị lệch dấu $ tiếp theo"
              className="inline-flex items-center gap-1 rounded-lg border border-rose-300 bg-rose-50 px-2.5 py-1 text-[11px] font-semibold text-rose-800 transition hover:bg-rose-100"
            >
              <AlertTriangle className="h-3.5 w-3.5" />
              {latexIssueCount} câu lệch dấu $ · Nhảy tới
            </button>
          )}

          <button
            type="button"
            disabled={directCommit.isPending || selectedQuestions.length === 0}
            onClick={() => void handleConfirmCommit()}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
          >
            {directCommit.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <CheckCircle2 className="h-4 w-4" />
            )}
            Xác nhận & Nhập vào Kho ({selectedQuestions.length} câu)
          </button>
        </div>
      </header>

      {issueEntries.length > 0 && (
        <div
          data-testid="import-warning-jump-bar"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-2 text-xs"
        >
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center gap-1 font-semibold text-amber-900">
              <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
              {latexIssueEntries.length > 0
                ? `${latexIssueEntries.length} câu lệch dấu $ · `
                : ""}
              {issueEntries.length} câu có cảnh báo:
            </span>
            {issueEntries.map((entry) => {
              const hasLatex = entry.issues.some((issue) => issue.kind === "latex");
              const isCurrent = entry.idx === activeIdx;
              const locations = entry.issues.map((issue) => issue.location).join(", ");
              const tooltip = entry.issues
                .map((issue) => `${issue.location}: ${issue.message}`)
                .join("\n");
              return (
                <button
                  key={entry.uid}
                  type="button"
                  onClick={() => selectQuestionIdx(entry.idx)}
                  title={tooltip}
                  className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold transition ${
                    hasLatex
                      ? "border-rose-300 bg-rose-50 text-rose-800 hover:bg-rose-100"
                      : "border-amber-300 bg-white text-amber-900 hover:bg-amber-100"
                  } ${isCurrent ? "ring-2 ring-indigo-500 ring-offset-1" : ""} ${
                    entry.selected ? "" : "opacity-60"
                  }`}
                >
                  <span>{entry.label}</span>
                  <span className="font-normal opacity-80">({locations})</span>
                </button>
              );
            })}
          </div>
          <button
            type="button"
            onClick={() => handleJumpToNextIssue(false)}
            className="shrink-0 rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-amber-900 hover:bg-amber-100"
          >
            Tới câu lỗi tiếp theo →
          </button>
        </div>
      )}

      {showSyntaxConfirm && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
          <div className="flex flex-wrap items-center gap-2">
            <span>
              Có <strong>{latexIssueCount} câu</strong> đang bị lệch hoặc thiếu dấu <code>$</code>{" "}
              / <code>$$</code>. Bấm vào câu bên dưới để nhảy tới sửa ở cột giữa, hoặc vẫn lưu ở
              trạng thái nháp:
            </span>
            <div className="flex flex-wrap items-center gap-1">
              {latexIssueEntries.map((entry) => {
                const latexLocs = entry.issues
                  .filter((issue) => issue.kind === "latex")
                  .map((issue) => issue.location)
                  .join(", ");
                return (
                  <button
                    key={entry.uid}
                    type="button"
                    onClick={() => {
                      selectQuestionIdx(entry.idx);
                      setConfirmSyntaxWarning(false);
                    }}
                    className="rounded-md border border-rose-300 bg-white px-2 py-0.5 text-[11px] font-semibold text-rose-800 hover:bg-rose-100"
                  >
                    {entry.label} ({latexLocs})
                  </button>
                );
              })}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setConfirmSyntaxWarning(false)}
              className="rounded-lg border border-amber-300 bg-white px-3 py-1 font-semibold text-amber-900 hover:bg-amber-100"
            >
              Quay lại sửa
            </button>
            <button
              type="button"
              onClick={() => void handleConfirmCommit(true)}
              className="rounded-lg bg-amber-600 px-3 py-1 font-semibold text-white hover:bg-amber-700"
            >
              Vẫn lưu nháp
            </button>
          </div>
        </div>
      )}

      {/* Compact Alerts */}
      {errorMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {statusNotice && !commitResult && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-2 text-xs font-medium text-indigo-900">
          {statusNotice}
        </div>
      )}

      {commitResult && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-xs text-emerald-950">
          <div className="flex items-center gap-2 font-bold">
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
            <span>
              Đã nhập thành công {commitResult.created_count} câu hỏi vào Kho đề
              {targetFolderId
                ? ` (Thư mục: ${
                    flatFolders.find((f) => f.id === targetFolderId)?.path ?? "đã chọn"
                  })`
                : ""}
              !
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={targetFolderId ? `/questions?folder=${targetFolderId}` : "/questions"}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-700"
            >
              <BookOpen className="h-3.5 w-3.5" />
              Mở Kho câu hỏi
            </Link>
            {commitResult.exam_id && (
              <Link
                to={`/exams/${commitResult.exam_id}`}
                className="rounded-lg border border-emerald-300 bg-white px-3 py-1.5 font-semibold text-emerald-800 hover:bg-emerald-100"
              >
                Mở Đề thi vừa tạo
              </Link>
            )}
            <button
              type="button"
              onClick={() => {
                setCommitResult(null);
                setPrimaryFile(null);
                setDetectedKind(null);
                setSourcePages([]);
                setSolutionSourcePages([]);
                setQuestions([]);
                setOcrSessionId(null);
                setPageOcrTexts({});
                setPageOcrBlocks({});
                setRawMarkdown("");
                setActiveSubIdx(null);
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Nhập tài liệu mới
            </button>
          </div>
        </div>
      )}

      {/* 3-Column Core Workspace: [1. Trang OCR | 2. Sửa Template từng câu | 3. Xem trước Final] */}
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <OcrSourceColumn
            detectedKind={detectedKind}
            primaryFile={primaryFile}
            solutionFile={solutionFile}
            busyConverting={busyConverting}
            onSelectPrimaryFile={(f) => void handleSelectPrimaryFile(f)}
            onSelectSolutionFile={setSolutionFile}
            onReconvertWithSolution={() => void handleReconvertWithSolution()}
            docxAssets={docxAssets}
            onAttachAssetToActive={handleAttachAssetToActive}
            rawTexSource={rawTexSource}
            sourcePages={sourcePages}
            solutionSourcePages={solutionSourcePages}
            activeQuestionAnchor={activeQuestionAnchor}
            onJumpToQuestionAnchor={handleJumpToQuestionAnchor}
            onAttachImageUrlToActive={handleAttachImageUrlToActive}
            ocrHealth={ocrHealth}
            inspectMeta={inspectMeta}
            session={session}
            activePageNo={activePageNo}
            onActivePageNoChange={setActivePageNo}
            busyOcrPage={runPageOcr.isPending}
            busyOcrAll={busyOcrAll}
            ocrProgressText={ocrProgressText}
            busyRegion={runRegionAction.isPending}
            onRunPageOcr={() => void handleRunPageOcr()}
            onRunPageRangeOcr={(fromP, toP) => void handleRunPageRangeOcr(fromP, toP)}
            onRunAllPagesOcr={() => void handleRunAllPagesOcr()}
            onRegionAction={(act, box) => void handleRegionAction(act, box)}
            onCropFigure={(box) => void handleCropFigure(box)}
            activeQuestionLabel={activeQuestionLabel}
            activePageBlocks={activePageBlocks}
            onPushOcrBlockToActive={(blk, target) => void handlePushOcrBlockToActive(blk, target)}
          />
        </div>

        <div className="lg:col-span-4">
          <QuestionTemplateEditorColumn
            questions={questions}
            activeIdx={activeIdx}
            activeSubIdx={activeSubIdx}
            onSelectIdx={selectQuestionIdx}
            onSelectSubIdx={setActiveSubIdx}
            onAddQuestion={(qType) => {
              const nextNum = getNextQuestionNumberForType(questions, qType);
              const fresh = createEmptyDraftQuestion(nextNum, qType);
              setQuestions((prev) => [...prev, fresh]);
              setActiveIdx(questions.length);
              setActiveSubIdx(qType === "essay" ? 0 : null);
            }}
            onUpdateQuestion={(idx, nextItem) => {
              setQuestions((prev) => prev.map((q, i) => (i === idx ? nextItem : q)));
            }}
            onDeleteQuestion={(idx) => {
              setQuestions((prev) => {
                const next = prev.filter((_, i) => i !== idx);
                setActiveIdx((cur) => Math.max(0, Math.min(cur, next.length - 1)));
                setActiveSubIdx(null);
                return next;
              });
            }}
            onMergeWithPrevious={handleMergeWithPrevious}
            onAbsorbIntoPreviousEssay={handleAbsorbIntoPreviousEssay}
          />
        </div>

        <div className="lg:col-span-4">
          <QuestionFinalPreviewColumn
            questions={questions}
            activeIdx={activeIdx}
            onSelectIdx={selectQuestionIdx}
          />
        </div>
      </div>
    </div>
  );
}
