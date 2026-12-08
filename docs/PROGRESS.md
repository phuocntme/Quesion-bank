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

## Decisions & Gotchas
- **Frontend CLI (`pnpm` 9.15.9 & `tsconfig`):** Luôn chạy `cd frontend && pnpm vitest run` (không dùng `pnpm -C`/`pnpm --dir`) và `pnpm exec tsc -b --noEmit`.
- **Database Schema (`0003_phase3_phase4_core`):** Hệ thống hiện có **`22` bảng**; không chỉnh sửa các migration đã phát hành (`0001`, `0002`, `0003`).
- **Git Ownership:** Mã nguồn thuộc user `phuoc`; **tuyệt đối không** `git commit` bằng `root`.

## Next Step (Cho User / Production)
1. Chuyển sang user `phuoc`, kiểm tra `git status` và commit + push mốc hoàn thành Phase 1–4 & tích hợp OCR lên `origin/main`.
2. Trên môi trường production có Docker Compose đầy đủ, chạy `docker compose up -d --build` (đã cấu hình sẵn cả `ocr-service`).
