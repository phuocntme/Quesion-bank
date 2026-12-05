# Đặc tả Kiến trúc & Sản phẩm — Hệ thống Ngân hàng Đề (Question Bank)

> **Trạng thái:** Bản nháp v1.2 (chuẩn hóa triển khai Docker Compose trên Ubuntu Server)  
> **Cập nhật:** 2026-12-05  
> **Ngôn ngữ giao diện:** Tiếng Việt  
> **Dữ liệu mẫu tham chiếu:** `example-data/bo-de-on-tap-cuoi-ki-1-toan-12-nam-2026-2027-theo-cau-truc-cong-van-7991.pdf` (78 trang, `/Producer: pdfTeX-1.40.25`) và `example-data/Bo_de_on_tap_CK1_Toan12_ThS_Truong_Tran_Thu_Thuy.docx`

---

## 1. Tổng quan & Bảng quyết định thiết kế

Hệ thống giúp giáo viên **nhập liệu, chuẩn hóa, biên tập (kèm đồ họa vector Toán học), kiểm định, sinh/trộn đề và xuất bản tài liệu in ấn** chất lượng cao, tối ưu trước cho **Toán THPT (lớp 10–12) theo Công văn 7991/BGDĐT-GDTrH** nhưng cấu trúc dữ liệu đủ tổng quát để mở rộng môn/cấp học và nhiều giáo viên về sau.

| Hạng mục | Quyết định đã chốt |
| :--- | :--- |
| **Đối tượng sử dụng** | Cá nhân giáo viên ở MVP; schema sẵn sàng (`owner_id`, `status`) để mở rộng cho tổ bộ môn. |
| **Luồng cốt lõi MVP** | Nhập liệu → Kho câu hỏi → Sinh/Trộn đề → Xuất **PDF / DOCX / Excel–CSV** phục vụ in ấn & chấm bài. |
| **Phạm vi môn học** | Toán THPT (10–12) chuẩn **CV 7991** trước; taxonomy & khung đề (blueprint) cấu hình động. |
| **Dữ liệu taxonomy khởi tạo** | **Không** seed sẵn cây SGK; giáo viên tự tạo & quản lý cây Chương/Bài/Dạng trên giao diện. |
| **Định dạng đầu vào** | MVP: **`.docx` (Word OMML)** + nhập tay. Ưu tiên đầu sau MVP: **`.tex` (`ex_test` — giữ nguyên TikZ gốc)**, kế tiếp là `.pdf` (AI-OCR). |
| **Bố cục `.docx` hỗ trợ** | Ưu tiên **2 file riêng biệt** (1 file Đề + 1 file Đáp án/Lời giải) **và** hỗ trợ **file gộp** (như file mẫu) nhờ kiến trúc 2 luồng tách & ghép cặp thống nhất. |
| **Đồ họa & bảng số liệu** | **Vector chỉnh sửa trực tiếp**: bộ dựng form (JSON → SVG/TikZ) cho BBT & đồ thị 2D; khung soạn TikZ/SVG (có preview `dvisvgm`) cho hình 3D; bảng thống kê lưu có cấu trúc; ảnh PNG import từ `.docx` giữ nguyên (khử trùng lặp) và nâng cấp sang vector khi cần. |
| **Bộ xuất bản** | **PDF qua `XeLaTeX`** (hỗ trợ TikZ/`tkz-tab` gốc, tải kèm `.tex`) + **DOCX** giữ công thức Word **OMML** chỉnh sửa được + **Excel/CSV** bảng đáp án nhanh. |
| **Sản phẩm xuất bản** | Đề đơn lẻ & nhiều mã đề trộn (`101`, `102`…), **Tuyển tập/Bộ đề** (bìa, lời ngỏ, mục lục tự động), **Hồ sơ thương hiệu** (`BrandingProfile`), bảng đáp án Excel/CSV (Azota/ZipGrade/QM…). |
| **Sinh & trộn đề** | Tự động bốc theo ma trận + hoán đổi/chọn tay; trộn nhiều mã đề có **cờ khóa thứ tự** phương án/ý nhỏ; cảnh báo **câu gần trùng lặp** khi nhập kho & khi ghép đề. |
| **AI & Sinh câu hỏi** | Adapter **đa provider BYOK** (Gemini, OpenAI, Claude, Ollama tương thích OpenAI; tắt AI vẫn dùng đầy đủ tính năng lõi). Hỗ trợ: (1) sinh biến thể, (2) sinh câu mới bù ô ma trận, (3) gợi ý gắn nhãn khi import, (4) tự giải & gợi ý biểu điểm cho câu chưa có lời giải, (5) hỗ trợ tạo **template tham số hóa (JSON + SymPy)** chạy trong worker sandbox. |
| **Triển khai & lưu trữ** | Tự host bằng **Docker Compose** (`PostgreSQL` + `Redis` + `FastAPI` + `Worker/TeX Live` + `React/Vite`). Dev local hỗ trợ `TASK_EXECUTION_MODE=inline` (không cần Redis). File media lưu trên **Docker local volume** qua interface `StorageBackend` (dễ chuyển MinIO/S3). |
| **Xác thực MVP** | **Không có màn hình đăng nhập** ở MVP, nhưng khi bật **`APP_ACCESS_KEY`** trên Ubuntu Server sẽ bảo vệ **cả đọc và ghi** `/api/*` và `/media/*` (trừ healthcheck), hỗ trợ **`X-Access-Key`**, HTTP Basic Auth và **`HttpOnly Cookie`** (để `<img>` & SSE `EventSource` không bị 401); DB giữ sẵn `users` / `owner_id`. |
| **Tech stack** | Backend: **Python `>=3.12,<3.14` (`uv`) + FastAPI + SQLAlchemy/Alembic + ARQ (Redis) + SymPy**. Frontend: **React + Vite + TypeScript (`pnpm`) + Tailwind + KaTeX**. |

### Ngoài phạm vi MVP (mở rộng giai đoạn sau)
- Cổng học sinh thi/luyện tập online, nộp ảnh tự luận và phân tích điểm cá nhân hóa.
- Chế độ trình chiếu dạy trên lớp (slide mode ẩn/hiện từng bước lời giải).
- Phân quyền đa giáo viên & màn hình đăng nhập / duyệt chéo đa cấp.
- Xuất phiếu bài tập tự do theo chuyên đề (không chia phần), xuất bảng ma trận & đặc tả Word/Excel nộp trường.
- Theo dõi lịch sử ra đề theo từng lớp/đợt thi (DB vẫn lưu timestamp `exam_items` để bật tính năng này dễ dàng).
- Nhập liệu `.tex` (`ex_test` — **ưu tiên đầu sau MVP**, có thể đưa vào sớm ở Giai đoạn 2.5 nếu có nguồn `.tex`), nhập `.pdf`/ảnh chụp bằng AI-OCR, AI chuyển ảnh PNG sang mã TikZ/JSON, AI+CAS kiểm định lại toàn bộ lời giải tự do.

---

## 2. Kết quả phân tích tài liệu mẫu

- **File PDF mẫu (78 trang, `/Producer: pdfTeX-1.40.25`):** 5 đề ôn tập cuối HK1 Toán 12 (90 phút, 10 điểm) = **105 câu hỏi** (60 trắc nghiệm 4 phương án, 10 Đúng/Sai [40 ý a–d], 20 trả lời ngắn, 15 tự luận [45 ý nhỏ]).
  - Ma trận chuẩn mỗi đề: Chương I (Hàm số: 2,25–3,25đ), Chương II (Vectơ & Oxyz: 4,0–4,5đ), Chương III (Thống kê ghép nhóm: 2,25–3,75đ).
  - Bố cục tuyển tập: Trang bìa → Lời ngỏ + Mục lục → Lặp 5 lần (`Đề số k` → `Bảng đáp án nhanh` → `Lời giải chi tiết` lặp lại đề kèm highlight đáp án).
  - Các biến thể bảng thống kê thực tế trong mẫu: bảng ngang tiêu chuẩn, **bảng xoay dọc** (Đ2 P.I C12, tr.19/26), **cột tổng cỡ mẫu `n = 45`** (Đ5 P.III C3, tr.67), **tần số tương đối `%`** (Đ3 P.I C12, tr.35), và **nhóm cuối đóng ngoặc vuông `[a; b]`** (Đ3 P.I C12, Đ5 P.I C12, Đ5 P.III C3).
- **File DOCX mẫu:** `1.628` đoạn `<w:p>` cấp cao, **`2.574` công thức Word OMML gốc (`<m:oMath>`)**, **`0` đối tượng MathType/OLE**, `52` bảng `<w:tbl>`, `62` ảnh `.png` trong `word/media/` (tham chiếu `93` lần do lặp giữa đề và lời giải).
  - *Chi tiết kỹ thuật quan trọng:* Tiêu đề `ĐỀ SỐ k` có thể nằm trong bảng `<w:tbl>` đầu trang; nhiều số nguyên đơn lẻ (vd. `30` trong `"trong 30 ngày"`) được bọc trong `<m:oMath>`. Do đó parser **bắt buộc duyệt cây XML theo đúng thứ tự node con** thay vì đọc `paragraph.text`.
- **Lỗi thực tế quan sát được trong mẫu (đầu vào thiết kế QA Gate):**
  - Lỗi toán/copy-paste: dư dấu `=` sau `\lim` (Đ1 P.I C2, tr.7), nhầm `x → −1±` thay vì `1±` (Đ1 P.II C1c, tr.11), thiếu chặn trên `k ≤ 30` (Đ1 P.III C3, tr.14), `(3·n)/4 = 500/2` (Đ2 P.II C1a, tr.26), kết luận `31,44` dù tính ra `31,25` (Đ4 P.I C11, tr.58), `a₅ − a₁ = 14 − 4 = 10` khi `a₁=19, a₅=21,5` (Đ4 P.III C3, tr.61).
  - Lỗi trình bày: sót token `- [•]` (Đ2 P.I C12, tr.26), thiếu/lặp/dư từ (Đ2 P.I C11, Đ3 P.II C2c, Đ5 P.IV C1c), lệch dấu khoảng `(0, +∞)` vs `(0; +∞)`, cắt đôi câu hỏi qua trang in.
  - Câu gần trùng lặp: Đ1 P.III C4 và Đ2 P.IV C3 cùng kịch bản máy bay 30' + 10' (tỷ lệ `3/4`).

> **Bản quyền:** Tài liệu mẫu thuộc tác giả ThS. Trương Trần Thu Thủy (`thpt.irismath.com`). Chỉ sử dụng để phát triển/kiểm thử nội bộ; dữ liệu vận hành cần dùng đề tự soạn hoặc có phép.

---

## 3. Kiến trúc hệ thống

```mermaid
flowchart LR
    Browser["React + Vite + TS (KaTeX, SVG Builders)"] --> Nginx["Nginx Reverse Proxy / Static"]
    Nginx --> API["FastAPI Backend (REST API)"]
    API --> PG["PostgreSQL 16 (pg_trgm + pgvector)"]
    API --> Redis["Redis (Job Queue & Cache)"]
    API --> Storage["StorageBackend (Docker Volume / S3)"]
    Redis --> Worker["ARQ Python Worker"]
    Worker --> TeX["TeX Live (xelatex + dvisvgm)"]
    Worker --> Docx["DOCX/OMML (lxml / Pandoc)"]
    Worker --> SymPy["SymPy Sandbox (Subprocess + AST)"]
    Worker --> AI["BYOK AI Adapter (Gemini/OpenAI/Claude/Ollama)"]
    Worker --> PG
    Worker --> Storage
```

### Nguyên tắc tách dịch vụ
- **Tác vụ nặng chạy bất đồng bộ (hỗ trợ 2 chế độ qua `TASK_EXECUTION_MODE=arq | inline`):**
  - `arq` (mặc định trên Docker/VPS): đẩy qua Redis + ARQ Worker cho biên dịch PDF (`xelatex`), preview TikZ → SVG (`xelatex -no-pdf` + `dvisvgm --no-fonts`), import `.docx` lớn, batch AI, chạy SymPy sinh hàng loạt biến thể. Frontend theo dõi tiến độ qua polling hoặc SSE (`/api/jobs/{id}/events`).
  - `inline` (dev local Windows không có Redis): thực thi cùng code tác vụ trong background task/threadpool của FastAPI (vẫn dùng subprocess cô lập cho `xelatex` và `SymPy`).
- **Tầng `StorageBackend` trừu tượng:** interface `put/get/delete/exists/url` với mặc định `LocalVolumeStorage` (đường dẫn chia theo SHA-256 prefix `ab/cd/<hash>.<ext>` để chống trùng lặp); nâng cấp sang MinIO/S3 chỉ cần đổi biến môi trường.
- **Tương thích dev local Windows (không có Docker / `pandoc`):**
  - Máy hiện có sẵn `Python 3.13`, `Node.js + pnpm`, và `MiKTeX` (`xelatex`, `dvisvgm`). Đường dẫn binary cấu hình qua `.env` (`XELATEX_BIN`, `DVISVGM_BIN`, `PANDOC_BIN`).
  - **Cơ sở dữ liệu:** Cần cài **PostgreSQL 16 local** (có `pg_trgm`; `pgvector` tùy chọn) hoặc cài Docker Desktop — không dùng SQLite thay thế để tránh lệch tính năng truy vấn & so trùng.
  - **Chuyển đổi `OMML ↔ LaTeX`:** Khi thiếu `pandoc` (dev Windows), backend dùng pipeline **thuần Python mã nguồn mở** (chi tiết ở Mục 6.2 & Mục 8), **không** bundle file XSLT độc quyền của Microsoft Office (`OMML2MML.XSL` / `MML2OMML.XSL`).

---

## 4. Mô hình dữ liệu & Chuẩn nội dung

### 4.1. Định dạng nội dung đa khối (`ContentBlock[]` JSON)
Thay vì nhồi chuỗi HTML/LaTeX rối rắm, mỗi trường nội dung (`stem`, `option.content`, `statement.content`, `sub_question.prompt`, `solution`) lưu dạng mảng **ContentBlock** (kèm bản text chuẩn hóa `search_text` để tìm kiếm & so trùng):

- `rich_text`: Markdown gọn + LaTeX nội tuyến `$...$` và khối `$$...$$` (ưu tiên render bằng KaTeX ở web, chuyển thẳng sang LaTeX khi xuất PDF, và convert sang OMML `<m:oMath>` khi xuất DOCX).
- `grouped_stats_table`: Bảng thống kê mẫu số liệu ghép nhóm có cấu trúc (hỗ trợ xoay ngang/dọc, tần số tương đối `%`, cột tổng `n = ...`, và nhóm cuối đóng ngoặc vuông `[a; b]`):
  ```json
  {
    "type": "grouped_stats_table",
    "orientation": "horizontal",
    "group_header": "Điểm thi",
    "groups": [
      { "label": "[0; 2)", "lower": 0, "upper": 2, "lower_closed": true, "upper_closed": false },
      { "label": "[8; 10]", "lower": 8, "upper": 10, "lower_closed": true, "upper_closed": true }
    ],
    "value_kind": "frequency",
    "unit_suffix": "",
    "series": [
      { "label": "Lớp 12A1", "values": [3, 5], "summary_label": "n = 45" }
    ],
    "summary_col_header": "",
    "show_midpoints": false,
    "show_cumulative": false
  }
  ```
  - `orientation`: `"horizontal"` (mỗi nhóm là 1 cột) hoặc `"vertical"` (mỗi nhóm là 1 hàng, vd. Đ2 P.I C12).
  - `value_kind`: `"frequency"` (số nguyên/thực) hoặc `"relative_frequency_pct"` (số thực kèm `unit_suffix: "%"`).
  - `summary_label` & `summary_col_header` tùy chọn (hiển thị cột/dòng tổng như `n = 45` ở Đ5 P.III C3).
- `generic_table`: Bảng tổng quát dự phòng (`headers`, `rows`, `alignments`) cho các bảng dữ liệu thô hoặc bảng phi-thống-kê khi mở rộng môn/cấp học.
- `figure_ref`: Tham chiếu tới bản ghi `assets` (hỗ trợ **5 `asset_kind`** ở Mục 5) kèm tùy chọn dàn trang:
  ```json
  {
    "type": "figure_ref",
    "asset_id": "uuid",
    "placement": "center",
    "width_cm": 5.5,
    "width_ratio": 0.38,
    "caption": ""
  }
  ```
  - `placement`: `"center"` (mặc định, xếp dưới chữ) hoặc `"right_beside"` (hình nằm cạnh chữ bên phải kiểu `\immini`; tự fallback về `"center"` nếu `width_ratio > 0.45`).

### 4.2. Các bảng PostgreSQL chính

| Bảng | Vai trò & trường trọng yếu |
| :--- | :--- |
| `users` | Placeholder cho đa giáo viên (`id`, `name`, `email`, `role`: `admin/reviewer/teacher`, `is_active`). MVP seed 1 `default_owner`. |
| `taxonomy_nodes` | Cây tự quản lý vô cấp (`id`, `parent_id`, `name`, `code`, `level_kind`: `grade/subject/chapter/lesson/topic`, `sort_order`). |
| `tags` / `question_tags` | Nhãn tự do (`thực tế`, `KNTT`, `CTST`, `thi thử 2026`…). |
| `assets` | Hình vẽ & đồ họa (`id`, `kind`: `variation_table \| function_plot_2d \| tikz \| svg \| image`, `spec_json`, `source_code`, `file_path`, `rendered_svg_path`, `sha256` unique cho ảnh raster, `width_cm`, `caption`). |
| `questions` | Kho câu hỏi chính (`id`, `code`, `question_type`: `mcq \| true_false \| short_answer \| essay`, `cognitive_level`: `nb \| th \| vd \| vdc`, `status`: `draft \| reviewed \| approved \| archived`, `stem_blocks`, `payload_json`, `solution_blocks`, `default_points`, `shuffle_options_locked`, `source_label`, `source_template_id`, `ai_generated`, `owner_id`, `search_text`, `embedding` [optional `pgvector`], `created_at`, `updated_at`). |
| `question_versions` | Snapshot JSON mỗi lần chỉnh sửa câu hỏi (khôi phục lịch sử). |
| `question_taxonomy` | Quan hệ N–N giữa `questions` và `taxonomy_nodes`. |
| `import_jobs` / `import_items` | Hàng đợi staging khi import `.docx` (lưu file đề, file đáp án/giải tùy chọn, danh sách câu đã tách, trạng thái ghép cặp, cảnh báo QA, ứng viên gần trùng lặp, trạng thái `pending/approved/rejected`). |
| `question_templates` | Template tham số hóa (`id`, `name`, `question_type`, `cognitive_level`, `taxonomy_node_ids`, `params_schema_json`, `expressions_json`, `constraints_json`, `stem_template`, `payload_template`, `solution_template`, `figure_templates_json`). |
| `exam_blueprints` | Khung ma trận đề lưu tái sử dụng, **chứa `scoring_policy_json` và `validation_profile_json`** (mặc định có sẵn preset `cv_7991_thpt` – 4 phần – 10đ – 90 phút và `tn_thpt_2025` – 3 phần). |
| `exams` | Đề gốc (`id`, `title`, `school_year`, `subject_label`, `duration_minutes`, `total_points`, `blueprint_id`, `branding_profile_id`, `status`, `owner_id`). |
| `exam_sections` / `exam_items` | Các phần của đề (I, II, III, IV) và câu hỏi gắn vào (`order_index`, `points_override`, `lock_position`, `lock_inner_shuffle`, `created_at`). |
| `exam_variants` | Các mã đề trộn (`id`, `exam_id`, `variant_code` vd. `101`, `seed`, `permutation_json`, `answer_key_json`). |
| `exam_collections` / `exam_collection_items` | **Tuyển tập / Bộ đề** (`title`, `subtitle`, `school_year`, `cover_config_json`, `foreword_markdown`, `include_toc`, `branding_profile_id`, thứ tự các `exam_id` hoặc `exam_variant_id`). |
| `branding_profiles` | Hồ sơ thương hiệu (`name`, `org_name`, `author_name`, `contact_info`, `website`, `font_family` [mặc định `TeX Gyre Termes`, tùy chọn `NewComputerModern`/`STIX Two`/`Libertinus`], `primary_color_hex`, `accent_color_hex` [mặc định `#C62828`, hỗ trợ đổi đen/xám khi in B&W], `logo_asset_id`, `watermark_text`, `watermark_logo_asset_id`, `watermark_opacity`, `header_template`, `footer_template`). |
| `export_jobs` | Lịch sử & file đã xuất (`target_type`: `exam \| variant \| collection`, `format`: `pdf \| tex \| docx \| xlsx \| csv`, `mode`: `exam_only \| answer_key \| full_solution \| bundle_zip`, `status`, `output_path`, `log_text`). |
| `ai_provider_configs` | Cấu hình BYOK (`id`, `provider`: `gemini \| openai \| anthropic \| openai_compatible`, `display_name`, `base_url`, `model_name`, `embedding_model`, `api_key_encrypted`, `is_default`, `enabled`). |

### 4.3. Đặc tả `payload_json` (tách khỏi quy tắc cứng của CV 7991)

Schema bảng `questions` lưu **cấu trúc tổng quát** (không đóng đinh số ô, dấu thập phân hay mức điểm cố định ở tầng DB để dễ mở rộng sang THCS, Toán Đại học hoặc môn khác):

1. **`mcq`:** danh sách phương án (mặc định 4 `A–D`) `{ key, blocks, is_correct, lock_position }` (`lock_position: true` cho phương án kiểu *"Cả A và B đều đúng"*).
2. **`true_false`:** danh sách mệnh đề (mặc định 4 `a–d`) `{ key, blocks, is_true, lock_position, explanation_blocks }`. Câu hỏi có cờ `shuffle_options_locked` nếu các ý phụ thuộc ngữ cảnh theo thứ tự.
3. **`short_answer`:** `{ answer_display, accepted_values: [...], numeric_value, tolerance, decimal_separator?, max_cells_override? }` (cho phép lưu đáp số dài hơn 4 ký tự hoặc phân số như `125/7` khi không áp dụng profile THPT).
4. **`essay`:** danh sách ý nhỏ `[{ key, prompt_blocks, points?, solution_blocks, rubric_notes }]`.

**Preset mặc định `cv_7991_thpt` (nằm trong `exam_blueprints.scoring_policy_json` & `validation_profile_json`):**
- Phần I (`mcq`): 12 câu × `0,25đ` = `3,0đ`.
- Phần II (`true_false`): 2 câu × tối đa `1,0đ` = `2,0đ` (lũy tiến: 1 ý `0,1` · 2 ý `0,25` · 3 ý `0,5` · 4 ý `1,0`).
- Phần III (`short_answer`): 4 câu × `0,5đ` = `2,0đ`, dấu thập phân `,`, **tối đa `4` ô ký tự** (kể cả `-` và `,`).
- Phần IV (`essay`): 3 câu = `3,0đ` (thường gồm 2 câu `0,75đ` + 1 câu `1,5đ`, chia ý `0,25–0,5đ`).

---

## 5. Hệ thống Đồ họa Vector & Bảng số liệu

| Loại `asset.kind` | Công cụ soạn thảo trên Web | Render Web | Xuất PDF (`XeLaTeX`) | Xuất DOCX |
| :--- | :--- | :--- | :--- | :--- |
| **`variation_table`** | Form trực quan (nhập hàng `x`, `f'(x)` hỗ trợ `0`, `+`, `-`, vạch kép `\|\|` không xác định, `f(x)` cực trị & mũi tên) | SVG thuần (realtime, không cần server) | Mã `tkz-tab` gốc | Ảnh SVG/PNG 300 DPI |
| **`function_plot_2d`** | Form trực quan (biểu thức $f(x)$, miền trục, tiệm cận đứng/ngang/xiên, điểm & nét đứt gióng tọa độ, đường $y=m$, nhãn) | SVG thuần (realtime) | Mã `pgfplots` / `TikZ` gốc | Ảnh SVG/PNG 300 DPI |
| **`tikz`** | Code editor (`TikZ`) + nút **Preview** + thư viện mẫu 3D (hình hộp, lăng trụ, chóp, tứ diện, hệ trục `Oxyz`) | SVG cache biên dịch qua `xelatex -no-pdf` → `dvisvgm --no-fonts` | Nhúng thẳng mã `TikZ` gốc | Ảnh PNG 300 DPI (từ SVG) |
| **`svg`** | Nhập/chỉnh sửa SVG trực tiếp hoặc tải lên file `.svg` | SVG inline (đã sanitize) | Chuyển PDF vector / `inkscape` hoặc nhúng hình chất lượng cao | Ảnh SVG/PNG 300 DPI |
| **`image`** | Giữ nguyên ảnh PNG/JPG/WebP trích từ `.docx` (tự khử trùng SHA-256); có nút **Nâng cấp / Thay bằng hình vector** | `<img>` từ `StorageBackend` | `\includegraphics` | Nhúng nguyên ảnh |

---

## 6. Pipeline Nhập liệu `.docx` & Kiểm định QA

### 6.1. Hai chế độ tải lên, một bộ máy xử lý
1. **Chế độ 2 file riêng biệt (ưu tiên):** `File A` (Đề thi) + `File B` (Đáp án & Lời giải chi tiết).
2. **Chế độ 1 file gộp (hỗ trợ mẫu `example-data/`):** Tự động tách đoạn theo marker (`ĐỀ SỐ k` kể cả bên trong `<w:tbl>`, `ĐÁP ÁN ĐỀ SỐ k`, `LỜI GIẢI CHI TIẾT ĐỀ SỐ k`).

### 6.2. Các bước xử lý trong Worker
1. **Duyệt XML theo thứ tự node** (`word/document.xml`): ghép nối tuần tự `<w:r>/<w:t>`, `<m:oMath>`/`<m:oMathPara>`, `<w:drawing>` (trích ảnh từ `word/media/` + tính SHA-256 khử trùng lặp), `<w:tbl>` (nhận diện bảng đáp án nhanh vs `grouped_stats_table` [ngang/dọc/cột tổng/`%`] vs `generic_table` vs bảng khung tiêu đề).
   - *Chuyển `OMML → LaTeX`:* Dùng bộ chuyển **thuần Python mã nguồn mở trên `lxml`** (tự duy trì/tùy biến kèm bảng ánh xạ chuẩn Toán THPT cho `m:eqArr` → `\begin{cases}`, `m:d` → `\left...\right`, `m:acc` → `\overrightarrow`/`\widehat`, `m:limLow` → `\lim`, `m:rad`, `m:f`, `\mathbb`, ký hiệu `·`, `±`, `∞`, `°`), kiểm chứng bằng **golden test** trên 2.574 công thức của file `.docx` mẫu. Không phụ thuộc `pandoc` hay file XSLT bản quyền Microsoft Office.
2. **Phát hiện MathType / OLE cũ:** Nếu gặp `<w:object>` / `word/embeddings/`, giữ ảnh preview thay thế (nếu có) và gắn cảnh báo `LEGACY_OLE_EQUATION` để giáo viên sửa thủ công.
3. **Phân đoạn theo profile cấu trúc (mặc định `cv_7991_thpt`):** Tách `PHẦN I/II/III/IV` → `Câu n.` → phương án `A./B./C./D.` hoặc ý `a)/b)/c)/d)` + tách điểm `(0,25 điểm)` cho tự luận.
4. **Ghép cặp 3 chiều (`Match Engine`):** Khớp `(exam_index, part, question_number)` giữa *Câu hỏi (luồng Đề)* ↔ *Bảng đáp án nhanh* ↔ *Lời giải chi tiết (luồng Giải)*; hỗ trợ nhận diện đáp án tô màu đỏ/bôi nền nếu thiếu bảng đáp án.
5. **Kiểm định quy tắc mặc định theo `validation_profile` (chạy không cần AI, mặc định `cv_7991_thpt`):**
   - Lệch đáp án giữa bảng đáp án nhanh và phần lời giải chi tiết.
   - Thiếu phương án / thiếu đáp án / thiếu lời giải.
   - Với `short_answer`: kiểm tra độ dài tối đa (`max_cells`, vd. `4` ký tự với `cv_7991_thpt` gồm cả `-` và `,`) và dấu thập phân theo profile.
   - Tổng điểm các ý tự luận không khớp điểm câu / tổng điểm phần ≠ mục tiêu của blueprint.
   - Lỗi cú pháp LaTeX cơ bản (ngoặc `{}` không khớp, sót token kiểu `- [•]`, dư dấu `=` sau `\lim`).
   - Quét **câu gần trùng lặp** so với kho hiện tại và trong chính batch import.
6. **Màn hình Staging Review:** Hiển thị danh sách câu đã tách kèm bản render KaTeX + badge cảnh báo; cho phép sửa inline, bấm *"AI gợi ý gắn nhãn"*, hoặc *"Duyệt nhanh tất cả câu sạch"* để lưu vào `questions`.

---

## 7. Sinh đề, Trộn đề & Phát hiện trùng lặp

- **Sinh đề kết hợp:**
  - Chọn `ExamBlueprint` (mặc định: CV 7991 hoặc tạo mới) định nghĩa các ô ràng buộc `(part, taxonomy_node, cognitive_level, question_type, count, points)`.
  - Thuật toán bốc câu ngẫu nhiên thỏa mãn ràng buộc, ưu tiên không trùng câu & không trùng cụm gần-trùng trong cùng đề/tuyển tập.
  - Nếu ô ma trận thiếu câu trong kho: báo rõ số câu thiếu kèm nút **“Sinh thêm bằng AI”** hoặc **“Sinh từ Template”** ngay tại chỗ.
  - Cho phép **hoán đổi từng câu** (1-click đổi câu khác cùng ô ma trận) hoặc chọn tay.
- **Trộn mã đề (`101`, `102`, …):**
  - Lưu `seed` + `permutation_json` để tái lập chính xác mọi lúc.
  - Đảo thứ tự câu *trong từng phần* (hoặc trong từng nhóm chủ đề/mức độ theo tùy chọn), tôn trọng cờ `lock_position`.
  - Đảo phương án `A–D` (bỏ qua phương án bị `lock_position`) và đảo ý `a–d` ở câu Đúng/Sai (chỉ khi `shuffle_options_locked = false`). Tự luận giữ nguyên thứ tự ý nhỏ.
- **Phát hiện câu gần trùng lặp (2 tầng):**
  - **Tầng 1 (Luôn bật, offline):** Chuẩn hóa văn bản + token hóa LaTeX (thay số cụ thể bằng placeholder `#NUM` để bắt dạng đổi số như 2 bài máy bay), so độ tương đồng bằng `pg_trgm` + Jaccard shingle.
  - **Tầng 2 (Tùy chọn khi có AI key):** So khớp cosine vector trên `pgvector` để bắt bài toán thực tế diễn đạt lại (paraphrase).

---

## 8. Xuất bản (PDF, DOCX, `.tex`, Excel/CSV)

- **PDF qua `XeLaTeX`:**
  - **Preamble tiếng Việt chuẩn `XeLaTeX`:** PDF mẫu của *Iris Math* biên dịch bằng `pdfTeX`, nên khi dùng `XeLaTeX` **tuyệt đối KHÔNG nạp `\usepackage[utf8]{vietnam}` hay `\usepackage[T5]{fontenc}`** (gây lỗi font và hỏng mũi tên `tkz-tab`). Bắt buộc dùng **`\usepackage{fontspec}`** với phông OpenType hỗ trợ tiếng Việt — mặc định **`TeX Gyre Termes`** (từ gói `fonts-texgyre`, tương đương Times New Roman chuẩn đề thi THPT Việt Nam) hoặc tùy chọn `NewComputerModern` / `STIX Two` / `Libertinus` qua `BrandingProfile.font_family` — kết hợp `amsmath/amssymb` truyền thống (ổn định với `tkz-tab` hơn `unicode-math`).
  - **Thương hiệu & trang trí:** màu chủ đạo (`primary_color_hex`), màu nhấn lời giải (`accent_color_hex`), logo, watermark nền mờ (`eso-pic`/`tikz`), header/footer động lấy từ `BrandingProfile`.
  - **Hình nằm cạnh chữ (`placement: "right_beside"`):** Dàn 2 cột bằng cặp **`minipage` (kiểu `\immini` của `ex_test`)**, **không** dùng `wrapfig` (tránh lỗi đè chữ gần cuối trang/trong danh sách). Tự fallback về `center` nếu hình rộng quá `45%` `\linewidth`.
  - **Tự chia 1 / 2 / 4 cột phương án `mcq`:** Trong `XeLaTeX`, đo **chiều rộng hộp in thực tế** bằng `\settowidth` (không đếm độ dài chuỗi LaTeX thô, vì `\dfrac{1}{2}` dài ký tự nhưng in rất hẹp) để tự động chọn `4 cột ngang`, `2×2` hoặc `1 cột dọc`. Trên Web dùng CSS Grid/heuristic tương ứng.
  - **Đặc tả giao diện chế độ `full_solution`** (dùng `accent_color_hex`, mặc định đỏ `#C62828`; hỗ trợ đổi đen/xám khi in đen trắng):
    - *Phần I (`mcq`):* hộp vuông nền `accent_color`, chữ trắng cho ký tự đáp án đúng (`[B]`), tô màu/đậm nội dung phương án đúng.
    - *Phần II (`true_false`):* nhãn hộp `[Đúng]` (nền `accent_color`, chữ trắng) / `[Sai]` (nền xám nhạt) căn sát lề phải từng ý `a–d`.
    - *Phần III (`short_answer`):* dãy `max_cells` ô vuông viền `accent_color` (mặc định 4 ô theo `cv_7991_thpt`) tách riêng từng ký tự (gồm cả `-` và `,`).
    - *Phần IV (`essay`):* hiển thị barem điểm từng ý `(0,25 điểm)` và lời giải chi tiết (cho phép ngắt trang khi dài).
  - **Chống cắt đôi câu hỏi sang trang:** bọc mỗi câu ngắn/trung bình trong khối chống ngắt (`needspace` / `tcolorbox` không viền `breakable=false` với ngưỡng chiều cao thông minh, cho phép ngắt ở lời giải dài để tránh khoảng trắng lớn bất hợp lý).
  - **Chế độ Tuyển tập (`Booklet`):** Tự sinh trang bìa, trang lời ngỏ, **mục lục tự động (`\tableofcontents` biên dịch 2 pass)**, đánh số trang liên tục, ghép lần lượt từng đề kèm đáp án & lời giải (hoặc gom đáp án ra cuối sách).
  - Cho phép tải file **`.tex` nguồn** (kèm thư mục ảnh dạng `.zip`).
- **DOCX có công thức OMML sửa được:**
  - Dựng bằng `python-docx`. Chiều `LaTeX → OMML (<m:oMath>)`: trên Docker ưu tiên gọi **`pandoc`** (cài sẵn trong worker image); trên Windows local thiếu `pandoc` dùng fallback **thuần Python mã nguồn mở** (`latex2mathml` + `mathml2omml` / converter nguồn mở, **không** dùng XSLT độc quyền của Microsoft Office).
  - Giữ đủ định dạng bảng đáp án nhanh, highlight đáp án đúng, ô vuông trả lời ngắn, header/footer & ảnh 300 DPI cho hình vector.
- **Bảng đáp án nhanh Excel/CSV:**
  - Xuất `.xlsx` (nhiều sheet theo mã đề) và `.csv` theo preset cột tương thích **Azota, ZipGrade, QM** và định dạng tổng quát (`Mã đề | Phần | Câu | Đáp án | Điểm`).

---

## 9. Tích hợp AI (BYOK) & Template tham số hóa

### 9.1. Adapter AI đa nhà cung cấp
- Giao diện thống nhất `LLMProvider` (chat structured JSON output + optional embedding) hỗ trợ:
  - **Google Gemini API**
  - **OpenAI API**
  - **Anthropic Claude API**
  - **OpenAI-compatible** (Ollama, vLLM, LM Studio, LiteLLM…)
- Khi **không cấu hình / tắt AI**, toàn bộ nút AI hiển thị trạng thái ẩn/disabled nhẹ nhàng, không làm gián đoạn luồng nhập/sửa/sinh/xuất đề.
- Mọi câu hỏi AI sinh ra **bắt buộc trả về JSON đúng schema `ContentBlock[]`**, chạy qua bộ **kiểm định QA tự động**, gắn cờ `ai_generated = true`, và vào trạng thái **`draft`** để giáo viên duyệt trước khi đưa vào đề.

### 9.2. Năm tính năng AI
1. **Sinh biến thể từ câu mẫu:** đổi số liệu, đổi bối cảnh thực tế, giữ nguyên dạng toán & mức độ (có thể yêu cầu chuyển dạng, vd. từ Trả lời ngắn sang Tự luận hoặc MCQ).
2. **Sinh câu mới theo ô ma trận:** nhận `(chương/bài, dạng toán, mức độ NB/TH/VD/VDC, loại câu hỏi, validation_profile, ngữ cảnh gợi ý)` + tùy chọn kèm 1–2 câu mẫu trong kho làm few-shot.
3. **Gợi ý gắn nhãn khi import:** đề xuất `taxonomy_node`, `cognitive_level`, `tags` theo cây phân loại hiện có của giáo viên.
4. **Tự giải & gợi ý biểu điểm:** nhận câu hỏi nhập tay hoặc import mới chỉ có đề bài (chưa có đáp án/lời giải), sinh đáp án, lời giải chi tiết và gợi ý barem điểm từng ý cho Tự luận (bắt buộc qua QA Validator và lưu ở trạng thái `draft`).
5. **Chuyển câu mẫu → Template tham số hóa:** AI sinh bản nháp JSON template (`params_schema`, `expressions` SymPy, `constraints`, `stem/solution_template`); giáo viên bấm **“Chạy thử 5 mẫu”** để kiểm tra trước khi lưu.

### 9.3. Cơ chế Template tham số hóa (an toàn)
- Cấu trúc **khai báo JSON + biểu thức toán SymPy** (không cho chạy code Python tùy ý):
  - `params`: khai báo biến ngẫu nhiên (`randint`, `choice`, `nonzero_int`, `rational`, `grouped_freq_list`…).
  - `constraints`: biểu thức điều kiện (vd. `discriminant > 0`, `len(answer_str) <= 4`, `gcd(a, b) == 1`).
  - `expressions`: phép tính SymPy/thống kê qua tập hàm whitelist (`diff`, `solve`, `limit`, `Matrix`, `sqrt`, `grouped_mean`, `grouped_variance`, `grouped_quartile`, `fmt_vn`, `to_latex`…).
  - `templates`: chuỗi nội suy biến `{{expr}}` cho đề bài, phương án nhiễu (distractors), đáp án đúng, lời giải, và cả `variation_table` / `function_plot_2d` JSON!
- **Sandbox thực thi:** Parse AST kiểm tra whitelist (cấm `import`, attribute `__*__`, I/O, vòng lặp vô hạn), chạy trong subprocess giới hạn thời gian (`timeout = 3s`) và giới hạn bộ nhớ (`max_attempts = 200` khi rejection-sampling theo `constraints`).

---

## 10. Hạ tầng Docker Compose (Ubuntu Server) & Bảo mật

### Services trong `docker-compose.yml`
1. `frontend` (Nginx serve static build React/Vite + reverse proxy `/api` & bảo vệ `/media`). Mặc định bind `${APP_BIND_ADDR:-127.0.0.1}:${APP_PORT:-8080}:80` (đặt sau Caddy/Nginx reverse proxy HTTPS trên Ubuntu Server, hoặc đổi `APP_BIND_ADDR` khi chạy nội bộ LAN/VPN).
2. `backend` (FastAPI + Uvicorn, **Python `>=3.12,<3.14`** cài gói bằng `uv`, **`init: true`** chống zombie subprocess).
3. `worker` (ARQ worker, **`init: true`**, cài sẵn **TeX Live** chọn lọc `scheme-medium` + **`fonts-texgyre` (`TeX Gyre Termes`)** + `NewComputerModern`/`STIX Two`/`Libertinus` kèm **`fc-cache -fv`** trong `Dockerfile.worker` + `pgf`/`tikz`/`pgfplots`/`tkz-tab`/`tcolorbox`/`needspace`/`eso-pic` + `dvisvgm` + `pandoc` + `sympy`).
4. `postgres` (`pgvector/pgvector:pg16` — có sẵn cả `pg_trgm` và `pgvector`; **KHÔNG mở `ports` ra `0.0.0.0`**, chỉ giao tiếp qua Docker internal network).
5. `redis` (`redis:7-alpine`; **KHÔNG mở `ports` ra `0.0.0.0`**, chỉ giao tiếp nội bộ).
- **Named volumes & `tmpfs`:**
  - `pg_data`, `media_data` (ảnh, SVG cache, file export — mount read-only vào `frontend` chỉ cho location `internal` khi dùng `X-Accel-Redirect`), `redis_data`.
  - **`tmpfs`** gắn cho `backend` và `worker` tại `/tmp/qbank-work:size=512m,noexec,nosuid,nodev` (`TEX_TEMP_DIR=/tmp/qbank-work`) để chứa thư mục tạm biên dịch `XeLaTeX` & `SymPy` subprocess (nhanh, tự dọn, giảm ghi mòn SSD).
- **Chuẩn line-ending Windows → Ubuntu:** Bắt buộc có file **`.gitattributes`** ở gốc repo ép `* text=auto eol=lf` (đặc biệt `*.sh`, `*.py`, `*.ts`, `*.tsx`, `*.yml`, `*.conf`, `Dockerfile*`, `*.tex`, `*.md`) để tránh lỗi CRLF khi push từ Windows lên Ubuntu Server.

### Cấu hình chuẩn `frontend/nginx.conf`
- **`client_max_body_size 50M;`** (cho phép upload file `.docx` nhiều ảnh và bộ đề lớn).
- **SSE (`/api/jobs/{id}/events`):** `proxy_http_version 1.1;`, `proxy_set_header Connection '';`, **`proxy_buffering off;`**, `proxy_cache off;`, **`proxy_read_timeout 3600s;`**, gửi kèm header `X-Accel-Buffering: no`.
- **Các endpoint `/api/` khác:** `proxy_read_timeout 180s;`, chuyển tiếp `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`.
- **Bảo vệ `/media/*`:** Proxy `/media/*` qua FastAPI để kiểm tra `APP_ACCESS_KEY`/Cookie; trên Docker Nginx, FastAPI trả header **`X-Accel-Redirect: /_internal_media/<path>`** để Nginx serve file tĩnh cực nhanh qua block `location /_internal_media/ { internal; alias /data/media/; }` (khi dev local không có Nginx, FastAPI dùng `FileResponse` trực tiếp).

### Lưu ý bảo mật (quan trọng dù tắt màn hình đăng nhập ở MVP)
- **Mạng:** Không mở cổng `postgres`/`redis` ra host (`0.0.0.0`). Chỉ expose `frontend` (ưu tiên `127.0.0.1` sau reverse proxy HTTPS hoặc trong LAN/VPN).
- **Cơ chế `APP_ACCESS_KEY` (Optional Auth Middleware):**
  - Khi `APP_ACCESS_KEY` để **rỗng** (dev local/LAN tin cậy): middleware tự động bypass.
  - Khi `APP_ACCESS_KEY` được **cấu hình** (Ubuntu Server): bảo vệ **cả đọc lẫn ghi** trên toàn bộ `/api/*` và `/media/*`, **ngoại trừ** `GET /api/health` (Docker healthcheck), `GET /api/access/status`, `POST /api/access/verify` và `POST /api/access/logout`.
  - Hỗ trợ **3 cách xác thực** (so sánh constant-time `hmac.compare_digest`):
    1. Header **`X-Access-Key: <key>`** (cho script/CLI/API client).
    2. **HTTP Basic Auth** (tùy chọn, mật khẩu = `APP_ACCESS_KEY`).
    3. **`HttpOnly; SameSite=Lax` Cookie** (`qbank_access`, bật `Secure` qua `COOKIE_SECURE=true` khi chạy HTTPS), chứa token ký HMAC-SHA256 bằng `APP_SECRET_KEY` — cấp qua `POST /api/access/verify` sau khi người dùng nhập key 1 lần trên modal tối giản ở Frontend. **Lý do bắt buộc:** trình duyệt không gắn được custom header cho thẻ `<img src="/media/...">` và `new EventSource('/api/jobs/{id}/events')`, nên dùng `HttpOnly Cookie` tránh lỗi `401`.
- **Biên dịch `XeLaTeX`:** Bắt buộc chạy với `-no-shell-escape -interaction=nonstopmode -halt-on-error`, biến môi trường `openin_any=p` `openout_any=p`, thư mục tạm cô lập trong `tmpfs` (`TEX_TEMP_DIR`), timeout cứng (30s cho TikZ, 120s cho tuyển tập PDF), và lọc lệnh nguy hiểm (`\write18`, `\input{/`, `\openin`, `\catcode`).
- **API Key AI:** Mã hóa đối xứng (`Fernet` với `APP_SECRET_KEY` từ `.env`) trước khi lưu vào PostgreSQL; API không bao giờ trả lại key gốc cho frontend (chỉ trả mask `••••1234`).
- **SVG:** Sanitize SVG tải lên (loại bỏ `<script>`, event handler `on*`, `javascript:`).

---

## 11. Cấu trúc thư mục dự án đề xuất

```text
Question-bank/
├── GEMINI.md
├── .gitattributes             # Ép eol=lf tránh lỗi CRLF giữa Windows và Ubuntu
├── docker-compose.yml
├── .env.example
├── docs/
│   └── SPEC.md
├── example-data/              # File mẫu (chỉ dùng dev/test, gitignore nếu cần)
├── backend/
│   ├── pyproject.toml
│   ├── Dockerfile             # FastAPI image nhẹ
│   ├── Dockerfile.worker      # Worker image có TeX Live + fonts-texgyre + Pandoc
│   ├── alembic/               # DB migrations
│   ├── app/
│   │   ├── main.py
│   │   ├── core/              # config, crypto, logging, storage backend
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic v2 DTOs + ContentBlock AST
│   │   ├── api/               # routers: questions, taxonomy, imports, exams, collections, exports, templates, ai, branding
│   │   ├── services/
│   │   │   ├── ingestion/     # docx_reader, omml_to_latex, matcher, qa_validator
│   │   │   ├── figures/       # variation_table, function_plot_2d, tikz_compiler
│   │   │   ├── exam/          # blueprint_picker, shuffler, dedup
│   │   │   ├── export/        # latex_builder, xelatex_runner, docx_exporter, spreadsheet_exporter
│   │   │   ├── template_engine/ # safe AST/SymPy sandbox + stats helpers
│   │   │   └── ai/            # provider adapters + prompt pipelines
│   │   └── workers/           # ARQ task definitions
│   └── tests/                 # unit + integration tests (gồm test trên file .docx mẫu)
└── frontend/
    ├── package.json
    ├── Dockerfile
    ├── nginx.conf
    └── src/
        ├── api/               # typed API client + TanStack Query hooks
        ├── components/
        │   ├── math/          # KaTeX renderer, ContentBlock viewer/editor
        │   ├── figures/       # VariationTableBuilder, FunctionPlot2DBuilder, TikZEditor
        │   ├── tables/        # GroupedStatsTableEditor
        │   └── layout/
        └── pages/             # Questions, Taxonomy, ImportStaging, ExamBuilder, Collections, Templates, Branding, Settings
```

---

## 12. Lộ trình triển khai (4 giai đoạn)

### Giai đoạn 1 — Khung dự án, Kho câu hỏi & Parser `.docx` (Core Vertical Slice)
- Khởi tạo monorepo `backend` (`uv`, Python `>=3.12,<3.14`, FastAPI + PostgreSQL 16 + Alembic + Redis/ARQ + **`TASK_EXECUTION_MODE=inline|arq`** + **`APP_ACCESS_KEY` [`X-Access-Key` + `HttpOnly Cookie` + `X-Accel-Redirect`]**) + `frontend` (`pnpm`, React/Vite/TS/Tailwind/KaTeX + `nginx.conf` chuẩn `50M`/SSE) + `docker-compose.yml` (`init: true`, `tmpfs`, không expose PG/Redis) + `.gitattributes` (`eol=lf`). *(Kế hoạch chi tiết: [PHASE1_PLAN.md](PHASE1_PLAN.md).)*
- CRUD **Taxonomy tự quản lý**, **4 loại câu hỏi tổng quát** (kèm preset `cv_7991_thpt` tách ở tầng `ExamBlueprint`, versioning), `StorageBackend` local volume.
- Xây bộ **import `.docx` 2 luồng** (2 file riêng biệt *và* 1 file gộp): converter **`OMML → LaTeX` thuần Python (`lxml`)**, trích ảnh SHA-256, nhận diện đủ biến thể `grouped_stats_table` (ngang/dọc/cột tổng/`%`/`[a; b]`) & `generic_table` & bảng đáp án nhanh, cảnh báo OLE/MathType, **QA Validator theo `validation_profile`**, màn hình **Staging Review**.
- *Nghiệm thu:* Import thành công file `.docx` mẫu (`105/105` câu, pass golden test công thức OMML) và 1 cặp test 2 file (Đề + Giải) tách riêng, phát hiện chính xác các lỗi mẫu (vd. `- [•]`, dư dấu `=`).

### Giai đoạn 2 — Đồ họa Vector & Bộ xuất bản (PDF / DOCX / Excel–CSV)
- Form dựng trực quan **Bảng biến thiên** (`variation_table` → SVG + `tkz-tab`) và **Đồ thị 2D** (`function_plot_2d` → SVG + `pgfplots`).
- Trình soạn **TikZ/SVG** kèm thư viện mẫu hình không gian 3D + preview `xelatex -no-pdf` → `dvisvgm --no-fonts` bất đồng bộ (kiểm chứng tương thích `fontspec` + `tkz-tab`).
- `GroupedStatsTableEditor` (hỗ trợ ngang/dọc, `%`, cột tổng, ngoặc `[a; b]`, tự tính giá trị đại diện / tần số tích lũy).
- `BrandingProfile` (`font_family` mặc định `TeX Gyre Termes`, `primary_color_hex` + `accent_color_hex`) + **Xuất PDF qua `XeLaTeX`** (`fontspec`, `\immini` bằng `minipage`, `\settowidth` tự chia 1/2/4 cột MCQ, styling `full_solution`, chống cắt câu, tải kèm `.tex`), **Xuất DOCX OMML** (`pandoc` + fallback thuần Python nguồn mở), **Xuất Excel/CSV** (Azota/ZipGrade/QM).
- **Tuyển tập (`Booklet/Collection`)**: bìa, lời ngỏ, mục lục tự động 2-pass.
- *Nghiệm thu:* Xuất lại được 1 tuyển tập 5 đề từ dữ liệu đã import với chất lượng tương đương PDF mẫu (không lỗi font tiếng Việt, không vỡ `tkz-tab`, không cắt đôi câu hỏi ngắn) và mở file DOCX sửa trực tiếp công thức trên Word.

### Giai đoạn 3 — Ma trận sinh đề, Trộn mã đề & Chống trùng lặp
- `ExamBlueprint` (kèm preset `cv_7991_thpt` & `tn_thpt_2025` cấu hình được cả `scoring_policy` và `validation_profile`).
- Bộ **sinh đề tự động theo ma trận** + hoán đổi/chọn tay từng câu.
- **Trộn nhiều mã đề** có seed tái lập + khóa vị trí câu/phương án/ý Đúng–Sai + xuất gộp ZIP tất cả mã đề & bảng đáp án.
- **Cảnh báo câu gần trùng lặp** tầng 1 (`pg_trgm` + normalized LaTeX shingle) ngay trong Staging Review và Exam Builder.
- *Nghiệm thu:* Tự động bắt được cặp gần trùng Đề 1 P.III C4 ↔ Đề 2 P.IV C3; trộn ra 4 mã đề giữ đúng khóa thứ tự và đáp án CSV khớp 100%.

### Giai đoạn 4 — AI (BYOK) & Template tham số hóa (SymPy)
- Trang Cài đặt **AI Provider BYOK** (Gemini, OpenAI, Claude, Ollama) mã hóa key, công tắc bật/tắt an toàn; bổ sung tầng 2 `pgvector` cho phát hiện trùng lặp ngữ nghĩa khi có embedding key.
- 4 luồng AI trực tiếp: sinh biến thể từ câu mẫu, sinh câu mới bù ô ma trận thiếu, gợi ý gắn nhãn khi import, **tự giải & gợi ý biểu điểm cho câu trống lời giải** (tất cả qua QA gate & lưu `draft`).
- **Template Engine (JSON + SymPy sandbox)** + luồng AI chuyển câu mẫu → template + màn hình chạy thử/sinh hàng loạt biến thể vào kho.
- *Nghiệm thu:* Tắt AI app chạy không lỗi; bật AI sinh được biến thể và lời giải đúng schema; template thống kê ghép nhóm & tọa độ `Oxyz` sinh 20 biến thể khác nhau chính xác 100% và chặn được biểu thức không an toàn trong sandbox.

> **Ưu tiên đầu ngay sau MVP (Giai đoạn 5 / tùy chọn chen sớm ở 2.5 nếu có nguồn file):** Bộ parser **`.tex` (`ex_test`)** để nhập trực tiếp kho đề LaTeX và giữ nguyên mã nguồn `TikZ`/`tkz-tab` vector gốc; tiếp theo là `.pdf`/ảnh (AI-OCR).
