# Kế hoạch Triển khai — Giai đoạn 2 (Đồ họa Vector & Bộ xuất bản — Cách C)

> **Tham chiếu đặc tả:** [SPEC.md](SPEC.md) (v1.2) · [GEMINI.md](../GEMINI.md) · [PHASE1_PLAN.md](PHASE1_PLAN.md)  
> **Trạng thái nền tảng:** Giai đoạn 1 (WS1–WS6) đã hoàn tất & xác minh sạch trên host Ubuntu (`23/23` backend pytest, `6/6` frontend vitest, `ruff`/`eslint`/`tsc`/`vite build` sạch, live HTTP/SSE/security smoke test đạt).  
> **Phương án môi trường (Cách C):** Chưa đóng gói full `docker compose`. Tiếp tục chạy `backend` (`backend/.venv`, `TASK_EXECUTION_MODE=inline`, `MEDIA_SERVE_MODE=direct`) và `frontend` (`pnpm -C frontend dev`) trực tiếp trên Ubuntu host, kết hợp **2 container phụ độc lập**:
> - `qbank-dev-pg` *(đã có)*: `pgvector/pgvector:pg16`, chỉ bind `127.0.0.1:5432`.
> - `qbank-dev-tex` *(mới — Cách C)*: container TeX Live + `fonts-texgyre` + `dvisvgm` + `pandoc` + `rsvg-convert` (`--network none`, không mở port), chạy nền `sleep infinity` và được gọi qua `docker exec` theo từng tác vụ biên dịch.

---

## 1. Tiêu chí nghiệm thu (Exit Criteria)

1. **Toolchain Cách C (`qbank-dev-tex`):** Build sạch target `tex-toolchain` từ `backend/Dockerfile.worker`, chạy cô lập (`--network none`, `--cap-drop ALL`, `--security-opt no-new-privileges`, non-root UID, `--init`, mount duy nhất `/tmp/qbank-work:/tmp/qbank-work`). Xác minh `fc-list` có `TeX Gyre Termes` (và map chính xác tên font Debian Trixie), `xelatex`, `dvisvgm`, `pandoc`, `rsvg-convert` hoạt động qua `ToolchainRunner`. Khi chuyển sang full Docker Compose về sau chỉ cần đổi `TEX_EXECUTION_MODE=local`, **không sửa code**.
2. **Đồ họa vector & bảng thống kê trên Web:**
   - Form dựng **Bảng biến thiên (`variation_table`)**: render **SVG thuần realtime** trên trình duyệt và sinh mã **`tkz-tab`** hợp lệ biên dịch được bằng `XeLaTeX` + `fontspec` (không gãy mũi tên, không lỗi dấu tiếng Việt).
   - Form dựng **Đồ thị hàm số 2D (`function_plot_2d`)**: parse biểu thức an toàn (whitelist, **không `eval` / `new Function`**), render **SVG thuần realtime** và sinh mã **`pgfplots`** tương ứng (đủ tiệm cận đứng/ngang/xiên, nét đứt gióng tọa độ, đường `y = m`, nhãn).
   - Trình soạn **`tikz` / `svg`** kèm thư viện **5 mẫu 3D** (hình hộp, lăng trụ, chóp `S.ABCD`, tứ diện, `Oxyz`), preview bất đồng bộ **`xelatex -no-pdf` → `dvisvgm --no-fonts`**, sanitize SVG, cache theo SHA-256; có nút **Nâng cấp ảnh PNG → hình vector** trên `figure_ref`.
   - **`GroupedStatsTableEditor`**: soạn trực quan bảng ngang/dọc, `%`, cột tổng `n = ...`, nhóm `[a; b)` & `[a; b]`, tự tính giá trị đại diện (`midpoints`) và hiển thị/bật tần số tích lũy (`show_cumulative`).
3. **Xuất PDF & `.tex` qua `XeLaTeX`:**
   - Tuyệt đối **không** nạp `\usepackage[utf8]{vietnam}` hoặc `\usepackage[T5]{fontenc}`; bắt buộc `\usepackage{fontspec}` + `amsmath/amssymb`.
   - Chạy an toàn với `-no-shell-escape -interaction=nonstopmode -halt-on-error`, `openin_any=p`, `openout_any=p`, thư mục tạm cô lập `/tmp/qbank-work/<job_uuid>/`, `timeout --kill-after=3` bên trong container (`30s` TikZ / `120s` PDF), lọc macro nguy hiểm (`\write18`, `\input{/`, `\include{/`, `\openin`, `\openout`, `\catcode`, `\directlua`).
   - Hỗ trợ đầy đủ: `right_beside` bằng cặp **`minipage`** kiểu `\immini` (không dùng `wrapfig`, tự fallback `center` khi `width_ratio > 0.45`), tự chia **1/2/4 cột MCQ bằng `\settowidth`**, styling `full_solution` theo `BrandingProfile.accent_color_hex` (mặc định `#C62828` + preset in đen trắng `#1F2937`), chống cắt đôi câu ngắn, và tải gói **`.tex` + `assets/` dạng `.zip`**.
4. **Tuyển tập (`Booklet` / `exam_collections`):** Từ 105 câu đã import của file `.docx` mẫu (`example-data/`), tạo nhanh được **5 đề** → ghép **1 tuyển tập 5 đề**, xuất PDF thành công với **trang bìa, lời ngỏ, mục lục tự động (`\tableofcontents` biên dịch 2-pass)**, đánh số trang liên tục, không lỗi font tiếng Việt và không vỡ hình/bảng.
5. **Xuất DOCX (Word OMML sửa được) & Excel/CSV:**
   - File `.docx` xuất ra chứa công thức **`<m:oMath>`** gốc chỉnh sửa được trên Microsoft Word / LibreOffice Writer (chuyển batch qua `pandoc` trong `qbank-dev-tex`, kèm fallback thuần Python nguồn mở khi thiếu `pandoc` — **không** dùng XSLT độc quyền Microsoft Office), nhúng ảnh vector rasterized **300 DPI** qua `rsvg-convert`.
   - File `.xlsx` (nhiều sheet theo đề) & `.csv` (**UTF-8 BOM** để mở đúng tiếng Việt trên Excel) hỗ trợ 4 preset cột: `general`, `azota`, `zipgrade`, `qm`.
6. **Bảo mật tải file xuất:** File xuất (`.pdf`, `.docx`, `.zip`, `.xlsx`, `.csv`) tải qua endpoint có xác thực riêng **`GET /api/exports/{id}/download`** (`Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, hỗ trợ `X-Accel-Redirect` khi `MEDIA_SERVE_MODE=x_accel`); **không** mở rộng whitelist `/media/*` (giữ `/media/*` chỉ phục vụ ảnh & SVG).

---

## 2. Ranh giới phạm vi (Không làm trong Giai đoạn 2)

- **Chưa** làm bộ sinh đề tự động theo ma trận, hoán đổi 1-click theo ô ma trận, trộn nhiều mã đề (`exam_variants`) và phát hiện câu gần trùng lặp `pg_trgm`/shingle → **Giai đoạn 3**. *(Ở Giai đoạn 2 tạo sẵn `exams`, `exam_sections`, `exam_items` ở mức **chọn tay / tạo nhanh từ phiên import** để xuất đề và tuyển tập ngay.)*
- **Chưa** làm adapter AI BYOK, `pgvector` semantic dedup và template engine SymPy → **Giai đoạn 4**.
- **Chưa** làm parser `.tex` (`ex_test`) và AI-OCR `.pdf`/ảnh → **Giai đoạn 5 (hậu MVP)**.
- **Chưa** chạy `docker compose up -d --build` (chỉ dùng `qbank-dev-pg` + `qbank-dev-tex` khi dev local).

---

## 3. Kiến trúc Cách C — Container `qbank-dev-tex` & `ToolchainRunner`

### 3.1. So sánh 2 chế độ thực thi (`TEX_EXECUTION_MODE`)

| Thuộc tính | `docker_exec` *(Cách C — Dev host hiện tại)* | `local` *(Docker Compose `worker` sau này)* |
| :--- | :--- | :--- |
| Nơi chạy FastAPI / `inline` worker | Ubuntu host (`backend/.venv`) | Container `backend` / `worker` |
| Nơi chạy `xelatex`, `dvisvgm`, `pandoc`, `rsvg-convert` | Container phụ `qbank-dev-tex` | Trực tiếp trong container `worker` |
| Lệnh gọi thực tế | `docker exec -w <job_dir> ... qbank-dev-tex timeout -k 3 <sec> <bin> <args...>` | `<bin> <args...>` với `cwd=<job_dir>` |
| Thư mục trao đổi tệp | `/tmp/qbank-work/<job_uuid>/` (mount cùng đường dẫn host ↔ container) | `/tmp/qbank-work/<job_uuid>/` (`tmpfs`) |
| Quyền truy cập `data/media` | **Không mount** vào `qbank-dev-tex` (chỉ copy ảnh của đúng job vào `<job_uuid>/assets/`) | Đọc qua `StorageBackend`, vẫn copy cô lập vào `<job_uuid>/assets/` |
| Chuyển đổi khi đóng gói | Sửa 1 biến `.env`: `TEX_EXECUTION_MODE=local` | Mặc định |

### 3.2. Tái sử dụng multi-stage `backend/Dockerfile.worker` (không trùng lặp Dockerfile)

Tách phần cài đặt hệ thống hiện tại của `backend/Dockerfile.worker` thành stage đầu `FROM python:3.12-slim AS tex-toolchain`, bổ sung thêm **`librsvg2-bin`** (cung cấp `rsvg-convert` cho SVG → PNG 300 DPI và SVG → PDF vector) và kiểm chứng **`dvisvgm`** trên Debian Trixie:

- Gói APT trong stage `tex-toolchain`:
  `texlive-xetex`, `texlive-latex-recommended`, `texlive-latex-extra`, `texlive-pictures`, `texlive-science`, `texlive-fonts-recommended`, `texlive-fonts-extra`, `texlive-lang-other`, `texlive-binaries`, `lmodern`, `fonts-texgyre`, `fonts-texgyre-math`, `fonts-stix`, `fonts-linuxlibertine`, `fontconfig`, `pandoc`, `librsvg2-bin` *(nếu `dvisvgm` không có sẵn từ `texlive-binaries` trên Trixie thì thêm gói `dvisvgm` tường minh)*.
- Giữ nguyên `/etc/fonts/conf.d/09-texlive.conf` + `fc-cache -fv`.
- Stage sau của `backend/Dockerfile.worker` bắt đầu bằng `FROM tex-toolchain AS worker` rồi mới cài `/app/.venv` và copy mã nguồn Python (để khi đóng gói Docker Compose sau này dùng lại toàn bộ cache layer TeX Live).

### 3.3. Lệnh dựng & chạy `qbank-dev-tex` (chạy 1 lần trên Ubuntu host)

```bash
# 1. Tạo thư mục tạm dùng chung (thuộc quyền user hiện tại)
mkdir -p /tmp/qbank-work/.home

# 2. Build duy nhất stage tex-toolchain (~1,5–2 GB lần đầu, cache vĩnh viễn)
docker build --target tex-toolchain -t qbank-dev-tex:local -f backend/Dockerfile.worker backend

# 3. Khởi chạy container phụ cô lập hoàn toàn (không mạng, không mở port, non-root)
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

# 4. Kiểm tra binary & font tiếng Việt
docker exec qbank-dev-tex sh -c 'xelatex --version | head -n 1 && dvisvgm --version && pandoc --version | head -n 1 && rsvg-convert --version'
docker exec qbank-dev-tex sh -c 'fc-list : family | grep -iE "TeX Gyre Termes|STIX Two|Libertine|NewComputerModern|NewCM" | sort -u'
```

> **Lưu ý xử lý timeout an toàn:** Khi host hủy lệnh `docker exec` do quá thời gian, tiến trình `xelatex` bên trong container **không tự chết** theo mặc định. Vì vậy `ToolchainRunner` luôn bọc bằng `timeout --kill-after=3 <timeout_sec> <binary> <args...>` bên trong `docker exec` (và đặt host subprocess timeout = `timeout_sec + 5s`), kèm `HOME=/tmp/qbank-work/.home` và `TEXMFVAR=/tmp/qbank-work/.home/.texmf-var` để container non-root không lỗi ghi vào `/`.

### 3.4. Biến môi trường mới (`.env.example`, `.env`, `backend/app/core/config.py`)

```dotenv
TEX_EXECUTION_MODE=docker_exec   # "docker_exec" (Cách C host dev) | "local" (trong worker container)
TEX_DOCKER_CONTAINER=qbank-dev-tex
TEX_TEMP_DIR=/tmp/qbank-work
XELATEX_BIN=xelatex
DVISVGM_BIN=dvisvgm
PANDOC_BIN=pandoc
RSVG_CONVERT_BIN=rsvg-convert
TEX_TIKZ_TIMEOUT_SEC=30
TEX_PDF_TIMEOUT_SEC=120
```

---

## 4. Lộ trình 6 Workstreams (chi tiết file & API)

### WS0 — Toolchain Cách C & Phụ thuộc Python
- `backend/Dockerfile.worker`: tách multi-stage `AS tex-toolchain` (thêm `librsvg2-bin`, xác minh `dvisvgm`) và `FROM tex-toolchain AS worker`.
- `backend/pyproject.toml`: bổ sung `openpyxl>=3.1` (xuất `.xlsx`), và gói fallback LaTeX → OMML nguồn mở (`latex2mathml>=3.77`; kiểm tra tương thích Python 3.12 của `mathml2omml` — nếu cần viết module `mathml_to_omml.py` gọn trên `lxml`, **cấm** dùng XSLT Microsoft Office). Cài vào `backend/.venv` bằng `pip install -e ".[dev]"`.
- `backend/app/core/config.py` & `.env.example`: thêm `tex_execution_mode`, `tex_docker_container`, `rsvg_convert_bin`, `tex_tikz_timeout_sec`, `tex_pdf_timeout_sec`.
- `backend/app/services/export/__init__.py` & `backend/app/services/export/toolchain.py`:
  - `ToolchainRunner`: `run_xelatex`, `run_dvisvgm`, `run_pandoc`, `run_rsvg_convert`, `check_health()` (dùng `asyncio.create_subprocess_exec` / `subprocess.run` với list args, **không** `shell=True`).
  - Context manager `isolated_job_dir(base_dir)` tạo `/tmp/qbank-work/<uuid>/` (`assets/` con) và luôn dọn sạch trong `finally` (giữ log trích gọn tối đa 64 KB lưu vào `export_jobs.log_text`).
  - `sanitize_latex_source(tex)` / `assert_safe_latex(tex)`: chặn các macro nguy hiểm (`\write18`, `\immediate\write`, `\input{/`, `\input{\string`, `\include{/`, `\openin`, `\openout`, `\read`, `\catcode`, `\directlua`, `\latelua`, `\pdfshellescape`, `\special{`).
- `backend/app/api/routers/health.py`: mở rộng trả thêm trường tùy chọn `toolchain` (không làm chậm healthcheck mặc định; hoặc endpoint `GET /api/exports/toolchain-status`).

### WS1 — Schema DB, Migration `0002_phase2_publishing` & Schemas Pydantic
*(Lưu ý: bảng `assets` từ Phase 1 đã có sẵn `kind`, `spec_json`, `source_code`, `file_path`, `rendered_svg_path`, `sha256`, `width_cm`, `caption`.)*

- `backend/app/models/`:
  - `branding.py` → **`branding_profiles`**: `id`, `name`, `is_default`, `org_name`, `author_name`, `contact_info`, `website`, `font_family` *(mặc định `tex_gyre_termes` → `TeX Gyre Termes`; tùy chọn `stix_two`, `libertine`, `new_cm`)*, `primary_color_hex` *(mặc định `#1E3A8A`)*, `accent_color_hex` *(mặc định `#C62828`)*, `logo_asset_id` (FK `assets.id` `SET NULL`), `watermark_text`, `watermark_logo_asset_id` (FK `assets.id` `SET NULL`), `watermark_opacity` *(float `0.06`)*, `header_template`, `footer_template`, `owner_id`.
  - `exam.py` → **`exams`**, **`exam_sections`**, **`exam_items`**:
    - `exams`: `id`, `title`, `code`, `school_year`, `subject_label`, `grade_label`, `duration_minutes`, `total_points`, `blueprint_id` (FK `exam_blueprints.id` `SET NULL`), `branding_profile_id` (FK `branding_profiles.id` `SET NULL`), `status` (`draft | ready | archived`), `notes`, `owner_id`.
    - `exam_sections`: `id`, `exam_id` (`CASCADE`), `order_index`, `part_label` (`I`/`II`/`III`/`IV`), `title`, `instructions`, `question_type`, `target_points`.
    - `exam_items`: `id`, `exam_id` (`CASCADE`), `section_id` (`CASCADE`), `question_id` (FK `questions.id` `RESTRICT`), `order_index`, `points_override`, `lock_position`, `lock_inner_shuffle`.
  - `collection.py` → **`exam_collections`**, **`exam_collection_items`**:
    - `exam_collections`: `id`, `title`, `subtitle`, `school_year`, `cover_config_json`, `foreword_markdown`, `include_toc` (bool `true`), `solution_layout` (`interleaved | end_of_book`), `branding_profile_id` (`SET NULL`), `owner_id`.
    - `exam_collection_items`: `id`, `collection_id` (`CASCADE`), `exam_id` (FK `exams.id` `RESTRICT`), `order_index`, `display_title_override`.
  - `export_job.py` → **`export_jobs`**: `id`, `job_record_id` (FK `job_records.id` `CASCADE`), `target_type` (`exam | collection`), `target_id` (UUID), `format` (`pdf | tex_zip | docx | xlsx | csv`), `mode` (`exam_only | answer_key | full_solution`), `options_json` (vd. preset CSV `azota`/`zipgrade`/`qm`, `bw_mode`, `branding_profile_id`), `status` (`queued | running | completed | failed`), `output_filename`, `output_file_key`, `output_mime_type`, `output_byte_size`, `log_text`, `error_message`, `owner_id`.
- `backend/alembic/versions/0002_phase2_publishing.py`:
  - Tạo 7 bảng trên + index FK.
  - Bổ sung partial unique index **`uq_assets_svg_sha256`** (`WHERE kind = 'svg' AND sha256 IS NOT NULL`, kèm bước dọn bản ghi SVG trùng nếu có) để dedup SVG nguyên tử như ảnh raster.
  - Seed 1 `branding_profiles` mặc định (`"Mặc định — Toán THPT (CV 7991)"`, `font_family="tex_gyre_termes"`, `primary_color_hex="#1E3A8A"`, `accent_color_hex="#C62828"`).
- `backend/app/schemas/`: `figures.py`, `branding.py`, `exams.py`, `collections.py`, `exports.py`.

### WS2 — Hệ thống Đồ họa Vector & Trình soạn Bảng thống kê
- **Backend (`backend/app/services/figures/`):**
  - `expr_parser.py`: Bộ parse biểu thức toán học an toàn (AST/recursive-descent whitelist: `x`, số thực, `+ - * / ^`, `sin`, `cos`, `tan`, `cot`, `sqrt`, `abs`, `ln`, `log`, `exp`, `pi`, `e`) → đánh giá số + sinh cú pháp `pgfplots` an toàn (**cấm** `eval`/`exec`).
  - `variation_table.py`: Validate `VariationTableSpec` → sinh SVG chuẩn (dùng khi rasterize DOCX) **và** sinh mã `tkz-tab` (`\tkzTabInit`, `\tkzTabLine`, `\tkzTabVar` hỗ trợ `0`, `+`, `-`, `d`/`||`, `-h`/`+h`, giới hạn `-\infty`/`+\infty`, cực trị).
  - `function_plot_2d.py`: Validate `FunctionPlot2DSpec` → sinh SVG chuẩn **và** sinh mã `pgfplots` (`axis lines=middle`, lưới tùy chọn, đường cong tránh điểm gián đoạn tiệm cận đứng, tiệm cận đứng/ngang/xiên nét đứt, điểm đặc biệt & đường gióng `dashed`, đường `y = m`, nhãn).
  - `tikz_templates.py`: Thư viện **5 mẫu TikZ 3D** có chú thích tiếng Việt (`box_3d`, `prism_triangular`, `pyramid_sabcd`, `tetrahedron`, `oxyz_axes`).
  - `tikz_compiler.py`: Kiểm tra `assert_safe_latex()`, bọc standalone preview preamble (`\usepackage{fontspec}`, `TeX Gyre Termes`, `tikz`, `pgfplots`, `tkz-tab`, `amsmath/amssymb`), chạy `xelatex -no-pdf` → `dvisvgm --no-fonts --exact-bbox`, chạy `sanitize_svg()`, lưu `rendered_svg_path` cache theo SHA-256 của `(source_code, preamble_version)`.
  - `svg_rasterizer.py`: Chuyển SVG (từ `variation_table`, `function_plot_2d`, `tikz`, `svg`) → **PNG 300 DPI** (cho DOCX) và **PDF vector** (cho `XeLaTeX` khi nhúng `kind="svg"`) bằng `rsvg-convert` qua `ToolchainRunner`.
- **Frontend (`frontend/src/components/figures/` & `tables/`):**
  - `safeMathExpr.ts`: Evaluator biểu thức thuần TypeScript (cùng whitelist với `expr_parser.py`, **không `eval`/`new Function`**).
  - `VariationTableView.tsx` & `VariationTableBuilder.tsx` (modal/panel form trực quan + SVG preview realtime).
  - `FunctionPlot2DView.tsx` & `FunctionPlot2DBuilder.tsx` (form trực quan + SVG preview realtime).
  - `TikZEditorModal.tsx` (chọn mẫu 3D, soạn TikZ/SVG, nút *Biên dịch Preview*, hiển thị log lỗi LaTeX).
  - `GroupedStatsTableEditor.tsx`: soạn nhóm `[a; b)` / `[a; b]`, nhiều chuỗi `series`, xoay ngang/dọc, tần số / `%`, cột tổng `summary_label`, tự tính `midpoints`, bật/tắt `show_cumulative`.
  - Cập nhật `GroupedStatsTableView.tsx` hỗ trợ hàng/cột **tần số tích lũy (`show_cumulative`)** và `GenericTableView.tsx` hỗ trợ `alignments`.
  - Cập nhật `ContentBlocksRenderer.tsx` render trực tiếp `variation_table` / `function_plot_2d` / `rendered_svg_url` cho `figure_ref`.

### WS3 — Bộ xuất PDF & `.tex` qua `XeLaTeX`
- `backend/app/services/export/latex_escape.py`: Escape ký tự đặc biệt LaTeX (`# $ % & _ { } ~ ^ \`) **chỉ ở phần văn bản thường**, giữ nguyên nội dung trong `$...$`, `$$...$$`, `\(...\)`, `\[...\]` (tái sử dụng logic đếm backslash lẻ `_is_escaped`).
- `backend/app/services/export/font_map.py`: Ánh xạ key `BrandingProfile.font_family` sang tên OpenType thực tế đã kiểm chứng bằng `fc-list` trong `qbank-dev-tex` (vd. `tex_gyre_termes` → `TeX Gyre Termes`, `stix_two` → `STIX Two Text`, `libertine` → `Linux Libertine O`, `new_cm` → `NewCM10-Regular` hoặc fallback an toàn `TeX Gyre Termes`).
- `backend/app/services/export/latex_builder.py`:
  - Preamble chuẩn `XeLaTeX` (`\documentclass[11pt,a4paper]{article}`, `\usepackage{fontspec}`, `amsmath`, `amssymb`, `geometry`, `xcolor`, `graphicx`, `array`, `booktabs`, `tabularx`, `fancyhdr`, `eso-pic`, `needspace`, `tcolorbox`, `tikz`, `pgfplots`, `tkz-tab`, `hyperref` — **cấm** `vietnam` & `fontenc[T5]`).
  - Macro `\qbankimmini` dùng cặp **`minipage`** (cấm `wrapfig`), tự động hạ về `center` khi `width_ratio > 0.45`.
  - Macro **`\qbankmcq`** dùng `\settowidth` đo chiều rộng hộp in thực tế của 4 phương án để tự chọn **4 cột ngang / 2×2 / 1 cột dọc**.
  - Styling `full_solution` theo `accent_color_hex` (và tùy chọn `bw_mode` đổi sang đen/xám `#1F2937`):
    - MCQ: hộp vuông `[B]` nền `accent_color`, chữ trắng + nhấn đậm phương án đúng.
    - Đúng/Sai: nhãn `[Đúng]` (nền `accent_color`, chữ trắng) / `[Sai]` (nền xám nhạt) căn sát lề phải từng ý `a–d`.
    - Trả lời ngắn: dãy `max_cells` ô vuông viền `accent_color` (đọc từ `validation_profile_json`, mặc định 4 ô cho `cv_7991_thpt`).
    - Tự luận: barem điểm `(0,25 điểm)` từng ý + lời giải chi tiết cho phép ngắt trang khi dài.
  - Bảng đáp án nhanh (`answer_key`) cho cả 3 phần trắc nghiệm (`mcq`, `true_false`, `short_answer`).
  - Render `grouped_stats_table` (ngang/dọc, `%`, `summary_label`, `midpoints`, `show_cumulative`, `[a; b]`) & `generic_table`.
  - **Chế độ Tuyển tập (`Booklet`):** trang bìa (từ `cover_config_json` + `BrandingProfile`), trang lời ngỏ, **`\tableofcontents`**, mục đề liên tục, hỗ trợ `interleaved` (Đề k → Đáp án k → Giải k) và `end_of_book` (Đề 1..n → Đáp án & Giải 1..n).
  - Đóng gói `.zip` cho định dạng `tex_zip` (`main.tex` + `assets/*` + `README.txt` hướng dẫn biên dịch `xelatex`).
- `backend/app/services/export/xelatex_runner.py`:
  - Copy đúng asset của job vào `<job_uuid>/assets/` (chuyển `svg` → PDF vector qua `rsvg-convert -f pdf`; nhúng thẳng mã `tkz-tab`/`pgfplots`/`tikz` gốc vào `.tex`).
  - Biên dịch **1 pass** (hoặc **2 pass** khi có `include_toc=True` / `Booklet` / `lastpage` tham chiếu `Trang X/Y`).
  - Trích xuất thông báo lỗi LaTeX rõ ràng (`! ...` + dòng lân cận) khi biên dịch thất bại.

### WS4 — Bộ xuất DOCX (Word OMML) & Excel/CSV
- `backend/app/services/export/omml_writer.py`:
  - Chiều `LaTeX → <m:oMath>` **ưu tiên `pandoc` chạy theo lô (batch)** qua `ToolchainRunner`: gom toàn bộ công thức của đề/tuyển tập vào **1 tệp Markdown/LaTeX có marker phân tách duy nhất**, gọi `pandoc -f latex -t docx` **1 lần** (~< 1 giây cho hàng nghìn công thức thay vì spawn hàng nghìn `docker exec`), trích `<m:oMath>` từ XML kết quả bằng `lxml` và chèn vào `python-docx`.
  - **Fallback thuần Python nguồn mở** (khi `pandoc` lỗi hoặc thiếu trên môi trường không có `qbank-dev-tex`): chuyển qua `latex2mathml` → bộ map `MathML → OMML` thuần Python bằng `lxml` (**không** dùng `OMML2MML.XSL` / `MML2OMML.XSL` của Microsoft).
- `backend/app/services/export/docx_exporter.py`:
  - Dựng bằng `python-docx`: header/footer theo `BrandingProfile`, tiêu đề phần, câu hỏi đa khối, bảng thống kê ghép nhóm có kẻ khung chuẩn, bảng đáp án nhanh, chế độ `exam_only` / `answer_key` / `full_solution` (tô màu/nền đáp án đúng, nhãn Đúng/Sai, ô vuông TLN).
  - Nhúng ảnh raster gốc và chuyển `variation_table` / `function_plot_2d` / `tikz` / `svg` sang **PNG 300 DPI** bằng `svg_rasterizer.py` trước khi chèn.
- `backend/app/services/export/spreadsheet_exporter.py`:
  - `.xlsx` (`openpyxl`): mỗi đề/tuyển tập có sheet tổng hợp + sheet riêng theo đề, auto-width, header tô màu theo `primary_color_hex`.
  - `.csv` (`utf-8-sig` — **UTF-8 BOM**): hỗ trợ 4 preset `general`, `azota`, `zipgrade`, `qm`.

### WS5 — API Routers, Background Tasks & Giao diện Frontend (Tiếng Việt)
- **Backend Routers (`backend/app/api/routers/`):**
  - `assets.py`: `GET/POST/PATCH /api/assets/vector`, `GET /api/assets/{id}`, `GET /api/assets/tikz/templates`, `POST /api/assets/tikz/preview` (biên dịch cache SVG qua `tikz_compiler`).
  - `branding.py`: `GET/POST/PATCH/DELETE /api/branding` (chặn xóa profile mặc định duy nhất).
  - `exams.py`: `GET/POST/PATCH/DELETE /api/exams`, `PUT /api/exams/{id}/structure` (cập nhật phần & danh sách `exam_items` + thứ tự + `points_override`), **`POST /api/exams/from-import/{import_job_id}`** *(tiện ích gom nhanh các câu đã duyệt của 1 phiên import thành N đề `Đề số 1..N` + tùy chọn tạo luôn 1 `ExamCollection` để test tuyển tập 5 đề ngay!)*.
  - `collections.py`: `GET/POST/PATCH/DELETE /api/collections`, `PUT /api/collections/{id}/items`.
  - `exports.py`: `POST /api/exports` (`202 Accepted`, tạo `JobRecord` + `ExportJob`), `GET /api/exports`, `GET /api/exports/{id}`, **`GET /api/exports/{id}/download`** (bảo vệ bởi `AccessKeyMiddleware`, `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, hỗ trợ `direct` & `x_accel`), `GET /api/exports/{id}/log`, `GET /api/exports/toolchain-status`.
- **Worker tasks (`backend/app/workers/export_tasks.py` + `app/core/tasks.py` + `app/workers/settings.py`):**
  - Tái sử dụng `TASK_EXECUTION_MODE=inline | arq` và `job_records` → SSE `/api/jobs/{id}/events` cập nhật tiến độ `%` theo từng bước (vd. `10% nạp dữ liệu → 35% render đồ họa → 70% biên dịch XeLaTeX/DOCX → 90% lưu tệp → 100% hoàn tất`).
- **Frontend (`frontend/src/`):**
  - Mở rộng sidebar [AppLayout.tsx](../frontend/src/components/layout/AppLayout.tsx) & [App.tsx](../frontend/src/App.tsx): thêm mục **Đề thi** (`/exams`, `/exams/:id`), **Tuyển tập** (`/collections`, `/collections/:id`), **Thương hiệu** (`/branding`), **Xuất bản** (`/exports`).
  - Tích hợp `VariationTableBuilder`, `FunctionPlot2DBuilder`, `TikZEditorModal`, `GroupedStatsTableEditor` và nút **Nâng cấp ảnh → vector** vào [QuestionEditorPage.tsx](../frontend/src/pages/QuestionEditorPage.tsx).
  - Thêm nút *"Tạo nhanh đề từ phiên import"* trên [ImportStagingPage.tsx](../frontend/src/pages/ImportStagingPage.tsx) (khi đã có câu được duyệt).
  - Hộp thoại/bảng chọn xuất bản: chọn định dạng (`PDF`, `TEX (.zip)`, `DOCX`, `Excel`, `CSV`), chế độ (`Chỉ đề`, `Bảng đáp án`, `Đề + Lời giải chi tiết`), hồ sơ thương hiệu, bật chế độ in đen trắng (`B&W`), preset CSV (`general`/`azota`/`zipgrade`/`qm`), theo dõi tiến độ SSE (kèm polling fallback `useJobRecord`), nút tải tệp & modal xem log lỗi LaTeX.

---

## 5. Kế hoạch kiểm thử & xác minh (Local host + `qbank-dev-pg` + `qbank-dev-tex`)

1. **Unit tests thuần Python (chạy nhanh < 2s, không cần `qbank-dev-tex`):**
   - `tests/figures/test_variation_table.py` — sinh SVG & `tkz-tab` cho hàm bậc 3, hàm phân thức có `||`, hàm bậc 4.
   - `tests/figures/test_function_plot_2d.py` — `expr_parser` (pass biểu thức hợp lệ; **reject** `__import__`, `eval`, ký tự `\write18`), sinh SVG & `pgfplots`.
   - `tests/export/test_latex_builder.py` — assert **không** có `vietnam` / `fontenc[T5]`, **có** `fontspec`, `minipage` cho `right_beside`, fallback `center` khi `width_ratio > 0.45`, `\settowidth` cho MCQ, lọc macro nguy hiểm (`\write18`, `\input{/`, `\catcode`), escape ký tự đặc biệt bảo toàn `$...$` và `\\$`.
   - `tests/export/test_spreadsheet_exporter.py` — `.xlsx` nhiều sheet + `.csv` UTF-8 BOM cho 4 preset (`general`, `azota`, `zipgrade`, `qm`).
   - `tests/export/test_omml_fallback.py` — fallback thuần Python `LaTeX → <m:oMath>` không cần `pandoc` / XSLT Microsoft.
2. **Integration tests với `qbank-dev-tex` (đánh dấu `@pytest.mark.tex`, tự skip nếu container không chạy; chạy đầy đủ khi `qbank-dev-tex` bật):**
   - `tests/figures/test_tikz_compiler.py` — biên dịch mẫu `variation_table` (`tkz-tab`), `function_plot_2d` (`pgfplots`), và mẫu 3D `pyramid_sabcd` qua `xelatex -no-pdf` → `dvisvgm --no-fonts` ra SVG hợp lệ đã sanitize; kiểm tra timeout & từ chối `\write18`.
   - `tests/export/test_pdf_export_e2e.py` — xuất PDF 1 đề & **tuyển tập 5 đề (105 câu từ file `.docx` mẫu)** biên dịch 2-pass có mục lục (`%PDF-`, kích thước hợp lệ, có nhiều trang, dọn sạch `/tmp/qbank-work/<uuid>` sau khi xong).
   - `tests/export/test_docx_export_e2e.py` — xuất `.docx` chế độ `full_solution` có ảnh vector 300 DPI + batch `pandoc` → mở lại file `.docx` bằng `zipfile` + `lxml` assert tồn tại `<m:oMath>` hợp lệ và ảnh PNG nhúng.
   - `tests/api/test_phase2_api.py` — CRUD `branding`, `exams`, `collections`, `from-import`, `POST /api/exports` + SSE progress + `GET /api/exports/{id}/download` (`401` khi thiếu key, `200` khi có cookie/`X-Access-Key`, `404` khi thử tải file `.pdf`/`.docx` qua `/media/*`).
3. **Frontend checks (`pnpm -C frontend ...`):**
   - Vitest bổ sung: `safeMathExpr.test.ts`, `VariationTableView.test.tsx`, `FunctionPlot2DView.test.tsx`, cập nhật `GroupedStatsTableView.test.tsx` (test `show_cumulative`).
   - `pnpm -C frontend test && pnpm -C frontend lint && pnpm -C frontend exec tsc --noEmit && pnpm -C frontend build` → `0` lỗi.
4. **Backend static checks:**
   - `backend/.venv/bin/ruff check backend && backend/.venv/bin/ruff format --check backend` → `0` lỗi.

---

## 6. Lưu ý kỹ thuật & rủi ro đã tính trước

- **Orphan `xelatex` khi `docker exec` timeout:** Xử lý bằng `timeout --kill-after=3` chạy **bên trong** `qbank-dev-tex` + `--init` để PID 1 dọn zombie.
- **Hiệu năng `pandoc` cho DOCX:** Tuyển tập 5 đề có ~2.574 công thức; bắt buộc **batch gom công thức trong 1 lệnh `pandoc`** thay vì gọi `docker exec` cho từng công thức.
- **Tương thích tên font Debian Trixie:** Kiểm chứng bằng `fc-list` ngay tại WS0 (đặc biệt `Linux Libertine O` từ `fonts-linuxlibertine`, `NewCM10-Regular`, `STIX Two Text`, `TeX Gyre Termes`) và cấu hình bảng ánh xạ trong `font_map.py`.
- **Tương thích `fontspec` + `tkz-tab`:** Dùng `amsmath`/`amssymb` truyền thống (không dùng `unicode-math`) và chạy test biên dịch BBT tiếng Việt ngay ở WS0/WS2 trước khi ghép vào template toàn đề.
- **Quyền file `/tmp/qbank-work`:** Chạy `qbank-dev-tex` với `--user "$(id -u):$(id -g)"` và `HOME=/tmp/qbank-work/.home` để tránh tạo file thuộc quyền `root` khiến backend host không dọn được.
- **Bản quyền dữ liệu mẫu:** Các file PDF/DOCX sinh ra từ `example-data/` khi test chỉ dùng kiểm thử nội bộ (bản quyền *ThS. Trương Trần Thu Thủy – thpt.irismath.com*), không lưu commit vào repo.

---

## 7. Thứ tự triển khai cuốn chiếu đề xuất

1. **Milestone 1 (WS0 + WS1):** Dựng `qbank-dev-tex`, viết `ToolchainRunner`, chạy test `fc-list` + biên dịch thử `fontspec` + `tkz-tab`; áp dụng migration `0002_phase2_publishing`.
2. **Milestone 2 (WS2):** Hoàn thiện 3 loại đồ họa vector (`variation_table`, `function_plot_2d`, `tikz`/`svg` preview) + `GroupedStatsTableEditor` và tích hợp vào `QuestionEditorPage`.
3. **Milestone 3 (WS3):** Hoàn thiện `latex_builder` + `xelatex_runner` (đề đơn lẻ + `Booklet` 2-pass + `tex_zip`), kiểm chứng PDF 5 đề mẫu.
4. **Milestone 4 (WS4):** Hoàn thiện `docx_exporter` (batch `pandoc` OMML + fallback thuần Python + PNG 300 DPI) và `spreadsheet_exporter` (`.xlsx` / `.csv` UTF-8 BOM).
5. **Milestone 5 (WS5):** Hoàn thiện toàn bộ REST API, background jobs SSE, các trang UI Tiếng Việt (`Đề thi`, `Tuyển tập`, `Thương hiệu`, `Xuất bản`) và chạy bộ test tổng kết Giai đoạn 2.
