# Bản đồ Kiến trúc & Tra cứu Mã nguồn (`docs/ARCHITECTURE_MAP.md`)

> **Phiên bản kiến trúc:** Sau tái cấu trúc Modular & Layered (Chặng 0–7, [phase_refactor.md](phase_refactor.md))  
> **Quy chuẩn miền & vận hành:** [GEMINI.md](../GEMINI.md) · [SPEC.md](SPEC.md) · [PROGRESS.md](PROGRESS.md)

---

## Mục lục
1. [Tổng quan 3 tầng & Quy tắc phụ thuộc](#1-tổng-quan-3-tầng--quy-tắc-phụ-thuộc)
2. [Bản đồ luồng End-to-End (11 luồng nghiệp vụ chính)](#2-bản-đồ-luồng-end-to-end-11-luồng-nghiệp-vụ-chính)
3. [Bản đồ `core/` & `services/common/`](#3-bản-đồ-core--servicescommon)
4. [Danh mục chi tiết Backend](#4-danh-mục-chi-tiết-backend)
5. [Danh mục chi tiết Frontend](#5-danh-mục-chi-tiết-frontend)
6. [Sổ tay tra cứu sửa lỗi & mở rộng](#6-sổ-tay-tra-cứu-sửa-lỗi--mở-rộng)

---

## 1. Tổng quan 3 tầng & Quy tắc phụ thuộc

### 1.1. Sơ đồ phụ thuộc 1 chiều (DAG — 0 vòng lặp)

```mermaid
flowchart TD
  subgraph Delivery["Lớp Điều phối (Backend Delivery)"]
    Main["app/main.py"]
    Routes["app/routes/* (18 routers + deps.py)"]
    Workers["app/workers/* (ARQ thin wrappers)"]
  end

  subgraph Business["Lớp Nghiệp vụ (app/services/*)"]
    SvcCommon["services/common (blocks, queries)"]
    SvcCoreMeta["health / access / tags / taxonomy / blueprints / branding"]
    SvcQuestions["services/questions"]
    SvcAssets["services/assets (media_service, vector_service)"]
    SvcImports["services/imports (service, runner)"]
    SvcExports["services/exports (service, runner, builders)"]
    SvcExams["services/exams (service, generator, shuffler) / collections"]
    SvcPhase34["services/{ocr, dedup, templates, ai}"]
    SvcJobs["services/jobs (service, dispatcher)"]
    SvcEngines["services/ingestion/* & services/figures/*"]
  end

  subgraph Foundation["Lớp Nền tảng (Backend Foundation)"]
    Schemas["app/schemas/*"]
    Models["app/models/* & app/db/*"]
    Core["app/core/* (config, exceptions, fonts, security, storage, toolchain)"]
  end

  subgraph Frontend["Frontend (frontend/src/)"]
    FePages["pages/<PageName>/* (15 trang độc lập)"]
    FeComps["components/* (dùng chung)"]
    FeHooks["api/hooks/* & api/client.ts"]
    FeTypes["api/types/* & utils/labels.ts"]
  end

  Main --> Routes
  Routes --> Business
  Workers --> SvcImports
  Workers --> SvcExports

  SvcImports --> SvcEngines
  SvcImports --> SvcQuestions
  SvcImports --> SvcAssets
  SvcImports --> SvcCoreMeta
  SvcImports --> SvcJobs
  SvcImports --> SvcCommon

  SvcExports --> SvcEngines
  SvcExports --> SvcJobs
  SvcExports --> SvcCommon

  SvcAssets --> SvcEngines
  SvcQuestions --> SvcEngines
  SvcQuestions --> SvcCoreMeta
  SvcQuestions --> SvcCommon
  SvcExams --> SvcCommon
  SvcCoreMeta --> SvcCommon

  Business --> Foundation
  Schemas --> Core
  Models --> Core

  FePages --> FeComps
  FePages --> FeHooks
  FePages --> FeTypes
  FeComps --> FeHooks
  FeComps --> FeTypes
  FeHooks --> FeTypes
```

### 1.2. Bảng trách nhiệm từng lớp

| Lớp | Đường dẫn | Trách nhiệm chính | Quy tắc biên giới (Không được phép) |
|---|---|---|---|
| **Core** | `backend/app/core/` | Cấu hình (`Settings`), hệ phân cấp `AppError`, bảng ánh xạ font `FONT_MAP`, bảo mật (`AccessKeyMiddleware`, cookie HMAC, Fernet), lưu trữ `StorageBackend` + `sanitize_svg`, runner `ToolchainRunner` + `assert_safe_latex`. | Không import `db`, `models`, `schemas`, `services`, `routes`, `workers`. |
| **DB** | `backend/app/db/` | `Base`, `UUIDPrimaryKeyMixin`, `TimestampMixin`, `get_engine()`, `get_sessionmaker()`, `get_db_session()`. | Không import `models` (trừ `alembic/env.py`), `schemas`, `services`, `routes`, `workers`. |
| **Models** | `backend/app/models/` | 15 file định nghĩa 22 bảng SQLAlchemy 2 ORM (`__init__.py` export đủ 22 model cho Alembic). | Không import `schemas`, `services`, `routes`, `workers`. |
| **Schemas** | `backend/app/schemas/` | 17 file DTO Pydantic v2 validate request/response, payload 4 loại câu hỏi, OCR, Dedup, SymPy Template, BYOK AI. | Chỉ import `core`; không import `services`, `routes`, `workers`. |
| **Services** | `backend/app/services/` | Toàn bộ logic nghiệp vụ thuần (CRUD, hydrate, versioning, QA, DOCX/OCR ingestion, dedup, SymPy sandbox, AI BYOK, vector/TikZ, xuất PDF/DOCX/XLSX/CSV/bundle_zip). Ném `core.exceptions.AppError`. | **0 import** `fastapi`, `app.routes`, `app.workers`. Các helper dùng chung đặt tại `services/common/`. |
| **Routes** | `backend/app/routes/` | 18 controller HTTP mỏng + `deps.py` + `register_routes`. Parse tham số HTTP, `Depends(...)`, gọi service, set cookie / `FileResponse` / `StreamingResponse`. | Không import chéo giữa các `routes/*.py` (trừ `routes/deps.py` & `routes/__init__.py`); không query SQLAlchemy trực tiếp. |
| **Workers** | `backend/app/workers/` | `WorkerSettings` (`process_docx_import_task`, `process_export_task`) ủy quyền trực tiếp cho `services/imports/runner.py` & `services/exports/runner.py`. | Không chứa logic pipeline; chỉ giải mã UUID và gọi `runner`. |
| **Frontend API** | `frontend/src/api/` | `client.ts` (`apiFetch`, `ApiError`, `UNAUTHORIZED_EVENT`), `types/*` (9 file miền + `index.ts`), `hooks/*` (14 file TanStack Query + `index.ts`). | Không import `components/*` hay `pages/*`. |
| **Frontend Components** | `frontend/src/components/` | UI tái sử dụng đa trang (`access`, `export`, `figures`, `layout`, `math`, `questions`, `tables`). | Không import ngược từ `pages/*`. |
| **Frontend Pages** | `frontend/src/pages/` | 15 thư mục trang độc lập (`<PageName>/index.ts` + subcomponent/helper nội bộ). | **0 cross-page import** (`pages/A/*` không import `pages/B/*`). |

---

## 2. Bản đồ luồng End-to-End (11 luồng nghiệp vụ chính)

### Luồng 1: Access Gate (`APP_ACCESS_KEY` & Phiên Cookie)
- **Mục đích:** Bảo vệ toàn bộ `/api/*` và `/media/*` (trừ whitelist `GET /api/health`, `GET /api/access/status`, `POST /api/access/verify`, `POST /api/access/logout`) bằng `X-Access-Key`, HTTP Basic Auth, hoặc `HttpOnly` cookie `qbank_access`.
- **Truy vết đầy đủ:**
  - `App.tsx` (mount `<AccessGateModal />` & `<AppLayout />`)
  - → `AccessGateModal` (`components/access/AccessGateModal.tsx`) lắng nghe `UNAUTHORIZED_EVENT` từ `apiFetch` (`api/client.ts`)
  - → Hooks: `useAccessStatus()`, `useVerifyAccessKey()`, `useLogoutAccess()` (`api/hooks/access.ts`)
  - → Middleware chặn trước mọi route: `AccessKeyMiddleware.__call__` → `is_request_authenticated` (`core/security.py`)
  - → Routes (`routes/access.py`):
    - `GET /api/access/status` → `access_status` → `services.access.service.get_access_status`
    - `POST /api/access/verify` → `access_verify` → `verify_and_issue_cookie_token` → `create_access_cookie_token` → `response.set_cookie("qbank_access", ..., httponly=True)`
    - `POST /api/access/logout` → `access_logout` → `response.delete_cookie("qbank_access")` → `build_logout_status`
  - → DB: Không dùng DB (dùng `Settings.app_access_key` & `Settings.app_secret_key`).

### Luồng 2: Taxonomy Tree (Cây phân loại vô cấp tự quản lý)
- **Mục đích:** Giáo viên tự tạo/sửa/di chuyển/xóa cây phân loại không giới hạn độ sâu, chống chu trình khi đổi cha.
- **Truy vết đầy đủ:**
  - Page: `TaxonomyPage` + `TaxonomyBranch` (`pages/TaxonomyPage/`)
  - → Hooks (`api/hooks/taxonomy.ts`): `useTaxonomyTree()`, `useCreateTaxonomy()`, `useUpdateTaxonomy()`, `useDeleteTaxonomy()`
  - → Routes (`routes/taxonomy.py`):
    - `GET /api/taxonomy/tree` → `get_taxonomy_tree` → `services.taxonomy.service.get_taxonomy_tree` → `build_taxonomy_tree`
    - `POST /api/taxonomy` → `create_taxonomy_node` → `create_taxonomy_node`
    - `PATCH /api/taxonomy/{node_id}` → `update_taxonomy_node` → `update_taxonomy_node` (duyệt tổ tiên chống vòng lặp, ném `BadRequestError`)
    - `DELETE /api/taxonomy/{node_id}?cascade=...` → `delete_taxonomy_node` → `delete_taxonomy_node` (chặn xóa nếu còn nhánh con khi `cascade=false`, ném `ConflictError`)
  - → DB Model: `TaxonomyNode` (`taxonomy_nodes`).

### Luồng 3: Question CRUD, Tìm kiếm, Hydration & Versioning
- **Mục đích:** Quản lý ngân hàng câu hỏi 4 dạng (`mcq`, `true_false`, `short_answer`, `essay`), nội dung `ContentBlock[]`, tìm kiếm theo từ khóa/lọc, kiểm định QA trực tiếp khi hydrate, và lưu/khôi phục lịch sử phiên bản.
- **Truy vết đầy đủ:**
  - Pages: `QuestionsPage` (`pages/QuestionsPage/`), `QuestionEditorPage` + `BlockListEditor` + `VersionHistoryPanel` (`pages/QuestionEditorPage/`)
  - → Hooks (`api/hooks/questions.ts`, `api/hooks/taxonomy.ts`): `useQuestions()`, `useQuestion()`, `useQuestionVersions()`, `useCreateQuestion()`, `useUpdateQuestion()`, `useRestoreQuestionVersion()`, `useDeleteQuestion()`, `useTags()`, `useCreateTag()`
  - → Routes (`routes/questions.py`, `routes/tags.py`):
    - `GET /api/questions` → `list_questions` → `services.questions.service.list_questions` (`escape_like` từ `services.common.queries`) → `hydrate_questions`
    - `POST /api/questions` → `create_question` → `validate_payload_for_type` (`schemas/payloads.py`) → `extract_search_text` (`schemas/blocks.py`) → `replace_question_links` → tạo `QuestionVersion` v1 → `hydrate_questions`
    - `GET /api/questions/{question_id}` → `get_question` → `hydrate_questions`
    - `PATCH /api/questions/{question_id}` → `update_question` → cập nhật + `replace_question_links` + tạo `QuestionVersion` v(n+1) via `make_question_snapshot` → `hydrate_questions`
    - `DELETE /api/questions/{question_id}?hard=...` → `delete_question` (mặc định đặt `status="archived"`, `hard=true` xóa DB)
    - `GET /api/questions/{question_id}/versions` → `list_question_versions`
    - `POST /api/questions/{question_id}/versions/{version_id}/restore` → `restore_question_version` → khôi phục snapshot & ghi version mới → `hydrate_questions`
    - `hydrate_questions`: nạp `QuestionTaxonomy`, `QuestionTag`, `Asset` qua `collect_asset_ids` + `inject_asset_urls_in_blocks` + `inject_asset_urls_in_payload` (`services/common/blocks.py`) + `load_validation_profile` (`services/blueprints/service.py`) + `validate_question_draft` (`services/ingestion/qa_validator.py`)
  - → DB Models: `Question` (`questions`), `QuestionVersion` (`question_versions`), `QuestionTaxonomy` (`question_taxonomy`), `QuestionTag` (`question_tags`), `Tag` (`tags`), `TaxonomyNode` (`taxonomy_nodes`), `Asset` (`assets`).

### Luồng 4: Assets Upload & Bảo mật phục vụ `/media/*` (Raster & SVG)
- **Mục đích:** Tải lên ảnh tĩnh (PNG/JPG/WebP/GIF) hoặc SVG, sanitize SVG, khử trùng lặp SHA-256 trên PostgreSQL, và phục vụ an toàn qua `/media/*` (tuyệt đối chặn `.pdf`, `.docx`, `.zip`).
- **Truy vết đầy đủ:**
  - Caller UI: `QuestionEditorPage`, `BrandingPage` → `uploadAssetFile()` (`api/hooks/assets.ts`)
  - → Routes (`routes/media.py`):
    - `POST /api/assets/upload` → `upload_asset` → `services.assets.media_service.upload_media_asset` → kiểm tra đuôi & giới hạn 10 MB + đọc kích thước Pillow → `upsert_image_or_svg_bytes` → nếu SVG gọi `sanitize_svg` (`core/storage.py`) → `storage.put_bytes` → `pg_insert(Asset).on_conflict_do_nothing(...)`
    - `GET /media/{key:path}` → `serve_media` → `resolve_media_asset_response` → kiểm tra path traversal (`storage.get_path`), whitelist `SERVABLE_MEDIA_EXTS`, gắn header `X-Content-Type-Options: nosniff`, `Content-Security-Policy: ... sandbox` (cho SVG), hoặc trả `X-Accel-Redirect: /_internal_media/{key}` khi `MEDIA_SERVE_MODE=x_accel`
  - → DB Model: `Asset` (`assets`).

### Luồng 5: Đồ họa Vector & TikZ Preview (`variation_table`, `function_plot_2d`, `tikz`, `svg`)
- **Mục đích:** Tạo/sửa tài nguyên vector có cấu trúc (Bảng biến thiên, Đồ thị 2D, SVG, TikZ), biên dịch TikZ sang SVG qua `XeLaTeX` + `dvisvgm` với cache bộ nhớ.
- **Truy vết đầy đủ:**
  - Components/Pages: `QuestionEditorPage` → `VariationTableBuilder`, `FunctionPlot2DBuilder`, `TikZEditorModal` (`components/figures/`)
  - → Hooks (`api/hooks/assets.ts`): `useTikzTemplates()`, `usePreviewTikz()`, `useCreateVectorAsset()`, `useUpdateVectorAsset()`, `useVectorAssets()`
  - → Routes (`routes/assets.py` — các route tĩnh đặt trước `/{asset_id}`):
    - `GET /api/assets/tikz/templates` → `get_tikz_templates` → `vector_service.list_templates` → `tikz_templates.list_tikz_templates`
    - `POST /api/assets/tikz/preview` → `preview_tikz` → `vector_service.preview_tikz` → `assert_safe_latex` (`core/toolchain.py`) → `validate_font_key` (`core/fonts.py`) → check `_TIKZ_PREVIEW_CACHE` via `compute_tikz_cache_key` → `tikz_compiler.compile_tikz_to_svg` (`ToolchainRunner.run_xelatex(..., no_pdf=True)` + `ToolchainRunner.run_dvisvgm` + `sanitize_svg`) → `storage.put_bytes`
    - `POST /api/assets/vector` / `PATCH /api/assets/vector/{asset_id}` → `create_vector_asset` / `update_vector_asset` → render SVG theo `kind` (`variation_table.render_variation_table_svg`, `function_plot_2d.render_function_plot_svg` + `expr_parser.validate_math_expr`, `sanitize_svg`, `_resolve_tikz_svg`) → lưu `Asset`
    - `GET /api/assets/vector` & `GET /api/assets/{asset_id}` → `list_vector_assets`, `get_vector_asset`
  - → DB Model: `Asset` (`assets`).

### Luồng 6: DOCX Import Pipeline (`combined` / `split_pair`) & Theo dõi tiến độ Job/SSE
- **Mục đích:** Upload 1 file DOCX gộp hoặc 2 file DOCX (Đề + Đáp án/Lời giải), bóc tách XML theo đúng thứ tự node, chuyển OMML → LaTeX, nhận diện bảng thống kê/bảng đáp án, kiểm định QA, và đẩy tiến độ qua SSE.
- **Truy vết đầy đủ:**
  - Page: `ImportUploadPage` (`pages/ImportUploadPage/`)
  - → Hooks (`api/hooks/imports.ts`, `api/hooks/jobs.ts`): `useBlueprints()`, `useImportJobs()`, `useStartDocxImport()`, `useJobRecord()` (polling dự phòng) + `EventSource("/api/jobs/{id}/events")`
  - → Routes (`routes/imports.py`, `routes/jobs.py`):
    - `POST /api/imports/docx` → `start_docx_import` → `services.imports.service.start_docx_import` (`_validate_docx_bytes`, `storage.put_bytes`, tạo `JobRecord` + `await db.flush()` + tạo `ImportJob`, gọi `dispatcher.enqueue_docx_import`)
    - `GET /api/jobs/{job_id}/events` → `stream_job_events` → `ensure_job_exists` + `StreamingResponse(stream_job_progress_events(...))` (`services/jobs/service.py`)
  - → Dispatcher & Worker: `services.jobs.dispatcher.enqueue_docx_import` → (mode `inline`: `asyncio.create_task` | mode `arq`: `workers.import_tasks.process_docx_import_task`) → `services.imports.runner.run_docx_import_job`
  - → Pipeline Engine (`services/ingestion/`):
    - `parse_docx_combined` / `parse_docx_split_pair` (`matcher.py`)
    - → `read_docx_bytes` (`docx_reader.py` duyệt `w:r`, `m:oMath`, `w:drawing`, `w:tbl`, cảnh báo `<w:object>`) → `omml_element_to_latex` (`omml_to_latex.py`)
    - → `extract_combined_streams` / `extract_exam_stream` / `extract_solution_stream` / `extract_answer_keys_from_nodes` (`segmenter.py`) + `classify_table` (`table_classifier.py`)
    - → `_reconcile_exam` + `validate_question_draft` + `validate_exam_section_points` (`qa_validator.py`)
    - → `upsert_image_or_svg_bytes` (`services/assets/media_service.py`) + `rewrite_blocks_assets` / `rewrite_payload_assets` (`services/common/blocks.py`)
  - → DB Models: `JobRecord` (`job_records`), `ImportJob` (`import_jobs`), `ImportItem` (`import_items`), `Asset` (`assets`), `ExamBlueprint` (`exam_blueprints`).

### Luồng 7: Staging Review, QA Re-validation & Approve (`approve` / `approve-clean` / `reject`)
- **Mục đích:** Giáo viên rà soát từng câu trích xuất từ DOCX, sửa nội dung/đáp án/taxonomy/tags trong modal, chạy lại QA validator, và duyệt vào kho câu hỏi ở trạng thái `draft`.
- **Truy vết đầy đủ:**
  - Page: `ImportStagingPage` + `StagingQuickEditModal` (`pages/ImportStagingPage/`)
  - → Hooks (`api/hooks/imports.ts`): `useImportJob()`, `useImportItems()`, `useUpdateImportItem()`, `useApproveImportItem()`, `useRejectImportItem()`, `useApproveCleanItems()`
  - → Routes (`routes/imports.py`):
    - `GET /api/imports/{job_id}` & `GET /api/imports/{job_id}/items` → `get_import_job`, `list_import_items`
    - `PATCH /api/imports/{job_id}/items/{item_id}` → `update_import_item` → `validate_payload_for_type`, bảo toàn `_PERSISTENT_WARNING_CODES` (trừ mã được dismiss), gọi `load_validation_profile` + `validate_question_draft`, đồng bộ `clean_items` / `warning_items`
    - `POST /api/imports/{job_id}/items/{item_id}/approve` → `approve_import_item` → `_approve_single_item` (tạo `Question` với `status="draft"`, `ensure_tag_ids`, `replace_question_links`, tạo `QuestionVersion` v1, cập nhật `approved_question_id`) → `hydrate_questions`
    - `POST /api/imports/{job_id}/approve-clean` → `approve_clean_items` → duyệt hàng loạt các mục `pending` không có cảnh báo và không phải `orphan_solution`
    - `POST /api/imports/{job_id}/items/{item_id}/reject` → `reject_import_item`
  - → DB Models: `ImportJob` (`import_jobs`), `ImportItem` (`import_items`), `Question` (`questions`), `QuestionVersion` (`question_versions`), `QuestionTaxonomy` (`question_taxonomy`), `QuestionTag` (`question_tags`), `Tag` (`tags`).

### Luồng 8: Exam Builder & Tạo đề nhanh từ Import (`from-import`)
- **Mục đích:** Tạo mới đề thi, chỉnh sửa cấu trúc phần/câu hỏi (`ExamSection` + `ExamItem`), khóa vị trí hoặc ghi đè điểm, hoặc sinh nhanh nhiều đề từ 1 phiên import đã duyệt theo `exam_index` & `part_label`.
- **Truy vết đầy đủ:**
  - Pages: `ExamsPage` (`pages/ExamsPage/`), `ExamDetailPage` + `ExamSectionItemRow` + `QuestionPickerModal` (`pages/ExamDetailPage/`), và nút tạo nhanh từ `ImportStagingPage`
  - → Hooks (`api/hooks/exams.ts`): `useExams()`, `useExam()`, `useCreateExam()`, `useUpdateExam()`, `useDeleteExam()`, `useUpdateExamStructure()`, `useCreateExamsFromImport()`
  - → Routes (`routes/exams.py` — `/from-import/{import_job_id}` đặt trước `/{exam_id}`):
    - `GET /api/exams` & `GET /api/exams/{exam_id}` → `list_exams` (`escape_like`), `get_exam` → `hydrate_exams`
    - `POST /api/exams` & `PATCH /api/exams/{exam_id}` → `create_exam`, `update_exam` → `_verify_refs`, `_verify_question_ids`, `_insert_sections_and_items`
    - `PUT /api/exams/{exam_id}/structure` → `update_exam_structure` → thay thế toàn bộ `ExamSection` & `ExamItem`
    - `POST /api/exams/from-import/{import_job_id}` → `create_exams_from_import` → gom nhóm `ImportItem` đã duyệt theo `exam_index` → tạo các `Exam`, `ExamSection` (theo thứ tự `_PART_ORDER`: I, II, III, IV), `ExamItem` (và tùy chọn tạo luôn `ExamCollection`)
    - `DELETE /api/exams/{exam_id}` → `delete_exam` (bắt `IntegrityError`, `rollback()`, ném `ConflictError` 409 nếu đề đang thuộc tuyển tập)
  - → DB Models: `Exam` (`exams`), `ExamSection` (`exam_sections`), `ExamItem` (`exam_items`), `ExamCollection` (`exam_collections`), `ExamCollectionItem` (`exam_collection_items`), `ImportJob` (`import_jobs`), `ImportItem` (`import_items`).

### Luồng 9: ExamCollection (Tuyển tập / Booklet nhiều đề)
- **Mục đích:** Gom nhiều đề thi thành tuyển tập/sách đề, cấu hình trang bìa (`cover_config_json`), lời nói đầu (`foreword_markdown`), mục lục (`include_toc`), và bố cục lời giải (`interleaved` | `end_of_book`).
- **Truy vết đầy đủ:**
  - Pages: `CollectionsPage` (`pages/CollectionsPage/`), `CollectionDetailPage` (`pages/CollectionDetailPage/`)
  - → Hooks (`api/hooks/collections.ts`): `useCollections()`, `useCollection()`, `useCreateCollection()`, `useUpdateCollection()`, `useDeleteCollection()`, `useUpdateCollectionItems()`
  - → Routes (`routes/collections.py`):
    - `GET /api/collections`, `POST /api/collections`, `GET /api/collections/{collection_id}`, `PATCH /api/collections/{collection_id}`, `PUT /api/collections/{collection_id}/items`, `DELETE /api/collections/{collection_id}`
    - → `services.collections.service`: `list_collections` (`escape_like`), `create_collection`, `get_collection`, `update_collection`, `update_collection_items`, `delete_collection` → `hydrate_collections`, `_verify_collection_refs`
  - → DB Models: `ExamCollection` (`exam_collections`), `ExamCollectionItem` (`exam_collection_items`), `Exam` (`exams`), `BrandingProfile` (`branding_profiles`).

### Luồng 10: Branding Profiles (Hồ sơ thương hiệu)
- **Mục đích:** Quản lý thông tin đơn vị/tác giả, logo/watermark, bảng màu (`primary_color_hex`, `accent_color_hex`), phông chữ OpenType (`tex_gyre_termes`, `stix_two`, `libertine`, `new_cm`), và chuyển đổi mặc định nguyên tử.
- **Truy vết đầy đủ:**
  - Page: `BrandingPage` + `BrandingPreviewCard` (`pages/BrandingPage/`)
  - → Hooks (`api/hooks/branding.ts`, `api/hooks/assets.ts`): `useBrandingProfiles()`, `useCreateBranding()`, `useUpdateBranding()`, `useDeleteBranding()`, `uploadAssetFile()`
  - → Routes (`routes/branding.py`):
    - `GET /api/branding` → `list_branding_profiles`
    - `POST /api/branding` → `create_branding_profile` (kiểm tra asset logo qua `verify_optional_asset`, bỏ cờ `is_default` ở các hồ sơ cũ nếu hồ sơ mới mặc định)
    - `PATCH /api/branding/{profile_id}` → `update_branding_profile` (chặn bỏ mặc định nếu là hồ sơ mặc định duy nhất → `ConflictError` 409)
    - `DELETE /api/branding/{profile_id}` → `delete_branding_profile` (chặn xóa hồ sơ mặc định duy nhất → `ConflictError` 409)
  - → Validation schema: `schemas/branding.py` gọi `validate_font_key` (`core/fonts.py`).
  - → DB Model: `BrandingProfile` (`branding_profiles`), `Asset` (`assets`).

### Luồng 11: Export PDF / TEX_ZIP / DOCX / XLSX / CSV, SSE & Tải tệp bảo vệ (+ Health / Blueprints / Tags)
- **Mục đích:** Xuất đề đơn hoặc tuyển tập sang 5 định dạng (`pdf`, `tex_zip`, `docx`, `xlsx`, `csv`) theo 3 chế độ (`exam_only`, `answer_key`, `full_solution`), theo dõi tiến độ SSE, xem log lỗi LaTeX, và tải tệp qua endpoint bảo vệ (không lộ ra `/media/*`). Kèm các luồng đọc nền tảng `health`, `blueprints`, `tags`.
- **Truy vết đầy đủ:**
  - UI: `ExportModal` (`components/export/ExportModal.tsx`) gọi từ `ExamsPage`, `ExamDetailPage`, `CollectionsPage`, `CollectionDetailPage`; và `ExportsPage` + `ToolchainStatusBar` (`pages/ExportsPage/`)
  - → Hooks (`api/hooks/exports.ts`, `api/hooks/jobs.ts`): `useToolchainStatus()`, `useStartExport()`, `useExportJobs()`, `useExportJob()`, `useExportLog()`, `useJobRecord()` + `EventSource("/api/jobs/{id}/events")`
  - → Routes (`routes/exports.py` — `/toolchain-status` đặt trước `/{export_id}`):
    - `GET /api/exports/toolchain-status` → `get_toolchain_status` → `ToolchainRunner.check_health` (`core/toolchain.py`)
    - `POST /api/exports` → `start_export` → `services.exports.service.start_export` (tạo `JobRecord` + `await db.flush()` + `ExportJob`, gọi `dispatcher.enqueue_export_job`)
    - `GET /api/exports`, `GET /api/exports/{export_id}`, `GET /api/exports/{export_id}/log` → `list_export_jobs`, `get_export_job`, `get_export_log`
    - `GET /api/exports/{export_id}/download` → `download_export_output` → `resolve_export_download` (gắn `Content-Disposition`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, hỗ trợ `X-Accel-Redirect`)
  - → Dispatcher & Worker: `services.jobs.dispatcher.enqueue_export_job` → (`inline` | ARQ `workers.export_tasks.process_export_task`) → `services.exports.runner.run_export_job`
  - → Export Engines (`services/exports/`):
    - `pdf` / `tex_zip`: `build_exam_latex` / `build_collection_latex` (`latex_builder.py`, `latex_escape.py`, `variation_table.render_variation_table_tkz_tab`, `function_plot_2d.render_function_plot_pgfplots`) → `compile_latex_to_pdf` (`xelatex_runner.py`, chạy 2-pass `XeLaTeX` trong `isolated_job_dir` qua `ToolchainRunner`, chặn macro cấm bằng `assert_safe_latex`) hoặc `build_tex_zip_bytes`
    - `docx`: `export_exam_docx` / `export_collection_docx` (`docx_exporter.py`) → `batch_latex_to_omml` (`omml_writer.py`: batch `pandoc` theo chunk 400 + fallback `latex2mathml` → `_MathMLToOmmlConverter`) + `svg_bytes_to_png` / `compile_tikz_to_svg` (`services/figures/`)
    - `xlsx` / `csv`: `export_exams_xlsx` / `export_exams_csv` (`spreadsheet_exporter.py`, preset `general`/`azota`/`zipgrade`/`qm`, CSV UTF-8 BOM)
  - → Luồng nền tảng đi kèm:
    - **Health:** `GET /api/health` (`routes/health.py`) → `services.health.service.check_health` (`SELECT 1`).
    - **Blueprints:** `useBlueprints()` → `GET /api/blueprints`, `GET /api/blueprints/{code}` (`routes/blueprints.py`) → `services.blueprints.service.{list_blueprints, get_blueprint, load_validation_profile}` → `ExamBlueprint` (`exam_blueprints`).
    - **Tags:** `useTags()`, `useCreateTag()` → `GET /api/tags`, `POST /api/tags` (`routes/tags.py`) → `services.tags.service.{list_tags, get_or_create_tag, ensure_tag_ids, slugify_tag}` → `Tag` (`tags`).
  - → DB Models: `ExportJob` (`export_jobs`), `JobRecord` (`job_records`), `Exam` (`exams`), `ExamCollection` (`exam_collections`), `BrandingProfile` (`branding_profiles`), `Asset` (`assets`).

---

## 3. Bản đồ `core/` & `services/common/`

> **Mục đích đánh giá ảnh hưởng (Impact Analysis):** Bảng dưới đây liệt kê toàn bộ symbol public và **danh sách module đang gọi trực tiếp** (xác minh từ AST trên đĩa) để đánh giá rủi ro trước khi chỉnh sửa lớp dùng chung.

| Module | Class / Hàm Public & Tham số chính | Các module đang gọi tới |
|---|---|---|
| `app/core/config.py` | `DEFAULT_DEV_SECRET`, `DEFAULT_OWNER_ID`, `Settings` (field cấu hình DB, Redis, `task_execution_mode`, storage, `app_access_key`, `app_secret_key`, `tex_execution_mode`, `tex_docker_container`, timeout...), `Settings.validate_security_settings()`, `get_settings()` | `core/{security,toolchain}.py`, `db/session.py`, `main.py`, `routes/{access,assets,deps,exports,health,imports,media}.py`, `services/access/service.py`, `services/assets/{media_service,vector_service}.py`, `services/{branding,collections,exams,health,questions}/service.py`, `services/exports/{runner,service}.py`, `services/imports/{runner,service}.py`, `services/jobs/dispatcher.py`, `workers/settings.py` |
| `app/core/exceptions.py` | `AppError(detail, *, status_code=None, headers=None)`, `BadRequestError` (400), `UnauthorizedError` (401), `NotFoundError` (404), `ConflictError` (409), `UnprocessableError` (422), `register_exception_handlers(app)` | `main.py`, `services/{access,blueprints,branding,collections,exams,imports,jobs,questions,taxonomy}/service.py`, `services/assets/{media_service,vector_service}.py`, `services/exports/service.py` |
| `app/core/fonts.py` | `DEFAULT_FONT_KEY`, `FONT_MAP`, `validate_font_key(font_key)`, `resolve_font_family(font_key)` | `schemas/branding.py`, `services/assets/vector_service.py`, `services/exports/__init__.py`, `services/exports/latex_builder.py`, `services/figures/tikz_compiler.py` |
| `app/core/security.py` | `ACCESS_COOKIE_NAME`, `ACCESS_COOKIE_TTL_SECONDS`, `create_access_cookie_token(access_key, secret_key, ttl_seconds)`, `verify_access_cookie_token(token, access_key, secret_key)`, `verify_access_key(candidate, expected)`, `is_request_authenticated(headers, cookies, settings)`, `AccessKeyMiddleware`, `encrypt_secret(plaintext, secret_key)`, `decrypt_secret(ciphertext, secret_key)`, `mask_secret(plaintext)` | `main.py`, `routes/access.py`, `services/access/service.py` |
| `app/core/storage.py` | `sanitize_svg(svg_bytes)`, `StoredObject`, `StorageBackend` (`put_bytes`, `put_raw_key`, `get_bytes`, `get_path`, `delete`, `exists`, `url`), `LocalVolumeStorage(root)` | `main.py`, `routes/{assets,deps,exports,imports,media}.py`, `services/assets/{media_service,vector_service}.py`, `services/exports/{runner,service}.py`, `services/figures/{svg_rasterizer,tikz_compiler}.py`, `services/imports/{runner,service}.py`, `services/jobs/dispatcher.py` |
| `app/core/toolchain.py` | `MAX_LOG_BYTES`, `assert_safe_latex(tex)`, `extract_latex_error(log_text)`, `isolated_job_dir(base_dir)`, `ToolchainResult` (`ok`, `combined_log`), `ToolchainRunner(settings)` (`build_command`, `run_xelatex`, `run_dvisvgm`, `run_pandoc`, `run_rsvg_convert`, `check_health`) | `services/assets/vector_service.py`, `services/exports/{__init__,docx_exporter,latex_builder,omml_writer,runner,service,xelatex_runner}.py`, `services/figures/{svg_rasterizer,tikz_compiler}.py` |
| `app/services/common/blocks.py` | `has_substantive_blocks(blocks)`, `collect_asset_refs_from_blocks(blocks, asset_ids, asset_shas)`, `collect_asset_ids(stem_blocks, payload_json, solution_blocks)`, `collect_question_asset_refs(q, asset_ids, asset_shas)`, `blocks_reference_shas(blocks, target_shas)`, `question_references_shas(q, target_shas)`, `rewrite_blocks_assets(blocks, asset_map)`, `rewrite_payload_assets(payload, asset_map)`, `inject_asset_urls_in_blocks(blocks, assets_by_id)`, `inject_asset_urls_in_payload(payload, assets_by_id)` | `services/exports/runner.py`, `services/imports/runner.py`, `services/imports/service.py`, `services/questions/service.py` |
| `app/services/common/queries.py` | `escape_like(value)` | `services/collections/service.py`, `services/exams/service.py`, `services/questions/service.py` |

---

## 4. Danh mục chi tiết Backend

### 4.1. `app/db/`, `app/models/` (12 files — 19 ORM models / 19 bảng DB) & `app/schemas/` (13 files)

- **Database (`app/db/`):**
  - `db/base.py`: `utc_now()`, `Base`, `UUIDPrimaryKeyMixin`, `TimestampMixin`.
  - `db/session.py`: `get_engine()`, `get_sessionmaker()`, `get_db_session()`.
- **ORM Models (`app/models/` — export đầy đủ tại `app/models/__init__.py`):**

| File Model | Class ORM | Tên bảng DB |
|---|---|---|
| `models/user.py` | `User` | `users` |
| `models/taxonomy.py` | `TaxonomyNode` | `taxonomy_nodes` |
| `models/tag.py` | `Tag` | `tags` |
| `models/asset.py` | `Asset` | `assets` |
| `models/blueprint.py` | `ExamBlueprint` | `exam_blueprints` |
| `models/question.py` | `Question`, `QuestionVersion`, `QuestionTaxonomy`, `QuestionTag` | `questions`, `question_versions`, `question_taxonomy`, `question_tags` |
| `models/import_job.py` | `ImportJob`, `ImportItem` | `import_jobs`, `import_items` |
| `models/job_record.py` | `JobRecord` | `job_records` |
| `models/branding.py` | `BrandingProfile` | `branding_profiles` |
| `models/exam.py` | `Exam`, `ExamSection`, `ExamItem` | `exams`, `exam_sections`, `exam_items` |
| `models/collection.py` | `ExamCollection`, `ExamCollectionItem` | `exam_collections`, `exam_collection_items` |
| `models/export_job.py` | `ExportJob` | `export_jobs` |

- **Pydantic Schemas (`app/schemas/`):**
  - `schemas/access.py`: `AccessStatusOut`, `AccessVerifyIn`, `AccessVerifyOut`
  - `schemas/blocks.py`: `RichTextBlock`, `GroupedStatsGroup`, `GroupedStatsSeries`, `GroupedStatsTableBlock`, `GenericTableBlock`, `FigureRefBlock`, `extract_blocks_text()`, `extract_search_text()`
  - `schemas/blueprints.py`: `ExamBlueprintOut`
  - `schemas/branding.py`: `BrandingProfileCreate`, `BrandingProfileUpdate`, `BrandingProfileOut`
  - `schemas/collections.py`: `ExamCollectionItemIn`, `ExamCollectionItemOut`, `ExamCollectionCreate`, `ExamCollectionUpdate`, `ExamCollectionItemsUpdate`, `ExamCollectionOut`, `ExamCollectionDetailOut`
  - `schemas/exams.py`: `ExamItemIn`, `ExamItemOut`, `ExamSectionIn`, `ExamSectionOut`, `ExamCreate`, `ExamUpdate`, `ExamStructureUpdate`, `ExamOut`, `ExamDetailOut`, `FromImportExamsRequest`, `FromImportExamsOut`
  - `schemas/exports.py`: `ExportCreate`, `ExportJobOut`, `ToolchainToolStatus`, `ToolchainStatusOut`, `ExportLogOut`
  - `schemas/figures.py`: `VariationPoint`, `VariationTableSpec`, `PlotCurve`, `PlotAsymptote`, `PlotPoint`, `PlotHorizontalLine`, `FunctionPlot2DSpec`, `VectorAssetCreate`, `VectorAssetUpdate`, `VectorAssetOut`, `TikzPreviewRequest`, `TikzPreviewResponse`, `TikzTemplateOut`
  - `schemas/imports.py`: `ImportJobOut`, `ImportItemOut`, `ImportItemUpdate`, `ApproveCleanResult`
  - `schemas/jobs.py`: `JobRecordOut`
  - `schemas/payloads.py`: `McqOption`, `McqPayload`, `TrueFalseStatement`, `TrueFalsePayload`, `ShortAnswerPayload`, `EssaySubQuestion`, `EssayPayload`, `validate_payload_for_type()`
  - `schemas/questions.py`: `AssetOut`, `QAWarningsItem`, `QuestionCreate`, `QuestionUpdate`, `QuestionVersionOut`, `QuestionOut`, `QuestionListOut`
  - `schemas/taxonomy.py`: `TaxonomyCreate`, `TaxonomyUpdate`, `TaxonomyNodeOut`, `TagCreate`, `TagOut`

### 4.2. `app/services/*` (16 module chức năng & engine)

| Module Service | File chính | Hàm / Class Public |
|---|---|---|
| `services/access/` | `service.py` | `is_gate_enabled`, `get_access_status`, `verify_and_issue_cookie_token`, `build_logout_status` |
| `services/assets/` | `media_service.py` | `MediaServeResolution`, `resolve_media_asset_response`, `upsert_image_or_svg_bytes`, `upload_media_asset` |
| `services/assets/` | `vector_service.py` | `to_vector_asset_out`, `list_vector_assets`, `create_vector_asset`, `list_templates`, `preview_tikz`, `update_vector_asset`, `get_vector_asset` |
| `services/blueprints/` | `service.py` | `list_blueprints`, `get_blueprint`, `load_validation_profile` |
| `services/branding/` | `service.py` | `verify_optional_asset`, `list_branding_profiles`, `create_branding_profile`, `update_branding_profile`, `delete_branding_profile` |
| `services/collections/` | `service.py` | `hydrate_collections`, `list_collections`, `create_collection`, `get_collection`, `update_collection`, `update_collection_items`, `delete_collection` |
| `services/common/` | `blocks.py`, `queries.py` | Xem [Mục 3](#3-bản-đồ-core--servicescommon) |
| `services/exams/` | `service.py` | `hydrate_exams`, `list_exams`, `create_exam`, `create_exams_from_import`, `get_exam`, `update_exam`, `update_exam_structure`, `delete_exam` |
| `services/exports/` | `service.py`, `runner.py`, `models.py`, `latex_escape.py`, `latex_builder.py`, `xelatex_runner.py`, `omml_writer.py`, `docx_exporter.py`, `spreadsheet_exporter.py` | `service`: `ExportDownloadResolution`, `get_toolchain_status`, `start_export`, `list_export_jobs`, `get_export_job`, `get_export_log`, `resolve_export_download`; `runner`: `run_export_job`; `latex_builder`: `build_exam_latex`, `build_collection_latex`, `build_tex_zip_bytes`; `xelatex_runner`: `compile_latex_to_pdf`; `docx_exporter`: `export_exam_docx`, `export_collection_docx`; `omml_writer`: `split_math_segments`, `latex_to_omml_fallback`, `batch_latex_to_omml`; `spreadsheet_exporter`: `export_exams_xlsx`, `export_exams_csv` |
| `services/figures/` | `expr_parser.py`, `variation_table.py`, `function_plot_2d.py`, `tikz_templates.py`, `tikz_compiler.py`, `svg_rasterizer.py` | `validate_math_expr`, `compile_math_expr`, `to_pgfplots_expr`, `render_variation_table_svg`, `render_variation_table_tkz_tab`, `render_function_plot_svg`, `render_function_plot_pgfplots`, `list_tikz_templates`, `TikzCompileResult`, `compute_tikz_cache_key`, `build_standalone_tikz_doc`, `compile_tikz_to_svg`, `svg_bytes_to_png`, `svg_bytes_to_pdf` |
| `services/health/` | `service.py` | `check_health` |
| `services/imports/` | `service.py`, `runner.py`, `unified_service.py` | `service`: `start_docx_import`, `list_import_jobs`, `get_import_job`, `list_import_items`, `update_import_item`, `approve_import_item`, `reject_import_item`, `approve_clean_items`; `runner`: `run_docx_import_job`; `unified_service`: `serialize_parsed_result_to_markdown`, `convert_document_to_workspace`, `preview_markdown_questions`, `direct_commit_questions` |
| `services/ingestion/` | `docx_reader.py`, `omml_to_latex.py`, `table_classifier.py`, `segmenter.py`, `matcher.py`, `qa_validator.py`, `tex_parser.py` | `read_docx_bytes`, `omml_element_to_latex`, `convert_omml_xml`, `classify_table`, `detect_part_header`, `extract_combined_streams`, `extract_answer_keys_from_nodes`, `extract_exam_stream`, `extract_solution_stream`, `parse_docx_combined`, `parse_docx_split_pair`, `validate_question_draft`, `validate_exam_section_points`, `convert_tex_to_markdown` |
| `services/ocr/` | `service.py`, `markdown_importer.py` | `service`: `check_ocr_health`, `inspect_ocr_upload`, `create_ocr_session`, `run_ocr_page`, `run_ocr_region`, `commit_ocr_to_import_job`; `markdown_importer`: `extract_referenced_image_filenames`, `extract_referenced_media_keys`, `markdown_to_doc_nodes`, `parse_ocr_markdown_to_import_result` (`_count_unescaped_double_dollars`, `_is_structural_boundary_line`, `_escape_percent_in_math`) |
| `services/jobs/` | `service.py`, `dispatcher.py` | `service`: `get_job_record`, `ensure_job_exists`, `update_job_record`, `stream_job_progress_events`; `dispatcher`: `enqueue_docx_import`, `enqueue_export_job` |
| `services/questions/` | `service.py` | `make_question_snapshot`, `replace_question_links`, `hydrate_questions`, `list_questions`, `create_question`, `get_question`, `update_question`, `delete_question`, `list_question_versions`, `restore_question_version` |
| `services/tags/` | `service.py` | `slugify_tag`, `list_tags`, `get_or_create_tag`, `ensure_tag_ids` |
| `services/taxonomy/` | `service.py` | `build_taxonomy_tree`, `get_taxonomy_tree`, `create_taxonomy_node`, `update_taxonomy_node`, `delete_taxonomy_node` |

### 4.3. `app/routes/*` & `app/workers/*` — Bảng ánh xạ REST Endpoints (60 endpoints)

- **Entrypoint & Dependency:**
  - `app/main.py`: `create_app()`, `app` — gắn `register_exception_handlers`, `register_routes`, `AccessKeyMiddleware`.
  - `app/routes/__init__.py`: `register_routes(app)` — đăng ký 14 router theo thứ tự ưu tiên cố định.
  - `app/routes/deps.py`: `get_app_settings`, `get_storage`, `get_db`, `DEFAULT_OWNER_ID`.
  - `app/workers/settings.py`: `WorkerSettings` (`functions = [process_docx_import_task, process_export_task]`, `on_shutdown`).
  - `app/workers/import_tasks.py`: `process_docx_import_task` → `services.imports.runner.run_docx_import_job`.
  - `app/workers/export_tasks.py`: `process_export_task` → `services.exports.runner.run_export_job`.

| Method | Path | Route File & Hàm | Service Function |
|---|---|---|---|
| `GET` | `/api/health` | `routes/health.py#healthcheck` | `services.health.service.check_health` |
| `GET` | `/api/access/status` | `routes/access.py#access_status` | `services.access.service.get_access_status` |
| `POST` | `/api/access/verify` | `routes/access.py#access_verify` | `services.access.service.verify_and_issue_cookie_token` |
| `POST` | `/api/access/logout` | `routes/access.py#access_logout` | `services.access.service.build_logout_status` |
| `GET` | `/media/{key:path}` | `routes/media.py#serve_media` | `services.assets.media_service.resolve_media_asset_response` |
| `POST` | `/api/assets/upload` | `routes/media.py#upload_asset` | `services.assets.media_service.upload_media_asset` |
| `GET` | `/api/assets/vector` | `routes/assets.py#list_vector_assets` | `services.assets.vector_service.list_vector_assets` |
| `POST` | `/api/assets/vector` | `routes/assets.py#create_vector_asset` | `services.assets.vector_service.create_vector_asset` |
| `GET` | `/api/assets/tikz/templates` | `routes/assets.py#get_tikz_templates` | `services.assets.vector_service.list_templates` |
| `POST` | `/api/assets/tikz/preview` | `routes/assets.py#preview_tikz` | `services.assets.vector_service.preview_tikz` |
| `PATCH` | `/api/assets/vector/{asset_id}` | `routes/assets.py#update_vector_asset` | `services.assets.vector_service.update_vector_asset` |
| `GET` | `/api/assets/{asset_id}` | `routes/assets.py#get_asset` | `services.assets.vector_service.get_vector_asset` |
| `GET` | `/api/branding` | `routes/branding.py#list_branding_profiles` | `services.branding.service.list_branding_profiles` |
| `POST` | `/api/branding` | `routes/branding.py#create_branding_profile` | `services.branding.service.create_branding_profile` |
| `PATCH` | `/api/branding/{profile_id}` | `routes/branding.py#update_branding_profile` | `services.branding.service.update_branding_profile` |
| `DELETE` | `/api/branding/{profile_id}` | `routes/branding.py#delete_branding_profile` | `services.branding.service.delete_branding_profile` |
| `GET` | `/api/taxonomy/tree` | `routes/taxonomy.py#get_taxonomy_tree` | `services.taxonomy.service.get_taxonomy_tree` |
| `POST` | `/api/taxonomy` | `routes/taxonomy.py#create_taxonomy_node` | `services.taxonomy.service.create_taxonomy_node` |
| `PATCH` | `/api/taxonomy/{node_id}` | `routes/taxonomy.py#update_taxonomy_node` | `services.taxonomy.service.update_taxonomy_node` |
| `DELETE` | `/api/taxonomy/{node_id}` | `routes/taxonomy.py#delete_taxonomy_node` | `services.taxonomy.service.delete_taxonomy_node` |
| `GET` | `/api/tags` | `routes/tags.py#list_tags` | `services.tags.service.list_tags` |
| `POST` | `/api/tags` | `routes/tags.py#create_tag` | `services.tags.service.get_or_create_tag` |
| `GET` | `/api/blueprints` | `routes/blueprints.py#list_blueprints` | `services.blueprints.service.list_blueprints` |
| `GET` | `/api/blueprints/{code}` | `routes/blueprints.py#get_blueprint` | `services.blueprints.service.get_blueprint` |
| `GET` | `/api/questions` | `routes/questions.py#list_questions` | `services.questions.service.list_questions` |
| `POST` | `/api/questions` | `routes/questions.py#create_question` | `services.questions.service.create_question` |
| `GET` | `/api/questions/{question_id}` | `routes/questions.py#get_question` | `services.questions.service.get_question` |
| `PATCH` | `/api/questions/{question_id}` | `routes/questions.py#update_question` | `services.questions.service.update_question` |
| `DELETE` | `/api/questions/{question_id}` | `routes/questions.py#delete_question` | `services.questions.service.delete_question` |
| `GET` | `/api/questions/{question_id}/versions` | `routes/questions.py#list_question_versions` | `services.questions.service.list_question_versions` |
| `POST` | `/api/questions/{question_id}/versions/{version_id}/restore` | `routes/questions.py#restore_question_version` | `services.questions.service.restore_question_version` |
| `POST` | `/api/imports/convert-document` | `routes/imports.py#convert_document` | `services.imports.unified_service.convert_document_to_workspace` |
| `POST` | `/api/imports/preview-markdown` | `routes/imports.py#preview_markdown` | `services.imports.unified_service.preview_markdown_questions` |
| `POST` | `/api/imports/direct-commit` | `routes/imports.py#direct_commit` | `services.imports.unified_service.direct_commit_questions` |
| `POST` | `/api/imports/docx` | `routes/imports.py#start_docx_import` | `services.imports.service.start_docx_import` |
| `GET` | `/api/imports` | `routes/imports.py#list_import_jobs` | `services.imports.service.list_import_jobs` |
| `GET` | `/api/imports/{job_id}` | `routes/imports.py#get_import_job` | `services.imports.service.get_import_job` |
| `GET` | `/api/imports/{job_id}/items` | `routes/imports.py#list_import_items` | `services.imports.service.list_import_items` |
| `PATCH` | `/api/imports/{job_id}/items/{item_id}` | `routes/imports.py#update_import_item` | `services.imports.service.update_import_item` |
| `POST` | `/api/imports/{job_id}/items/{item_id}/approve` | `routes/imports.py#approve_import_item` | `services.imports.service.approve_import_item` |
| `POST` | `/api/imports/{job_id}/items/{item_id}/reject` | `routes/imports.py#reject_import_item` | `services.imports.service.reject_import_item` |
| `POST` | `/api/imports/{job_id}/approve-clean` | `routes/imports.py#approve_clean_items` | `services.imports.service.approve_clean_items` |
| `GET` | `/api/exams` | `routes/exams.py#list_exams` | `services.exams.service.list_exams` |
| `POST` | `/api/exams` | `routes/exams.py#create_exam` | `services.exams.service.create_exam` |
| `POST` | `/api/exams/from-import/{import_job_id}` | `routes/exams.py#create_exams_from_import` | `services.exams.service.create_exams_from_import` |
| `GET` | `/api/exams/{exam_id}` | `routes/exams.py#get_exam` | `services.exams.service.get_exam` |
| `PATCH` | `/api/exams/{exam_id}` | `routes/exams.py#update_exam` | `services.exams.service.update_exam` |
| `DELETE` | `/api/exams/{exam_id}` | `routes/exams.py#delete_exam` | `services.exams.service.delete_exam` |
| `PUT` | `/api/exams/{exam_id}/structure` | `routes/exams.py#update_exam_structure` | `services.exams.service.update_exam_structure` |
| `GET` | `/api/collections` | `routes/collections.py#list_collections` | `services.collections.service.list_collections` |
| `POST` | `/api/collections` | `routes/collections.py#create_collection` | `services.collections.service.create_collection` |
| `GET` | `/api/collections/{collection_id}` | `routes/collections.py#get_collection` | `services.collections.service.get_collection` |
| `PATCH` | `/api/collections/{collection_id}` | `routes/collections.py#update_collection` | `services.collections.service.update_collection` |
| `DELETE` | `/api/collections/{collection_id}` | `routes/collections.py#delete_collection` | `services.collections.service.delete_collection` |
| `PUT` | `/api/collections/{collection_id}/items` | `routes/collections.py#update_collection_items` | `services.collections.service.update_collection_items` |
| `GET` | `/api/exports/toolchain-status` | `routes/exports.py#get_toolchain_status` | `services.exports.service.get_toolchain_status` |
| `POST` | `/api/exports` | `routes/exports.py#start_export` | `services.exports.service.start_export` |
| `GET` | `/api/exports` | `routes/exports.py#list_export_jobs` | `services.exports.service.list_export_jobs` |
| `GET` | `/api/exports/{export_id}` | `routes/exports.py#get_export_job` | `services.exports.service.get_export_job` |
| `GET` | `/api/exports/{export_id}/log` | `routes/exports.py#get_export_log` | `services.exports.service.get_export_log` |
| `GET` | `/api/exports/{export_id}/download` | `routes/exports.py#download_export_output` | `services.exports.service.resolve_export_download` |
| `GET` | `/api/jobs/{job_id}` | `routes/jobs.py#get_job_status` | `services.jobs.service.get_job_record` |
| `GET` | `/api/jobs/{job_id}/events` | `routes/jobs.py#stream_job_events` | `services.jobs.service.{ensure_job_exists, stream_job_progress_events}` |

---

## 5. Danh mục chi tiết Frontend

### 5.1. Điều hướng `App.tsx` & `pages/*` (18 thư mục trang)

| Route (`App.tsx`) | Thư mục Trang | Các file trong thư mục | Hooks (`api/hooks`) & Shared Components sử dụng |
|---|---|---|---|
| `/` (và `*`) | `pages/HomePage/` | `index.ts`, `HomePage.tsx` | `useQuestions`, `useExams`, `useCollections`, `useOcrHealth`, `useAiStatus` |
| `/guide` | `pages/UserGuidePage/` | `index.ts`, `UserGuidePage.tsx`, `guideData.ts`, `UserGuidePage.test.tsx` | `MathText`, `PageHeader` |
| `/latex` | `pages/LatexStudioPage/` | `index.ts`, `LatexStudioPage.tsx` | `LatexComposerPanel`, `PageHeader` |
| `/questions` | `pages/QuestionsPage/` | `index.ts`, `QuestionsPage.tsx` | `useQuestions`, `useDeleteQuestion`, `useTaxonomyTree`, `useTags`; `QuestionCardBody`, `PageHeader`, `EmptyState` |
| `/questions/new`, `/questions/:id/edit` | `pages/QuestionEditorPage/` | `index.ts`, `QuestionEditorPage.tsx`, `BlockListEditor.tsx`, `BlockListEditor.test.tsx`, `blockOrder.ts`, `VersionHistoryPanel.tsx`, `defaults.ts` | `useQuestion`, `useQuestionVersions`, `useCreateQuestion`, `useUpdateQuestion`, `useRestoreQuestionVersion`, `useCheckTextDuplicates`, `useAiStatus`, `useAiSolveQuestion`, `useAiGenerateVariant`, `useAiDraftTemplate`, `useCreateTemplate`, `useTaxonomyTree`, `useTags`, `useCreateTag`, `uploadAssetFile`, `useCreateVectorAsset`, `useUpdateVectorAsset`; `VariationTableBuilder`, `FunctionPlot2DBuilder`, `TikZEditorModal`, `GroupedStatsTableEditor`, `QuestionCardBody`, `MathRichTextArea`, `LatexComposerModal` |
| `/import` (và `/imports`, `/ocr` redirect) | `pages/UnifiedImportPage/` | `index.ts`, `UnifiedImportPage.tsx`, `OcrSourceColumn.tsx`, `QuestionTemplateEditorColumn.tsx`, `EssayTemplateEditor.tsx`, `BlockFramesEditor.tsx`, `QuestionFinalPreviewColumn.tsx`, `draftHelpers.ts`, `draftHelpers.test.ts`, `fileDetector.ts`, `fileDetector.test.ts`, `UnifiedImportPage.test.tsx` | `useConvertDocument`, `usePreviewMarkdown`, `useDirectCommitImport`, `useOcrHealth`, `useOcrSession`, `useInspectOcrUpload`, `useCreateOcrSession`, `useRunOcrPage`, `useRunOcrRegion`, `uploadAssetFile`; `RegionCropCanvas`, `QuestionCardBody`, `GroupedStatsTableEditor`, `ImageInsertToolbar`, `MathRichTextArea` |
| `/imports` (legacy component kept) | `pages/ImportUploadPage/` | `index.ts`, `ImportUploadPage.tsx` | `useBlueprints`, `useImportJobs`, `useStartDocxImport`, `useJobRecord`; `PageHeader`, `StepProgress` |
| `/imports/:jobId` | `pages/ImportStagingPage/` | `index.ts`, `ImportStagingPage.tsx`, `ImportStagingPage.test.tsx`, `StagingQuickEditModal.tsx`, `helpers.ts` | `useImportJob`, `useImportItems`, `useUpdateImportItem`, `useApproveImportItem`, `useRejectImportItem`, `useApproveCleanItems`, `useCreateExamsFromImport`, `useAiStatus`, `useAiSuggestTags`, `useTaxonomyTree`; `QuestionCardBody`, `MathRichTextArea` |
| `/ocr` (legacy component kept) | `pages/OcrWorkbenchPage/` | `index.ts`, `OcrWorkbenchPage.tsx` | `useOcrHealth`, `useOcrSessions`, `useOcrSession`, `useInspectOcrUpload`, `useCreateOcrSession`, `useDeleteOcrSession`, `useRunOcrPage`, `useRunOcrRegion`, `usePostprocessOcrSession`, `useSaveOcrDraft`, `useCommitOcrToImport`, `useBlueprints`; `RegionCropCanvas`, `MathText`, `LatexComposerModal`, `PageHeader`, `StepProgress` |
| `/taxonomy` | `pages/TaxonomyPage/` | `index.ts`, `TaxonomyPage.tsx`, `TaxonomyBranch.tsx` | `useTaxonomyTree`, `useCreateTaxonomy`, `useUpdateTaxonomy`, `useDeleteTaxonomy` |
| `/blueprints` | `pages/BlueprintsPage/` | `index.ts`, `BlueprintsPage.tsx`, `blueprintHelpers.ts`, `blueprintHelpers.test.ts` | `useBlueprints`, `useCreateBlueprint`, `useUpdateBlueprint`, `useDeleteBlueprint`; `PageHeader` |
| `/templates` | `pages/TemplatesPage/` | `index.ts`, `TemplatesPage.tsx`, `starterTemplates.ts`, `starterTemplates.test.ts` | `useTemplates`, `useCreateTemplate`, `useUpdateTemplate`, `useDeleteTemplate`, `usePreviewTemplateDraft`, `useGenerateQuestionsFromTemplate`; `QuestionCardBody`, `PageHeader` |
| `/exams` | `pages/ExamsPage/` | `index.ts`, `ExamsPage.tsx`, `MatrixGeneratorModal.tsx` | `useExams`, `useCreateExam`, `useDeleteExam`, `useGenerateExamFromMatrix`, `useBlueprints`, `useBrandingProfiles`, `useTaxonomyTree`; `ExportModal` |
| `/exams/:id` | `pages/ExamDetailPage/` | `index.ts`, `ExamDetailPage.tsx`, `ExamSectionItemRow.tsx`, `ExamVariantsPanel.tsx`, `QuestionPickerModal.tsx` | `useExam`, `useUpdateExam`, `useUpdateExamStructure`, `useSwapExamItem`, `useExamDuplicates`, `useExamVariants`, `useGenerateExamVariants`, `useDeleteExamVariant`, `useBlueprints`, `useBrandingProfiles`, `useTaxonomyTree`, `useQuestion`, `useQuestions`; `ExportModal`, `QuestionCardBody` |
| `/collections` | `pages/CollectionsPage/` | `index.ts`, `CollectionsPage.tsx` | `useCollections`, `useCreateCollection`, `useDeleteCollection`, `useBrandingProfiles`; `ExportModal` |
| `/collections/:id` | `pages/CollectionDetailPage/` | `index.ts`, `CollectionDetailPage.tsx` | `useCollection`, `useUpdateCollection`, `useUpdateCollectionItems`, `useExams`, `useBrandingProfiles`; `ExportModal` |
| `/branding` | `pages/BrandingPage/` | `index.ts`, `BrandingPage.tsx`, `BrandingPreviewCard.tsx`, `formUtils.ts` | `useBrandingProfiles`, `useCreateBranding`, `useUpdateBranding`, `useDeleteBranding`, `uploadAssetFile` |
| `/exports` | `pages/ExportsPage/` | `index.ts`, `ExportsPage.tsx`, `ToolchainStatusBar.tsx` | `useExportJobs`, `useExportLog`, `useToolchainStatus` |
| `/settings/ai` | `pages/AiSettingsPage/` | `index.ts`, `AiSettingsPage.tsx` | `useAiStatus`, `useAiProviders`, `useCreateAiProvider`, `useUpdateAiProvider`, `useDeleteAiProvider`, `useTestAiProvider`, `useAiEmbedQuestions` |

### 5.2. `components/*`, `api/*` & `utils/labels.ts`

- **Shared Components (`frontend/src/components/`):**
  - `access/AccessGateModal.tsx`: `AccessGateModal` (`useAccessStatus`, `useVerifyAccessKey`).
  - `export/ExportModal.tsx`: `ExportModal` (`useBrandingProfiles`, `useStartExport`, `useExportJob`, `useExportLog`, `useJobRecord`, `EventSource`).
  - `figures/`: `safeMathExpr.ts` (`compileMathExpr`, `validateMathExpr`), `VariationTableView.tsx` (`VariationTableView`, `formatVariationToken`), `VariationTableBuilder.tsx` (`VariationTableBuilder`), `FunctionPlot2DView.tsx` (`FunctionPlot2DView`), `FunctionPlot2DBuilder.tsx` (`FunctionPlot2DBuilder`), `TikZEditorModal.tsx` (`TikZEditorModal`).
  - `layout/AppLayout.tsx`: `AppLayout` (sidebar phân nhóm 4 cụm + mobile drawer + topbar hành động nhanh & chỉ báo OCR/AI + nút khóa phiên khi bật `APP_ACCESS_KEY`).
  - `math/`: `MathText.tsx` (`MathText`), `MarkdownMathPreview.tsx` (`MarkdownMathPreview`), `ImageInsertToolbar.tsx` (`ImageInsertToolbar`, `extractClipboardImageFile`), `ContentBlocksRenderer.tsx` (`ContentBlocksRenderer`), `latexCatalog.ts` (`QUICK_LATEX_ITEMS`, `LATEX_CATEGORIES`, `insertLatexSnippet`, `validateLatexDraft`, `autoFixCommonLatex`), `LatexComposerPanel.tsx` (`LatexComposerPanel`), `LatexComposerModal.tsx` (`LatexComposerModal`), `MathRichTextArea.tsx` (`MathRichTextArea`).
  - `ocr/`: `RegionCropCanvas.tsx` (`RegionCropCanvas`, `computeNormalizedBox`, `clampNormalized`).
  - `questions/QuestionCardView.tsx`: `QuestionCardBody`.
  - `tables/`: `GroupedStatsTableView.tsx` (`GroupedStatsTableView`), `GroupedStatsTableEditor.tsx` (`GroupedStatsTableEditor`), `GenericTableView.tsx` (`GenericTableView`).
  - `ui/`: `ErrorBoundary.tsx` (`ErrorBoundary`), `PageHeader.tsx` (`PageHeader`), `EmptyState.tsx` (`EmptyState`), `StepProgress.tsx` (`StepProgress`), `index.ts`.
- **API Client, Hooks & Types (`frontend/src/api/`):**
  - `api/client.ts`: `UNAUTHORIZED_EVENT`, `ApiError`, `apiFetch<T>()`.
  - `api/types/` (`index.ts` re-export):
    - `common.ts`: `QAWarning`, `TaxonomyNode`, `Tag`, `ExamBlueprint`, `JobRecord`, `Asset`, `AccessStatus`.
    - `questions.ts`: `QuestionType`, `CognitiveLevel`, `QuestionStatus`, `RichTextBlock`, `GroupedStatsGroup`, `GroupedStatsSeries`, `GroupedStatsTableBlock`, `GenericTableBlock`, `FigureRefBlock`, `ContentBlock`, `McqOption`, `McqPayload`, `TrueFalseStatement`, `TrueFalsePayload`, `ShortAnswerPayload`, `EssaySubQuestion`, `EssayPayload`, `Question`, `QuestionListResponse`, `QuestionVersion`.
    - `figures.ts`: `VariationPoint`, `VariationTableSpec`, `PlotCurve`, `PlotAsymptote`, `PlotPoint`, `PlotHorizontalLine`, `FunctionPlot2DSpec`, `VectorAsset`, `TikzTemplate`, `TikzPreviewResponse`.
    - `imports.ts`: `ImportJob`, `ImportItem`, `UnifiedAsset`, `UnifiedConvertResponse`, `UnifiedPreviewRequest`, `UnifiedPreviewItem`, `UnifiedPreviewResponse`, `DirectCommitItemInput`, `DirectCommitRequest`, `DirectCommitResponse`.
    - `publishing.ts`: `BrandingProfile`, `ExamSection`, `ExamItem`, `Exam`, `ExamCollectionItem`, `ExamCollection`, `ExportJob`, `ToolchainToolStatus`, `ToolchainStatus`, `ExportLogResponse`, `FromImportExamsResult`.
  - `api/hooks/` (`index.ts` re-export):
    - `access.ts`: `useAccessStatus`, `useVerifyAccessKey`, `useLogoutAccess`.
    - `taxonomy.ts`: `useTaxonomyTree`, `useCreateTaxonomy`, `useUpdateTaxonomy`, `useDeleteTaxonomy`, `useTags`, `useCreateTag`, `useBlueprints`.
    - `questions.ts`: `QuestionFilters`, `useQuestions`, `useQuestion`, `useQuestionVersions`, `useCreateQuestion`, `useUpdateQuestion`, `useRestoreQuestionVersion`, `useDeleteQuestion`.
    - `assets.ts`: `uploadAssetFile`, `useVectorAssets`, `useCreateVectorAsset`, `useUpdateVectorAsset`, `useTikzTemplates`, `usePreviewTikz`.
    - `imports.ts`: `useImportJobs`, `useImportJob`, `useImportItems`, `useStartDocxImport`, `useUpdateImportItem`, `useApproveImportItem`, `useRejectImportItem`, `useApproveCleanItems`, `useConvertDocument`, `usePreviewMarkdown`, `useDirectCommitImport`.
    - `jobs.ts`: `useJobRecord`.
    - `branding.ts`: `useBrandingProfiles`, `useCreateBranding`, `useUpdateBranding`, `useDeleteBranding`.
    - `exams.ts`: `useExams`, `useExam`, `useCreateExam`, `useUpdateExam`, `useDeleteExam`, `useUpdateExamStructure`, `useCreateExamsFromImport`.
    - `collections.ts`: `useCollections`, `useCollection`, `useCreateCollection`, `useUpdateCollection`, `useDeleteCollection`, `useUpdateCollectionItems`.
    - `exports.ts`: `useExportJobs`, `useExportJob`, `useStartExport`, `useExportLog`, `useToolchainStatus`.
- **Utils (`frontend/src/utils/labels.ts`):** Toàn bộ `*_LABELS` tiếng Việt, `FlatTaxonomyOption`, `flattenTaxonomyTree`.

---

## 6. Sổ tay tra cứu sửa lỗi & mở rộng

| Tình huống ("Muốn sửa / mở rộng X...") | File & Hàm cần mở trước tiên |
|---|---|
| Lỗi đọc DOCX (`w:r`, `m:oMath`, `w:drawing`, `<w:object>` OLE, bảng) | `backend/app/services/ingestion/docx_reader.py` (`_DocxXmlWalker`, `read_docx_bytes`) |
| Lỗi chuyển công thức Word OMML sang LaTeX | `backend/app/services/ingestion/omml_to_latex.py` (`_OmmlConverter`, `omml_element_to_latex`) |
| Lỗi tách Đề / Đáp án / Lời giải hoặc gộp đề từ 1 hoặc 2 file DOCX | `backend/app/services/ingestion/segmenter.py` & `matcher.py` (`detect_part_header`, `extract_*`, `_reconcile_exam`, `parse_docx_*`) |
| Lỗi OCR Markdown nuốt câu Tự luận do `$$`/`%`, cắt hình 300-DPI, hoặc `/import` 3 cột | `backend/app/services/ocr/markdown_importer.py` (`_count_unescaped_double_dollars`, `_is_structural_boundary_line`, `_escape_percent_in_math`), `ocr-service/app/main.py`, `frontend/src/pages/UnifiedImportPage/` & `components/math/MathText.tsx` |
| Lỗi nhận diện bảng thống kê ghép nhóm / bảng đáp án | `backend/app/services/ingestion/table_classifier.py` (`classify_table`, `_try_*`) |
| Lỗi cảnh báo QA (`qa_warnings`) khi Staging hoặc Hydrate | `backend/app/services/ingestion/qa_validator.py` (`validate_question_draft`, `validate_exam_section_points`) & `services/imports/service.py#update_import_item` |
| Lỗi dựng đề LaTeX, chia cột MCQ (`\settowidth`), `\qbankimmini`, `fontspec` | `backend/app/services/exports/latex_builder.py` (`_build_preamble`, `_render_question`, `build_exam_latex`, `build_collection_latex`) & `latex_escape.py` |
| Lỗi biên dịch `XeLaTeX`, `docker_exec`, timeout, hoặc `assert_safe_latex` | `backend/app/core/toolchain.py` (`ToolchainRunner`, `assert_safe_latex`, `extract_latex_error`) & `services/exports/xelatex_runner.py#compile_latex_to_pdf` |
| Lỗi xuất Word `.docx` / OMML (`pandoc` batch hoặc fallback thuần Python) | `backend/app/services/exports/omml_writer.py` (`batch_latex_to_omml`, `_MathMLToOmmlConverter`) & `docx_exporter.py` (`export_exam_docx`, `export_collection_docx`) |
| Lỗi xuất `.xlsx` / `.csv` (Azota, ZipGrade, QM, BOM UTF-8) | `backend/app/services/exports/spreadsheet_exporter.py` (`export_exams_xlsx`, `export_exams_csv`) |
| Lỗi vẽ Bảng biến thiên / Đồ thị 2D / Preview TikZ / Raster PNG | `backend/app/services/figures/{variation_table,function_plot_2d,expr_parser,tikz_compiler,svg_rasterizer}.py` & `services/assets/vector_service.py` |
| Lỗi bảo mật `APP_ACCESS_KEY`, Cookie `qbank_access`, `/media/*`, tải export | `backend/app/core/security.py` (`AccessKeyMiddleware`), `services/assets/media_service.py#resolve_media_asset_response`, `services/exports/service.py#resolve_export_download` |
| Lỗi tiến độ SSE `/api/jobs/{id}/events` hoặc chế độ `inline`/`arq` | `backend/app/services/jobs/service.py#stream_job_progress_events`, `services/jobs/dispatcher.py`, `frontend/src/components/export/ExportModal.tsx` |
| Lỗi giao diện công thức KaTeX hoặc render 4 loại block trên React | `frontend/src/components/math/{MathText,ContentBlocksRenderer}.tsx`, `components/tables/GroupedStatsTableView.tsx`, `components/figures/{VariationTableView,FunctionPlot2DView}.tsx` |
| Lỗi form soạn câu hỏi hoặc bảo toàn block phụ | `frontend/src/pages/QuestionEditorPage/{QuestionEditorPage.tsx,BlockListEditor.tsx,defaults.ts}` |
| Thêm API endpoint / module nghiệp vụ mới | Tạo `models/` + `schemas/` → `services/<feature>/service.py` → `routes/<feature>.py` → đăng ký trong `routes/__init__.py` → `api/types/` + `api/hooks/` → `pages/<PageName>/` → `App.tsx` |
