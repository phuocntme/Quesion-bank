# Tiến độ bàn giao — Question Bank

> Cập nhật: 2026-12-05 (cuối phiên) · Môi trường: Ubuntu host + `qbank-dev-pg` (`127.0.0.1:5432`) + `qbank-dev-tex` (`--network none`).

## Done
- **Phase 1 — Vá lỗi & kiểm chứng lại:**
  - Backend: bắt `CookieError` (`app/core/security.py`), whitelist `/media/*` chặn `.docx` + header `nosniff`/SVG CSP (`app/api/routers/media.py`), sanitize SVG nhúng DOCX (`app/workers/import_tasks.py`), `validate_payload_for_type` trả `422` (`app/schemas/payloads.py`), guard `409` + bảo toàn cảnh báo OLE/OMML/SVG & `answer_conflict` trên Staging (`app/api/routers/imports.py`), escape `%`/`_`/`\` & clear `null` (`app/api/routers/questions.py`), `POST /api/tags` trả `200`/`201` (`app/api/routers/tags.py`), sửa `_has_unbalanced_latex` (`\$` vs `\\$`) + `validate_exam_section_points` (`app/services/ingestion/qa_validator.py`), thêm `__init__.py` cho `app/db` và `app/services`.
  - Frontend: `<Route path="*">` (`App.tsx`), nhãn Tiếng Việt (`utils/labels.ts`), polling fallback SSE qua `useJobRecord` (`ImportUploadPage.tsx`), `useCreateTag` (`api/hooks.ts`), bảo toàn block phụ + Tag UI + `code` + `qa_warnings` (`QuestionEditorPage.tsx`), mở rộng *Sửa nhanh* Staging (`ImportStagingPage.tsx`), debounce + confirm lưu trữ (`QuestionsPage.tsx`), hỗ trợ `\(...\)` & `\[...\]` (`MathText.tsx`).
- **Tài liệu & Git hygiene:** Tạo `docs/PHASE2_PLAN.md` (Cách C); cập nhật `.gitignore` (thêm `*.tsbuildinfo`, `example-data/`).
- **Phase 2 — Đồ họa Vector & Bộ xuất bản (WS0–WS5, Cách C):**
  - **WS0:** `backend/Dockerfile.worker` 2-stage (`tex-toolchain` + `worker`), dựng container `qbank-dev-tex` (`XeTeX 2025`, `dvisvgm 3.4.4`, `pandoc 3.1.11.1`, `rsvg-convert 2.60.0`), viết `app/services/export/{toolchain,font_map,latex_escape,models}.py`, cài `openpyxl==3.1.5` & `latex2mathml==3.81.1`.
  - **WS1:** Migration `0002_phase2_publishing` (7 bảng `branding_profiles`, `exams`, `exam_sections`, `exam_items`, `exam_collections`, `exam_collection_items`, `export_jobs` + index `uq_assets_svg_sha256` + seed `BrandingProfile` mặc định) và ORM/schemas tương ứng.
  - **WS2:** Backend `app/services/figures/{expr_parser,variation_table,function_plot_2d,tikz_templates,tikz_compiler,svg_rasterizer}.py`; Frontend `safeMathExpr.ts`, `VariationTable{View,Builder}`, `FunctionPlot2D{View,Builder}`, `TikZEditorModal`, `GroupedStatsTableEditor`, `show_cumulative` (`GroupedStatsTableView`), `alignments` (`GenericTableView`), tích hợp vào `QuestionEditorPage.tsx`.
  - **WS3:** `latex_builder.py` + `xelatex_runner.py` (`fontspec`, `minipage` `\qbankimmini`, `\settowidth` `\qbankmcq`, `full_solution` + `bw_mode`, Booklet 2-pass `\tableofcontents`, `tex_zip`).
  - **WS4:** `omml_writer.py` (batch `pandoc` + fallback `latex2mathml` → `lxml`), `docx_exporter.py` (PNG 300 DPI), `spreadsheet_exporter.py` (`.xlsx` + `.csv` UTF-8 BOM: `general`/`azota`/`zipgrade`/`qm`).
  - **WS5:** 5 router (`assets`, `branding`, `exams` gồm `from-import`, `collections`, `exports` gồm `/api/exports/{id}/download`), `app/workers/export_tasks.py` + SSE, `ExportModal`, nút tạo nhanh đề từ Staging, 6 trang UI mới (`ExamsPage`, `ExamDetailPage`, `CollectionsPage`, `CollectionDetailPage`, `BrandingPage`, `ExportsPage`), cập nhật `AppLayout.tsx` & `App.tsx`.
- **Kiểm thử đã pass sau chỉnh sửa cuối:**
  - Backend: `ruff check` & `ruff format --check` (`107` file sạch); `pytest backend/tests -v` **`51 passed` (`21.36s`, `0` skipped)**.
  - Frontend: `vitest` **`15 passed`** (`5` file); `eslint` `0`; `tsc -b --noEmit` `0`; `vite build` `1.677` module.
  - Live HTTP/SSE E2E: `toolchain-status` OK; TikZ 3D `pyramid_sabcd` SVG `6.275` B; 5 đề (105 câu) PDF Booklet `1.754.180` B (`/media/*` trả `404`); Đề 1 DOCX `322.325` B (`343` `<m:oMath>`); CSV Azota BOM `710` B. Đã dọn `uvicorn`, `data/media`, `/tmp/qbank-work` và dữ liệu smoke test.

## In Progress / Left Off
- **`.env` (gốc repo):** Chưa ghi 5 biến Cách C (do timeout hộp xác nhận đọc `.env` ở Wave 1): `TEX_EXECUTION_MODE=docker_exec`, `TEX_DOCKER_CONTAINER=qbank-dev-tex`, `RSVG_CONVERT_BIN=rsvg-convert`, `TEX_TIKZ_TIMEOUT_SEC=30`, `TEX_PDF_TIMEOUT_SEC=120`.
- **Git & tài liệu bàn giao:** Đã commit & push mốc Phase 1 + Phase 2 lên `origin/main` (`2c920a4`); chỉ còn tệp `docs/PROGRESS.md` mới tạo chưa commit/push.
- **Đóng gói full `docker compose up -d --build`:** Tạm hoãn theo yêu cầu đến khi hoàn thiện.

## Decisions & Gotchas
- **Python `venv` + `pip`:** Dùng `backend/.venv` thay `uv` ở cả host và Dockerfile.
- **Cách C (`qbank-dev-tex`) trên Debian Trixie:** Phải cài tường minh gói `dvisvgm` (không đi kèm `texlive-binaries`) và `librsvg2-bin`; dùng `fonts-linuxlibertine` (`Linux Libertine O`) và `NewComputerModern10` (không phải `NewCM10-Regular`).
- **`docker exec` timeout:** Bọc `timeout --kill-after=3` bên trong container (`app/services/export/toolchain.py:122-125`) và bắt exit code `124`/`137` để không bỏ sót `xelatex` chạy ngầm.
- **XeLaTeX & `pgfplots`:** Cấm `vietnam`/`fontenc[T5]`/`wrapfig`; không bọc nội dung nhiều đoạn bằng `\textit{...}`/`\textbf{...}`/`\textcolor{...}{...}` (dùng `{\itshape ...}` / `{\color{...} ...}`); đặt `trig format=rad` để khớp SVG.
- **DOCX OMML & Bảo mật:** Batch `pandoc` (chunk 400 + sentinel) và `copy.deepcopy` `<m:oMath>` trước khi append; không dùng XSLT Microsoft; file xuất tải qua `/api/exports/{id}/download`, giữ `/media/*` chỉ cho ảnh/SVG; `safeMathExpr.ts` dùng `Map` (tránh `in` khớp `Object.prototype.constructor`).
- **Frontend & Host:** Luôn dùng `pnpm -C frontend ...` và `tsc -b --noEmit` (`tsconfig.json` gốc dùng project references); sandbox thiếu `/usr/bin/bash`; agent chạy bằng `root` còn repo thuộc `phuoc` (tránh `git commit` bằng `root`).
- **Dev DB:** `test_integration_api.py` (Phase 1) để lại `assets=61`, `job_records=12` trong `qbank-dev-pg` (vô hại ở môi trường dev).

## Next Session Top 3 Tasks
1. **Bổ sung 5 biến `TEX_*` vào `.env` & test UI thực tế:** Chạy `uvicorn` (`:8000`) + `pnpm -C frontend dev` (`:5173`), kiểm tra trực quan vẽ BBT/2D/TikZ, `from-import`, và mở thử PDF/DOCX/CSV xuất ra trên Word/PDF viewer.
2. **Chốt commit bàn giao:** Commit & push `docs/PROGRESS.md` lên `origin/main` (nếu chưa chạy cuối phiên hôm nay).
3. **Lập `docs/PHASE3_PLAN.md` & triển khai Giai đoạn 3:** Sinh đề tự động theo ma trận `ExamBlueprint`, trộn nhiều mã đề `exam_variants` (seed tái lập + khóa vị trí), cảnh báo gần-trùng tầng 1 (`pg_trgm` + LaTeX shingle).
