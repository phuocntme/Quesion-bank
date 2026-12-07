# Kế hoạch Tái cấu trúc Kiến trúc Module hóa & Phân tầng (`docs/phase_refactor.md`)

> **Tham chiếu:** [SPEC.md](SPEC.md) (v1.2) · [GEMINI.md](../GEMINI.md) · [PHASE1_PLAN.md](PHASE1_PLAN.md) · [PHASE2_PLAN.md](PHASE2_PLAN.md)  
> **Nguyên tắc tối thượng:** Chỉ chuyển đổi kiến trúc theo từng chặng có kiểm chứng tự động — **bảo toàn 100% hành vi hiện tại**, **0 phụ thuộc vòng**, kiểm tra & sửa bug dứt điểm ở **Chặng 6**, và xuất bản bản đồ tra cứu hàm/luồng [ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md) ở **Chặng 7**.  
> **Môi trường dev hiện tại (Cách C):** `backend/.venv` + `qbank-dev-pg` (`127.0.0.1:5432`) + `qbank-dev-tex` (`docker_exec`), `frontend` chạy `pnpm -C frontend ...`.

---

## 1. Mục tiêu & Tiêu chí nghiệm thu (Exit Criteria)

1. **Kiến trúc Module hóa & Phân tầng rõ ràng (Modular & Layered Architecture):**
   - **Backend (`backend/app/`):**
     - `routes/` & `workers/`: Chỉ làm lớp điều phối mỏng — validate request/payload, lấy dependency (`db`, `storage`, `settings`), gọi & ghép các hàm từ `services/<feature>/`, trả về response/DTO. Không chứa truy vấn SQLAlchemy trực tiếp hay logic nghiệp vụ.
     - `services/<feature>/`: Mỗi module chức năng độc lập làm đúng một nhiệm vụ nghiệp vụ; không import `fastapi` hoặc `HTTPException`; dùng exception miền từ `core/exceptions.py`.
     - `core/`, `db/`, `models/`, `schemas/`: Lớp nền tảng thuần (không import ngược lên `services/`, `routes/`, hay `workers/`).
   - **Frontend (`frontend/src/`):**
     - `pages/<PageName>/`: Tổ chức theo từng trang kèm subcomponent/helper nội bộ trang và `index.ts`.
     - `api/hooks/` & `api/types/`: Tách file `hooks.ts` (690 dòng) và `types.ts` (502 dòng) theo nhóm miền chức năng, giữ barrel `index.ts`.
     - `components/`: Chỉ chứa các thành phần dùng chung giữa nhiều trang.
2. **Bảo toàn 100% hành vi & Hợp đồng triển khai:**
   - Diff OpenAPI `/openapi.json` trước và sau tái cấu trúc **khớp 100%** (path, HTTP method, request/response schema, status code).
   - Giữ nguyên entrypoint `app.main:app` ([Dockerfile](../backend/Dockerfile)), `app.workers.settings:WorkerSettings` ([Dockerfile.worker](../backend/Dockerfile.worker)), `alembic/env.py` (`from app.models import *`), và toàn bộ 20 bảng DB hiện tại.
   - Giữ nguyên toàn bộ bất biến miền & bảo mật trong [GEMINI.md](../GEMINI.md) (CV 7991 tách khỏi schema `questions`, `APP_ACCESS_KEY` 3 chế độ, `/media/*` chỉ phục vụ ảnh/SVG, `/api/exports/{id}/download` có header bảo vệ, sanitize SVG, lọc macro `XeLaTeX`, không XSLT độc quyền Microsoft).
3. **0 phụ thuộc vòng & 0 vi phạm ranh giới tầng:** Được kiểm chứng tự động bằng script phân tích AST Python và `tsc -b --noEmit` / `eslint`.
4. **Kiểm tra đánh giá Bug & Bản đồ tra cứu sau cùng:**
   - Hoàn thành trọn vẹn **Chặng 6 (Bug Audit & Sửa lỗi)** với mọi kiểm thử pass 100%.
   - Lập **[docs/ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md)** ở **Chặng 7** sau khi code đã ổn định hoàn toàn để tra cứu nhanh mọi luồng, hàm, core khi bảo trì.

---

## 2. Chẩn đoán hiện trạng

Qua kiểm toán toàn bộ mã nguồn `backend/app`, `backend/tests`, `backend/alembic` và `frontend/src`:

1. **4 điểm phụ thuộc chéo / phụ thuộc vòng & ngược tầng trong Backend:**
   - **Router ↔ Router:** `backend/app/api/routers/imports.py` (dòng 25–26) import trực tiếp `_make_snapshot`, `_replace_links` từ `routers/questions.py` và `slugify_tag` từ `routers/tags.py`, đồng thời phải lazy-import `_hydrate_questions` bên trong hàm (dòng 439, 449) để tránh circular import.
   - **Core ↔ Workers:** `backend/app/core/tasks.py` (dòng 16–17) import `workers/export_tasks.py` & `workers/import_tasks.py`, trong khi cả 2 file worker đều import từ `core/*`.
   - **Services `figures` ↔ `export`:** `services/export/{latex_builder,docx_exporter,xelatex_runner}.py` import `services/figures/*`, nhưng `services/figures/tikz_compiler.py` (dòng 9–10) và `services/figures/svg_rasterizer.py` (dòng 6) lại import ngược `toolchain.py` & `font_map.py` từ `services/export/`. Ngược lại `services/export/xelatex_runner.py` (dòng 9) cũng import `extract_latex_error` từ `services/figures/tikz_compiler.py`.
   - **Schema → Service (ngược tầng):** `backend/app/schemas/branding.py` (dòng 11) import `validate_font_key` từ `services/export/font_map.py`.
2. **Nghiệp vụ trộn lẫn trong Router & Worker:**
   - 14 router trong `backend/app/api/routers/` đang trực tiếp thực hiện truy vấn ORM, hydrate DTO, versioning, kiểm tra vòng lặp cây taxonomy, SHA-256 dedup: `questions.py` (535 dòng), `imports.py` (512 dòng), `exams.py` (478 dòng), `assets.py` (464 dòng), `collections.py` (219 dòng), `exports.py` (203 dòng), `media.py` (202 dòng), `taxonomy.py` (166 dòng), `branding.py` (161 dòng).
   - `workers/import_tasks.py` (370 dòng) & `workers/export_tasks.py` (645 dòng) chứa toàn bộ pipeline thay vì ủy quyền xuống `services/`.
3. **Trùng lặp logic & lẫn DTO:**
   - Escaping `LIKE` (`_escape_like`) lặp lại ở 3 router (`questions.py`, `exams.py`, `collections.py`).
   - Quét/ghi đè `asset_id`/`url` cho `figure_ref` lặp lại ở `routers/questions.py`, `workers/import_tasks.py`, `workers/export_tasks.py`.
   - Upsert SHA-256 cho ảnh/SVG lặp lại ở `routers/media.py`, `routers/assets.py`, `workers/import_tasks.py`.
   - Schema `ExportLogOut` bị khai báo ngay trong `routers/exports.py` (dòng 31–35) thay vì nằm trong `schemas/exports.py`.
4. **Frontend phình to theo file đơn:**
   - `QuestionEditorPage.tsx` (1.418 dòng), `ExamDetailPage.tsx` (926 dòng), `ImportStagingPage.tsx` (762 dòng), `BrandingPage.tsx` (673 dòng), `CollectionDetailPage.tsx` (440 dòng), `ExamsPage.tsx` (403 dòng) đang gộp toàn bộ modal, subcomponent, helper vào chung 1 file trang.
   - `frontend/src/api/hooks.ts` (690 dòng) & `frontend/src/api/types.ts` (502 dòng) gom tất cả 11 tính năng vào 2 file khổng lồ.

---

## 3. Sơ đồ kiến trúc mục tiêu, Cây thư mục & Bảng ánh xạ

### 3.1. Sơ đồ phụ thuộc 1 chiều (DAG — 0 vòng lặp)

```mermaid
flowchart TD
  subgraph Delivery["Lớp điều phối (Entrypoints)"]
    Main["app/main.py"]
    Routes["app/routes/* (FastAPI thin controllers)"]
    Workers["app/workers/* (ARQ thin wrappers)"]
  end

  subgraph Services["Lớp nghiệp vụ (app/services/<feature>)"]
    SvcJobs["jobs (service, dispatcher)"]
    SvcImports["imports (service, runner)"]
    SvcExports["exports (service, runner, PDF/DOCX/XLSX)"]
    SvcQuestions["questions"]
    SvcExams["exams / collections"]
    SvcAssets["assets (media_service, vector_service)"]
    SvcMeta["taxonomy / tags / blueprints / branding / access / health"]
    SvcIngestion["ingestion (pure DOCX/OMML/QA)"]
    SvcFigures["figures (pure SVG/TikZ/plot)"]
    SvcCommon["common (blocks, queries)"]
  end

  subgraph Foundation["Lớp nền tảng (Data & Infra)"]
    Schemas["app/schemas/*"]
    Models["app/models/* & app/db/*"]
    Core["app/core/* (config, exceptions, fonts, security, storage, toolchain)"]
  end

  Main --> Routes
  Routes --> Services
  Workers --> SvcImports
  Workers --> SvcExports

  SvcImports --> SvcIngestion
  SvcImports --> SvcQuestions
  SvcImports --> SvcTags["tags"]
  SvcImports --> SvcAssets
  SvcImports --> SvcBlueprints["blueprints"]
  SvcImports --> SvcJobs
  SvcImports --> SvcCommon

  SvcExports --> SvcFigures
  SvcExports --> SvcJobs
  SvcExports --> SvcCommon

  SvcAssets --> SvcFigures
  SvcQuestions --> SvcIngestion
  SvcQuestions --> SvcBlueprints
  SvcQuestions --> SvcCommon
  SvcExams --> SvcCommon
  SvcCollections["collections"] --> SvcCommon

  Services --> Foundation
  Schemas --> Core
```

> **Quy tắc bất di bất dịch:**
> - `routes/*` **không** import `routes/*` khác và **không** query DB trực tiếp.
> - `services/*` **không** import `fastapi` hoặc `routes/*` hay `workers/*`.
> - `core/`, `db/`, `models/`, `schemas/` **không** import `services/`, `routes/`, hay `workers/`.

### 3.2. Cây thư mục mới — Backend (`backend/app/`)

```text
backend/app/
├── __init__.py
├── main.py                         # App factory create_app(), middleware, exception handlers, register_routes
├── core/                           # Hạ tầng thuần (0 phụ thuộc lên services/routes/workers)
│   ├── __init__.py
│   ├── config.py
│   ├── exceptions.py               # [MỚI] AppError, NotFoundError, BadRequestError, ConflictError, UnprocessableError, UnauthorizedError + handlers
│   ├── fonts.py                    # [DI CHUYỂN] Từ services/export/font_map.py
│   ├── security.py
│   ├── storage.py
│   └── toolchain.py                # [DI CHUYỂN] Từ services/export/toolchain.py (+ extract_latex_error từ tikz_compiler.py)
├── db/                             # Giữ nguyên (base.py, session.py)
├── models/                         # Giữ nguyên 12 file model (tương thích 100% Alembic)
├── schemas/                        # Giữ nguyên 13 file schema (+ ExportLogOut vào exports.py)
├── routes/                         # [MỚI] Thay thế api/routers/ — lớp điều phối HTTP mỏng
│   ├── __init__.py                 # register_routes(app) giữ nguyên thứ tự ưu tiên route
│   ├── deps.py                     # [DI CHUYỂN] Từ api/deps.py
│   ├── access.py
│   ├── assets.py
│   ├── blueprints.py
│   ├── branding.py
│   ├── collections.py
│   ├── exams.py
│   ├── exports.py
│   ├── health.py
│   ├── imports.py
│   ├── jobs.py
│   ├── media.py
│   ├── questions.py
│   ├── tags.py
│   └── taxonomy.py
├── services/                       # Lớp xử lý nghiệp vụ theo từng module chức năng
│   ├── __init__.py
│   ├── common/                     # [MỚI] Helper dùng chung giữa các service
│   │   ├── __init__.py
│   │   ├── blocks.py               # extract/collect/rewrite/inject figure_ref trong blocks & payload
│   │   └── queries.py              # escape_like
│   ├── access/
│   │   ├── __init__.py
│   │   └── service.py
│   ├── assets/
│   │   ├── __init__.py
│   │   ├── media_service.py        # Serve media validation, upload raster/SVG, SHA-256 upsert
│   │   └── vector_service.py       # CRUD vector asset, TikZ cache & preview
│   ├── blueprints/
│   │   ├── __init__.py
│   │   └── service.py
│   ├── branding/
│   │   ├── __init__.py
│   │   └── service.py
│   ├── collections/
│   │   ├── __init__.py
│   │   └── service.py
│   ├── exams/
│   │   ├── __init__.py
│   │   └── service.py
│   ├── exports/                    # [ĐỔI TÊN + MỞ RỘNG] Từ services/export/
│   │   ├── __init__.py
│   │   ├── service.py              # [MỚI] start_export, list/get/log, download resolution, toolchain status
│   │   ├── runner.py               # [DI CHUYỂN] Pipeline từ workers/export_tasks.py
│   │   ├── models.py
│   │   ├── latex_escape.py
│   │   ├── latex_builder.py
│   │   ├── xelatex_runner.py
│   │   ├── omml_writer.py
│   │   ├── docx_exporter.py
│   │   └── spreadsheet_exporter.py
│   ├── figures/                    # Giữ nguyên 6 engine thuần vector
│   │   ├── __init__.py
│   │   ├── expr_parser.py
│   │   ├── function_plot_2d.py
│   │   ├── svg_rasterizer.py
│   │   ├── tikz_compiler.py
│   │   ├── tikz_templates.py
│   │   └── variation_table.py
│   ├── health/
│   │   ├── __init__.py
│   │   └── service.py
│   ├── imports/
│   │   ├── __init__.py
│   │   ├── service.py              # Start DOCX import, list/get/update staging, approve/reject/approve-clean
│   │   └── runner.py               # [DI CHUYỂN] Pipeline từ workers/import_tasks.py
│   ├── ingestion/                  # Giữ nguyên 6 engine pure-Python DOCX/OMML/QA
│   │   ├── __init__.py
│   │   ├── docx_reader.py
│   │   ├── matcher.py
│   │   ├── omml_to_latex.py
│   │   ├── qa_validator.py
│   │   ├── segmenter.py
│   │   └── table_classifier.py
│   ├── jobs/
│   │   ├── __init__.py
│   │   ├── dispatcher.py           # [DI CHUYỂN] Từ core/tasks.py
│   │   └── service.py              # get_job, update_job_progress, stream_job_progress_events
│   ├── questions/
│   │   ├── __init__.py
│   │   └── service.py
│   ├── tags/
│   │   ├── __init__.py
│   │   └── service.py
│   └── taxonomy/
│       ├── __init__.py
│       └── service.py
└── workers/                        # Wrapper ARQ mỏng
    ├── __init__.py
    ├── settings.py                 # Giữ nguyên WorkerSettings
    ├── import_tasks.py             # Chỉ gọi services.imports.runner.run_docx_import_job
    └── export_tasks.py             # Chỉ gọi services.exports.runner.run_export_job
```

### 3.3. Cây thư mục mới — Frontend (`frontend/src/`)

```text
frontend/src/
├── main.tsx
├── App.tsx                         # Import từng trang từ ./pages/<PageName>
├── index.css
├── api/
│   ├── client.ts
│   ├── hooks/                      # [TÁCH] Từ api/hooks.ts (690 dòng)
│   │   ├── index.ts                # Barrel re-export toàn bộ hooks
│   │   ├── access.ts
│   │   ├── assets.ts
│   │   ├── branding.ts
│   │   ├── collections.ts
│   │   ├── exams.ts
│   │   ├── exports.ts
│   │   ├── imports.ts
│   │   ├── jobs.ts
│   │   ├── questions.ts
│   │   └── taxonomy.ts
│   └── types/                      # [TÁCH] Từ api/types.ts (502 dòng)
│       ├── index.ts                # Barrel re-export toàn bộ types
│       ├── common.ts
│       ├── figures.ts
│       ├── imports.ts
│       ├── publishing.ts
│       └── questions.ts
├── components/                     # Thành phần dùng chung nhiều trang
│   ├── access/
│   │   └── AccessGateModal.tsx     # [DI CHUYỂN] Từ components/AccessGateModal.tsx
│   ├── export/ExportModal.tsx
│   ├── figures/                    # Giữ nguyên (kèm *.test.ts[x])
│   ├── layout/AppLayout.tsx
│   ├── math/                       # Giữ nguyên (kèm MathText.test.tsx)
│   ├── questions/QuestionCardView.tsx
│   └── tables/                     # Giữ nguyên (kèm GroupedStatsTableView.test.tsx)
├── pages/                          # Tổ chức theo từng trang (Page-based)
│   ├── BrandingPage/
│   │   ├── index.ts
│   │   ├── BrandingPage.tsx
│   │   ├── BrandingPreviewCard.tsx
│   │   └── formUtils.ts
│   ├── CollectionDetailPage/
│   │   ├── index.ts
│   │   └── CollectionDetailPage.tsx
│   ├── CollectionsPage/
│   │   ├── index.ts
│   │   └── CollectionsPage.tsx
│   ├── ExamDetailPage/
│   │   ├── index.ts
│   │   ├── ExamDetailPage.tsx
│   │   ├── ExamSectionItemRow.tsx
│   │   └── QuestionPickerModal.tsx
│   ├── ExamsPage/
│   │   ├── index.ts
│   │   └── ExamsPage.tsx
│   ├── ExportsPage/
│   │   ├── index.ts
│   │   ├── ExportsPage.tsx
│   │   └── ToolchainStatusBar.tsx
│   ├── ImportStagingPage/
│   │   ├── index.ts
│   │   ├── ImportStagingPage.tsx
│   │   ├── StagingQuickEditModal.tsx
│   │   └── helpers.ts
│   ├── ImportUploadPage/
│   │   ├── index.ts
│   │   └── ImportUploadPage.tsx
│   ├── QuestionEditorPage/
│   │   ├── index.ts
│   │   ├── QuestionEditorPage.tsx
│   │   ├── BlockListEditor.tsx
│   │   ├── VersionHistoryPanel.tsx
│   │   └── defaults.ts
│   ├── QuestionsPage/
│   │   ├── index.ts
│   │   └── QuestionsPage.tsx
│   └── TaxonomyPage/
│       ├── index.ts
│       ├── TaxonomyPage.tsx
│       └── TaxonomyBranch.tsx
├── test/setup.ts
└── utils/labels.ts
```

### 3.4. Bảng ánh xạ đầy đủ (File cũ → File mới)

#### Backend (`backend/`)
| File cũ | File mới / Hành động | Mô tả ngắn |
|---|---|---|
| `app/main.py` | `app/main.py` | Đăng ký `register_exception_handlers(app)` & `register_routes(app)` |
| `app/api/deps.py` | `app/routes/deps.py` | Giữ `DEFAULT_OWNER_ID`, `get_db`, `get_storage`, `get_app_settings` |
| `app/api/__init__.py`, `app/api/routers/__init__.py` | `app/routes/__init__.py` (xóa `app/api/`) | Giữ đúng thứ tự ưu tiên route |
| *(Mới)* | `app/core/exceptions.py` | Exception miền + mapping HTTP |
| `app/services/export/font_map.py` | `app/core/fonts.py` | Chuyển xuống `core/` để `schemas/` & `figures/` dùng sạch |
| `app/services/export/toolchain.py` | `app/core/toolchain.py` | Chuyển xuống `core/` kèm `extract_latex_error` |
| `app/core/tasks.py` | `app/services/jobs/dispatcher.py` (xóa `core/tasks.py`) | Cắt vòng lặp `core ↔ workers` |
| *(Mới)* | `app/services/common/{queries,blocks}.py` | `escape_like` & helper quét/inject/rewrite `figure_ref` |
| `app/api/routers/health.py` | `app/routes/health.py` + `app/services/health/service.py` | Tách DB ping |
| `app/api/routers/access.py` | `app/routes/access.py` + `app/services/access/service.py` | Tách verify & tạo token cookie |
| `app/api/routers/taxonomy.py` | `app/routes/taxonomy.py` + `app/services/taxonomy/service.py` | Tách `_build_tree`, cycle guard, cascade guard |
| `app/api/routers/tags.py` | `app/routes/tags.py` + `app/services/tags/service.py` | Tách `slugify_tag`, `ensure_tag_ids` |
| `app/api/routers/blueprints.py` | `app/routes/blueprints.py` + `app/services/blueprints/service.py` | Tách `load_validation_profile` dùng chung |
| `app/api/routers/branding.py` | `app/routes/branding.py` + `app/services/branding/service.py` | Tách atomic default switch & delete guard |
| `app/api/routers/media.py` | `app/routes/media.py` + `app/services/assets/media_service.py` | Tách serve validation, SVG sanitize, SHA-256 dedup |
| `app/api/routers/assets.py` | `app/routes/assets.py` + `app/services/assets/vector_service.py` | Tách vector CRUD & TikZ preview cache |
| `app/api/routers/questions.py` | `app/routes/questions.py` + `app/services/questions/service.py` | Tách hydrate, links, snapshot, search, restore |
| `app/api/routers/imports.py` | `app/routes/imports.py` + `app/services/imports/service.py` | Loại bỏ hoàn toàn import chéo giữa router |
| `app/api/routers/exams.py` | `app/routes/exams.py` + `app/services/exams/service.py` | Tách hydrate, structure replace, `from-import` |
| `app/api/routers/collections.py` | `app/routes/collections.py` + `app/services/collections/service.py` | Tách hydrate, verify refs, replace items |
| `app/api/routers/exports.py` | `app/routes/exports.py` + `app/services/exports/service.py` + `app/schemas/exports.py` | Đưa `ExportLogOut` về `schemas/exports.py` |
| `app/api/routers/jobs.py` | `app/routes/jobs.py` + `app/services/jobs/service.py` | Tách tra cứu job & luồng SSE |
| `app/services/export/*.py` | `app/services/exports/*.py` (xóa `services/export/`) | Thống nhất thư mục số nhiều `exports/` |
| `app/workers/import_tasks.py` | `app/services/imports/runner.py` + `app/workers/import_tasks.py` | Tách pipeline import; worker chỉ gọi wrapper |
| `app/workers/export_tasks.py` | `app/services/exports/runner.py` + `app/workers/export_tasks.py` | Tách pipeline export; worker chỉ gọi wrapper |
| `app/services/{figures,ingestion}/*` | Giữ nguyên vị trí | Đổi import `services.export.{font_map,toolchain}` → `core.{fonts,toolchain}` |
| `app/db/*`, `app/models/*`, `app/workers/settings.py` | Giữ nguyên | Không thay đổi đường dẫn |
| `tests/{export,figures,api}/*.py` | Giữ nguyên vị trí | Đổi import `app.services.export.*` → `app.services.exports.*` / `app.core.*` |

#### Frontend (`frontend/src/`)
| File cũ | File mới / Hành động | Mô tả ngắn |
|---|---|---|
| `api/types.ts` | `api/types/{index,common,questions,figures,imports,publishing}.ts` | Tách 502 dòng thành 5 file + barrel `index.ts` |
| `api/hooks.ts` | `api/hooks/{index,access,assets,branding,collections,exams,exports,imports,jobs,questions,taxonomy}.ts` | Tách 690 dòng thành 10 file + barrel `index.ts` |
| `components/AccessGateModal.tsx` | `components/access/AccessGateModal.tsx` | Nhóm theo thư mục `components/access/` |
| `pages/QuestionsPage.tsx` | `pages/QuestionsPage/{index.ts,QuestionsPage.tsx}` | — |
| `pages/QuestionEditorPage.tsx` | `pages/QuestionEditorPage/{index.ts,QuestionEditorPage.tsx,BlockListEditor.tsx,VersionHistoryPanel.tsx,defaults.ts}` | Tách trình soạn đa khối & lịch sử phiên bản |
| `pages/ImportUploadPage.tsx` | `pages/ImportUploadPage/{index.ts,ImportUploadPage.tsx}` | — |
| `pages/ImportStagingPage.tsx` | `pages/ImportStagingPage/{index.ts,ImportStagingPage.tsx,StagingQuickEditModal.tsx,helpers.ts}` | Tách modal sửa nhanh & helper |
| `pages/TaxonomyPage.tsx` | `pages/TaxonomyPage/{index.ts,TaxonomyPage.tsx,TaxonomyBranch.tsx}` | Tách component cây đệ quy |
| `pages/ExamsPage.tsx` | `pages/ExamsPage/{index.ts,ExamsPage.tsx}` | — |
| `pages/ExamDetailPage.tsx` | `pages/ExamDetailPage/{index.ts,ExamDetailPage.tsx,ExamSectionItemRow.tsx,QuestionPickerModal.tsx}` | Tách item row & modal chọn câu |
| `pages/CollectionsPage.tsx` | `pages/CollectionsPage/{index.ts,CollectionsPage.tsx}` | — |
| `pages/CollectionDetailPage.tsx` | `pages/CollectionDetailPage/{index.ts,CollectionDetailPage.tsx}` | — |
| `pages/BrandingPage.tsx` | `pages/BrandingPage/{index.ts,BrandingPage.tsx,BrandingPreviewCard.tsx,formUtils.ts}` | Tách preview card & form utils |
| `pages/ExportsPage.tsx` | `pages/ExportsPage/{index.ts,ExportsPage.tsx,ToolchainStatusBar.tsx}` | Tách thanh trạng thái công cụ TeX |
| `App.tsx` | `App.tsx` | Cập nhật import trang & `AccessGateModal` |
| `components/{export,figures,layout,math,questions,tables}/*`, `api/client.ts`, `utils/labels.ts` | Giữ nguyên vị trí | Cập nhật import `../../api/hooks` / `../../api/types` khi cần |

---

## 4. Hướng dẫn triển khai từng bước & Cách test từng hạng mục

> **Mẹo triển khai an toàn:** Thực hiện tuần tự từ **Chặng 0 → Chặng 7**. Kết thúc mỗi chặng phải chạy ngay cụm lệnh kiểm thử của chặng đó, xanh 100% mới chuyển sang chặng kế tiếp.

---

### Chặng 0 — Chụp mốc chuẩn (Pre-flight Baseline)

1. Kiểm tra 2 container nền đang chạy sạch (`qbank-dev-pg`, `qbank-dev-tex`):
   ```bash
   docker ps --filter name=qbank-dev
   ```
2. Chạy toàn bộ test trước khi động vào code:
   ```bash
   backend/.venv/bin/ruff check backend/app backend/tests
   backend/.venv/bin/ruff format --check backend/app backend/tests
   backend/.venv/bin/pytest backend/tests -v
   pnpm -C frontend vitest run
   pnpm -C frontend lint
   pnpm -C frontend exec tsc -b --noEmit
   pnpm -C frontend build
   ```
3. Chụp snapshot hợp đồng OpenAPI hiện tại để đối chiếu sau refactor (Chặng 6):
   ```bash
   PYTHONPATH=backend backend/.venv/bin/python -c \
     "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2, sort_keys=True))" \
     > /tmp/openapi_before.json
   ```

---

### Chặng 1 — Tầng nền tảng Backend (`core/`, `schemas/`, `services/common/`)

**Mục tiêu:** Cắt 2 đường phụ thuộc ngược (`schemas → services` và `figures ↔ export`), tạo nền tảng exception miền & helper dùng chung.

**Các bước thực hiện:**
1. Tạo `backend/app/core/exceptions.py`:
   - Định nghĩa `AppError(Exception)` (gồm `status_code`, `detail`, `headers`) cùng 5 lớp con: `BadRequestError` (`400`), `UnauthorizedError` (`401`), `NotFoundError` (`404`), `ConflictError` (`409`), `UnprocessableError` (`422`).
   - Định nghĩa `register_exception_handlers(app: FastAPI)` đăng ký handler `@app.exception_handler(AppError)` trả về JSON `{"detail": exc.detail}` giữ nguyên format mặc định của FastAPI.
2. Di chuyển `backend/app/services/export/font_map.py` → `backend/app/core/fonts.py`.
3. Di chuyển `backend/app/services/export/toolchain.py` → `backend/app/core/toolchain.py` và đưa thêm `extract_latex_error` (từ `tikz_compiler.py`) vào đây.
4. Cập nhật import trong:
   - `backend/app/schemas/branding.py` → dùng `app.core.fonts`.
   - `backend/app/schemas/exports.py` → bổ sung `ExportLogOut`.
   - `backend/app/services/figures/tikz_compiler.py` & `svg_rasterizer.py` → dùng `app.core.fonts`, `app.core.toolchain`.
   - Đổi tên/import `app/services/export/` → `app/services/exports/` cho 7 file engine còn lại (`models`, `latex_escape`, `latex_builder`, `xelatex_runner`, `omml_writer`, `docx_exporter`, `spreadsheet_exporter`), xóa thư mục `services/export/`.
5. Tạo `backend/app/services/common/queries.py` (`escape_like`) và `backend/app/services/common/blocks.py` (`has_substantive_blocks`, `collect_asset_ids`, `collect_asset_refs_from_blocks`, `collect_question_asset_refs`, `rewrite_blocks_assets`, `rewrite_payload_assets`, `inject_asset_urls_in_blocks`, `inject_asset_urls_in_payload`).

**Cách test Chặng 1:**
```bash
# Cập nhật tạm import ở test đơn vị export/figures hoặc test import trực tiếp:
backend/.venv/bin/pytest backend/tests/core/ backend/tests/ingestion/ -v
# Kiểm tra schemas & figures không import ngược lên services/exports hay routes:
PYTHONPATH=backend backend/.venv/bin/python -c \
  "import app.core.exceptions, app.core.fonts, app.core.toolchain, app.services.common.blocks, app.services.figures.tikz_compiler, app.services.exports.docx_exporter; print('OK')"
```

---

### Chặng 2 — Tách toàn bộ Nghiệp vụ Backend vào `services/<feature>/` & Rút gọn `workers/`

**Mục tiêu:** Đưa 100% logic xử lý (CRUD, hydrate, versioning, pipeline worker, SSE, dedup) về đúng module trong `services/<feature>/`; biến `workers/*.py` thành wrapper ARQ tối giản; xóa `core/tasks.py`.

**Thứ tự viết service (từ module lá lên module phối hợp):**
1. **`services/health/service.py`:** `check_health(db, settings)`.
2. **`services/access/service.py`:** `get_access_status`, `verify_and_issue_cookie_token`, `is_gate_enabled`.
3. **`services/tags/service.py`:** `slugify_tag`, `list_tags`, `get_or_create_tag`, `ensure_tag_ids`.
4. **`services/taxonomy/service.py`:** `build_taxonomy_tree`, `get_taxonomy_tree`, `create_taxonomy_node`, `update_taxonomy_node` (cycle guard), `delete_taxonomy_node` (cascade guard).
5. **`services/blueprints/service.py`:** `list_blueprints`, `get_blueprint`, `load_validation_profile`.
6. **`services/branding/service.py`:** `verify_optional_asset`, `list_branding_profiles`, `create_branding_profile`, `update_branding_profile` (atomic default switch), `delete_branding_profile`.
7. **`services/assets/media_service.py` & `vector_service.py`:**
   - `media_service`: `resolve_media_asset_response` (path traversal & ext check), `upsert_image_or_svg_bytes` (dùng chung cho upload API & `imports/runner`), `upload_media_asset`.
   - `vector_service`: `list_vector_assets`, `create_vector_asset`, `update_vector_asset`, `get_vector_asset`, `preview_tikz` (cache + compile), `list_templates`.
8. **`services/questions/service.py`:** `make_question_snapshot`, `replace_question_links`, `hydrate_questions`, `list_questions`, `create_question`, `get_question`, `update_question`, `delete_question`, `list_question_versions`, `restore_question_version`.
9. **`services/jobs/service.py` & `dispatcher.py`:**
   - `service.py`: `get_job_record`, `update_job_record`, `stream_job_progress_events` (SSE generator).
   - `dispatcher.py`: chuyển từ `core/tasks.py`, điều phối `run_docx_import_job` (`services.imports.runner`) và `run_export_job` (`services.exports.runner`); xóa `core/tasks.py`.
10. **`services/imports/service.py` & `runner.py`:**
    - `runner.py`: tách toàn bộ logic từ `workers/import_tasks.py`, tái sử dụng `services.assets.media_service.upsert_image_or_svg_bytes` và `services.common.blocks`.
    - `service.py`: `start_docx_import`, `list_import_jobs`, `get_import_job`, `list_import_items`, `update_import_item`, `approve_import_item`, `reject_import_item`, `approve_clean_items` — gọi `services.questions`, `services.tags`, `services.blueprints`, `services.jobs`.
11. **`services/exams/service.py` & `services/collections/service.py`:** toàn bộ CRUD, hydrate, `create_exams_from_import`, `update_exam_structure`, `update_collection_items`.
12. **`services/exports/service.py` & `runner.py`:**
    - `runner.py`: tách toàn bộ logic từ `workers/export_tasks.py`.
    - `service.py`: `get_toolchain_status`, `start_export`, `list_export_jobs`, `get_export_job`, `get_export_log`, `resolve_export_download`.
13. **Cập nhật `workers/import_tasks.py` & `workers/export_tasks.py`:** chỉ còn hàm entrypoint `process_docx_import_task` và `process_export_task` gọi xuống `runner.py`.

**Cách test Chặng 2:**
```bash
# Kiểm tra toàn bộ services/ KHÔNG import fastapi hay routes/ hay workers/:
PYTHONPATH=backend backend/.venv/bin/python - <<'PY'
import ast, pathlib
bad = []
for p in pathlib.Path("backend/app/services").rglob("*.py"):
    tree = ast.parse(p.read_text())
    for node in ast.walk(tree):
        mods = ([node.module] if isinstance(node, ast.ImportFrom) and node.module else
                [a.name for a in node.names] if isinstance(node, ast.Import) else [])
        for m in mods:
            if m.startswith(("fastapi", "app.routes", "app.api", "app.workers")):
                bad.append((str(p), m))
assert not bad, f"Layer violation in services: {bad}"
print("Layer check PASSED (0 violations)")
PY
# Chạy unit tests ingestion, figures, export (sau khi cập nhật import tests sang services.exports):
backend/.venv/bin/pytest backend/tests/ingestion/ backend/tests/figures/ backend/tests/export/ -v
```

---

### Chặng 3 — Lớp điều phối mỏng Backend (`routes/`) & Cập nhật `tests/`

**Mục tiêu:** Thay `app/api/` bằng `app/routes/` siêu mỏng; xóa `app/api/`; cập nhật test import.

**Các bước thực hiện:**
1. Tạo `backend/app/routes/deps.py` (chuyển từ `app/api/deps.py`).
2. Tạo 14 file route trong `backend/app/routes/*.py`: mỗi endpoint chỉ giữ decorator FastAPI, Pydantic model / `Query` / `Form` / `File`, `Depends(...)`, gọi 1 (hoặc kết hợp 2–3) hàm service, và trả response (kể cả set cookie ở `access.py` hoặc `FileResponse`/header ở `media.py`, `exports.py`, `jobs.py`).
3. Tạo `backend/app/routes/__init__.py` với hàm `register_routes(app: FastAPI)` giữ nguyên **đúng thứ tự đăng ký** như `main.py` cũ và **đảm bảo thứ tự route ưu tiên** trong từng file (`assets/vector` & `assets/tikz/*` trước `assets/{asset_id}`, `exams/from-import/{id}` trước `exams/{exam_id}`, `exports/toolchain-status` trước `exports/{export_id}`).
4. Cập nhật `backend/app/main.py` gọi `register_exception_handlers` & `register_routes`.
5. Xóa hoàn toàn thư mục `backend/app/api/`.
6. Cập nhật đường dẫn import trong 8 file test (`tests/export/*.py`, `tests/figures/test_tikz_compiler.py`, `tests/api/test_phase2_api.py`).

**Cách test Chặng 3:**
```bash
backend/.venv/bin/ruff check backend/app backend/tests
backend/.venv/bin/ruff format --check backend/app backend/tests
backend/.venv/bin/pytest backend/tests -v
# Kiểm tra Alembic vẫn nhận đủ 20 bảng:
PYTHONPATH=backend backend/.venv/bin/python -c \
  "from app.db.base import Base; import app.models; print(len(Base.metadata.tables), sorted(Base.metadata.tables))"
```

---

### Chặng 4 — Tách tầng API Frontend (`api/types/` & `api/hooks/` + `components/access/`)

**Mục tiêu:** Chia nhỏ `types.ts` (502 dòng) & `hooks.ts` (690 dòng) theo module chức năng; không làm gãy bất kỳ import cũ nào trong khi chuyển đổi.

**Các bước thực hiện:**
1. Tạo `frontend/src/api/types/{common,questions,figures,imports,publishing,index}.ts`, đảm bảo `types/index.ts` re-export **đủ 100%** interface/type cũ rồi xóa `api/types.ts`.
2. Tạo `frontend/src/api/hooks/{access,taxonomy,questions,assets,imports,jobs,branding,exams,collections,exports,index}.ts`, đảm bảo `hooks/index.ts` re-export **đủ 100%** hook + helper (`uploadAssetFile`, `QuestionFilters`) rồi xóa `api/hooks.ts`.
3. Di chuyển `components/AccessGateModal.tsx` → `components/access/AccessGateModal.tsx` và cập nhật import trong `App.tsx`.

**Cách test Chặng 4:**
```bash
pnpm -C frontend exec tsc -b --noEmit
pnpm -C frontend lint
pnpm -C frontend vitest run
```

---

### Chặng 5 — Tổ chức lại Frontend theo từng trang (`pages/<PageName>/`)

**Mục tiêu:** Mỗi trang là 1 thư mục độc lập trong `frontend/src/pages/<PageName>/`; tách nhỏ các trang trên 500 dòng thành subcomponent/helper rõ ràng; cập nhật `App.tsx`.

**Các bước thực hiện:**
1. Tạo thư mục cho 5 trang gọn (`QuestionsPage`, `ImportUploadPage`, `ExamsPage`, `CollectionsPage`, `CollectionDetailPage`), mỗi thư mục có `<PageName>.tsx` và `index.ts`.
2. Tạo thư mục & tách module nội bộ cho 6 trang lớn:
   - `QuestionEditorPage/`: `QuestionEditorPage.tsx`, `BlockListEditor.tsx`, `VersionHistoryPanel.tsx`, `defaults.ts`, `index.ts`.
   - `ExamDetailPage/`: `ExamDetailPage.tsx`, `ExamSectionItemRow.tsx`, `QuestionPickerModal.tsx`, `index.ts`.
   - `ImportStagingPage/`: `ImportStagingPage.tsx`, `StagingQuickEditModal.tsx`, `helpers.ts`, `index.ts`.
   - `BrandingPage/`: `BrandingPage.tsx`, `BrandingPreviewCard.tsx`, `formUtils.ts`, `index.ts`.
   - `TaxonomyPage/`: `TaxonomyPage.tsx`, `TaxonomyBranch.tsx`, `index.ts`.
   - `ExportsPage/`: `ExportsPage.tsx`, `ToolchainStatusBar.tsx`, `index.ts`.
3. Cập nhật các đường dẫn import tương đối (`../../api/...`, `../../components/...`, `../../utils/...`) trong tất cả file trang và `frontend/src/App.tsx`.
4. Xóa 11 file `.tsx` nằm phẳng ở gốc `frontend/src/pages/`.

**Cách test Chặng 5:**
```bash
pnpm -C frontend exec tsc -b --noEmit
pnpm -C frontend lint
pnpm -C frontend vitest run
pnpm -C frontend build
```

---

### Chặng 6 — Kiểm tra, Đánh giá Bug & Sửa lỗi (Bug Audit & Fix Pass)

> **Bắt buộc thực hiện trước khi lập `ARCHITECTURE_MAP.md`.** Mục tiêu là rà soát toàn diện mọi lỗi tiềm ẩn phát sinh khi di chuyển file, tách hàm, ánh xạ exception hoặc tách state React.

#### Checklist 6 hạng mục rà soát bắt buộc:

1. **Kiểm tra đồ thị phụ thuộc & phát hiện 0 vòng lặp (Python + TypeScript):**
   ```bash
   # Kiểm tra chu trình trong toàn bộ backend/app bằng DFS Python AST
   PYTHONPATH=backend backend/.venv/bin/python - <<'PY'
   import ast, pathlib
   root = pathlib.Path("backend/app")
   graph = {}
   for p in root.rglob("*.py"):
       mod = ".".join(p.relative_to("backend").with_suffix("").parts).removesuffix(".__init__")
       deps = set()
       tree = ast.parse(p.read_text())
       for n in ast.walk(tree):
           if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("app"):
               deps.add(n.module)
           elif isinstance(n, ast.Import):
               for a in n.names:
                   if a.name.startswith("app"):
                       deps.add(a.name)
       graph[mod] = deps
   # Phát hiện mọi cycle có thực trên file/package
   visited, stack, cycles = set(), set(), []
   def dfs(u, path):
       visited.add(u); stack.add(u)
       for v in graph.get(u, ()):
           if v not in graph: continue
           if v in stack: cycles.append(path[path.index(v):] + [v])
           elif v not in visited: dfs(v, path + [v])
       stack.remove(u)
   for node in sorted(graph):
       if node not in visited: dfs(node, [node])
   assert not cycles, f"Circular imports detected: {cycles}"
   print(f"Checked {len(graph)} modules: 0 circular imports.")
   PY
   ```
   - Kiểm tra frontend: không có trang nào trong `pages/A/` import từ `pages/B/`, và `components/` không import từ `pages/`.

2. **So sánh OpenAPI Schema (`before` vs `after`):**
   ```bash
   PYTHONPATH=backend backend/.venv/bin/python -c \
     "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2, sort_keys=True))" \
     > /tmp/openapi_after.json
   diff -u /tmp/openapi_before.json /tmp/openapi_after.json
   ```
   - Mục tiêu: **không mất route**, không đổi prefix, không sai status code, không thay đổi trường JSON.

3. **Kiểm tra Transaction, `flush()`, `IntegrityError` & SSE session:**
   - Kiểm tra mọi chỗ tạo `JobRecord` + `ImportJob`/`ExportJob` vẫn `await db.flush()` sau `db.add(job_record)`.
   - Kiểm tra `delete_exam` khi đề nằm trong `exam_collection_items` vẫn bắt `IntegrityError`, `rollback()` và trả `409 Conflict`.
   - Kiểm tra `update_vector_asset` / `upload_media_asset` vẫn giữ `on_conflict_do_nothing` cho SHA-256 SVG/image.
   - Kiểm tra SSE `stream_job_progress_events` luôn đóng/mở session sạch theo từng tick và dừng khi `completed`/`failed`/`disconnected`.

4. **Kiểm tra Bảo mật & Invariant `GEMINI.md`:**
   - Chạy lại `backend/tests/core/test_security.py`, `backend/tests/api/test_integration_api.py`, `backend/tests/api/test_phase2_api.py`.
   - Xác nhận `/media/*` trả `404` với `.pdf`, `.docx`, `.zip`; `/api/exports/{id}/download` có đủ `Content-Disposition`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`.
   - Xác nhận `assert_safe_latex`, `sanitize_svg`, `APP_ACCESS_KEY` (header/Basic/cookie) giữ nguyên hành vi 100%.

5. **Kiểm tra hồi quy giao diện React sau khi tách trang:**
   - Kiểm tra các prop callback/state giữa trang cha và subcomponent mới tách (`QuestionEditorPage` ↔ `BlockListEditor` / `VersionHistoryPanel`; `ExamDetailPage` ↔ `QuestionPickerModal` / `ExamSectionItemRow`; `ImportStagingPage` ↔ `StagingQuickEditModal`; `BrandingPage` ↔ `BrandingPreviewCard`; `TaxonomyPage` ↔ `TaxonomyBranch`).
   - Xác nhận `TikZEditorModal`, `VariationTableBuilder`, `FunctionPlot2DBuilder`, `GroupedStatsTableEditor`, `ExportModal`, `AccessGateModal` mở/đóng/lưu dữ liệu và invalidate TanStack Query cache đúng.

6. **Live E2E Smoke Test với Backend + DB + `qbank-dev-tex` thật:**
   - Bật `uvicorn` tạm trên cổng test, thử healthcheck, toolchain-status, import `.docx`, approve clean, tạo đề, preview TikZ, xuất PDF/DOCX/CSV/XLSX qua HTTP/SSE, sau đó xóa sạch dữ liệu smoke và tắt server tạm.

#### Quy trình ghi nhận & sửa Bug (Bug Log Template trong khi thực hiện Chặng 6):
Mỗi lỗi phát hiện ở Chặng 6 phải được ghi nhận theo mẫu dưới đây, **viết test hồi quy (nếu thiếu)**, sửa tận gốc, và chạy lại toàn bộ suite kiểm thử cho đến khi **0 bug còn tồn đọng**:

| Mã Bug | Mức độ | File / Hàm liên quan | Nguyên nhân gốc | Cách sửa | Kiểm chứng sau sửa |
|---|---|---|---|---|---|
| *(Điền thực tế khi chạy Chặng 6)* | High/Med/Low | `path/to/file.py#fn` | ... | ... | `pytest ...` / `vitest ...` |

---

### Chặng 7 — Xuất bản bản đồ mã nguồn (`docs/ARCHITECTURE_MAP.md`)

> Chỉ viết tài liệu này **sau khi Chặng 6 đã sửa hết bug và xanh 100% kiểm thử**, để mọi đường dẫn file và tên hàm được xác minh 100% khớp thực tế trên đĩa.

Tài liệu [docs/ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md) sẽ gồm **6 phần tra cứu nhanh**:
1. **Tổng quan 3 tầng & Quy tắc phụ thuộc:** Bảng trách nhiệm từng lớp (`core`, `db`, `models`, `schemas`, `services`, `routes`, `workers`, `frontend/api`, `frontend/components`, `frontend/pages`).
2. **Bản đồ luồng End-to-End (11 luồng nghiệp vụ chính):** Truy vết từng luồng từ UI → Hook → Route → Chuỗi hàm `service.func_1 -> service.func_2` → Worker/Engine → Bảng DB (ví dụ: Luồng Import DOCX 2 chế độ, Luồng Approve & Hydration Câu hỏi, Luồng Dựng đề & Tuyển tập, Luồng Biên dịch TikZ/Vector, Luồng Xuất PDF/DOCX/XLSX/CSV + SSE).
3. **Bản đồ `core/` & `services/common/`:** Liệt kê từng file, danh sách hàm/lớp public, tham số chính, và danh sách module đang gọi tới (để biết phạm vi ảnh hưởng khi sửa core).
4. **Danh mục chi tiết Backend (`services/`, `routes/`, `workers/`, `models/`, `schemas/`):** Từng module chức năng + các hàm public chính + ánh xạ endpoint REST.
5. **Danh mục chi tiết Frontend (`pages/`, `components/`, `api/hooks/`, `api/types/`, `utils/`):** Component chính, hooks sử dụng, và luồng điều hướng `App.tsx`.
6. **Sổ tay tra cứu sửa lỗi ("Muốn sửa X → mở file/hàm nào?"):** Bảng tra nhanh theo tình huống thực tế (VD: lỗi convert OMML, lỗi chia cột MCQ XeLaTeX, lỗi QA warning khi staging, lỗi quyền `APP_ACCESS_KEY`, lỗi form `QuestionEditorPage`).

---

## 5. Ma trận lệnh kiểm thử tổng hợp (Quick Reference)

| Phạm vi | Lệnh chạy chính xác | Mục tiêu đạt |
|---|---|---|
| Backend lint & format | `backend/.venv/bin/ruff check backend/app backend/tests && backend/.venv/bin/ruff format --check backend/app backend/tests` | 0 lỗi lint, 0 file lệch format |
| Backend full test (kèm `qbank-dev-pg` + `qbank-dev-tex`) | `backend/.venv/bin/pytest backend/tests -v` | 51/51 passed, 0 skipped |
| Backend DB metadata check | `PYTHONPATH=backend backend/.venv/bin/python -c "from app.db.base import Base; import app.models; print(len(Base.metadata.tables))"` | 20 bảng |
| Frontend unit test | `pnpm -C frontend vitest run` | 5 files / 15 tests passed |
| Frontend lint & typecheck | `pnpm -C frontend lint && pnpm -C frontend exec tsc -b --noEmit` | 0 errors |
| Frontend production build | `pnpm -C frontend build` | Build thành công (`vite build`) |

---

## 6. Quy tắc an toàn & Bàn giao

- Không sửa bất kỳ file nào trong `backend/alembic/versions/` hay xóa/đổi tên cột DB.
- Không commit `example-data/` hoặc file sinh tạm `/tmp/*` vào Git.
- Sau khi hoàn tất đủ **Chặng 0 → Chặng 7**, cập nhật [docs/PROGRESS.md](PROGRESS.md) và gợi ý `git commit` sạch cho đợt tái cấu trúc (chạy bởi user `phuoc`, không commit bằng `root`).
