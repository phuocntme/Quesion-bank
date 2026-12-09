# Tiến độ bàn giao — Question Bank

> Cập nhật: 2026-12-08 · Môi trường: Ubuntu host (Cách C) + `qbank-dev-pg` (`127.0.0.1:5432`) + `qbank-dev-tex` (`--network none`) + `qbank-ocr-service` (`127.0.0.1:8090`).

## Done
- **Phase 1 & Phase 2 (Core, DOCX Ingestion, Vector Figures, Publishing):** Migration `0001_initial_core` + `0002_phase2_publishing` (`19` bảng DB), DOCX ingestion 2 luồng, đồ họa BBT/2D/TikZ, và xuất PDF/TEX/DOCX/XLSX/CSV.
- **Tái cấu trúc Modular & Layered (Chặng 0 → Chặng 7 — [phase_refactor.md](phase_refactor.md)):** Kiến trúc 3 tầng 1 chiều (`core/db/models/schemas` ← `services` ← `routes/workers`, Frontend `pages/` độc lập 0 import chéo).
- **Tích hợp OCR Service (PDF Scan & Ảnh Đề Toán 300-DPI):**
  - `docker-compose.yml`: Bổ sung `ocr-service` (CPU threads + Pix2Text/VieSVTR/Tesseract/RapidOCR + 300-DPI cropper, internal network).
  - Backend: `app/schemas/ocr.py`, `app/services/ocr/{service.py,markdown_importer.py}`, `app/routes/ocr.py` (`/api/ocr/*` + `commit-import` tạo `ImportJob` `mode="ocr_markdown"` kèm ảnh khử trùng lặp SHA-256).
  - Frontend: `pages/OcrWorkbenchPage/` (`OcrWorkbenchPage.tsx`, `RegionCropCanvas.tsx` kéo chọn vùng cắt hình 300-DPI / OCR công thức / OCR văn bản + Markdown/KaTeX preview + CTA Staging Review), tích hợp liên kết trực tiếp từ `ImportUploadPage`.
- **Phase 3 (Blueprints CRUD, Matrix Auto-Generator, Shuffler Multi-Variant, Near-Duplicate Detection):**
  - Migration `0003_phase3_phase4_core` (`exam_variants`, `question_templates`, `ai_provider_configs`, `questions.{source_template_id, embedding_json}`, `import_items.duplicate_candidates_json`; tổng **`22` bảng DB**).
  - Backend: `app/services/dedup/service.py` + `routes/dedup.py` (Tier 1 offline `pg_trgm` + normalized LaTeX `#NUM` shingle + Tier 2 cosine embedding), `routes/blueprints.py` CRUD (bảo vệ `is_system=True`), `services/exams/{generator.py, shuffler.py}` (sinh theo ma trận có báo cáo `deficits`, hoán đổi 1-click, trộn nhiều mã đề `101..104` tôn trọng khóa vị trí/khóa đảo ý), và xuất `bundle_zip` qua `services/exports/runner.py`.
  - Frontend: `pages/BlueprintsPage/`, nâng cấp `ExamsPage` (`MatrixGeneratorModal.tsx`), `ExamDetailPage` (`ExamVariantsPanel.tsx`, nút 1-click Đổi câu, kiểm tra trùng câu trong đề), `ExportModal` hỗ trợ `variant` & `exam_variants_bundle` (`bundle_zip`), `ImportStagingPage` hiển thị cảnh báo nghi trùng lặp.
- **Phase 4 (Declarative SymPy Template Engine & BYOK Multi-Provider AI):**
  - Backend: `app/services/templates/{sandbox.py, service.py}` + `routes/templates.py` (Sandbox `python -I` subprocess + AST whitelist chặt chẽ, thư viện thống kê ghép nhóm `grouped_mean`/`grouped_variance`/`grouped_std`/`grouped_quartile`/`grouped_iqr` + hình học Oxyz + `round_vn`/`to_latex`); `app/services/ai/{providers.py, service.py}` + `routes/ai.py` (adapter Gemini, OpenAI, Anthropic, OpenAI-compatible/Ollama, mã hóa khóa Fernet & mask, tắt AI chạy đủ tính năng lõi, 5 luồng AI xuất câu hỏi `draft` có QA validation + tạo vector embedding).
  - Frontend: `pages/TemplatesPage/` (kèm 2 mẫu khởi tạo 1-click Thống kê ghép nhóm & Oxyz, chạy thử Sandbox KaTeX, sinh hàng loạt vào kho), `pages/AiSettingsPage/`, nâng cấp `ImportStagingPage` (AI gợi ý gắn nhãn) & `QuestionEditorPage` (Kiểm tra trùng lặp, AI tự giải, AI sinh biến thể, AI tạo nháp Template).
- **QA Audit, Kiểm thử & Live Smoke Test (2026-12-08):**
  - Backend: `ruff check` (`0` lỗi), `ruff format --check` (`163` files sạch), AST DAG check (`137` files: `0` vi phạm tầng, `0` chu trình), `pytest backend/tests -v`: **`64 passed`** (gồm `test_ocr_integration.py` 4/4, `test_phase3_engine.py` 2/2, `test_sympy_sandbox.py` 5/5, `test_ai_providers_and_pipelines.py` 2/2 + 51 test nền).
  - Frontend: `pnpm exec tsc -b --noEmit` (`0` lỗi), `pnpm lint` (`0` lỗi), `pnpm vitest run`: **`8 files / 24 passed`**, `pnpm build` (`1726` modules sạch), kiểm tra `0` cross-page import.
  - Live HTTP E2E Smoke Test (`uvicorn :8019` nối `qbank-dev-pg` + `qbank-ocr-service :8090`): pass `GET /api/health`, `GET /api/ocr/health` (`available: true`), `GET /api/blueprints`, `POST /api/dedup/check`, `POST /api/templates/preview-draft` (SymPy), `GET /api/ai/status`.

- **Nâng cấp Giao diện Low-Tech UX, Trang Hướng dẫn & Trợ lý Viết LaTeX ([UI_GUIDE_LATEX_PLAN.md](UI_GUIDE_LATEX_PLAN.md)):**
  - Nền tảng giao diện (`index.html`, `index.css`): Font `Be Vietnam Pro` + `JetBrains Mono`, bộ UI primitives dùng chung (`components/ui/{PageHeader,EmptyState,StepProgress}`).
  - Điều hướng & 3 trang mới: `AppLayout.tsx` phân nhóm 4 cụm + mobile drawer + topbar thao tác nhanh; `HomePage` (`/`), `UserGuidePage` (`/guide` — tìm kiếm tức thì, sơ đồ 4 bước, 5 tab quy trình, bảng công thức chép 1 chạm, 8 FAQ), `LatexStudioPage` (`/latex` — soạn công thức trực quan & chuyển thẳng sang `/questions/new`).
  - Trợ lý LaTeX (`components/math/`): `latexCatalog.ts` (8 nhóm ký hiệu Toán THPT, tự nhận diện trong/ngoài `$...$`, chẩn đoán lỗi tiếng Việt, tự sửa 1 chạm), `LatexComposerPanel` (bảng ký hiệu KaTeX + 4 trình dựng form cho Phân số, Tích phân/Giới hạn, Hệ PT `\begin{cases}`, Oxyz), `LatexComposerModal`, `MathRichTextArea` — đã tích hợp vào `QuestionEditorPage`, `BlockListEditor`, `StagingQuickEditModal`, `OcrWorkbenchPage`; thu gọn vùng JSON nâng cao trên `BlueprintsPage` & `TemplatesPage`.
  - Kiểm thử Frontend sau hoàn thiện: `tsc -b --noEmit` (`0` lỗi), `eslint .` (`0` lỗi), `vitest run` (**`11 files / 34 passed`**), `vite build` (`1741` modules sạch), **`0`** vi phạm cross-page / `components -> pages`.
- **Kéo thả Block nội dung câu hỏi (`@dnd-kit` trong `QuestionEditorPage`):**
  - Nâng cấp `BlockListEditor.tsx` + `blockOrder.ts` dùng `@dnd-kit/core`, `@dnd-kit/sortable`, `@dnd-kit/utilities` (hỗ trợ kéo thả bằng tay cầm `⋮⋮`, bàn phím, cảm ứng và nút `↑` / `↓` 1 chạm cho Đề bài & Lời giải).
  - Kiểm thử sau cập nhật: `tsc -b --noEmit` (`0` lỗi), `eslint .` (`0` lỗi), `vitest run` (**`12 files / 36 passed`** gồm `BlockListEditor.test.tsx`), `vite build` (`1746` modules), `0` vi phạm phân tầng.
- **Tinh chỉnh UX Low-Tech sau kiểm thử vai trò Giáo viên Toán:**
  - `latexCatalog.ts` & `LatexComposerPanel.tsx`: đặt con trỏ sau dấu `$` / `$$` đóng khi chèn từ form nhanh (`placeCursorAfterClosing`), cảnh báo khi quên bọc `$...$` (`unwrapped_math`), `autoFixCommonLatex` tự đóng `$` lẻ ở cuối & bọc toán tử `<=`/`>=`/`!=`/`->`/`+-`, làm rõ nút tab đang bật.
  - Việt hóa sạch nhãn kỹ thuật (`ContentBlock[]`, `blueprint`, `Staging Review`, `Seed`, `Sandbox`) trên `QuestionEditorPage`, `ImportUploadPage`, `TemplatesPage`, `ExportsPage` (`ToolchainStatusBar` thu gọn chi tiết kỹ thuật theo mặc định); bổ sung từ khóa `"trộn đề"` ở `UserGuidePage/guideData.ts`; thêm nút lối tắt `Trộn mã đề` trên `ExamsPage` và giữ gọn 2 nút Hero trên `HomePage`.

- **Sửa lỗi trắng màn hình trang duyệt OCR (`/imports/:jobId`) & Toolchain Docker GHCR (2026-12-09):**
  - `ImportStagingPage.tsx`, `QuestionEditorPage.tsx` & `api/types/dedup.ts`: Xử lý an toàn ứng viên trùng lặp nội bộ lô (`source: "batch"`, `question_id: null`, `peer_label`) không gọi `.slice()` trên `null`; bổ sung `ErrorBoundary.tsx` bọc `<Routes>` ở `App.tsx`; thêm test hồi quy `ImportStagingPage.test.tsx`.
  - `docker-compose.ghcr.yml`: Cho service `backend` dùng chung image `worker:latest` (đã có đủ `xelatex`, `dvisvgm`, `pandoc`, `rsvg-convert`) để `ToolchainStatusBar` trên `/exports` và preview TikZ hoạt động đồng bộ khi self-host.
  - Kiểm thử Frontend: `tsc -b --noEmit` (`0` lỗi), `eslint .` (`0` lỗi), `vitest run` (**`13 files / 38 passed`**), `vite build` (`1747` modules), `0` vi phạm phân tầng.

## Decisions & Gotchas
- **Frontend CLI (`pnpm` 9.15.9 & `tsconfig`):** Luôn chạy `cd frontend && pnpm vitest run` (không dùng `pnpm -C`/`pnpm --dir`) và `pnpm exec tsc -b --noEmit`.
- **Database Schema (`0003_phase3_phase4_core`):** Hệ thống hiện có **`22` bảng**; không chỉnh sửa các migration đã phát hành (`0001`, `0002`, `0003`).
- **Git Ownership:** Mã nguồn thuộc user `phuoc`; **tuyệt đối không** `git commit` bằng `root`.

## Next Step (Cho User / Production)
1. Chuyển sang user `phuoc`, kiểm tra `git status` và commit + push mốc hoàn thành Phase 1–4 & tích hợp OCR lên `origin/main`.
2. Trên môi trường production có Docker Compose đầy đủ, chạy `docker compose up -d --build` (đã cấu hình sẵn cả `ocr-service`).
