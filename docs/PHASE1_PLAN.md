# Kế hoạch Triển khai — Giai đoạn 1 (Core Vertical Slice)

> **Tham chiếu đặc tả:** [SPEC.md](SPEC.md) (v1.2) · [GEMINI.md](../GEMINI.md)  
> **Mục tiêu:** Dựng hoàn chỉnh khung monorepo chuẩn triển khai **Docker Compose trên Ubuntu Server** (và dev local Windows), xây kho câu hỏi + taxonomy vô cấp, và hoàn thiện **pipeline import `.docx` 2 luồng** (kiểm chứng trên toàn bộ **105 câu / 2.574 công thức OMML / 62 ảnh `.png`** của file mẫu và 1 cặp test **2 file riêng biệt**).

---

## 1. Tiêu chí nghiệm thu (Exit Criteria)

1. `docker compose up -d --build` chạy sạch trên Ubuntu Server (`frontend`, `backend`, `worker`, `postgres`, `redis`); `postgres`/`redis` không mở cổng host; `backend`/`worker` có `init: true` + `tmpfs` `/tmp/qbank-work`; `GET /api/health` trả `200 OK`.
2. Khi đặt `APP_ACCESS_KEY`: mọi route đọc/ghi `/api/*` và `/media/*` (trừ `GET /api/health`, `/api/access/*`) trả `401` nếu thiếu credential; sau khi gọi `POST /api/access/verify`, trình duyệt load trực tiếp `<img src="/media/...">` (qua `X-Accel-Redirect` trên Nginx) và `EventSource('/api/jobs/{id}/events')` thành công qua **`HttpOnly Cookie`**; CLI/curl gọi qua header `X-Access-Key` thành công.
3. Import file gộp `example-data/Bo_de_on_tap_CK1_Toan12_ThS_Truong_Tran_Thu_Thuy.docx` tách chính xác **5 đề = 105/105 câu** (60 `mcq`, 10 `true_false` [40 ý], 20 `short_answer`, 15 `essay` [45 ý]), **93 `<w:drawing>` → ≤ 62 bản ghi `assets`** (khử trùng lặp SHA-256), nhận diện đủ biến thể bảng thống kê (`horizontal`, `vertical`, cột tổng `n = 45`, `%`, nhóm đóng `[a; b]`).
4. Import cặp **2 file `.docx` riêng biệt** (1 file Đề + 1 file Đáp án/Lời giải — fixture tạo tự động trong `tests/`) ghép cặp chính xác 3 chiều `21/21` câu.
5. `OMML → LaTeX` thuần Python (`lxml`) pass **golden tests** đại diện và quét toàn bộ **2.574 `<m:oMath>`** không lỗi (không dùng `pandoc` hay XSLT độc quyền Microsoft Office).
6. **QA Validator** (chạy theo `validation_profile` preset `cv_7991_thpt`, không cần AI) phát hiện chính xác các lỗi thật trong mẫu (vd. sót `- [•]` Đ2 P.I C12, dư `=` sau `\lim` Đ1 P.I C2, cùng các test case tiêu cực: lệch đáp án, trả lời ngắn `> 4` ký tự, `<w:object>` OLE giả lập).
7. Frontend Tiếng Việt hoạt động đầy đủ: quản lý cây Taxonomy tự tạo (rỗng ban đầu), duyệt/sửa inline/duyệt nhanh trên màn hình **Staging Review**, xem/tìm/lọc/tạo/sửa tay 4 dạng câu hỏi + xem/khôi phục `question_versions`, render Toán bằng **KaTeX**.

---

## 2. Ranh giới phạm vi (Không làm trong Giai đoạn 1)

- Chưa xây form vẽ BBT/đồ thị 2D, biên dịch TikZ/PDF `XeLaTeX` & DOCX/Excel export (Giai đoạn 2).
- Chưa xây ma trận sinh/trộn đề & cảnh báo gần-trùng `pg_trgm`/`pgvector` (Giai đoạn 3).
- Chưa xây adapter AI BYOK & SymPy template engine (Giai đoạn 4).
- **Tuy nhiên**, schema DB và `Dockerfile.worker` (cài sẵn TeX Live + **`fonts-texgyre`** + `fc-cache -fv` + `dvisvgm` + `pandoc`) được chuẩn bị sẵn để Giai đoạn 2 cắm thẳng vào không phải sửa lại nền tảng.

> **Lưu ý thời gian build Docker:** Tách riêng `backend/Dockerfile` (nhẹ ~200 MB, build rất nhanh) và `backend/Dockerfile.worker` (đặt layer TeX Live + `fonts-texgyre` + `fc-cache -fv` lên trên để Docker cache vĩnh viễn khi sửa code Python; lần build đầu trên Ubuntu Server tải ~1,5–2 GB).

---

## 3. Lộ trình 6 Workstreams (chi tiết file)

### WS1 — Khởi tạo Monorepo, Line-ending & Docker Compose (Ubuntu Server)
- `.gitattributes` — ép `* text=auto eol=lf` (`*.sh`, `*.py`, `*.ts`, `*.tsx`, `*.yml`, `*.conf`, `Dockerfile*`, `*.tex`, `*.md`); đánh dấu `*.docx`, `*.pdf`, `*.png` là `binary`.
- `.gitignore` — bỏ qua `.venv`, `__pycache__`, `node_modules`, `dist`, `.env`, media local, cache pytest/ruff.
- `.env.example` — đầy đủ biến cấu hình (`DATABASE_URL`, `REDIS_URL`, `TASK_EXECUTION_MODE=arq|inline`, `STORAGE_BACKEND=local`, `MEDIA_ROOT`, `MEDIA_SERVE_MODE=x_accel|direct`, `TEX_TEMP_DIR=/tmp/qbank-work`, `APP_ACCESS_KEY`, `APP_SECRET_KEY`, `COOKIE_SECURE`, `APP_BIND_ADDR`, `APP_PORT`, `XELATEX_BIN`, `DVISVGM_BIN`, `PANDOC_BIN`).
- `docker-compose.yml`:
  - `frontend`: build `frontend/Dockerfile`, bind `${APP_BIND_ADDR:-127.0.0.1}:${APP_PORT:-8080}:80`, mount `media_data:/data/media:ro`.
  - `backend`: build `backend/Dockerfile` (`python:3.12-slim` + `uv`), `init: true`, `tmpfs: [/tmp/qbank-work:size=512m,noexec,nosuid,nodev]`, mount `media_data:/data/media`, healthcheck `GET /api/health`.
  - `worker`: build `backend/Dockerfile.worker` (`python:3.12-slim` + `uv` + TeX Live + `fonts-texgyre` + `NewComputerModern`/`STIX Two` + `fc-cache -fv` + `dvisvgm` + `pandoc`), `init: true`, `tmpfs` tương tự, mount `media_data:/data/media`.
  - `postgres`: `pgvector/pgvector:pg16`, **không khai báo `ports`**, volume `pg_data`, healthcheck `pg_isready`.
  - `redis`: `redis:7-alpine`, **không khai báo `ports`**, volume `redis_data`, healthcheck `redis-cli ping`.
- `frontend/nginx.conf`:
  - `client_max_body_size 50M;`
  - `location ~ ^/api/jobs/[^/]+/events$` — `proxy_http_version 1.1`, `proxy_set_header Connection ''`, `proxy_buffering off`, `proxy_cache off`, `proxy_read_timeout 3600s`, `X-Accel-Buffering: no`.
  - `location /api/` — `proxy_read_timeout 180s`.
  - `location /media/` → `proxy_pass http://backend:8000` (qua auth FastAPI).
  - `location /_internal_media/ { internal; alias /data/media/; }` (sendfile sau khi FastAPI xác thực và trả `X-Accel-Redirect`).
  - SPA fallback `try_files $uri $uri/ /index.html;`.

### WS2 — Backend Core, Bảo mật (`APP_ACCESS_KEY`), Storage & Task Runner
- `backend/pyproject.toml` — `requires-python = ">=3.12,<3.14"`, quản lý bằng `uv`. Core: `fastapi`, `uvicorn[standard]`, `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `pydantic-settings`, `arq`, `redis`, `lxml`, `python-multipart`, `cryptography`, `python-docx`. Dev: `pytest`, `pytest-asyncio`, `httpx`, `ruff`.
- `backend/app/core/config.py` — `pydantic-settings`; fail-fast/cảnh báo nếu bật `APP_ACCESS_KEY` mà chưa cấu hình `APP_SECRET_KEY`.
- `backend/app/core/security.py`:
  - Token cookie `qbank_access` ký **HMAC-SHA256** (`hmac.compare_digest`, TTL 7 ngày, `HttpOnly`, `SameSite=Lax`, `Secure` theo `COOKIE_SECURE`).
  - Middleware khóa **cả đọc và ghi** `/api/*` và `/media/*` khi `APP_ACCESS_KEY` khác rỗng (whitelist: `GET /api/health`, `GET /api/access/status`, `POST /api/access/verify`, `POST /api/access/logout`). Chấp nhận `X-Access-Key`, HTTP Basic Auth, hoặc cookie `qbank_access`.
  - Helper `Fernet` sẵn sàng cho BYOK AI keys ở Giai đoạn 4.
- `backend/app/core/storage.py` — `StorageBackend` + `LocalVolumeStorage` lưu theo prefix SHA-256 `ab/cd/<sha256>.<ext>` (chặn path traversal).
- `backend/app/core/tasks.py` & `backend/app/workers/settings.py` — facade `enqueue_job()` chạy `arq` (Redis) hoặc `inline` (`asyncio.create_task` + threadpool cho local Windows), cập nhật tiến độ vào bảng `job_records` để SSE hoạt động đồng nhất ở cả 2 mode.

### WS3 — Schema PostgreSQL, Alembic & Blueprint Presets
- `backend/app/db/session.py` & `backend/app/db/base.py` — async SQLAlchemy 2 + UUID PK + UTC timestamps.
- `backend/app/models/`:
  - `users` (seed 1 `default_owner`; **không** seed `taxonomy_nodes`).
  - `taxonomy_nodes` (cây vô cấp `parent_id`, chống vòng lặp khi di chuyển).
  - `tags`, `question_tags`.
  - `assets` (`kind`: `variation_table | function_plot_2d | tikz | svg | image`, unique `sha256` cho ảnh raster, `file_path`, `mime_type`, kích thước).
  - `exam_blueprints` (chứa `scoring_policy_json` & `validation_profile_json`; seed 2 preset `cv_7991_thpt` và `tn_thpt_2025`).
  - `questions` (4 `question_type` tổng quát — không hard-code `max_cells = 4` hay điểm CV 7991 — `stem_blocks`, `payload_json`, `solution_blocks`, `search_text`, `shuffle_options_locked`, `owner_id`, `status`) + `question_versions` + `question_taxonomy`.
  - `import_jobs`, `import_items` (`mode`: `combined | split_pair`, `validation_profile_code`, `warnings_json`, `match_status`, `status`: `pending | approved | rejected`, `approved_question_id`).
  - `job_records` (trạng thái/tiến độ `%` cho SSE).
- `backend/alembic/versions/0001_initial_core.py` — bật `CREATE EXTENSION IF NOT EXISTS pg_trgm;`, tạo index GIN trigram trên `questions.search_text`, seed `default_owner` + 2 preset blueprint.
- `backend/app/schemas/` — Pydantic v2 discriminated union cho `ContentBlock[]` (`rich_text`, `grouped_stats_table`, `generic_table`, `figure_ref`) và `payload_json` tổng quát cho 4 dạng câu hỏi.

### WS4 — Bộ Parser `.docx` 2 Luồng, `OMML → LaTeX` & QA Validator
*(Tầng thuần Python, tách biệt hoàn toàn khỏi DB để unit/golden tests chạy < 2 giây trên mọi máy.)*

- `backend/app/services/ingestion/omml_to_latex.py`:
  - Chuyển `<m:oMath>` / `<m:oMathPara>` → LaTeX trực tiếp bằng **`lxml`** (nguồn mở, không XSLT Microsoft Office).
  - Hỗ trợ đủ các thẻ trong 2.574 công thức mẫu: `m:r`/`m:t` (chuẩn hóa ký hiệu Toán học Unicode), `m:f`, `m:rad`, `m:sSup`/`m:sSub`/`m:sSubSup`, `m:d` (ngoặc đơn/kép, hệ phương trình `{` / `[`), `m:eqArr` (`cases`/`aligned`), `m:acc` (`\overrightarrow`, `\widehat`, `\overline`, `\vec`, `\bar`), `m:bar`, `m:limLow`/`m:limUpp`, `m:nary`, `m:func`, `m:m`, `m:box`/`m:groupChr`.
  - Cảnh báo `OMML_UNSUPPORTED_TAG` nếu gặp thẻ lạ.
- `backend/app/services/ingestion/docx_reader.py`:
  - Duyệt `word/document.xml` theo **đúng thứ tự node** (`w:p`, `w:tbl`, và bên trong `w:p`: `w:r`, `m:oMath`, `m:oMathPara`, `w:drawing`, `w:object`).
  - Lưu metadata màu chữ/bôi nền/gạch chân để nhận diện đáp án tô đỏ nếu thiếu bảng đáp án; trích binary ảnh + SHA-256; gắn `LEGACY_OLE_EQUATION` nếu gặp `<w:object>`.
- `backend/app/services/ingestion/table_classifier.py`:
  - Phân loại `<w:tbl>`: `exam_header` (`ĐỀ SỐ \d+`), `answer_key_mcq` / `answer_key_tf` / `answer_key_short`, `grouped_stats_table` (`horizontal` & `vertical`, `frequency` & `relative_frequency_pct`, cột tổng `summary_label`, nhóm đóng/mở `[a; b)` & `[a; b]`), và `generic_table`.
- `backend/app/services/ingestion/segmenter.py`:
  - 2 luồng `extract_exam_stream` và `extract_solution_stream`; dùng chung cho **1 file gộp** (`ĐỀ SỐ k` → `ĐÁP ÁN ĐỀ SỐ k` → `LỜI GIẢI CHI TIẾT ĐỀ SỐ k`) và **2 file riêng biệt** (File A + File B).
  - Tách `PHẦN I–IV` → `Câu n.` → `A./B./C./D.` (cùng dòng hoặc nhiều dòng) / `a)/b)/c)/d)` / barem `(0,25 điểm)` / `Đáp số:`.
- `backend/app/services/ingestion/matcher.py`:
  - Ghép cặp 3 chiều `(exam_index, part, question_number)`: Đề ↔ Bảng đáp án nhanh ↔ Lời giải chi tiết.
  - Khử trùng lặp `figure_ref` qua `sha256`; gán `match_status` (`matched | missing_solution | missing_answer | orphan_solution | answer_conflict`).
- `backend/app/services/ingestion/qa_validator.py`:
  - Đọc `validation_profile` (mặc định `cv_7991_thpt`).
  - Rules: `ANSWER_MISMATCH`, `MISSING_ANSWER`, `MISSING_SOLUTION`, `MISSING_OPTIONS`, `SHORT_ANSWER_TOO_LONG`, `SHORT_ANSWER_DECIMAL_SEP`, `ESSAY_POINTS_MISMATCH`, `LATEX_UNBALANCED_BRACES`, `LATEX_SUSPECT_TOKEN` (`- [•]`, dư `=` sau `\lim_{...}`), `LEGACY_OLE_EQUATION`, `OMML_UNSUPPORTED_TAG`.

### WS5 — REST API Routers & SSE
- `health.py`: `GET /api/health`
- `access.py`: `GET /api/access/status`, `POST /api/access/verify`, `POST /api/access/logout`
- `media.py`: `GET /media/{key:path}` (`X-Accel-Redirect` trên Nginx Docker / `FileResponse` khi dev local; sanitize SVG tải lên)
- `taxonomy.py`: `GET /api/taxonomy/tree`, `POST/PATCH/DELETE /api/taxonomy/{id}`, move/reorder chống chu trình
- `tags.py` & `blueprints.py`: danh sách/tạo tags & đọc presets `exam_blueprints`
- `questions.py`: list (search + filter + paginate), create, detail, patch (tự snapshot `question_versions` + revalidate), archive/delete, list/restore versions, `POST /api/assets/upload`
- `imports.py`: `POST /api/imports/docx`, list/detail jobs, `PATCH .../items/{item_id}`, `POST .../approve`, `POST .../reject`, `POST .../approve-clean`
- `jobs.py`: `GET /api/jobs/{id}`, `GET /api/jobs/{id}/events` (SSE + heartbeat + `X-Accel-Buffering: no`)

### WS6 — Frontend React + Vite + TypeScript + Tailwind + KaTeX (Tiếng Việt)
- Khởi tạo bằng `pnpm` (React + Vite + TypeScript + Tailwind CSS + TanStack Query + React Router + KaTeX + Lucide + Vitest + Testing Library).
- `AccessGateModal` (gọi `/api/access/status` → nhập `APP_ACCESS_KEY` 1 lần → nhận `HttpOnly Cookie`).
- Bộ component hiển thị: `MathText` (KaTeX + fallback lỗi cú pháp), `GroupedStatsTableView` (ngang/dọc/`%`/cột tổng/`[a; b]`), `GenericTableView`, `ContentBlocksRenderer` (`center` & `right_beside`).
- 5 trang chính:
  1. `ImportUploadPage` (tab *2 file riêng biệt* & *1 file gộp*, chọn `validation_profile`, thanh tiến độ SSE realtime, lịch sử import).
  2. `ImportStagingPage` (lọc theo trạng thái/cảnh báo, preview KaTeX + ảnh `/media/*`, drawer sửa inline + gắn taxonomy/mức độ, *Duyệt* / *Từ chối* / *Duyệt nhanh tất cả câu sạch*).
  3. `QuestionsPage` (tìm kiếm, lọc loại/mức độ/trạng thái/taxonomy/tag, chuyển chế độ xem *Đề* / *Đề + Lời giải*).
  4. `QuestionEditorPage` (tạo/sửa tay 4 dạng câu hỏi, `lock_position`, `shuffle_options_locked`, barem tự luận, upload ảnh, live preview KaTeX, lịch sử & khôi phục phiên bản).
  5. `TaxonomyPage` (quản lý cây vô cấp tự tạo).

---

## 4. Kế hoạch kiểm thử & xác minh

### Trên máy Windows local (chạy ngay sau khi code, không cần Docker/PG)
> **Ghi chú môi trường đã kiểm tra:** Máy Windows hiện có `python` 3.13, `node`/`pnpm`, `git`, `MiKTeX`; **chưa cài `uv`, `docker`, `psql`, `redis`, `pandoc`**. Sẽ cài nhanh `uv` (hoặc dùng `.venv` Python 3.13 tạm khi chạy test local, vẫn chuẩn hóa `pyproject.toml` cho `uv` trên Ubuntu Server).

1. `tests/ingestion/test_omml_to_latex.py` — golden tests + quét toàn bộ **2.574 `<m:oMath>`** trong file `.docx` mẫu (0 crash, 0 thẻ lạ ngoài dự kiến).
2. `tests/ingestion/test_table_classifier.py` — bảng ngang, dọc (Đ2 P.I C12), cột tổng `n = 45` (Đ5 P.III C3), `%` (Đ3 P.I C12), `[a; b]`, bảng đáp án nhanh.
3. `tests/ingestion/test_docx_pipeline_sample.py` — assert **5 đề = 105 câu** (60/10/20/15), đáp án khớp lời giải, `93 → ≤ 62` ảnh duy nhất, QA bắt `- [•]` và dư `=` sau `\lim`.
4. `tests/ingestion/test_docx_split_pair.py` — test 2 file `.docx` riêng biệt (21/21 câu) + negative cases (`ANSWER_MISMATCH`, `MISSING_SOLUTION`, `LEGACY_OLE_EQUATION`, `SHORT_ANSWER_TOO_LONG`).
5. `tests/core/test_security.py` — bypass khi `APP_ACCESS_KEY=""`, `401` khi bật key trên `/api/*` & `/media/*`, pass qua `X-Access-Key`, Basic Auth và `HttpOnly Cookie`.
6. `ruff check .` & `ruff format --check .` pass 0 lỗi.
7. Frontend: `pnpm vitest run`, `pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm build` pass 0 lỗi.

### Trên Ubuntu Server (Docker Compose)
1. `docker compose up -d --build` → `docker compose ps` cả 5 service `healthy`/`running`.
2. `ss -tulpn` xác nhận `5432` & `6379` **không** lắng nghe trên `0.0.0.0`.
3. `docker compose exec -T backend uv run alembic upgrade head` và `docker compose exec -T backend uv run pytest` (bao gồm API CRUD & import integration tests trên PostgreSQL 16 thật).
4. `docker compose exec -T worker fc-list | grep -i "TeX Gyre Termes"` xác nhận font có sẵn.
5. Smoke test trình duyệt với `APP_ACCESS_KEY` đang bật: `/media/*` chưa xác thực trả `401` → nhập key qua modal → upload `.docx` mẫu → tiến độ SSE chạy realtime → ảnh `<img>` load qua `X-Accel-Redirect` (200 OK).

---

## 5. Điểm cần xác nhận nhanh trước khi code

1. **Docker `Dockerfile.worker` ở Giai đoạn 1:** Bạn muốn cài **đầy đủ TeX Live + `fonts-texgyre` + `pandoc` ngay trong Giai đoạn 1** (lần build đầu ~1,5–2 GB nhưng Giai đoạn 2 dùng ngay), hay để nhẹ ở Giai đoạn 1 rồi thêm layer TeX Live khi bước sang Giai đoạn 2? *(Khuyến nghị: cài sẵn luôn để verify `fc-list` & Ubuntu image một lần cho gọn.)*
2. **Base Python image Docker:** Chọn **`python:3.12-slim`** (ổn định wheel rộng nhất) hay **`python:3.13-slim`** (khớp hệt máy Windows local 3.13)? *(Cả hai đều nằm trong `>=3.12,<3.14`.)*
3. **Cài `uv` trên Windows:** Khi bắt đầu code, tôi có thể chạy test local bằng `python -m venv` có sẵn hoặc bạn muốn tôi cài `uv` trên máy Windows luôn?
