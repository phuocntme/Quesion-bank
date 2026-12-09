# Question Bank — Project Guidelines

Hệ thống ngân hàng đề phục vụ giảng dạy, tối ưu trước cho **Toán THPT (lớp 10–12) chuẩn Công văn 7991/BGDĐT-GDTrH** (code local/SSH, triển khai thật bằng Docker Compose trên **Ubuntu Server**).  
Tài liệu đặc tả đầy đủ (v1.2): [docs/SPEC.md](docs/SPEC.md) · Bản đồ mã nguồn: [docs/ARCHITECTURE_MAP.md](docs/ARCHITECTURE_MAP.md) · Kế hoạch tái cấu trúc: [docs/phase_refactor.md](docs/phase_refactor.md).

## Tech Stack
- **Backend:** Python `>=3.12,<3.14` (ưu tiên `uv`), FastAPI, SQLAlchemy 2 (async) + Alembic, Pydantic v2, PostgreSQL 16 (`pg_trgm`, optional `pgvector`), Redis + ARQ worker (`TASK_EXECUTION_MODE=arq | inline`), SymPy, `ruff`, `pytest`.
- **Frontend:** React, Vite, TypeScript (`pnpm`), Tailwind CSS, TanStack Query, KaTeX, `vitest` (Tiếng Việt UI).
- **Document & Graphics:** `XeLaTeX` + `dvisvgm` (PDF & TikZ→SVG), `python-docx` + `OMML ↔ LaTeX` (`lxml` thuần Python nguồn mở cho đọc; `pandoc` trên Docker / `latex2mathml` + `mathml2omml` nguồn mở khi dev thiếu `pandoc`), Excel/CSV export.
- **Deployment (Ubuntu Server):** `docker-compose.yml` (`frontend`/Nginx, `backend` [`init: true`], `worker` [`init: true`, TeX Live + `fonts-texgyre` (`TeX Gyre Termes`) + `NewComputerModern`/`STIX Two` + `fc-cache -fv` + Pandoc], `postgres` nội bộ, `redis` nội bộ, `tmpfs` cho `/tmp/qbank-work`). Lưu media trên Docker local volume qua lớp `StorageBackend` (dễ đổi sang MinIO/S3). Luôn giữ `.gitattributes` ép `eol=lf`.
- **Local Windows Dev:** Máy dev hiện có `python` (3.13), `node`/`pnpm`, `git`, `MiKTeX` (`xelatex`, `dvisvgm`); **chưa có `uv`, `docker`, `pandoc`, `psql`, `redis`**. Đặt `TASK_EXECUTION_MODE=inline` để chạy không cần Redis; cần cài **PostgreSQL 16 local** (không thay bằng SQLite) hoặc triển khai test tích hợp trên Ubuntu Server / Docker.

## Commands

### Ubuntu Host Cách C (Môi trường Dev hiện tại)
Môi trường dev hiện tại chạy Backend & Frontend trực tiếp trên Ubuntu host, dùng 3 container phụ trợ `qbank-dev-pg` (`127.0.0.1:5432`), `qbank-dev-tex` (`TEX_EXECUTION_MODE=docker_exec`, `TEX_DOCKER_CONTAINER=qbank-dev-tex`) và `qbank-ocr-service` (`127.0.0.1:8090`), cùng `TASK_EXECUTION_MODE=inline`:

```bash
# Kiểm tra 3 container nền đang chạy
docker ps --filter name=qbank-
# Rebuild & khởi động lại OCR container khi sửa mã nguồn trong ocr-service/ (không bind-mount host; giữ nguyên named volumes)
docker compose -f ocr-service/docker-compose.yml up -d --build

# Backend dev server (chạy trong backend/ hoặc truyền PYTHONPATH=backend)
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
# Hoặc từ thư mục gốc repo:
PYTHONPATH=backend backend/.venv/bin/uvicorn app.main:app --reload --port 8000

# Database migration (Alembic)
cd backend && .venv/bin/alembic upgrade head
cd backend && .venv/bin/alembic revision --autogenerate -m "mo_ta_migration"

# Backend lint, format check & tests
backend/.venv/bin/ruff check backend/app backend/tests
backend/.venv/bin/ruff format --check backend/app backend/tests
backend/.venv/bin/pytest backend/tests -v
backend/.venv/bin/pytest backend/tests/ingestion/test_omml_to_latex.py -v

# Frontend dev server, lint, typecheck, test & build
cd frontend && pnpm dev
cd frontend && pnpm lint
cd frontend && pnpm exec tsc -b --noEmit
cd frontend && pnpm vitest run
cd frontend && pnpm vitest run src/components/math/MathText.test.tsx
cd frontend && pnpm build
```

> [!WARNING]
> **Lưu ý công cụ Frontend (`pnpm` 9 & `tsconfig` project references):**
> - **KHÔNG** dùng `pnpm -C frontend vitest run` hoặc `pnpm --dir frontend vitest run`: trên `pnpm` 9.x sẽ lỗi `ERR_PNPM_RECURSIVE_EXEC_FIRST_FAIL` (exit 254). Luôn chạy `cd frontend && pnpm vitest run` (hoặc `pnpm --dir frontend exec vitest run`).
> - **KHÔNG** dùng `tsc --noEmit` đơn lẻ: `frontend/tsconfig.json` dùng project references nên `tsc --noEmit` bỏ qua kiểm tra thực tế; bắt buộc dùng `pnpm exec tsc -b --noEmit`.

### Docker Compose (Ubuntu Server Production / môi trường có đủ Docker)
```bash
# Khởi động / build lại toàn bộ stack
docker compose up -d --build

# Xem log nhanh
docker compose logs -f backend worker

# Database migration (Alembic)
docker compose exec -T backend uv run alembic upgrade head
docker compose exec -T backend uv run alembic revision --autogenerate -m "mo_ta_migration"

# Backend lint, format check & test
docker compose exec -T backend uv run ruff check .
docker compose exec -T backend uv run ruff format --check .
docker compose exec -T backend uv run pytest tests/ingestion/test_omml_to_latex.py
docker compose exec -T backend uv run pytest

# Frontend lint, typecheck & test
cd frontend && pnpm lint
cd frontend && pnpm exec tsc -b --noEmit
cd frontend && pnpm vitest run src/components/math/MathText.test.tsx
```

## Kiến trúc Modular & Layered và Quy trình Thay đổi Tính năng

Kiến trúc mã nguồn tuân thủ đồ thị phụ thuộc 1 chiều (**0 chu trình, 0 import ngược tầng**); xem bản đồ chi tiết từng file và hàm tại [docs/ARCHITECTURE_MAP.md](docs/ARCHITECTURE_MAP.md) và đặc tả phân tầng tại [docs/phase_refactor.md](docs/phase_refactor.md).

### 1. Thêm hoặc Sửa tính năng Backend (`backend/app/`)
1. **Dữ liệu & Hợp đồng (`models/` & `schemas/`):**
   - Khai báo/cập nhật ORM model trong `app/models/<feature>.py` (đăng ký trong `app/models/__init__.py`) và tạo Alembic migration mới (`alembic revision --autogenerate`).
   - Định nghĩa Pydantic v2 DTO trong `app/schemas/<feature>.py`. `schemas/` chỉ được import từ `app/core/*`, tuyệt đối không import `services/` hay `routes/`.
2. **Nghiệp vụ thuần (`services/<feature>/service.py`):**
   - Toàn bộ logic truy vấn ORM, hydrate, validate nghiệp vụ, versioning đặt trong `app/services/<feature>/`.
   - **Cấm** import `fastapi`, `HTTPException`, `app.routes`, hay `app.workers` trong `services/`. Dùng các lớp exception miền từ `app.core.exceptions` (`AppError`, `BadRequestError`, `NotFoundError`, `ConflictError`, `UnprocessableError`, `UnauthorizedError`).
   - Tái sử dụng helper dùng chung trong `app/services/common/` (`escape_like`, `collect_*`, `inject_asset_urls_*`, `rewrite_*`) thay vì lặp lại logic.
3. **Lớp điều phối HTTP mỏng (`routes/<feature>.py` & `routes/__init__.py`):**
   - Endpoint chỉ validate input qua FastAPI/Pydantic, lấy `db`/`storage`/`settings` từ `app.routes.deps`, gọi hàm `services/<feature>/`, và trả response (hoặc set cookie / `FileResponse` / `StreamingResponse`).
   - **Bất biến thứ tự route:** Các route tĩnh hoặc tiền tố đặc biệt **bắt buộc đặt trước** route tham số động `/{id}` (vd. `/vector`, `/tikz/templates`, `/tikz/preview` trước `/{asset_id}`; `/from-import/{import_job_id}` trước `/{exam_id}`; `/toolchain-status` trước `/{export_id}`), và giữ đúng thứ tự `include_router` trong `app/routes/__init__.py`.
   - Không import chéo giữa các file `routes/*.py` (ngoài `routes/deps.py` và `routes/__init__.py`).
4. **Kiểm thử & Kiểm tra AST:**
   - Viết/cập nhật test trong `backend/tests/`, sau đó chạy `ruff check`, `ruff format --check`, kiểm tra 0 chu trình AST / 0 vi phạm tầng `services/`, và chạy `pytest`.

### 2. Xóa hoặc Ngừng dùng tính năng
1. **Tra ngược tác động trước khi xóa:** Kiểm tra trong [docs/ARCHITECTURE_MAP.md](docs/ARCHITECTURE_MAP.md) (đặc biệt Mục 3 & Mục 4) và grep toàn repo (`rg`) xem `services/common/*`, `routes/__init__.py`, `workers/settings.py`, `App.tsx`, `api/hooks/index.ts`, `api/types/index.ts`, và `tests/` nào đang tham chiếu tới module đó.
2. **Xóa từng lớp từ trên xuống dưới:** Xóa theo thứ tự Frontend (`App.tsx` → `pages/<PageName>/` → `api/hooks/` → `api/types/`) và Backend (`routes/<feature>.py` + `routes/__init__.py` → `workers/` nếu có → `services/<feature>/` → `schemas/` → `tests/`).
3. **Bảo toàn lịch sử Database:** Tuyệt đối **không** xóa hoặc sửa trực tiếp các file migration đã phát hành trong `backend/alembic/versions/`; nếu cần bỏ bảng/cột DB, hãy tạo một Alembic migration mới ở bước cuối cùng.

### 3. Thêm hoặc Sửa tính năng Frontend (`frontend/src/`)
1. **Kiểu dữ liệu & API Hooks (`api/types/` & `api/hooks/`):**
   - Thêm type/interface vào đúng file miền trong `src/api/types/<domain>.ts` và đảm bảo re-export qua `src/api/types/index.ts`.
   - Thêm TanStack Query hooks vào `src/api/hooks/<domain>.ts` (dùng `apiFetch` từ `src/api/client.ts`) và re-export qua `src/api/hooks/index.ts`.
2. **Components & Pages (`components/` & `pages/<PageName>/`):**
   - Thành phần dùng chung nhiều trang đặt tại `src/components/<group>/` (không được import từ `src/pages/`).
   - Mỗi màn hình đặt gọn trong `src/pages/<PageName>/` kèm `index.ts` và các subcomponent/helper nội bộ trang; **tuyệt đối không** import chéo giữa `pages/A/` và `pages/B/`.
   - **Chuẩn Low-Tech UX & Trợ lý LaTeX:** Tái sử dụng `components/ui/` (`PageHeader`, `EmptyState`, `StepProgress`) cho khung trang nhất quán; dùng `MathRichTextArea` hoặc nút mở `LatexComposerModal` cho mọi ô nhập có công thức toán (không dùng `<textarea>` thô); mọi vùng nhập JSON kỹ thuật phải đặt trong accordion thu gọn mặc định đóng (*"Tùy chỉnh nâng cao (JSON)"*).
   - **Luồng nhập tài liệu hợp nhất (`/import`):** Thiết kế 3 cột (`1. Trang OCR | 2. Sửa Template từng câu | 3. Xem trước Final`), tự nhận diện PDF/Ảnh/`.docx`/`.tex`, nạp đủ trang PDF + cho phép OCR theo khoảng trang, hỗ trợ riêng template Tự luận nhiều ý (`sub_questions`), đánh số câu mới theo từng Phần (`I–IV`), và cảnh báo xác nhận nếu còn câu lệch dấu `$` / `$$`.
   - Đăng ký route tại `src/App.tsx` (và mục điều hướng tại `src/components/layout/AppLayout.tsx` nếu là trang chính).
3. **Kiểm thử:** Chạy đủ `cd frontend && pnpm exec tsc -b --noEmit && pnpm lint && pnpm vitest run && pnpm build`.

## Bảo trì & Cập nhật dự án lên GitHub

### Checklist bắt buộc trước khi commit
- Backend:
  - `backend/.venv/bin/ruff check backend/app backend/tests` (0 lỗi)
  - `backend/.venv/bin/ruff format --check backend/app backend/tests` (0 lệch format)
  - `backend/.venv/bin/pytest backend/tests -v` (100% passed, 0 skipped)
  - Kiểm tra OpenAPI schema & đồ thị phụ thuộc AST (0 chu trình, `services/` không import `fastapi`/`routes`/`workers`).
- Frontend:
  - `cd frontend && pnpm exec tsc -b --noEmit` (0 lỗi TypeScript)
  - `cd frontend && pnpm lint` (0 lỗi ESLint)
  - `cd frontend && pnpm vitest run` (100% passed)
  - `cd frontend && pnpm build` (build Vite sạch)

### Quy trình Git (Chạy bằng user `phuoc`)
> [!CAUTION]
> **Tuyệt đối KHÔNG chạy `git commit` bằng user `root`!** Mã nguồn trên host thuộc sở hữu user `phuoc`; commit bằng `root` sẽ gây lệch quyền sở hữu file (`.git/objects` thuộc `root`) hoặc lỗi `dubious ownership`. Luôn chuyển sang `phuoc` (`su - phuoc` hoặc SSH với user `phuoc`).
> - Lưu ý: `su - phuoc` đưa shell về `$HOME`, hãy `cd /home/phuoc/Question-bank` trước khi chạy `git`. Nếu agent vừa chỉnh sửa tệp dưới quyền `root`, phải chạy `chown -R phuoc:phuoc` cho các thư mục đã sửa trước khi kết thúc.

- Không bao giờ stage/commit các tệp bí mật, dữ liệu mẫu có bản quyền hoặc artifact build: `.env`, `example-data/`, `data/`, `backend/.venv/`, `frontend/node_modules/`, `frontend/dist/`, `/tmp/*`.
- Luôn kiểm tra trước khi push:
```bash
git status
git diff --stat
git add -A
git commit -m "<type>: <mô tả ngắn gọn bằng tiếng Anh hoặc tiếng Việt rõ nghĩa>"
git push origin main
```

## Domain Rules (Non-Negotiable)
1. **Tách quy tắc CV 7991 khỏi lõi DB `questions`:**
   - Bảng `questions` lưu 4 dạng câu hỏi tổng quát (`mcq`, `true_false`, `short_answer`, `essay`), hỗ trợ `lock_position` từng phương án và `shuffle_options_locked` cho câu Đúng/Sai; **không** đóng cứng `max_cells = 4` hay điểm `0,25 / 0,5` trong schema gốc.
   - Ràng buộc điểm số & định dạng (vd. preset **`cv_7991_thpt`**: MCQ `0,25đ`, Đúng/Sai lũy tiến `0,1/0,25/0,5/1,0`, Trả lời ngắn `0,5đ` dấu `,` tối đa `4` ô ký tự, Tự luận `3,0đ`) thuộc về `exam_blueprints.scoring_policy_json` & `validation_profile_json`.
2. **Taxonomy không seed cứng:** Không seed sẵn cây sách giáo khoa; giáo viên tự tạo/quản lý cây phân loại vô cấp.
3. **Nội dung đa khối (`ContentBlock[]`):** Gồm `rich_text` (Markdown + LaTeX), `grouped_stats_table` (hỗ trợ `orientation: horizontal | vertical`, tần số tương đối `%`, cột tổng `summary_label`, nhóm đóng/mở `[a; b]` & `[a; b)`), `generic_table` dự phòng, và `figure_ref` (5 `asset_kind`: `variation_table`, `function_plot_2d`, `tikz`, `svg`, `image` + `placement: center | right_beside`).
4. **Ingestion hợp nhất (`.docx` / `.tex` / OCR Markdown):**
   - **DOCX 2 luồng:** Hỗ trợ **2 file riêng biệt** (Đề + Đáp án/Lời giải) và **1 file gộp** (như `example-data/`); duyệt node XML theo đúng thứ tự (`w:r`, `m:oMath`, `w:drawing`, `w:tbl`, không dùng `paragraph.text` thuần), cảnh báo `<w:object>`, khử trùng lặp ảnh bằng SHA-256, **không** bundle file XSLT độc quyền của Microsoft (`OMML2MML.XSL` / `MML2OMML.XSL`).
   - **`.tex` & OCR Markdown / Tự luận:** Hỗ trợ `.tex` (`ex_test`); nhận diện Tự luận theo từ khóa `TỰ LUẬN` (`PHẦN II. TỰ LUẬN`, `PHẦN B. TỰ LUẬN`, `TỰ LUẬN`) và `Bài N.` / `(X điểm)` kèm các ý phụ `a)-f)`, `1)-N)`; vòng gom `$$ ... $$` nhiều dòng phải tách `$$` cuối dòng có chữ dẫn và dừng trước tiêu đề `PHẦN`/`Câu`/`Bài`; tự escape `%` chưa escape thành `\%` trong khối toán (`markdown_importer.py` và `MathText.tsx`).
5. **Quy tắc `XeLaTeX` & dàn trang in:**
   - **Cấm** nạp `\usepackage[utf8]{vietnam}` hoặc `\usepackage[T5]{fontenc}` dưới `XeLaTeX` (PDF mẫu dùng `pdfTeX`). Bắt buộc dùng `\usepackage{fontspec}` + phông OpenType tiếng Việt (**`TeX Gyre Termes`** từ `fonts-texgyre` mặc định chuẩn đề thi VN, hoặc `NewComputerModern`/`STIX Two`/`Libertinus`) + `amsmath/amssymb` (tránh xung đột `tkz-tab`).
   - Preview TikZ dùng `xelatex -no-pdf` → `dvisvgm --no-fonts`.
   - Hình cạnh chữ (`right_beside`) dùng cặp `minipage` kiểu `\immini` (không dùng `wrapfig`), fallback `center` khi rộng > `45%` `\linewidth`.
   - Tự chia 1/2/4 cột MCQ bằng `\settowidth` đo hộp in thực tế (không đếm độ dài chuỗi LaTeX thô).
6. **AI & Template an toàn:**
   - AI dùng adapter đa provider **BYOK** (Gemini, OpenAI, Claude, Ollama/OpenAI-compatible) cho 5 luồng: sinh biến thể, sinh câu mới, gợi ý gắn nhãn, **tự giải & gợi ý biểu điểm**, tạo nháp template. **Tắt AI phải chạy đầy đủ mọi tính năng lõi.**
   - Mọi câu hỏi import hoặc do AI sinh ra đều đi qua QA Validator (theo `validation_profile`) và bắt đầu ở trạng thái `draft`.
   - Phát hiện trùng lặp phải hoạt động offline trước (`pg_trgm` + normalized LaTeX shingle); `pgvector` là lớp tùy chọn.
7. **Xác thực MVP (`APP_ACCESS_KEY`):** Không tạo màn hình đăng nhập đa tài khoản ở MVP (vẫn giữ sẵn `users` / `owner_id` / `status`). Khi `APP_ACCESS_KEY` được đặt, bảo vệ **cả đọc lẫn ghi** `/api/*` và `/media/*` (trừ `GET /api/health` và endpoint verify/logout); hỗ trợ **header `X-Access-Key`**, HTTP Basic Auth và **`HttpOnly Cookie`** (để `<img>` `/media/*` và SSE `EventSource` không lỗi 401; Nginx dùng `X-Accel-Redirect`).

## Security & Infrastructure Invariants
- `docker-compose.yml` **không** mở cổng `postgres`/`redis` ra `0.0.0.0`; bật `init: true` cho `backend`/`worker`; mount `tmpfs` cho thư mục tạm `XeLaTeX` (`/tmp/qbank-work`).
- `nginx.conf` bật `client_max_body_size 50M;`, tắt `proxy_buffering` và tăng `proxy_read_timeout` cho SSE `/api/jobs/{id}/events`.
- `XeLaTeX` luôn chạy với `-no-shell-escape -interaction=nonstopmode -halt-on-error`, `openin_any=p`, `openout_any=p`, thư mục tạm cô lập trong `tmpfs`, timeout cứng, và từ chối macro nguy hiểm (`\write18`, `\input{/`, `\openin`, `\catcode`).
- Template tham số hóa (`SymPy`) dùng cấu trúc **JSON khai báo + AST whitelist** trong subprocess có timeout — **cấm** `eval`/`exec` tự do.
- API key AI phải được mã hóa (`Fernet`) khi lưu DB và luôn mask khi trả về API.
- Sanitize mọi SVG tải lên trước khi render inline.

## Sample Data Notice
- File trong `example-data/` chỉ dùng để phát triển/kiểm thử nội bộ (có bản quyền tác giả *ThS. Trương Trần Thu Thủy – thpt.irismath.com*).
