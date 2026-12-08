# OCR Workbench — Tối ưu CPU (VieSVTR v7 + Tesseract Best + Pix2Text MFR-1.5)

Dịch vụ thử nghiệm độc lập cho PDF và hình ảnh đề Toán THPT chạy **100% trên CPU thông thường** (không cần GPU, giới hạn cứng `2 CPU` & `1.5 GB RAM`).

- **Tiền xử lý thông minh:** Tự ghép nền trắng cho ảnh RGBA, phóng nét (`LANCZOS` + `UnsharpMask`) tự động với ảnh chụp màn hình độ phân giải thấp.
- **Hậu xử lý & Chuẩn hóa dữ liệu (`app/postprocess.py`):** Tự động lọc header/footer lặp qua nhiều trang và watermark; sửa lỗi chính tả Toán tiếng Việt & chữ nghiêng `r`→`x`; ghép phân thức/tỉ số bị tách nhiều dòng sang LaTeX (`\frac{...}{...}`); lọc nhiễu chữ trên hình vẽ 3D/tọa độ thành gợi ý cắt hình; sửa cả **bảng số liệu ghép nhóm ngang và dọc** sang Markdown; chuẩn hóa ký hiệu toán (`\infty`, `\le`, `s^2 = \sqrt{3}`); và **đối chiếu 3 luồng Đề ↔ Đáp án ↔ Lời giải chi tiết** để tách sẵn `questions.json` chuẩn CV 7991 (hỗ trợ OCR nhiều trang liên tiếp qua nút `⚡ OCR tất cả trang`).
- **Toán + Tiếng Việt tự động (`viesvtr_math` mặc định):** Kết hợp **`Pix2Text MFD-1.5` ONNX** (tự phát hiện vùng công thức inline/độc lập) + **`Pix2Text MFR-1.5` ONNX** (đọc chuẩn vectơ `\overrightarrow`, phân thức `\frac`, căn thức, giới hạn) + **`VieSVTR v7` ONNX** (chỉ đọc phần chữ tiếng Việt đã che vùng công thức). Ngoài ra có chế độ **`viesvtr` Nhanh** (~4–5s/trang) và **`Tesseract Best`** (`Apache-2.0`).
- **Công thức Toán (`Pix2Text MFR-1.5` ONNX):** Chạy thuần `onnxruntime` CPU (không PyTorch) kèm hậu xử lý làm sạch LaTeX cho khoanh vùng phân thức, lũy thừa, vectơ.
- **Cắt hình 300 DPI & Trình soạn thảo KaTeX:** Kéo chuột cắt hình sắc nét, dán Markdown+LaTeX ngoài và xem trước trực tiếp.
- **Cổng chờ AI (`app/ai_assist.py`):** Sẵn sàng tích hợp Gemini/OpenAI/Mistral làm trợ lý OCR về sau.

---

## 1. Khởi chạy

```bash
cd /home/phuoc/Question-bank/ocr-service
docker compose up -d --build
```

Mở trình duyệt tại: **http://127.0.0.1:8090**

---

## 2. Chạy unit test & kiểm thử `curl`

```bash
docker exec qbank-ocr-service pytest /app/tests -v
curl -fsS http://127.0.0.1:8090/api/health
docker stats --no-stream qbank-ocr-service
```

---

## 3. Dừng hoặc xóa hoàn toàn

```bash
cd /home/phuoc/Question-bank/ocr-service
docker compose down -v
```
