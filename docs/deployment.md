# Cẩm nang Triển khai, Đóng gói Docker & Đẩy Code lên GitHub

Tài liệu tổng hợp đầy đủ 3 quy trình chuẩn cho dự án **Question Bank (Ngân hàng đề Toán THPT — Chuẩn Công văn 7991)**:
1. **Chạy & Kiểm thử trực tiếp trên Local (Cách C)** — khởi động nhanh trong vài giây, sửa code có hiệu lực ngay.
2. **Đóng gói & Triển khai bằng Docker Compose** — tự build từ mã nguồn ([docker-compose.yml](../docker-compose.yml)) hoặc chạy độc lập 1 file đa nền tảng từ GHCR ([docker-compose.ghcr.yml](../docker-compose.ghcr.yml)).
3. **Kiểm thử & Đẩy code lên GitHub** — checklist bắt buộc, quy trình `git` đúng user `phuoc`, và kích hoạt GitHub Actions build image `linux/amd64` + `linux/arm64`.

---

## Tổng quan 3 chế độ triển khai

| Chế độ | Khi nào nên dùng | Cổng truy cập web | Công cụ cần trên máy |
|---|---|---|---|
| **1. Dev Local (Cách C)** | Code, sửa lỗi, test từng luồng nhanh không cần build lại image | `http://localhost:5173` *(Backend `:8000`)* | Python 3.12 (`backend/.venv`), Node/pnpm (`frontend/node_modules`), Docker (cho 3 container nền) |
| **2. Docker Compose từ Source** (`docker-compose.yml`) | Triển khai trực tiếp trên Ubuntu Server từ repo `git pull` | `http://127.0.0.1:8080` *(tùy chỉnh qua `APP_PORT`)* | Docker + Docker Compose v2 |
| **3. Docker Compose 1 File GHCR** (`docker-compose.ghcr.yml`) | Cài nhanh lên bất kỳ máy nào (Ubuntu x64/ARM64, macOS M1–M4, Windows Docker Desktop) không cần clone source | `http://127.0.0.1:8080` *(tùy chỉnh qua `APP_PORT`)* | Docker + Docker Compose v2 |

---

## Phần 1 — Triển khai & Kiểm thử trên Local (Cách C)

Ở chế độ này, **Backend** (`uvicorn --reload`) và **Frontend** (`vite dev`) chạy trực tiếp trên host Ubuntu để phản hồi tức thì (`1–2s` sau khi sửa code), còn 3 thành phần nặng (PostgreSQL, TeX Live, OCR) chạy qua 3 container phụ trợ: `qbank-dev-pg`, `qbank-dev-tex`, `qbank-ocr-service`.

### Cách nhanh nhất: Chạy & tắt toàn bộ dự án bằng 1 lệnh (`./demo.sh`)

> [!NOTE]
> `demo.sh` là script chạy cục bộ đặt tại thư mục gốc dự án (`/home/phuoc/Question-bank/demo.sh`) và **đã được thêm vào `.gitignore`** nên không bao giờ bị upload lên GitHub. Nếu bạn clone dự án sang máy mới chưa có file `demo.sh`, hãy làm theo các bước thủ công ở mục bên dưới.

#### 1. Khởi chạy toàn bộ dự án
```bash
./demo.sh start
# (hoặc ./demo.sh up)
```
Lệnh này tự động làm trọn gói 4 bước:
1. Kiểm tra & bật (hoặc tạo mới nếu chưa có) 3 container nền: `qbank-dev-pg`, `qbank-dev-tex`, `qbank-ocr-service`.
2. Chờ PostgreSQL sẵn sàng (`pg_isready`) và chạy `alembic upgrade head`.
3. Khởi chạy nền Backend (`:8000`) và Frontend (`:5173`), ghi PID & log vào `/tmp/qbank-demo/`.
4. Kiểm tra cổng `:8000` và `:5173` phản hồi rồi in ra các đường dẫn truy cập:
   - Giao diện chính: `http://localhost:5173`
   - Trang hướng dẫn: `http://localhost:5173/guide`
   - Trợ lý LaTeX: `http://localhost:5173/latex`
   - API Docs (Swagger): `http://localhost:8000/docs`

#### 2. Tắt toàn bộ dự án
```bash
./demo.sh stop
# (hoặc ./demo.sh down)
```
Dừng gọn tiến trình Frontend, Backend và 3 container nền (`qbank-ocr-service`, `qbank-dev-tex`, `qbank-dev-pg`). Toàn bộ **dữ liệu PostgreSQL (`qbank_dev_pg_data`) và cache model OCR vẫn được giữ nguyên**.

#### 3. Kiểm tra trạng thái & xem log trực tiếp
```bash
# Kiểm tra tình trạng 3 container qbank-*, /api/health, /api/ocr/health và Frontend :5173
./demo.sh status

# Theo dõi log realtime của Backend & Frontend (Ctrl+C để thoát xem log, server vẫn chạy)
./demo.sh logs
```
Log và PID được lưu tại `/tmp/qbank-demo/backend.log` và `/tmp/qbank-demo/frontend.log`.

#### 4. Dọn dẹp toàn bộ container demo & tệp tạm
```bash
./demo.sh clean
```
Dừng toàn bộ dịch vụ, xóa 3 container demo (`qbank-ocr-service`, `qbank-dev-tex`, `qbank-dev-pg`) cùng hai thư mục tạm `/tmp/qbank-work` và `/tmp/qbank-demo` (named Docker volume chứa DB & cache OCR vẫn được giữ an toàn).

#### Bảng tóm tắt nhanh `./demo.sh`

| Lệnh | Tác dụng | Ghi chú |
|---|---|---|
| `./demo.sh start` *(hoặc `up`)* | Bật 3 container nền + Alembic + Backend + Frontend | Chạy kiểm tra sức khỏe tới khi `:8000` & `:5173` sẵn sàng |
| `./demo.sh stop` *(hoặc `down`)* | Tắt Backend, Frontend và 3 container nền | Giữ nguyên DB volume & cache OCR |
| `./demo.sh status` | Xem trạng thái container & healthcheck API/UI | Kiểm tra nhanh xem dịch vụ nào đang chạy/dừng |
| `./demo.sh logs` | Xem log realtime (`tail -f`) từ `/tmp/qbank-demo/` | Nhấn `Ctrl+C` để thoát màn hình log |
| `./demo.sh clean` | Tắt dịch vụ, xóa 3 container demo & `/tmp/qbank-*` | Named Docker volume vẫn được giữ an toàn |

### Bước 1: Khởi tạo / Bật 3 container nền *(nếu chạy thủ công từng bước)*

#### 1.1. PostgreSQL 16 (`qbank-dev-pg`)
```bash
# Nếu đã tạo trước đó, chỉ cần bật lại:
docker start qbank-dev-pg 2>/dev/null || \
docker run -d \
  --name qbank-dev-pg \
  --restart unless-stopped \
  -p 127.0.0.1:5432:5432 \
  -e POSTGRES_DB=qbank \
  -e POSTGRES_USER=qbank \
  -e POSTGRES_PASSWORD=qbank_dev_pass \
  -v qbank_dev_pg_data:/var/lib/postgresql/data \
  pgvector/pgvector:pg16
```

#### 1.2. TeX Live + Pandoc + dvisvgm (`qbank-dev-tex`, cô lập `--network none`)
```bash
mkdir -p /tmp/qbank-work/.home

# Nếu đã có container thì bật lại; chưa có thì build stage tex-toolchain (~4.5GB, 1 lần duy nhất)
if docker ps -a --format '{{.Names}}' | grep -qx qbank-dev-tex; then
  docker start qbank-dev-tex
else
  docker build --target tex-toolchain -t qbank-dev-tex:local -f backend/Dockerfile.worker backend
  docker run -d \
    --name qbank-dev-tex \
    --init \
    --restart unless-stopped \
    --network none \
    --cap-drop ALL \
    --security-opt no-new-privileges \
    --memory 2g \
    --cpus 2 \
    --pids-limit 128 \
    --user "$(id -u):$(id -g)" \
    -v /tmp/qbank-work:/tmp/qbank-work \
    qbank-dev-tex:local \
    sleep infinity
fi
```

#### 1.3. Dịch vụ OCR CPU (`qbank-ocr-service`, cổng `127.0.0.1:8090`)
```bash
cd /home/phuoc/Question-bank/ocr-service
docker compose up -d --build
# (Lần sau khi đã build sẵn chỉ cần: docker start qbank-ocr-service hoặc docker compose up -d)
```

> [!NOTE]
> Container `qbank-ocr-service` đóng gói mã nguồn `ocr-service/app/` trực tiếp vào Docker image (không bind-mount từ host). Mỗi khi sửa mã nguồn trong `ocr-service/`, cần chạy lại `docker compose -f ocr-service/docker-compose.yml up -d --build` (hai volume `ocr_runs` và `ocr_cache` được giữ nguyên).

Kiểm tra nhanh cả 3 container nền đều `Up`:
```bash
docker ps --filter name=qbank- --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

---

### Bước 2: Cấu hình `.env` cho chạy Local

Đảm bảo tệp `/home/phuoc/Question-bank/.env` có các giá trị phù hợp cho Cách C *(tạo từ `.env.example` nếu chưa có)*:

```env
POSTGRES_DB=qbank
POSTGRES_USER=qbank
POSTGRES_PASSWORD=qbank_dev_pass
DATABASE_URL=postgresql+asyncpg://qbank:qbank_dev_pass@127.0.0.1:5432/qbank

# Chạy nền trực tiếp không cần Redis khi dev local
TASK_EXECUTION_MODE=inline

# Lưu & phục vụ ảnh trực tiếp từ FastAPI khi không đi qua Nginx
STORAGE_BACKEND=local
MEDIA_ROOT=/home/phuoc/Question-bank/data/media
MEDIA_SERVE_MODE=direct
TEX_TEMP_DIR=/tmp/qbank-work

# Bảo mật (để trống nếu muốn tắt khóa khi test local; đặt chuỗi bất kỳ nếu muốn bật khóa)
APP_ACCESS_KEY=
APP_SECRET_KEY=dev-secret-change-in-production
COOKIE_SECURE=false

# Gọi TeX Live qua docker exec vào qbank-dev-tex
TEX_EXECUTION_MODE=docker_exec
TEX_DOCKER_CONTAINER=qbank-dev-tex
XELATEX_BIN=xelatex
DVISVGM_BIN=dvisvgm
PANDOC_BIN=pandoc
RSVG_CONVERT_BIN=rsvg-convert
TEX_TIKZ_TIMEOUT_SEC=30
TEX_PDF_TIMEOUT_SEC=120

# Kết nối OCR Service chạy ở cổng 8090 trên localhost
OCR_SERVICE_URL=http://127.0.0.1:8090
OCR_TIMEOUT_SEC=180
SYMPY_SANDBOX_TIMEOUT_SEC=3
AI_REQUEST_TIMEOUT_SEC=60
```

---

### Bước 3: Nâng cấp Schema Database & Khởi chạy Backend + Frontend

1. **Chạy Alembic migration (khi mới tạo DB hoặc vừa pull migration mới):**
   ```bash
   cd /home/phuoc/Question-bank/backend && .venv/bin/alembic upgrade head
   ```
2. **Mở Terminal 1 — Chạy Backend (`:8000`):**
   ```bash
   cd /home/phuoc/Question-bank/backend
   .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
3. **Mở Terminal 2 — Chạy Frontend (`:5173`):**
   ```bash
   cd /home/phuoc/Question-bank/frontend
   pnpm dev --host 0.0.0.0 --port 5173
   ```

### Bước 4: Kiểm tra đường dẫn & Sức khỏe dịch vụ Local
- **Giao diện Web:** http://localhost:5173
- **Trang Hướng dẫn:** http://localhost:5173/guide
- **Trợ lý LaTeX:** http://localhost:5173/latex
- **Swagger API:** http://localhost:8000/docs

Kiểm tra nhanh bằng lệnh:
```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/ocr/health
curl -fsS http://127.0.0.1:8000/api/exports/toolchain-status
```

### Dừng hoặc dọn dẹp môi trường Demo/Dev Local
```bash
# Dừng tạm 3 container (giữ nguyên dữ liệu DB và cache OCR):
docker stop qbank-dev-pg qbank-dev-tex qbank-ocr-service

# Hoặc xóa container nhưng giữ nguyên volume dữ liệu:
docker rm -f qbank-dev-pg qbank-dev-tex qbank-ocr-service && rm -rf /tmp/qbank-work
```

---

## Phần 2 — Đóng gói & Triển khai bằng Docker Compose

Hệ thống Docker đầy đủ gồm **6 container**: `postgres` (`pgvector/pgvector:pg16`), `redis` (`redis:7-alpine`), `backend` (FastAPI + Alembic), `worker` (ARQ + TeX Live + Pandoc + dvisvgm + rsvg-convert), `ocr-service` (OCR CPU + 300-DPI cropper), và `frontend` (Nginx reverse proxy + SPA + `X-Accel-Redirect` cho `/media/`).

> [!IMPORTANT]
> **Thống nhất `worker` image cho `backend`:** Trong Docker, `backend` xử lý cả preview TikZ đồng bộ (`POST /api/assets/tikz/preview`) và kiểm tra công cụ (`/api/exports/toolchain-status`), nên `docker-compose.ghcr.yml` đã cấu hình sẵn `backend` dùng chung image `worker:latest` (đã cài TeX Live + Pandoc + `rsvg-convert`) mà không tốn thêm dung lượng đĩa.

### Cách A — Tự build trực tiếp từ mã nguồn (`docker-compose.yml`)

Phù hợp khi chạy ngay trên Ubuntu Server có mã nguồn trong `/home/phuoc/Question-bank`:

1. Tạo/chỉnh `.env` ở thư mục gốc repo (chú ý các biến khác với Cách C):
   ```env
   POSTGRES_DB=qbank
   POSTGRES_USER=qbank
   POSTGRES_PASSWORD=mat_khau_db_manh
   DATABASE_URL=postgresql+asyncpg://qbank:mat_khau_db_manh@postgres:5432/qbank

   REDIS_URL=redis://redis:6379/0
   TASK_EXECUTION_MODE=arq
   STORAGE_BACKEND=local
   MEDIA_ROOT=/data/media
   MEDIA_SERVE_MODE=x_accel
   TEX_TEMP_DIR=/tmp/qbank-work

   APP_ACCESS_KEY=mat_khau_truy_cap_web
   APP_SECRET_KEY=chuoi_bi_mat_ngau_nhien_32_ky_tu_tro_len
   COOKIE_SECURE=false

   APP_BIND_ADDR=0.0.0.0
   APP_PORT=8080

   TEX_EXECUTION_MODE=local
   OCR_SERVICE_URL=http://ocr-service:8090
   ```
2. Build và khởi chạy toàn bộ stack:
   ```bash
   cd /home/phuoc/Question-bank
   docker compose up -d --build
   ```
3. Theo dõi log & trạng thái:
   ```bash
   docker compose ps
   docker compose logs -f backend worker ocr-service
   ```

---

### Cách B — Triển khai 1 file bằng Image đa nền tảng từ GitHub (`docker-compose.ghcr.yml`)

Phù hợp khi cài sang máy khác (**Linux x64/ARM64, macOS Apple Silicon M1–M4, Windows Docker Desktop**) mà **không cần tải mã nguồn hay build nặng tại máy đích**:

1. Chép duy nhất tệp [docker-compose.ghcr.yml](../docker-compose.ghcr.yml) *(có thể đổi tên thành `docker-compose.yml`)* vào thư mục mới và tạo tệp `.env` bên cạnh:
   ```env
   POSTGRES_PASSWORD=mat_khau_db_manh
   DATABASE_URL=postgresql+asyncpg://qbank:mat_khau_db_manh@postgres:5432/qbank
   APP_SECRET_KEY=chuoi_bi_mat_ngau_nhien_32_ky_tu_tro_len
   APP_ACCESS_KEY=mat_khau_truy_cap_web
   APP_BIND_ADDR=0.0.0.0
   APP_PORT=8080
   IMAGE_PREFIX=ghcr.io/phuocntme/quesion-bank
   IMAGE_TAG=latest
   ```
2. Nếu 4 package trên GitHub Container Registry đang để **Private**, đăng nhập 1 lần bằng GitHub PAT (`read:packages`):
   ```bash
   echo "<GITHUB_PAT>" | docker login ghcr.io -u phuocntme --password-stdin
   ```
   *(Nếu đã chuyển 4 package sang **Public** trên GitHub → tab **Packages**, bỏ qua bước đăng nhập này.)*
3. Kéo image và khởi chạy:
   ```bash
   docker compose -f docker-compose.ghcr.yml pull
   docker compose -f docker-compose.ghcr.yml up -d
   ```
4. Khi có bản cập nhật mới từ GitHub Actions:
   ```bash
   docker compose -f docker-compose.ghcr.yml pull
   docker compose -f docker-compose.ghcr.yml up -d --remove-orphans
   ```

> [!WARNING]
> **Lưu ý `COOKIE_SECURE`:** Chỉ đặt `COOKIE_SECURE=true` khi truy cập web qua **HTTPS** (Cloudflare Tunnel / Nginx TLS). Nếu bạn truy cập bằng HTTP thường qua địa chỉ IP LAN (vd. `http://192.168.1.10:8080`), bắt buộc giữ `COOKIE_SECURE=false` để trình duyệt lưu được cookie đăng nhập `APP_ACCESS_KEY`.

---

## Phần 3 — Kiểm thử & Đẩy Code lên GitHub

### Bước 1: Checklist kiểm thử bắt buộc trước khi commit

**Backend:**
```bash
cd /home/phuoc/Question-bank
backend/.venv/bin/ruff check backend/app backend/tests
backend/.venv/bin/ruff format --check backend/app backend/tests
backend/.venv/bin/pytest backend/tests -v
```

**Frontend** *(luôn đứng trong `frontend/`, không dùng `pnpm -C`/`--dir` với `vitest` trên `pnpm` 9.x, và luôn dùng `tsc -b`)*:
```bash
cd /home/phuoc/Question-bank/frontend
pnpm exec tsc -b --noEmit
pnpm lint
pnpm vitest run
pnpm build
```

**Kiểm tra phân tầng kiến trúc Frontend (`0` vi phạm):**
- `frontend/src/components/**` không được import từ `frontend/src/pages/**`.
- Các thư mục `frontend/src/pages/<A>/` không được import chéo lẫn nhau (`0` cross-page imports).

---

### Bước 2: Quy trình Git an toàn (Bắt buộc chạy bằng user `phuoc`)

> [!CAUTION]
> **Tuyệt đối không chạy `git commit` bằng user `root`!** Nếu trước đó agent hoặc phiên làm việc chạy dưới quyền `root` có chỉnh sửa tệp, hãy khôi phục quyền sở hữu trước khi chuyển sang `phuoc`.

```bash
# 1. (Nếu đang ở root) Khôi phục quyền sở hữu cho toàn bộ mã nguồn đã sửa:
chown -R phuoc:phuoc /home/phuoc/Question-bank

# 2. Chuyển sang user phuoc và vào đúng thư mục repo:
su - phuoc
cd /home/phuoc/Question-bank

# 3. (Chỉ chạy 1 lần nếu máy chưa khai báo danh tính Git cho user phuoc)
git config user.name "Phuoc"
git config user.email "you@example.com"

# 4. Kiểm tra kỹ danh sách tệp thay đổi (tránh commit .env, data/, .venv/, node_modules/):
git status
git diff --stat

# 5. Commit và push lên GitHub:
git add -A
git commit -m "feat: mô tả ngắn gọn thay đổi"
git push origin main
```

---

### Bước 3: Build Docker Image đa nền tảng tự động trên GitHub Actions

Repository đã cấu hình sẵn workflow [.github/workflows/docker-publish.yml](../.github/workflows/docker-publish.yml):

- **Tự động chạy** mỗi khi `git push origin main` hoặc đẩy tag phiên bản `v*` (ví dụ `git tag v1.0.0 && git push origin v1.0.0`).
- **Chạy thủ công** trong tab **Actions** → **Build & Push Multi-Platform Docker Images** → **Run workflow** (có thể chọn platform `linux/amd64,linux/arm64` hoặc chỉ `linux/amd64` cho nhanh).
- **4 image được đẩy lên GHCR:**
  - `ghcr.io/phuocntme/quesion-bank/backend`
  - `ghcr.io/phuocntme/quesion-bank/worker`
  - `ghcr.io/phuocntme/quesion-bank/ocr-service`
  - `ghcr.io/phuocntme/quesion-bank/frontend`

*(Tham khảo thêm giới hạn Public/Private GHCR tại [DOCKER_GHCR_DEPLOY.md](DOCKER_GHCR_DEPLOY.md).)*

---

## Phần 4 — Xử lý nhanh các sự cố thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Mở trang `/exports` báo thiếu `xelatex`, `dvisvgm`, `pandoc`, `rsvg-convert` hoặc preview TikZ lỗi | `backend` đang dùng image `backend:latest` gọn thay vì `worker:latest` (hoặc thiếu `TEX_EXECUTION_MODE=docker_exec` ở local) | Trong Docker GHCR: cho `backend` dùng image `worker:latest` kèm `command` uvicorn. Ở Local: đặt `TEX_EXECUTION_MODE=docker_exec` và bật `qbank-dev-tex`. |
| Vào trang bị hỏi mật khẩu hoặc `401` liên tục dù đã nhập đúng `APP_ACCESS_KEY` | Đang bật `COOKIE_SECURE=true` nhưng truy cập qua `http://` (IP LAN / HTTP không HTTPS) | Đặt `COOKIE_SECURE=false` trong `.env` và `docker compose up -d` lại (chỉ bật `true` khi chạy HTTPS). |
| Chạy `su - phuoc` xong gõ `git status` báo `fatal: not a git repository` | `su - phuoc` đưa shell về `$HOME` (`/home/phuoc`) | Luôn chạy `cd /home/phuoc/Question-bank` sau khi `su - phuoc`. |
| Chạy `pnpm -C frontend vitest run` báo lỗi exit `254` | Lỗi của `pnpm` 9.x với recursive exec | Đổi thành `cd /home/phuoc/Question-bank/frontend && pnpm vitest run`. |
| File PDF/Word xuất xong không thấy hoặc ảnh câu hỏi báo `404` trong Docker | Container `frontend` (Nginx) và `backend`/`worker` không mount chung volume `media_data` hoặc sai `MEDIA_SERVE_MODE` | Kiểm tra trong compose cả `backend`, `worker`, `frontend` đều mount `media_data:/data/media` và `MEDIA_SERVE_MODE=x_accel`. |
