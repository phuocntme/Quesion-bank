# Triển khai Đa nền tảng qua GitHub Container Registry (GHCR)

Tài liệu hướng dẫn build tự động bộ 4 Docker image đa kiến trúc (**`linux/amd64`** cho máy chủ/PC Windows/Intel và **`linux/arm64`** cho Mac Apple Silicon M1–M4 / VPS ARM) trên GitHub Actions, và chạy hệ thống ở bất kỳ đâu chỉ với **1 file duy nhất**: [docker-compose.ghcr.yml](../docker-compose.ghcr.yml).

---

## 1. Cách build image đa nền tảng trên GitHub

Workflow [.github/workflows/docker-publish.yml](../.github/workflows/docker-publish.yml) sẽ tự động build song song 4 image và đẩy lên GHCR:
- `ghcr.io/phuocntme/quesion-bank/backend`
- `ghcr.io/phuocntme/quesion-bank/worker` *(kèm TeX Live, XeLaTeX, dvisvgm, Pandoc, rsvg-convert)*
- `ghcr.io/phuocntme/quesion-bank/ocr-service`
- `ghcr.io/phuocntme/quesion-bank/frontend`

### Kích hoạt build theo 1 trong 3 cách:
1. **Push lên nhánh `main`:**
   ```bash
   su - phuoc
   cd /home/phuoc/Question-bank
   git add -A
   git commit -m "chore: add multi-platform GHCR workflow and compose"
   git push origin main
   ```
2. **Gắn tag phát hành (ví dụ `v1.0.0`):** tự động tạo thêm tag `1.0.0`, `1.0` và `latest`.
3. **Chạy thủ công trên GitHub:** Vào tab **Actions** → chọn **Build & Push Multi-Platform Docker Images** → bấm **Run workflow** (mặc định build `linux/amd64,linux/arm64`).

> [!NOTE]
> Lần build đầu tiên của image `worker` (có TeX Live đầy đủ) trên ARM64 qua QEMU sẽ mất khoảng 15–25 phút. Các lần sau nhờ lớp cache GHCR (`:buildcache`) sẽ nhanh hơn rất nhiều.

---

## 2. Quyền kéo image (Public hoặc Private GHCR)

Mặc định package mới tạo trên GHCR có thể ở trạng thái **Private**. Bạn chọn 1 trong 2 cách:

- **Cách A — Chuyển 4 package sang Public (khuyên dùng nếu muốn kéo ở mọi máy không cần đăng nhập):**
  1. Vào trang GitHub cá nhân → tab **Packages**.
  2. Mở từng package (`backend`, `worker`, `ocr-service`, `frontend`) → **Package settings** → **Change visibility** → chọn **Public**.
- **Cách B — Giữ Private và đăng nhập bằng Personal Access Token (PAT):**
  1. Tạo GitHub Classic PAT có quyền `read:packages`.
  2. Trên máy chạy Docker Compose, đăng nhập 1 lần:
     ```bash
     echo "<GITHUB_PAT>" | docker login ghcr.io -u phuocntme --password-stdin
     ```

---

## 3. Chạy chỉ với 1 file `docker-compose.ghcr.yml` trên mọi hệ điều hành

Trên máy đích (Ubuntu x64/ARM64, macOS Apple Silicon/Intel, hoặc Windows Docker Desktop), bạn **không cần clone toàn bộ mã nguồn** — chỉ cần copy duy nhất file `docker-compose.ghcr.yml` vào một thư mục trống rồi chạy:

```bash
docker compose -f docker-compose.ghcr.yml pull
docker compose -f docker-compose.ghcr.yml up -d
```

Sau khi container khởi động xong (backend tự chạy `alembic upgrade head`):
- Mở trình duyệt tại: **http://127.0.0.1:8080**
- Xem trạng thái các container:
  ```bash
  docker compose -f docker-compose.ghcr.yml ps
  ```
- Xem log khi cần:
  ```bash
  docker compose -f docker-compose.ghcr.yml logs -f backend worker ocr-service
  ```

---

## 4. Cấu hình khuyến nghị khi chạy trên VPS / mạng LAN

Tạo file `.env` cùng thư mục với `docker-compose.ghcr.yml` để đặt mật khẩu thật và mở truy cập qua LAN/tên miền:

```env
POSTGRES_PASSWORD=mat_khau_db_rat_manh
APP_SECRET_KEY=chuoi_bi_mat_ngau_nhien_dai_it_nhat_32_ky_tu
APP_ACCESS_KEY=ma_khoa_dang_nhap_giao_vien
APP_BIND_ADDR=0.0.0.0
APP_PORT=8080
IMAGE_TAG=latest
```

Sau đó khởi động lại:
```bash
docker compose -f docker-compose.ghcr.yml up -d
```
