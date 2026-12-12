# Báo cáo Audit Production — Question Bank

> Ngày thực hiện: 2026-12-12 · Môi trường kiểm thử: Ubuntu Host (`uvicorn` + `vite`), `qbank-dev-pg`, `qbank-dev-tex`, `qbank-ocr-service` và stack Docker cô lập `qbank-audit` (cổng `8083`, `arq` + `nginx` + `X-Accel-Redirect`).

## 1. Bảng theo dõi kiểm tra

| Khu vực | Hạng mục kiểm tra | Kết quả | Lỗi phát hiện | Sửa lỗi (tệp) | Kiểm thử hồi quy |
|---|---|---|---|---|---|
| Static Baseline (Backend) | `ruff check`, `ruff format --check`, `pytest -W error::RuntimeWarning` | Đạt (84/84 passed sau audit, 0 skipped, 0 warnings) | Không | — | [backend/tests/](file:///home/phuoc/Question-bank/backend/tests) |
| Static Baseline (OCR) | `docker exec qbank-ocr-service pytest /app/tests` | Đạt (13/13 passed) | Không | — | [test_service.py](file:///home/phuoc/Question-bank/ocr-service/tests/test_service.py) |
| Architecture Layering | AST cycles (`0`), `services/` isolation (`0`), Frontend 1-way (`0`) | Đạt (0 chu trình, 0 vi phạm) | Không | — | AST & regex checks |
| API OpenAPI & E2E Sweep | 83 OpenAPI paths (GET tĩnh, GET UUID thật + ngẫu nhiên 404, POST sai schema 4xx), 26/26 luồng DOCX/TeX/OCR/Folder/Bulk/Version/Exam/Shuffle/Export/SymPy/Dedup/AI/TikZ/SVG/SSE | Đạt (26/26 pass, 0 lỗi 500, 0 traceback) | Không | — | `scratch/api_smoke.py` |
| Auth Gate (`APP_ACCESS_KEY`) | Kiểm tra header `X-Access-Key`, HTTP Basic, HttpOnly Cookie (`/api/access/verify`), 401 khi thiếu khóa cho `/api/*` & `/media/*`, `/api/health` mở | Đạt (100% pass) | Không | — | [test_security.py](file:///home/phuoc/Question-bank/backend/tests/core/test_security.py) |
| Browser UI Sweep (15 routes + Flows) | Quét 15 tuyến `App.tsx`, tạo/nhập thủ công `/import` -> thư mục, lọc/duyệt hàng loạt `/questions`, Trợ lý LaTeX, tạo đề/nhập điểm/trộn 2 mã/xuất PDF `/exams` | Đạt (0 lỗi console, 0 lỗi mạng) | Liên kết `/imports` thay vì `/import`; thanh chọn hàng loạt đè header (`top-2 z-30`); ô `"Nhập điểm"` hơi hẹp (`w-20`); thanh tiến trình xuất tệp trễ sync 100% | [guideData.ts](file:///home/phuoc/Question-bank/frontend/src/pages/UserGuidePage/guideData.ts), [CollectionsPage.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/CollectionsPage/CollectionsPage.tsx), [ExamsPage.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/ExamsPage/ExamsPage.tsx), [ImportStagingPage.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/ImportStagingPage/ImportStagingPage.tsx), [BulkActionBar.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/QuestionsPage/BulkActionBar.tsx), [ExamSectionItemRow.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/ExamDetailPage/ExamSectionItemRow.tsx), [ExportModal.tsx](file:///home/phuoc/Question-bank/frontend/src/components/export/ExportModal.tsx) | [UserGuidePage.test.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/UserGuidePage/UserGuidePage.test.tsx) + Browser spot-check (6/6 PASS) |
| Performance (Backend API & SQL) | Đo p50/p95 (20 lần), đếm SQL (N+1), `EXPLAIN ANALYZE`, profiling `preview-markdown` (105 câu) | Đạt mọi ngưỡng p95 < 300ms | `build_import_duplicate_map` chạy 105 truy vấn DB lẻ & 13.820 lần `SequenceMatcher` mất **19,61s** | Tải 1 lần + `_PreparedText` + cận trên toán học tại [service.py](file:///home/phuoc/Question-bank/backend/app/services/dedup/service.py) (**19,61s → 0,16s**, 0 sai khác JSON) | [test_dedup_fastpath.py](file:///home/phuoc/Question-bank/backend/tests/dedup/test_dedup_fastpath.py) |
| Performance (Frontend Bundle) | `pnpm build` (code-splitting `React.lazy` + `Suspense` + `manualChunks`) | Đạt (0 cảnh báo > 500 kB) | Bundle đơn `index-*.js` ban đầu **1,159.53 kB** | Chia lazy routes trong [App.tsx](file:///home/phuoc/Question-bank/frontend/src/App.tsx), `<Suspense>` trong [AppLayout.tsx](file:///home/phuoc/Question-bank/frontend/src/components/layout/AppLayout.tsx), `manualChunks` trong [vite.config.ts](file:///home/phuoc/Question-bank/frontend/vite.config.ts) | `pnpm build` |
| Production Config & Docker (`qbank-audit`) | `docker compose config -q`, nginx hardening, secret guard, cô lập `qbank-audit` cổng `8083` (`arq` + `X-Accel` + PDF + healthchecks) | Đạt (6/6 container healthy, 0 lỗi log, PDF 3 trang có `"Câu"`) | Mount `./example-data` trong `docker-compose.yml`; thiếu healthcheck `frontend`; thiếu gzip/cache/security headers Nginx; `.env.example` chưa nhấn mạnh `APP_SECRET_KEY` bắt buộc | [docker-compose.yml](file:///home/phuoc/Question-bank/docker-compose.yml), [docker-compose.ghcr.yml](file:///home/phuoc/Question-bank/docker-compose.ghcr.yml), [nginx.conf](file:///home/phuoc/Question-bank/frontend/nginx.conf), [.env.example](file:///home/phuoc/Question-bank/.env.example) | `docker compose config -q` + smoke `:8083` |

## 2. Số liệu hiệu năng Trước / Sau

### Backend API & Pipeline (trên tập dữ liệu thực 127+ câu)
| Hạng mục | Ngưỡng mục tiêu | Trước tối ưu | Sau tối ưu | Số truy vấn SQL |
|---|---|---|---|---|
| `GET /api/health` | p95 < 50 ms | p50 `2.06 ms` / p95 `2.57 ms` | Không đổi | — |
| `GET /api/questions?page=1&page_size=20` | p95 < 300 ms | p50 `9.75 ms` / p95 `10.81 ms` | Không đổi | `6` (0 N+1) |
| `GET /api/questions` (lọc + tìm kiếm `hàm số`) | p95 < 300 ms | p50 `6.37 ms` / p95 `7.86 ms` | Không đổi | `6` (`EXPLAIN`: `2.671 ms`, đã có index GIN `pg_trgm` + btree) |
| `GET /api/taxonomy/tree` | p95 < 300 ms | p50 `3.50 ms` / p95 `4.06 ms` | Không đổi | `2` (0 N+1) |
| `GET /api/exams` | p95 < 300 ms | p50 `4.39 ms` / p95 `5.17 ms` | Không đổi | `3` (0 N+1) |
| `GET /api/exams/{id}` | p95 < 300 ms | p50 `4.20 ms` / p95 `4.77 ms` | Không đổi | `3` (0 N+1) |
| `POST /api/imports/convert-document` (105 câu DOCX) | < 20,000 ms | `678.7 ms` | Không đổi | — |
| `POST /api/imports/preview-markdown` (105 câu DOCX) | < 5,000 ms | **`19,611.7 ms`** (`108` SQL) | **`162.3 ms` (nhanh hơn 120x)** | `0` sai khác JSON trên 105 câu |
| Xuất PDF đề thi end-to-end (`XeLaTeX`) | < 30,000 ms | `1,888.4 ms` | Không đổi | — |

> **Ghi chú kỹ thuật về Dedup fast-path (`build_import_duplicate_map`):** Khi kho ≤ `3.000` câu hỏi chưa lưu trữ, hàm tải 1 lần `(id, code, question_type, search_text)`, tính trước tập shingle/từ (`_PreparedText`), bỏ giới hạn `LIMIT 300` và cho phép xét cặp khác loại câu hỏi nếu có ≥ 1 từ chuẩn hóa trùng nhau (tập ứng viên rộng hơn truy vấn `pg_trgm >= 0.15` cũ nhưng vẫn áp đúng ngưỡng `score >= threshold`), nhờ vậy không bỏ sót câu trùng mà rút ngắn 120x thời gian xử lý. Đối với nhánh fallback > `3.000` câu, vẫn giữ nguyên văn bản `stem_txt` gốc truyền vào `find_duplicates_for_text`.

### Frontend Bundle (`vite build`)
| Metric | Trước tối ưu | Sau tối ưu (`React.lazy` + `manualChunks`) |
|---|---|---|
| Entry chunk (`dist/assets/index-*.js`) | **`1,159.53 kB`** (gzip `313.80 kB`) — *vượt 500 kB* | **`21.78 kB`** (gzip `6.93 kB`) |
| Chunk lớn nhất (`react-vendor-*.js`) | — | **`263.85 kB`** (gzip `83.80 kB`) |
| `katex-*.js` | Gộp chung trong `index` | **`261.07 kB`** (gzip `77.50 kB`) |
| `UnifiedImportPage-*.js` | Gộp chung trong `index` | **`93.42 kB`** (gzip `24.44 kB`) |
| `ui-vendor-*.js` (`@dnd-kit` + `lucide-react`) | Gộp chung trong `index` | **`80.03 kB`** (gzip `22.59 kB`) |
| `QuestionEditorPage-*.js` / `query-*.js` / `ExamDetailPage-*.js` | Gộp chung trong `index` | `69.03 kB` / `41.22 kB` / `37.64 kB` |
| Cảnh báo Vite chunk > 500 kB | Có (`(!)`) | **0 cảnh báo** |

## 3. Các lỗi đã khắc phục trong đợt Audit
1. **Nút thắt hiệu năng `preview-markdown` (19,6s → 0,16s):** Loại bỏ N+1 truy vấn SQL (105 lần quét bảng `questions`) và ~99% lệnh gọi `difflib.SequenceMatcher` thừa bằng `_PreparedText` và cận trên toán học trong [service.py](file:///home/phuoc/Question-bank/backend/app/services/dedup/service.py).
2. **Bundle Frontend đơn khối 1,16 MB:** Lazy-load toàn bộ các trang qua `React.lazy` + `Suspense` trong [App.tsx](file:///home/phuoc/Question-bank/frontend/src/App.tsx) / [AppLayout.tsx](file:///home/phuoc/Question-bank/frontend/src/components/layout/AppLayout.tsx) và cấu hình `manualChunks` trong [vite.config.ts](file:///home/phuoc/Question-bank/frontend/vite.config.ts).
3. **Liên kết điều hướng cũ `/imports`:** Cập nhật toàn bộ liên kết từ `/imports` sang `/import` tại [guideData.ts](file:///home/phuoc/Question-bank/frontend/src/pages/UserGuidePage/guideData.ts), [CollectionsPage.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/CollectionsPage/CollectionsPage.tsx), [ExamsPage.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/ExamsPage/ExamsPage.tsx), [ImportStagingPage.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/ImportStagingPage/ImportStagingPage.tsx).
4. **Lỗi giao diện nhỏ trên `/questions`, `/exams/:id`:** Sửa `sticky top-16 z-20` cho [BulkActionBar.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/QuestionsPage/BulkActionBar.tsx) không đè thanh header; mở rộng ô nhập điểm `w-24` ở [ExamSectionItemRow.tsx](file:///home/phuoc/Question-bank/frontend/src/pages/ExamDetailPage/ExamSectionItemRow.tsx) để không cắt chữ `"Nhập điểm"`; đồng bộ thanh progress 100% khi `isCompleted` ở [ExportModal.tsx](file:///home/phuoc/Question-bank/frontend/src/components/export/ExportModal.tsx).
5. **Cấu hình Production Docker & Nginx:** Gỡ bỏ mount `./example-data` khỏi [docker-compose.yml](file:///home/phuoc/Question-bank/docker-compose.yml); bổ sung `healthcheck` cho service `frontend` ở cả hai file compose; thêm nén `gzip`, cache `immutable` cho `/assets/`, `no-cache` cho `index.html` và security headers (`X-Content-Type-Options`, `Referrer-Policy`) trong [nginx.conf](file:///home/phuoc/Question-bank/frontend/nginx.conf); ghi rõ `APP_SECRET_KEY` bắt buộc ở [.env.example](file:///home/phuoc/Question-bank/.env.example).

## 4. Giới hạn còn tồn tại (đã ghi nhận, không ảnh hưởng vận hành Production)
- **Upload tệp `.docx` trên trình duyệt kiểm thử tự động:** Trong phiên kiểm thử, `webview_browser` chạy trên Windows host tìm thư mục `browser_sandbox/uploads` phía Windows nên tách biệt với container Linux; tuy nhiên toàn bộ luồng upload/convert/tách ảnh/A4 preview/direct-commit cho `.docx` đã được kiểm chứng đầy đủ qua API (Flows 1A–1C) và trên stack Docker cô lập `:8083`.
- **Bản ghi lịch sử xuất tệp (`/exports`):** API hiện chưa hỗ trợ endpoint xóa từng bản ghi lịch sử xuất tệp (`export_jobs`), nên một vài bản ghi test lịch sử vẫn lưu lại trên môi trường dev (không ảnh hưởng đến `127` câu hỏi và `4` thư mục thực của người dùng).
- **Cảnh báo PostgreSQL collation trong container dev (`2.36` vs `2.41`):** Đây là cảnh báo của image volume PostgreSQL hiện có trên máy dev; trên stack production mới (`pgvector/pg16` volume mới) không phát sinh lỗi hay traceback.
