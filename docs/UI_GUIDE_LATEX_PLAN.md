# Kế hoạch Nâng cấp Giao diện, Trang Hướng dẫn & Công cụ Hỗ trợ Viết LaTeX

> **Tham chiếu dự án:** [SPEC.md](SPEC.md) (v1.2) · [ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md) · [PROGRESS.md](PROGRESS.md) · [GEMINI.md](../GEMINI.md)  
> **Trạng thái nền tảng:** Toàn bộ Giai đoạn 1–4 + OCR Service (`ocr-service/`) đã hoàn tất, kiểm thử sạch và đẩy lên `origin/main` (commit `80a025c`).  
> **Phạm vi thực hiện:** **100% Frontend (`frontend/`)** — không cần sửa Backend/DB, không cần viết migration mới và **không cần cài thêm npm package** ngoài bộ thư viện hiện có (`react` 19, `tailwindcss` v4, `katex` 0.16, `lucide-react`, `@tanstack/react-query`, `react-router-dom` 7).

---

## 1. Mục tiêu tổng quan

Bản nâng cấp này tập trung vào 3 trụ cột giúp hệ thống chuyển từ giao diện thiên về kỹ thuật sang một công cụ **hiện đại, trực quan, dễ làm quen ngay cả với giáo viên không rành công nghệ (Low-tech UX)**:

1. **Nâng cấp Giao diện & Trải nghiệm sử dụng (Modern Low-tech UX):**
   - Áp dụng hệ thống màu sắc & typography sáng, tương phản cao (`Be Vietnam Pro` cho tiếng Việt rõ nét + `JetBrains Mono` cho mã LaTeX).
   - Tổ chức lại thanh điều hướng bên trái thành **4 nhóm tác vụ theo quy trình giáo viên**, bổ sung thanh Topbar gọn gàng với nút thao tác nhanh và **menu trượt (mobile drawer)** cho màn hình nhỏ.
   - Tạo trang **Tổng quan (`/`)** thân thiện với số liệu sống, 4 thẻ bắt đầu nhanh khổ lớn và lối tắt tức thì tới Trợ lý LaTeX / Hướng dẫn.
   - Thu gọn các ô cấu hình kỹ thuật (JSON thô trên `BlueprintsPage` và `TemplatesPage`) vào mục mở rộng **"Tùy chỉnh nâng cao (JSON)"** để giáo viên phổ thông không bị rối mắt.

2. **Trang Hướng dẫn sử dụng tương tác (`/guide` — `UserGuidePage`):**
   - Thiết kế bằng ngôn ngữ đời thường, tránh thuật ngữ lập trình.
   - Tích hợp thanh tìm kiếm tức thì (vd. `"tích phân"`, `"trộn đề"`, `"OCR"`, `"xuất Word"`), sơ đồ **4 bước làm việc thực tế**, **5 tab hướng dẫn chi tiết** kèm nút mở thẳng từng màn hình, **bảng tra cứu công thức Toán THPT** hiển thị KaTeX thật + nút chép 1 chạm, và mục **Hỏi – Đáp (FAQ)** xử lý các vướng mắc thường gặp.

3. **Công cụ Hỗ trợ Viết LaTeX Trực quan (`components/math/` + `/latex` `LatexStudioPage`):**
   - Giúp giáo viên viết công thức mà **không cần thuộc cú pháp LaTeX**:
     - **8 nhóm ký hiệu Toán THPT** (bấm vào hình công thức KaTeX thật thay vì đoán mã).
     - **4 trình dựng công thức điền ô không cần gõ mã (Zero-code Form Builders)** cho Phân số, Tích phân/Giới hạn, Hệ phương trình (`\begin{cases}`), và Điểm/Vectơ `Oxyz`.
   - Tự động nhận diện vị trí con trỏ (đang ở trong hay ngoài `$...$` / `$$...$$`), bọc đoạn chữ đang chọn, phát hiện lỗi cú pháp phổ biến kèm thông báo tiếng Việt dễ hiểu + nút **"Sửa lỗi thường gặp"** 1 chạm.
   - Tích hợp trực tiếp vào **Trình soạn câu hỏi**, **Duyệt Import DOCX**, **OCR PDF/Ảnh**, và một **Phòng soạn LaTeX độc lập (`/latex`)** cho phép bấm **"Tạo câu hỏi mới từ nội dung này →"** để chuyển nội dung thẳng sang `/questions/new`.

---

## 2. Quyết định thiết kế cần xác nhận (User Review)

> [!IMPORTANT]
> Trước khi bắt đầu triển khai Wave 1, vui lòng xác nhận 2 điểm thay đổi trải nghiệm sau:
>
> 1. **Trang mặc định tại `/`:** Thay đổi `/` từ redirect sang `/questions` thành **Trang Tổng quan (`HomePage`)** với thống kê sống và các nút bắt đầu nhanh theo quy trình giáo viên. Trang **Kho câu hỏi (`/questions`)** vẫn giữ nguyên toàn bộ chức năng và truy cập trực tiếp từ thanh điều hướng.
> 2. **Bảng màu & Phông chữ:** Dùng giao diện **Sáng hiện đại** với màu chủ đạo **Indigo / Blue**, nền **Slate** dịu mắt, trạng thái **Emerald / Amber** tương phản cao chuẩn giáo dục; kết hợp phông **`Be Vietnam Pro`** (hỗ trợ dấu tiếng Việt sắc nét) và **`JetBrains Mono`** cho vùng mã công thức.

---

## 3. Kiến trúc & Ràng buộc bất biến (`GEMINI.md`)

Toàn bộ phần Frontend tuân thủ nghiêm ngặt kiến trúc phân tầng một chiều của dự án:

```mermaid
flowchart LR
  P["pages/<PageName>/"] --> C["components/ui, math, figures, ..."]
  P --> H["api/hooks/ & utils/"]
  C --> T["api/types/ & utils/"]
  C -. "CẤM import ngược" .-> P
  P1["pages/A/"] -. "CẤM import chéo (0 cross-page)" .-> P2["pages/B/"]
```

- **Bất biến phụ thuộc 1 chiều:**
  - `src/components/*` tuyệt đối **không** import từ `src/pages/*`.
  - Các thư mục `src/pages/<PageName>/` tuyệt đối **không** import chéo lẫn nhau (**0 cross-page imports**). Luồng chuyển dữ liệu giữa `/latex` và `/questions/new` đi qua `react-router-dom` `navigate("/questions/new", { state: { initialStemText } })`.
- **Tái sử dụng hoàn toàn API Hooks hiện có:** `HomePage`, `UserGuidePage`, `LatexStudioPage` chỉ dùng lại `useQuestions`, `useExams`, `useCollections`, `useOcrHealth`, `useAiStatus`, `useAccessStatus`, `useLogoutAccess` từ `src/api/hooks/` — không đụng vào Backend.
- **Quy ước công cụ kiểm thử Frontend (`pnpm` 9 + TypeScript project references):**
  - Luôn chạy `cd frontend && pnpm vitest run` (không dùng `pnpm -C frontend vitest run`).
  - Luôn chạy `cd frontend && pnpm exec tsc -b --noEmit` (không dùng `tsc --noEmit` đơn lẻ).
- **Quyền sở hữu tệp trên host Ubuntu:** Giữ nguyên quyền `phuoc:phuoc` cho toàn bộ tệp chỉnh sửa và không chạy `git commit` bằng `root`.

---

## 4. Chi tiết 4 Wave triển khai

### Wave 1 — Nền tảng Giao diện & UI Primitives

Mục tiêu: Chuẩn hóa font chữ, màu sắc, focus ring và bộ component khung trang dùng chung cho toàn bộ ứng dụng.

- **[MODIFY] `frontend/index.html`**
  - Nạp Google Fonts `Be Vietnam Pro` (`400;500;600;700`) và `JetBrains Mono` (`400;500`) với fallback hệ thống mượt mà khi máy dev/triển khai chạy mạng nội bộ offline.
- **[MODIFY] `frontend/src/index.css`**
  - Thiết lập `font-family: "Be Vietnam Pro", "Inter", "Segoe UI", system-ui, sans-serif;` cho `body`.
  - Thiết lập `.font-mono, code, pre` dùng `"JetBrains Mono", ui-monospace, monospace`.
  - Tinh chỉnh `scroll-behavior: smooth`, scrollbar mảnh dễ nhìn, và style đồng nhất cho vùng hiển thị KaTeX (`.katex-display` cuộn ngang an toàn trên màn hình nhỏ).
- **[NEW] `frontend/src/components/ui/PageHeader.tsx`**
  - Khối tiêu đề trang thống nhất gồm: biểu tượng (tuỳ chọn), tiêu đề tiếng Việt rõ nghĩa, mô tả 1 dòng dễ hiểu cho người mới, cụm nút hành động chính bên phải và badge gợi ý bước (`Bước 1 → 2 → 3`).
- **[NEW] `frontend/src/components/ui/EmptyState.tsx`**
  - Khung trạng thái rỗng thân thiện: icon minh họa, tiêu đề ngắn, lời giải thích cách bắt đầu, nút hành động chính và liên kết phụ mở `/guide`.
- **[NEW] `frontend/src/components/ui/StepProgress.tsx`**
  - Thanh chỉ dẫn các bước tuần tự (dùng cho quy trình Import DOCX, OCR PDF/Ảnh và Tạo khung đề).
- **[NEW] `frontend/src/components/ui/index.ts`**
  - Barrel export cho `PageHeader`, `EmptyState`, `StepProgress`.

---

### Wave 2 — Công cụ Hỗ trợ Viết LaTeX (`frontend/src/components/math/`)

Mục tiêu: Xây dựng bộ công cụ viết LaTeX trực quan dùng chung ở mọi màn hình soạn câu hỏi, duyệt import, OCR và trang `/latex`.

- **[NEW] `frontend/src/components/math/latexCatalog.ts`**
  - **8 nhóm ký hiệu Toán THPT** (mỗi phần tử gồm `id`, `label`, `previewTex`, `snippet` dùng dấu `|` để đặt con trỏ thông minh):
    1. *Phân số, Căn & Lũy thừa*: `\frac{|}{}`, `\sqrt{|}`, `\sqrt[n]{|}`, `x^{|}`, `x_{|}`, `\left| | \right|`
    2. *Giải tích (Giới hạn, Đạo hàm, Tích phân)*: `\lim_{x \to |}`, `\int_{|}^{}  \, dx`, `\left. | \right|_{a}^{b}`, `f'(|)`, `\sum_{k=1}^{n} |`
    3. *Lượng giác & Logarit*: `\sin |`, `\cos |`, `\tan |`, `\log_{|}{}`, `\ln |`, `e^{|}`
    4. *Tập hợp, Quan hệ & Bất đẳng thức*: `\in`, `\notin`, `\subset`, `\cup`, `\cap`, `\varnothing`, `\mathbb{R}`, `\le`, `\ge`, `\ne`, `\approx`, `\Leftrightarrow`, `\Rightarrow`
    5. *Hình học & Không gian Oxyz*: `\overrightarrow{AB}`, `\vec{u} = (|; ; )`, `\widehat{ABC}`, `\perp`, `\parallel`, `\triangle ABC`, `^\circ`
    6. *Hệ phương trình & Ngoặc co giãn*: `\begin{cases} | \\  \end{cases}`, `\left( | \right)`, `\left[ | \right]`
    7. *Xác suất & Thống kê*: `C_{n}^{k}`, `A_{n}^{k}`, `P(|)`, `\overline{x}`, `\sigma`
    8. *Khung mẫu câu hỏi nhanh*: biểu thức hàm bậc 3, tích phân mẫu, phương trình mặt phẳng `(P)`, bảng dấu nhanh.
  - **3 hàm xử lý cốt lõi thuần TypeScript (dễ unit test):**
    - `insertLatexSnippet(text, selStart, selEnd, snippet, options?)`:
      - Tự kiểm tra con trỏ đang đứng **trong** hay **ngoài** cặp `$...$` hoặc `$$...$$`. Nếu đang ở ngoài (chế độ văn bản trộn công thức), tự động bọc `$...$` (hoặc `$$...$$` cho block) khi thích hợp.
      - Nếu người dùng đang bôi đen một đoạn text (selection), tự đưa đoạn đó thay vào vị trí `|`.
      - Trả về `{ nextText, cursorStart, cursorEnd }` để đặt lại vùng chọn chính xác trên `<textarea>`.
    - `validateLatexDraft(text)`:
      - Kiểm tra lỗi cú pháp thường gặp với thông báo tiếng Việt thân thiện: số dấu `$` đơn lẻ (chưa đóng công thức), cặp `{` / `}` không cân bằng, `\left` thiếu `\right`, hoặc `\begin{...}` chưa đóng `\end{...}`.
    - `autoFixCommonLatex(text)`:
      - Sửa nhanh 1 chạm các ký tự gõ tay bên trong vùng toán hoặc toàn chuỗi: `<=` → `\le`, `>=` → `\ge`, `!=` → `\ne`, `->` → `\to`, `+-` → `\pm`, `...` → `\dots`.
- **[NEW] `frontend/src/components/math/LatexComposerPanel.tsx`**
  - Hai chế độ song song trong cùng panel:
    1. **Bảng phím ký hiệu trực quan (8 tab):** Mỗi nút hiển thị công thức render thật bằng `MathText` + nhãn tiếng Việt ngắn ở tooltip/chú thích, giúp người dùng không cần thuộc lệnh.
    2. **Điền ô tạo công thức nhanh (Zero-code Form Builders)** cho 4 cấu trúc hay gõ sai nhất:
       - *Phân số:* ô `Tử số` / `Mẫu số` → sinh `\frac{...}{...}`
       - *Tích phân / Giới hạn:* chọn loại (`\int` hoặc `\lim`), nhập cận dưới / cận trên / biểu thức / biến → sinh công thức chuẩn
       - *Hệ phương trình:* danh sách dòng thêm/bớt linh hoạt → sinh `\begin{cases} ... \\ ... \end{cases}`
       - *Điểm & Vectơ Oxyz:* chọn Điểm `A(x; y; z)` hoặc Vectơ `\vec{u} = (x; y; z)` → sinh chuẩn quy ước Toán VN
  - Khung **Xem trước trực tiếp** dùng `MathText`, hiển thị cảnh báo lỗi tiếng Việt từ `validateLatexDraft` kèm nút **"Sửa lỗi thường gặp (1 chạm)"**, và các nút **Chèn vào ô đang soạn** / **Sao chép**.
- **[NEW] `frontend/src/components/math/LatexComposerModal.tsx`**
  - Modal gọn nhẹ bọc `LatexComposerPanel` để gọi ở bất kỳ trường nhập liệu nào (phương án trắc nghiệm, mệnh đề Đúng/Sai, trả lời ngắn, trình sửa OCR, duyệt import).
- **[NEW] `frontend/src/components/math/MathRichTextArea.tsx`**
  - Component thay thế trực tiếp cho `<textarea>` nhập đề bài và lời giải:
    - Thanh công cụ nhanh 1 dòng phía trên gồm 8 nút hay dùng nhất (`Phân số`, `Căn`, `Mũ`, `Chỉ số`, `Tích phân`, `Hệ PT`, `Vectơ`, `Chèn $...$`).
    - Nút **"Trợ lý LaTeX đầy đủ"** mở `LatexComposerModal` đồng bộ với văn bản hiện tại.
    - Thanh cảnh báo lỗi nhẹ nhàng ngay dưới ô nhập (chỉ hiện khi có lỗi cú pháp) kèm nút **"Sửa nhanh"**.
    - Nút bật/tắt khung **Xem trước công thức (KaTeX)** ngay bên dưới ô nhập.

---

### Wave 3 — Điều hướng Phân nhóm & 3 Trang Mới (`AppLayout`, `HomePage`, `UserGuidePage`, `LatexStudioPage`)

Mục tiêu: Tổ chức lại luồng điều hướng rõ ràng theo công việc giáo viên và bổ sung 3 màn hình trọng tâm.

- **[MODIFY] `frontend/src/components/layout/AppLayout.tsx`**
  - Tổ chức Sidebar thành **4 nhóm dễ hiểu**:
    - **Bắt đầu:** `Tổng quan` (`/`), `Hướng dẫn sử dụng` (`/guide`), `Trợ lý viết LaTeX` (`/latex`)
    - **Ngân hàng câu hỏi:** `Kho câu hỏi` (`/questions`), `Nhập từ file Word` (`/imports`), `Quét PDF / Ảnh OCR` (`/ocr`), `Cây phân loại` (`/taxonomy`)
    - **Soạn & Xuất đề thi:** `Đề thi & Trộn mã đề` (`/exams`), `Khung đề & Ma trận` (`/blueprints`), `Tuyển tập đề` (`/collections`), `Xuất PDF / Word` (`/exports`)
    - **Nâng cao & Cài đặt:** `Mẫu câu tự sinh (SymPy)` (`/templates`), `Giao diện & Tiêu đề` (`/branding`), `Trợ lý AI` (`/settings/ai`)
  - Bổ sung **Topbar sticky** gồm:
    - Nút mở drawer điều hướng trên thiết bị màn hình nhỏ / tablet.
    - Lối tắt nhanh 1 chạm: `+ Soạn câu hỏi`, `Trợ lý LaTeX`, `Hướng dẫn`.
    - Chỉ báo trạng thái gọn (OCR sẵn sàng / AI đang bật hoặc tắt).
- **[NEW] `frontend/src/pages/HomePage/HomePage.tsx` & `frontend/src/pages/HomePage/index.ts`**
  - Lời chào thân thiện + giải thích ngắn mục đích hệ thống.
  - **4 thẻ thống kê sống** (dùng lại `useQuestions`, `useExams`, `useCollections`, `useOcrHealth`, `useAiStatus`): Tổng số câu hỏi, Số đề thi, Số tuyển tập, Trạng thái OCR / AI.
  - **4 thẻ "Bắt đầu nhanh" khổ lớn:**
    1. *Nhập từ file Word (.docx)* → `/imports`
    2. *Quét đề từ PDF hoặc Ảnh chụp (OCR)* → `/ocr`
    3. *Soạn câu hỏi mới (+ Hỗ trợ LaTeX)* → `/questions/new`
    4. *Tạo đề & Trộn nhiều mã đề* → `/exams`
  - **Khối hỗ trợ người mới:** Nút nổi bật dẫn tới **Trợ lý viết LaTeX (`/latex`)** và **Hướng dẫn từng bước (`/guide`)**.
- **[NEW] `frontend/src/pages/UserGuidePage/guideData.ts`, `UserGuidePage.tsx`, `index.ts`**
  - Thanh tìm kiếm tức thì lọc cả nội dung hướng dẫn, bảng công thức và FAQ.
  - Sơ đồ **4 bước làm việc thực tế** (`Bước 1: Đưa câu hỏi vào kho` → `Bước 2: Kiểm tra & Gắn chủ đề` → `Bước 3: Sinh đề & Trộn mã` → `Bước 4: Xuất PDF / Word đẹp`), mỗi bước có nút mở thẳng trang tương ứng.
  - **5 tab hướng dẫn từng bước** bằng tiếng Việt đời thường:
    1. *Nhập câu hỏi từ file Word (.docx)* (1 file gộp hoặc 2 file đề + lời giải)
    2. *Quét đề từ PDF hoặc Ảnh chụp (OCR + khoanh vùng 300 DPI)*
    3. *Soạn câu hỏi, gõ LaTeX không cần nhớ mã & vẽ hình (BBT, Đồ thị, TikZ)*
    4. *Tạo đề theo Ma trận & Trộn nhiều mã đề chuẩn CV 7991*
    5. *Xuất PDF / Word / Excel, Mẫu câu tự sinh & Bật/tắt AI (tùy chọn)*
  - **Bảng tra cứu nhanh công thức Toán THPT** (mỗi mục render bằng `MathText`, hiển thị mã nguồn gọn và có nút **Chép** 1 chạm).
  - **8 câu hỏi thường gặp (FAQ accordion)** cho người ít rành công nghệ (ví dụ: *"Không có AI có dùng được toàn bộ hệ thống không?"*, *"Tôi không biết gõ LaTeX thì làm sao?"*, *"File PDF quét bị mờ hay dính hình vẽ thì xử lý thế nào?"*, *"Cần mở rộng JSON trong Khung đề hay không?"*).
- **[NEW] `frontend/src/pages/LatexStudioPage/LatexStudioPage.tsx` & `index.ts`**
  - Phòng soạn thảo công thức độc lập toàn màn hình sử dụng `LatexComposerPanel`.
  - Danh sách **mẫu đề bài Toán THPT bấm 1 chạm** (Hàm số bậc 3, Tích phân từng phần, Hệ bất phương trình, Hình học không gian `Oxyz`, Bảng số liệu mẫu) để giáo viên sửa trực tiếp mà không phải gõ từ đầu.
  - Nút hành động nổi bật **"Tạo câu hỏi mới từ nội dung này →"** điều hướng sang `/questions/new` kèm `{ state: { initialStemText } }`.
- **[MODIFY] `frontend/src/App.tsx`**
  - Đăng ký các route mới: `/` → `<HomePage />`, `/guide` → `<UserGuidePage />`, `/latex` → `<LatexStudioPage />`, và cập nhật fallback `*` → `<Navigate to="/" replace />`.

---

### Wave 4 — Tích hợp Trợ lý LaTeX & Tinh chỉnh Low-Tech trên các trang hiện có

Mục tiêu: Đưa trải nghiệm soạn công thức trực quan và bố cục rõ ràng vào tất cả các trang thao tác hằng ngày.

- **[MODIFY] `frontend/src/pages/QuestionEditorPage/BlockListEditor.tsx`**
  - Thay `<textarea>` thuần ở các khối `rich_text` (Đề bài & Lời giải) bằng `MathRichTextArea` (giữ nguyên toàn bộ nút thêm ảnh, bảng thống kê, bảng biến thiên, đồ thị 2D, TikZ).
- **[MODIFY] `frontend/src/pages/QuestionEditorPage/QuestionEditorPage.tsx`**
  - Đọc `useLocation().state?.initialStemText` khi tạo mới câu hỏi (`!id`) để nhận sẵn nội dung từ `/latex` (`LatexStudioPage`).
  - Thêm nút **chèn công thức nhanh (`Σ`)** mở `LatexComposerModal` ngay bên cạnh từng ô nhập **Phương án Trắc nghiệm (A/B/C/D)**, **Mệnh đề Đúng/Sai (a/b/c/d)** và **Đáp án Trả lời ngắn**.
- **[MODIFY] `frontend/src/pages/ImportStagingPage/StagingQuickEditModal.tsx`**
  - Thay `<textarea>` sửa đề bài và lời giải trong modal duyệt nhanh câu hỏi import bằng `MathRichTextArea`.
- **[MODIFY] `frontend/src/pages/OcrWorkbenchPage/OcrWorkbenchPage.tsx`**
  - Thêm `PageHeader` và `StepProgress` 4 bước (`Bước 1: Tải PDF/Ảnh` → `Bước 2: Quét toàn trang / Khoanh vùng` → `Bước 3: Chỉnh sửa công thức` → `Bước 4: Đưa vào phiên duyệt`).
  - Tích hợp thanh chèn nhanh LaTeX + nút mở `LatexComposerModal` ngay trên trình chỉnh sửa Markdown OCR.
- **[MODIFY] `frontend/src/pages/BlueprintsPage/BlueprintsPage.tsx` & `frontend/src/pages/TemplatesPage/TemplatesPage.tsx`**
  - Bọc các vùng nhập JSON kỹ thuật (`scoringJson`, `validationJson` ở `BlueprintsPage`; `stemJson`, `payloadJson`, `solutionJson` ở `TemplatesPage`) trong khối accordion thu gọn **"Tùy chỉnh nâng cao (JSON — mặc định đã cấu hình sẵn)"**, mặc định đóng để người dùng phổ thông thao tác thuần bằng form trực quan.
- **[MODIFY] `frontend/src/pages/QuestionsPage/QuestionsPage.tsx` & `frontend/src/pages/ImportUploadPage/ImportUploadPage.tsx`**
  - Áp dụng `PageHeader`, `StepProgress` (trên `ImportUploadPage`) và `EmptyState` thống nhất với phần còn lại của hệ thống.

---

## 5. Kế hoạch Kiểm thử & Nghiệm thu (Verification Plan)

### 5.1. Unit Tests mới (Vitest + React Testing Library)
1. **`frontend/src/components/math/latexCatalog.test.ts`**
   - Kiểm tra `insertLatexSnippet`: chèn ngoài `$...$` (tự bọc `$...$`), chèn bên trong `$...$` (không lặp `$`), bọc selection tại vị trí `|`, đặt đúng vị trí con trỏ.
   - Kiểm tra `validateLatexDraft`: phát hiện dấu `$` lẻ, ngoặc `{`/`}` lệch, `\left` thiếu `\right`, `\begin{cases}` thiếu `\end{cases}`.
   - Kiểm tra `autoFixCommonLatex`: chuẩn hóa `<=`, `>=`, `!=`, `->`, `+-`.
2. **`frontend/src/components/math/MathRichTextArea.test.tsx`**
   - Kiểm tra bấm nút thanh công cụ chèn công thức, hiển thị cảnh báo tiếng Việt khi thiếu `$`, bấm nút sửa lỗi 1 chạm, và bật/tắt xem trước KaTeX.
3. **`frontend/src/pages/UserGuidePage/UserGuidePage.test.tsx`**
   - Kiểm tra chuyển 5 tab hướng dẫn, lọc tìm kiếm từ khóa, bấm nút chép công thức và mở/đóng câu hỏi FAQ.

### 5.2. Lệnh kiểm tra tự động bắt buộc sau khi triển khai
```bash
cd frontend && pnpm exec tsc -b --noEmit
cd frontend && pnpm lint
cd frontend && pnpm vitest run
cd frontend && pnpm build
```

### 5.3. Kiểm tra kiến trúc & Quyền sở hữu tệp
- Rà soát 0 import chéo giữa `src/pages/*/` và 0 import ngược từ `src/components/*` vào `src/pages/*`.
- Chạy `chown -R phuoc:phuoc /home/phuoc/Question-bank/frontend /home/phuoc/Question-bank/docs`.
- Cập nhật cuối kỳ sau khi hoàn tất Wave 4: đồng bộ [docs/ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md) và [docs/PROGRESS.md](PROGRESS.md).

### 5.4. Kiểm tra thủ công trên trình duyệt (`http://localhost:5173`)
1. Mở `/` (`HomePage`): kiểm tra số liệu thống kê sống, 4 thẻ bắt đầu nhanh, và responsive mobile drawer khi thu hẹp cửa sổ.
2. Mở `/guide` (`UserGuidePage`): thử tìm kiếm `"tích phân"`, chuyển đủ 5 tab, bấm chép công thức và mở FAQ.
3. Mở `/latex` (`LatexStudioPage`): dựng 1 phân số & 1 hệ phương trình bằng form không gõ mã, bấm **"Tạo câu hỏi mới từ nội dung này →"**, xác nhận nội dung được điền sẵn ở `/questions/new`.
4. Trên `/questions/new`: dùng nút chèn công thức ở Đề bài và Phương án A/B/C/D, bật xem trước KaTeX.
5. Kiểm tra OCR Workbench (`/ocr`), Duyệt Import (`/imports/:jobId`) có nút trợ lý LaTeX, và xác nhận mục JSON trên `/blueprints` & `/templates` mặc định được thu gọn sạch sẽ.

---

## 6. Bảng theo dõi tiến độ (Tracking Checklist)

| Wave | Hạng mục | Trạng thái |
| :--- | :--- | :---: |
| **Wave 1** | Nền tảng Typography (`index.html`, `index.css`) & `components/ui/` (`PageHeader`, `EmptyState`, `StepProgress`) | ✅ Hoàn thành |
| **Wave 2** | Trợ lý LaTeX (`latexCatalog.ts`, `LatexComposerPanel`, `LatexComposerModal`, `MathRichTextArea`) | ✅ Hoàn thành |
| **Wave 3** | Điều hướng phân nhóm (`AppLayout`, `App.tsx`) & 3 trang mới (`HomePage`, `UserGuidePage`, `LatexStudioPage`) | ✅ Hoàn thành |
| **Wave 4** | Tích hợp vào `QuestionEditorPage`, `ImportStagingPage`, `OcrWorkbenchPage`, `BlueprintsPage`, `TemplatesPage`, `QuestionsPage`, `ImportUploadPage` | ✅ Hoàn thành |
| **Verify** | Viết 3 file Vitest mới + chạy `tsc -b`, `lint`, `vitest run`, `build` + kiểm tra 0 cross-page imports + cập nhật `ARCHITECTURE_MAP.md` & `PROGRESS.md` | ✅ Hoàn thành |
