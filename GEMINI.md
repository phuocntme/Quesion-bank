# Question Bank — Project Guidelines

Hệ thống ngân hàng đề phục vụ giảng dạy, tối ưu trước cho **Toán THPT (lớp 10–12) chuẩn Công văn 7991/BGDĐT-GDTrH** (code local/SSH, triển khai thật bằng Docker Compose trên **Ubuntu Server**).  
Tài liệu đặc tả đầy đủ (v1.2): [docs/SPEC.md](docs/SPEC.md).

## Tech Stack
- **Backend:** Python `>=3.12,<3.14` (ưu tiên `uv`), FastAPI, SQLAlchemy 2 (async) + Alembic, Pydantic v2, PostgreSQL 16 (`pg_trgm`, optional `pgvector`), Redis + ARQ worker (`TASK_EXECUTION_MODE=arq | inline`), SymPy, `ruff`, `pytest`.
- **Frontend:** React, Vite, TypeScript (`pnpm`), Tailwind CSS, TanStack Query, KaTeX, `vitest` (Tiếng Việt UI).
- **Document & Graphics:** `XeLaTeX` + `dvisvgm` (PDF & TikZ→SVG), `python-docx` + `OMML ↔ LaTeX` (`lxml` thuần Python nguồn mở cho đọc; `pandoc` trên Docker / `latex2mathml` + `mathml2omml` nguồn mở khi dev thiếu `pandoc`), Excel/CSV export.
- **Deployment (Ubuntu Server):** `docker-compose.yml` (`frontend`/Nginx, `backend` [`init: true`], `worker` [`init: true`, TeX Live + `fonts-texgyre` (`TeX Gyre Termes`) + `NewComputerModern`/`STIX Two` + `fc-cache -fv` + Pandoc], `postgres` nội bộ, `redis` nội bộ, `tmpfs` cho `/tmp/qbank-work`). Lưu media trên Docker local volume qua lớp `StorageBackend` (dễ đổi sang MinIO/S3). Luôn giữ `.gitattributes` ép `eol=lf`.
- **Local Windows Dev:** Máy dev hiện có `python` (3.13), `node`/`pnpm`, `git`, `MiKTeX` (`xelatex`, `dvisvgm`); **chưa có `uv`, `docker`, `pandoc`, `psql`, `redis`**. Đặt `TASK_EXECUTION_MODE=inline` để chạy không cần Redis; cần cài **PostgreSQL 16 local** (không thay bằng SQLite) hoặc triển khai test tích hợp trên Ubuntu Server / Docker.

## Commands

### Docker Compose (Ubuntu Server / môi trường có Docker)
```bash
# Khởi động / build lại toàn bộ stack
docker compose up -d --build

# Xem log nhanh
docker compose logs -f backend worker

# Database migration (Alembic)
docker compose exec -T backend uv run alembic upgrade head
docker compose exec -T backend uv run alembic revision --autogenerate -m "mo_ta_migration"

# Backend lint & format check (Ruff)
docker compose exec -T backend uv run ruff check .
docker compose exec -T backend uv run ruff format --check .

# Backend test (1 file đơn lẻ & toàn bộ)
docker compose exec -T backend uv run pytest tests/ingestion/test_omml_to_latex.py
docker compose exec -T backend uv run pytest

# Frontend lint, typecheck & test (1 file đơn lẻ) — chạy trong thư mục frontend/ hoặc container dev
pnpm --dir frontend lint
pnpm --dir frontend exec tsc --noEmit
pnpm --dir frontend vitest run src/components/math/MathText.test.tsx
```

### Local Dev (Windows PowerShell / SSH trực tiếp, ưu tiên `uv` & `pnpm`)
```powershell
# Cài dependencies
cd backend; uv sync --all-groups
cd frontend; pnpm install

# Chạy dev servers (đặt TASK_EXECUTION_MODE=inline trong .env nếu không có Redis)
cd backend; uv run uvicorn app.main:app --reload --port 8000
cd backend; uv run arq app.workers.settings.WorkerSettings   # chỉ cần khi TASK_EXECUTION_MODE=arq
cd frontend; pnpm dev

# Database migration (Alembic)
cd backend; uv run alembic upgrade head
cd backend; uv run alembic revision --autogenerate -m "mo_ta_migration"

# Lint & typecheck
cd backend; uv run ruff check .
cd backend; uv run ruff format --check .
cd frontend; pnpm lint
cd frontend; pnpm exec tsc --noEmit

# Chạy 1 file test đơn lẻ
cd backend; uv run pytest tests/ingestion/test_omml_to_latex.py
cd frontend; pnpm vitest run src/components/math/MathText.test.tsx
```

## Domain Rules (Non-Negotiable)
1. **Tách quy tắc CV 7991 khỏi lõi DB `questions`:**
   - Bảng `questions` lưu 4 dạng câu hỏi tổng quát (`mcq`, `true_false`, `short_answer`, `essay`), hỗ trợ `lock_position` từng phương án và `shuffle_options_locked` cho câu Đúng/Sai; **không** đóng cứng `max_cells = 4` hay điểm `0,25 / 0,5` trong schema gốc.
   - Ràng buộc điểm số & định dạng (vd. preset **`cv_7991_thpt`**: MCQ `0,25đ`, Đúng/Sai lũy tiến `0,1/0,25/0,5/1,0`, Trả lời ngắn `0,5đ` dấu `,` tối đa `4` ô ký tự, Tự luận `3,0đ`) thuộc về `exam_blueprints.scoring_policy_json` & `validation_profile_json`.
2. **Taxonomy không seed cứng:** Không seed sẵn cây sách giáo khoa; giáo viên tự tạo/quản lý cây phân loại vô cấp.
3. **Nội dung đa khối (`ContentBlock[]`):** Gồm `rich_text` (Markdown + LaTeX), `grouped_stats_table` (hỗ trợ `orientation: horizontal | vertical`, tần số tương đối `%`, cột tổng `summary_label`, nhóm đóng/mở `[a; b]` & `[a; b)`), `generic_table` dự phòng, và `figure_ref` (5 `asset_kind`: `variation_table`, `function_plot_2d`, `tikz`, `svg`, `image` + `placement: center | right_beside`).
4. **DOCX Ingestion 2 luồng:** Hỗ trợ cả **2 file riêng biệt** (Đề + Đáp án/Lời giải) và **1 file gộp** (như `example-data/`). Duyệt node XML theo đúng thứ tự (`w:r`, `m:oMath`, `w:drawing`, `w:tbl`) — **không** dùng `paragraph.text` thuần; gắn cảnh báo `<w:object>` (MathType/OLE cũ); khử trùng lặp ảnh bằng SHA-256. **Không** bundle file XSLT độc quyền của Microsoft Office (`OMML2MML.XSL` / `MML2OMML.XSL`). *(Ưu tiên đầu sau MVP: parser `.tex` `ex_test` giữ nguyên TikZ gốc.)*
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
