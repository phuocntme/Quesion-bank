export interface WorkflowOverviewStep {
  step: number;
  title: string;
  description: string;
  to: string;
  cta: string;
}

export interface GuideStepDetail {
  title: string;
  detail: string;
}

export interface GuideTabItem {
  id: string;
  label: string;
  summary: string;
  targetRoute: string;
  targetLabel: string;
  steps: GuideStepDetail[];
  tip: string;
}

export interface MathCheatsheetItem {
  id: string;
  label: string;
  tex: string;
  note: string;
}

export interface GuideFaqItem {
  id: string;
  question: string;
  answer: string;
}

export const WORKFLOW_OVERVIEW: WorkflowOverviewStep[] = [
  {
    step: 1,
    title: "Đưa câu hỏi vào hệ thống",
    description:
      "Tải lên file Word (.docx), quét PDF/Ảnh bằng OCR, hoặc tự soạn mới với Trợ lý LaTeX.",
    to: "/imports",
    cta: "Nhập Word / OCR",
  },
  {
    step: 2,
    title: "Kiểm tra & Gắn chủ đề",
    description:
      "Xem lại nội dung hiển thị thực tế, sửa nhanh công thức và gắn chuyên đề, mức độ nhận thức.",
    to: "/questions",
    cta: "Mở Kho câu hỏi",
  },
  {
    step: 3,
    title: "Lập đề & Trộn đề nhiều mã",
    description:
      "Chọn Khung đề (chuẩn CV 7991), sinh đề theo ma trận và trộn đề thành nhiều mã khác nhau mà không lệch đáp án.",
    to: "/exams",
    cta: "Tạo & Trộn đề",
  },
  {
    step: 4,
    title: "Xuất PDF / Word / Tuyển tập",
    description:
      "Tải bản PDF đẹp chuẩn in ấn, file Word có công thức sửa được hoặc file chấm trắc nghiệm.",
    to: "/exports",
    cta: "Đi tới Xuất bản",
  },
];

export const GUIDE_TABS: GuideTabItem[] = [
  {
    id: "docx",
    label: "1. Nhập từ Word (.docx)",
    summary:
      "Dùng khi bạn đã có sẵn file đề thi Word. Hệ thống tự đổi công thức Word gốc sang LaTeX, tách từng câu và lưu ảnh không bị trùng.",
    targetRoute: "/imports",
    targetLabel: "Mở trang Nhập từ Word",
    steps: [
      {
        title: "Chọn đúng chế độ tệp",
        detail:
          "Nếu có 2 file riêng (1 file Đề + 1 file Đáp án/Lời giải), chọn chế độ '2 file riêng biệt'. Nếu đề và lời giải nằm chung trong 1 file, chọn chế độ '1 file gộp'.",
      },
      {
        title: "Giữ nguyên chuẩn kiểm định mặc định",
        detail:
          "Chọn sẵn 'Chuẩn Công văn 7991' để hệ thống tự kiểm tra số lựa chọn trắc nghiệm, 4 ý Đúng/Sai và định dạng dấu phẩy ở câu Trả lời ngắn.",
      },
      {
        title: "Chờ thanh tiến trình chạy xong rồi bấm Duyệt",
        detail:
          "Sau khi xử lý hoàn tất, màn hình sẽ hiện nút 'Mở màn hình duyệt câu hỏi' để bạn rà soát từng câu trước khi lưu chính thức vào Kho.",
      },
      {
        title: "Sửa nhanh & Đưa vào Kho câu hỏi",
        detail:
          "Ở màn hình duyệt, bấm 'Sửa nhanh' nếu cần chỉnh chữ/công thức (có sẵn thanh công cụ LaTeX), sau đó chọn các câu đạt yêu cầu để lưu vào Kho.",
      },
    ],
    tip: "Nếu file Word cũ chứa công thức MathType cổ (dạng đối tượng nhúng), hệ thống sẽ đánh dấu cảnh báo màu vàng để bạn kiểm tra lại công thức ở bước Duyệt.",
  },
  {
    id: "ocr",
    label: "2. Quét PDF / Ảnh OCR",
    summary:
      "Dùng cho đề thi dạng file PDF scan, file PDF không copy được hoặc ảnh chụp đề từ điện thoại.",
    targetRoute: "/ocr",
    targetLabel: "Mở trang Quét PDF / Ảnh OCR",
    steps: [
      {
        title: "Tải tệp PDF hoặc Ảnh lên & chọn trang",
        detail:
          "Chọn tệp .pdf, .png hoặc .jpg. Với PDF nhiều trang, nhập khoảng trang cần quét (ví dụ: 1-3 hoặc 2,4) rồi bấm Khởi tạo phiên.",
      },
      {
        title: "Bấm OCR 1 trang hoặc OCR tất cả",
        detail:
          "Chế độ mặc định 'VieSVTR + Math' nhận diện tốt cả tiếng Việt lẫn công thức Toán. Bạn cũng có thể kéo chuột khoanh trực tiếp 1 câu trên ảnh trang.",
      },
      {
        title: "Khoanh vùng cắt hình minh họa 300 DPI",
        detail:
          "Khi trong đề có hình vẽ hoặc bảng biến thiên, kéo khung chọn quanh hình đó rồi bấm nút cắt hình để lấy ảnh sắc nét chèn vào bài.",
      },
      {
        title: "Làm sạch công thức & Chuyển sang Duyệt câu hỏi",
        detail:
          "Bấm 'Làm sạch & Kiểm tra Toán' hoặc mở 'Trợ lý LaTeX' để chỉnh lại công thức ngay bên phải, rồi bấm nút xanh 'Chuyển sang Duyệt câu hỏi'.",
      },
    ],
    tip: "Với PDF scan bị mờ hoặc chữ dính nền, hãy thử bật tùy chọn 'Ép OCR ảnh (bỏ text PDF)' trước khi bấm quét lại.",
  },
  {
    id: "authoring",
    label: "3. Soạn câu hỏi & LaTeX",
    summary:
      "Tự tạo câu hỏi mới hoặc chỉnh sửa câu hỏi có sẵn mà không cần nhớ mã LaTeX phức tạp.",
    targetRoute: "/questions/new",
    targetLabel: "Mở Trình soạn câu hỏi",
    steps: [
      {
        title: "Gõ văn bản kết hợp thanh công cụ nhanh",
        detail:
          "Ngay phía trên ô nhập đề bài và lời giải có sẵn 8 nút bấm nhanh (Phân số, Căn, Lũy thừa, Tích phân, Hệ PT, Vectơ...). Bấm là chèn đúng cặp dấu $...$.",
      },
      {
        title: "Dùng Trợ lý LaTeX khi gặp công thức dài",
        detail:
          "Bấm nút 'Trợ lý LaTeX' màu tím hoặc mở trang Phòng soạn LaTeX (/latex) để chọn từ 8 nhóm ký hiệu Toán THPT hoặc điền form không cần gõ mã.",
      },
      {
        title: "Kiểm tra lỗi & Xem trước trực tiếp",
        detail:
          "Nếu gõ thiếu dấu $ hoặc ngoặc {}, khung cảnh báo tiếng Việt sẽ hiện ngay bên dưới kèm nút 'Sửa nhanh'. Bật 'Xem trước' để thấy đề hiển thị giống bản in.",
      },
      {
        title: "Vẽ Bảng biến thiên, Đồ thị 2D & Hình TikZ",
        detail:
          "Ngay trong phần Đề bài / Lời giải có các nút '+ Bảng biến thiên', '+ Đồ thị 2D', '+ TikZ / SVG' giúp tạo hình vector sắc nét mà không cần chụp ảnh.",
      },
    ],
    tip: "Bạn có thể vào thẳng mục 'Trợ lý viết LaTeX' trên menu bên trái để soạn thử đề bài, sau đó bấm 'Tạo câu hỏi mới từ nội dung này' để chuyển sang trang soạn.",
  },
  {
    id: "exams",
    label: "4. Tạo đề & Trộn đề",
    summary:
      "Xây dựng đề thi chuẩn Công văn 7991 gồm 4 phần (Trắc nghiệm, Đúng/Sai, Trả lời ngắn, Tự luận) và trộn đề thành nhiều mã tự động.",
    targetRoute: "/exams",
    targetLabel: "Mở trang Đề thi & Trộn đề",
    steps: [
      {
        title: "Chọn hoặc điều chỉnh Khung đề & Ma trận",
        detail:
          "Hệ thống đã cài sẵn khung đề chuẩn 7991. Nếu cần đổi số câu hay điểm từng phần, mở mục 'Khung đề & Ma trận' và chỉ cần sửa các ô số trực quan.",
      },
      {
        title: "Sinh đề tự động từ Kho câu hỏi",
        detail:
          "Tại trang Đề thi, bấm tạo đề theo ma trận và chọn chuyên đề mong muốn. Hệ thống tự nhặt câu hỏi khớp dạng bài và mức độ.",
      },
      {
        title: "Hoán đổi 1 chạm nếu chưa ưng câu nào",
        detail:
          "Trong trang chi tiết đề thi, bạn có thể bấm nút đổi câu khác cùng chuyên đề/mức độ chỉ với 1 lần nhấn.",
      },
      {
        title: "Trộn đề thành nhiều mã chuẩn (ví dụ: 101, 102, 103, 104)",
        detail:
          "Mở bảng Trộn mã đề trong chi tiết đề thi, chọn số lượng mã muốn sinh. Các phương án có bật 'Khóa vị trí' sẽ được giữ nguyên đúng chỗ.",
      },
    ],
    tip: "Không cần đụng vào phần 'Tùy chỉnh nâng cao (JSON)' trong Khung đề trừ khi bạn là quản trị viên muốn sửa thang điểm lũy tiến đặc biệt.",
  },
  {
    id: "publishing",
    label: "5. Xuất PDF / Word & AI",
    summary:
      "Xuất bản thành phẩm để in phát cho học sinh, lưu trữ file Word hoặc xuất danh sách đáp án cho máy chấm.",
    targetRoute: "/exports",
    targetLabel: "Mở trang Xuất PDF / Word",
    steps: [
      {
        title: "Xuất PDF in ngay chuẩn xuất bản",
        detail:
          "Chọn đề thi hoặc mã đề muốn xuất, chọn mẫu (Đề thi không lời giải, Đề + Đáp án, hoặc Đề + Lời giải chi tiết) rồi bấm Xuất PDF.",
      },
      {
        title: "Xuất file Word (.docx) công thức sửa được",
        detail:
          "Chọn định dạng Word (.docx) nếu bạn muốn mở lại bằng Microsoft Word để chỉnh sửa thêm — công thức được xuất dưới dạng Equation gốc sửa được trực tiếp.",
      },
      {
        title: "Ghép nhiều đề thành Tuyển tập",
        detail:
          "Vào mục 'Tuyển tập đề', chọn nhiều đề thi để hệ thống đóng thành 1 cuốn PDF duy nhất có trang bìa, lời ngỏ và mục lục tự động.",
      },
      {
        title: "Dùng Mẫu câu tự sinh & Trợ lý AI (không bắt buộc)",
        detail:
          "Mục 'Mẫu câu tự sinh' tạo hàng loạt câu cùng dạng nhưng khác số. Trợ lý AI (Gemini/OpenAI/Claude) hoàn toàn tùy chọn — nếu tắt AI, mọi chức năng lõi vẫn chạy 100%.",
      },
    ],
    tip: "Trong mục 'Giao diện & Tiêu đề', bạn có thể đổi tên trường, tên kỳ thi và màu nhấn trước khi xuất PDF.",
  },
];

export const MATH_CHEATSHEET: MathCheatsheetItem[] = [
  { id: "cs-frac", label: "Phân số", tex: String.raw`$\frac{2x + 1}{x - 3}$`, note: "Tử ở ngoặc đầu, mẫu ở ngoặc sau" },
  { id: "cs-sqrt", label: "Căn bậc hai", tex: String.raw`$\sqrt{x^2 + 1}$`, note: "Mở và đóng ngoặc nhọn { }" },
  { id: "cs-sqrtn", label: "Căn bậc n", tex: String.raw`$\sqrt[3]{x - 2}$`, note: "Số bậc đặt trong ngoặc vuông [ ]" },
  { id: "cs-pow", label: "Số mũ & Chỉ số", tex: String.raw`$u_{n+1} = 2x^{3}$`, note: "Dùng ^ cho mũ, _ cho chỉ số" },
  { id: "cs-int", label: "Tích phân", tex: String.raw`$\int_{0}^{1} (x^2 + 1)\,dx$`, note: "Cận dưới _ , cận trên ^" },
  { id: "cs-lim", label: "Giới hạn", tex: String.raw`$\lim_{x \to +\infty} \frac{1}{x}$`, note: "\\to là mũi tên tiến tới" },
  { id: "cs-deriv", label: "Đạo hàm", tex: String.raw`$y' = 3x^2 - 6x$`, note: "Dấu nháy đơn ' biểu thị đạo hàm" },
  { id: "cs-log", label: "Logarit", tex: String.raw`$\log_{2}(x + 1)$`, note: "Cơ số đặt sau dấu gạch dưới _" },
  {
    id: "cs-sys",
    label: "Hệ phương trình",
    tex: String.raw`$$\begin{cases} x + y = 3 \\ 2x - y = 0 \end{cases}$$`,
    note: "Dùng \\\\ để xuống dòng trong hệ",
  },
  { id: "cs-vec", label: "Vectơ AB", tex: String.raw`$\overrightarrow{AB} = (1; -2; 3)$`, note: "Mũi tên trên đầu 2 chữ cái" },
  { id: "cs-angle", label: "Góc & Độ", tex: String.raw`$\widehat{ABC} = 60^\circ$`, note: "Ký hiệu góc rộng và độ" },
  { id: "cs-ineq", label: "So sánh", tex: String.raw`$x \ge 1,\; y \le 5,\; z \ne 0$`, note: "Lớn hơn bằng, nhỏ hơn bằng, khác" },
  { id: "cs-set", label: "Tập hợp", tex: String.raw`$x \in [1; +\infty) \subset \mathbb{R}$`, note: "Thuộc, tập con và tập số thực" },
  { id: "cs-comb", label: "Tổ hợp / Chỉnh hợp", tex: String.raw`$C_{n}^{k} + A_{n}^{2}$`, note: "Tính xác suất và đếm" },
  { id: "cs-mean", label: "Trung bình mẫu", tex: String.raw`$\overline{x} = 7{,}5$`, note: "Dấu phẩy thập phân chuẩn VN" },
  { id: "cs-iff", label: "Tương đương / Suy ra", tex: String.raw`$x = 1 \Leftrightarrow x^2 = 1$`, note: "Dùng trong biến đổi lời giải" },
];

export const GUIDE_FAQS: GuideFaqItem[] = [
  {
    id: "faq-no-ai",
    question: "Tôi không nhập khóa API AI thì có dùng được toàn bộ hệ thống không?",
    answer:
      "Có! Hệ thống được thiết kế để chạy đầy đủ 100% tính năng lõi hoàn toàn ngoại tuyến: nhập Word, quét PDF/Ảnh OCR, soạn câu hỏi + vẽ hình vector, sinh đề theo ma trận, trộn nhiều mã đề và xuất PDF/Word đều không cần AI.",
  },
  {
    id: "faq-no-latex",
    question: "Tôi không thuộc lệnh LaTeX thì gõ công thức toán như thế nào?",
    answer:
      "Bạn không cần học thuộc lệnh. Hãy dùng thanh nút nhanh phía trên ô nhập hoặc bấm 'Trợ lý LaTeX' (hoặc mở mục Trợ lý viết LaTeX bên menu trái). Ở đó có sẵn hình công thức thật để bấm chọn và mục 'Điền ô tạo công thức nhanh' cho phân số, tích phân, hệ phương trình và tọa độ Oxyz.",
  },
  {
    id: "faq-red-latex",
    question: "Tại sao công thức khi xem trước hiện chữ màu đỏ hoặc báo thiếu dấu $?",
    answer:
      "Nguyên nhân phổ biến nhất là quên đóng dấu $, gõ thiếu 1 dấu ngoặc nhọn }, hoặc gõ dấu <= / -> trực tiếp. Hãy nhìn thông báo màu vàng ngay dưới ô nhập và bấm nút 'Sửa nhanh' hoặc 'Sửa lỗi thường gặp' — hệ thống sẽ tự vá phần lớn lỗi gõ tay phổ biến.",
  },
  {
    id: "faq-word-pair",
    question: "File Word của tôi gồm 1 file Đề và 1 file Lời giải riêng thì nhập thế nào?",
    answer:
      "Vào mục 'Nhập từ file Word', chọn chế độ '2 file riêng biệt (Đề + Đáp án/Giải)', sau đó tải file Đề vào ô trên và file Lời giải vào ô dưới. Hệ thống sẽ tự ghép đáp án và lời giải khớp từng câu sang màn hình Duyệt.",
  },
  {
    id: "faq-ocr-figures",
    question: "Trang đề PDF có hình vẽ hình học hoặc bảng biến thiên thì OCR có lấy được hình không?",
    answer:
      "Có. Trên trang 'Quét PDF / Ảnh OCR', bạn chỉ cần giữ chuột kéo một khung chữ nhật bao quanh hình vẽ trên ảnh trang rồi bấm nút cắt hình 300 DPI. Ảnh cắt ra sẽ xuất hiện ở danh sách bên dưới với nút 'Chèn' 1 chạm.",
  },
  {
    id: "faq-json",
    question: "Tôi thấy mục 'Tùy chỉnh nâng cao (JSON)' trong Khung đề và Mẫu câu tự sinh — có cần sửa không?",
    answer:
      "Không cần. Các mục JSON đã được cấu hình sẵn theo chuẩn mặc định (như Thông tư / Công văn 7991) và được thu gọn lại để tránh nhầm lẫn. Giáo viên chỉ cần điền các ô thông thường phía trên.",
  },
  {
    id: "faq-lock-options",
    question: "Khi trộn đề (trộn nhiều mã đề), làm sao giữ cố định một phương án (ví dụ: 'Cả A và B đều đúng')?",
    answer:
      "Khi soạn hoặc sửa câu hỏi trắc nghiệm, hãy tick vào ô 'Khóa vị trí' ở ngay bên phải phương án đó. Với câu Đúng/Sai muốn giữ nguyên thứ tự cả 4 ý a, b, c, d, hãy tick 'Khóa đảo thứ tự các ý'.",
  },
  {
    id: "faq-export-word",
    question: "File Word (.docx) xuất ra có sửa lại được công thức trong Microsoft Word không?",
    answer:
      "Có. Công thức toán khi xuất Word được chuyển thành đối tượng Equation gốc của Microsoft Word, và các hình vẽ được nhúng ở độ nét cao (300 DPI) để bạn chỉnh sửa thêm bất kỳ lúc nào.",
  },
];
