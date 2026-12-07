# Tiến độ bàn giao — Question Bank

> Cập nhật: 2026-12-07 · Môi trường: Ubuntu host (Cách C) + `qbank-dev-pg` (`127.0.0.1:5432`) + `qbank-dev-tex` (`--network none`).

## Done
- **Phase 1 & Phase 2 (Core, DOCX Ingestion, Vector Figures, Publishing):** Đã hoàn thành đầy đủ, commit & push mốc `547c9bf` trên `origin/main` (Migration `0001_initial_core` + `0002_phase2_publishing` với `19` bảng DB).
- **Tái cấu trúc Modular & Layered (Chặng 0 → Chặng 7 — [phase_refactor.md](phase_refactor.md)):**
  - **Backend (Chặng 1–3):** Tạo `app/core/exceptions.py`, chuyển `fonts.py` & `toolchain.py` xuống `app/core/`, tách `app/services/common/{blocks,queries}.py`, chuyển 100% logic vào 16 module `app/services/*`, thay `app/api/` bằng 14 controller mỏng trong `app/routes/` + `deps.py` + `register_routes`, rút gọn `app/workers/{import_tasks,export_tasks}.py`, xóa `app/core/tasks.py` & `app/services/export/`.
  - **Frontend (Chặng 4–5):** Tách `src/api/types.ts` → `src/api/types/{common,questions,figures,imports,publishing,index}.ts`, `src/api/hooks.ts` → 10 file theo miền + `index.ts`, chuyển `AccessGateModal.tsx` → `components/access/AccessGateModal.tsx`, tổ chức lại 11 trang thành `src/pages/<PageName>/` (tách subcomponent/helper cho 6 trang lớn).
  - **Chặng 6 QA Audit & Kiểm chứng:** 0 bug còn tồn đọng; OpenAPI `/openapi.json` diff `0` dòng (`186360` B khớp 100%); AST check `113` module `0` chu trình & `0` vi phạm tầng; `ruff check` & `ruff format --check` (`135` files sạch); `pytest backend/tests -v` **`51 passed`**; Frontend `tsc -b --noEmit` (`0`), `eslint` (`0`), `vitest run` **`5 files / 15 tests passed`**, `vite build` (`1709` modules); Live HTTP/SSE E2E smoke test pass toàn bộ & đã dọn sạch dữ liệu tạm.
  - **Chặng 7 Tài liệu hóa:** Xuất bản [ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md), cập nhật [GEMINI.md](../GEMINI.md) (lệnh Cách C, quy trình thêm/xóa/sửa, quy trình Git) và `docs/PROGRESS.md`.

## In Progress / Left Off
- **Git commit & push đợt tái cấu trúc + tài liệu:** Các thay đổi refactor Backend/Frontend và 3 tài liệu (`ARCHITECTURE_MAP.md`, `GEMINI.md`, `PROGRESS.md`) chưa được commit lên `origin/main` (chờ user `phuoc` commit sau khi nghiệm thu).
- **`.env` (gốc repo):** Cần xác nhận đủ 5 biến Cách C (`TEX_EXECUTION_MODE=docker_exec`, `TEX_DOCKER_CONTAINER=qbank-dev-tex`, `RSVG_CONVERT_BIN=rsvg-convert`, `TEX_TIKZ_TIMEOUT_SEC=30`, `TEX_PDF_TIMEOUT_SEC=120`).
- **Đóng gói full `docker compose up -d --build`:** Tạm hoãn đến khi hoàn tất nghiệm thu trên host.

## Decisions & Gotchas
- **Frontend CLI (`pnpm` 9.15.9 & `tsconfig`):** **Không** chạy `pnpm -C frontend vitest run` hoặc `pnpm --dir frontend vitest run` (gây `ERR_PNPM_RECURSIVE_EXEC_FIRST_FAIL`); chạy `cd frontend && pnpm vitest run` và luôn dùng `pnpm exec tsc -b --noEmit` (thay cho `tsc --noEmit`).
- **Backend CLI & Thứ tự Route:** Dùng `backend/.venv/bin/{uvicorn,alembic,ruff,pytest}`. Trong `app/routes/`, mọi route tĩnh (`/vector`, `/tikz/*`, `/from-import/{id}`, `/toolchain-status`) phải đứng trước `/{id}`, và giữ đúng thứ tự `register_routes`.
- **Database Schema:** `Base.metadata.tables` có **`19` bảng** (không sửa migration đã phát hành `0001`/`0002`). `test_integration_api.py` có thể để lại dữ liệu test dev trong `qbank-dev-pg`.
- **Git Ownership:** Repo thuộc user `phuoc`; **tuyệt đối không** `git commit` bằng `root` (tránh `dubious ownership` và lệch quyền `.git/objects`). Sandbox agent thiếu `/usr/bin/bash` (chú ý khi chạy lệnh tự động).

## Next Session Top 3 Tasks
1. **Commit & push mốc tái cấu trúc:** Đăng nhập user `phuoc`, chạy pre-commit checklist trong [GEMINI.md](../GEMINI.md), rồi `git add -A && git commit && git push origin main`.
2. **Kiểm tra UI thực tế trên Cách C:** Khởi chạy `uvicorn` (`:8000`) + `cd frontend && pnpm dev` (`:5173`), kiểm tra trực quan Import DOCX, BBT/2D/TikZ, `from-import`, và xuất PDF/DOCX/CSV/XLSX.
3. **Lập `docs/PHASE3_PLAN.md` & triển khai Giai đoạn 3:** Sinh đề tự động theo ma trận `ExamBlueprint`, trộn nhiều mã đề `exam_variants` (seed tái lập + khóa vị trí), và phát hiện gần-trùng offline (`pg_trgm` + LaTeX shingle).
