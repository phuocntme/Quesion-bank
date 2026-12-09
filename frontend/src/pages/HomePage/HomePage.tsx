import {
  ArrowRight,
  BookCopy,
  BookOpen,
  CheckCircle2,
  FileText,
  FileUp,
  HelpCircle,
  Plus,
  ScanText,
  Sigma,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  useAiStatus,
  useCollections,
  useExams,
  useOcrHealth,
  useQuestions,
} from "../../api/hooks";

const quickActions = [
  {
    to: "/import",
    title: "Nhập tài liệu (Word / PDF / Ảnh / .tex)",
    description:
      "Thả 1 tệp bất kỳ để chuyển sang LaTeX, xem trước 2 cột, cắt/dán ảnh 300-DPI và lưu thẳng vào Kho.",
    icon: FileUp,
    accent: "bg-blue-50 text-blue-700 ring-blue-100",
    cta: "Mở Không gian Nhập tài liệu",
  },
  {
    to: "/import",
    title: "Quét PDF & Cắt hình thông minh (OCR)",
    description:
      "Nhận diện công thức Toán Việt, tự động cắt hình vẽ 300-DPI và chèn ảnh trực tiếp vào đúng câu hỏi.",
    icon: ScanText,
    accent: "bg-indigo-50 text-indigo-700 ring-indigo-100",
    cta: "Quét PDF / Ảnh ngay",
  },
  {
    to: "/questions/new",
    title: "Soạn câu hỏi mới (+ LaTeX)",
    description:
      "Gõ công thức Toán trực quan không cần nhớ mã, vẽ bảng biến thiên, đồ thị 2D và hình không gian TikZ.",
    icon: Plus,
    accent: "bg-emerald-50 text-emerald-700 ring-emerald-100",
    cta: "Bắt đầu soạn câu hỏi",
  },
  {
    to: "/exams",
    title: "Tạo đề & Trộn nhiều mã đề",
    description:
      "Sinh đề tự động theo Ma trận Công văn 7991, trộn 4–24 mã đề khác nhau và xuất PDF/Word in ngay.",
    icon: FileText,
    accent: "bg-amber-50 text-amber-700 ring-amber-100",
    cta: "Đi tới Đề thi",
  },
];

export function HomePage() {
  const { data: questionsData, isLoading: loadingQuestions } = useQuestions({
    page: 1,
    page_size: 1,
  });
  const { data: exams = [], isLoading: loadingExams } = useExams();
  const { data: collections = [], isLoading: loadingCollections } = useCollections();
  const { data: ocrHealth } = useOcrHealth();
  const { data: aiStatus } = useAiStatus();

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Welcome Hero */}
      <section className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-indigo-600 via-indigo-700 to-blue-700 p-6 text-white shadow-sm sm:p-8">
        <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl space-y-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-indigo-50 ring-1 ring-white/25">
              Hệ thống Ngân hàng đề Toán THPT • Chuẩn Công văn 7991
            </span>
            <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
              Quản lý câu hỏi, soạn công thức và xuất đề thi thật nhẹ nhàng
            </h2>
            <p className="text-sm leading-relaxed text-indigo-100">
              Dù bạn mới sử dụng lần đầu, mọi thao tác đều đi theo 4 bước rõ ràng: Đưa câu hỏi từ
              Word/PDF hoặc tự soạn → Kiểm tra & gắn chủ đề → Sinh đề & Trộn mã → Xuất PDF/Word.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap gap-3">
            <Link
              to="/guide"
              className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-indigo-700 shadow-xs transition hover:bg-indigo-50"
            >
              <HelpCircle className="h-4 w-4 shrink-0" />
              Xem hướng dẫn 3 phút
            </Link>
            <Link
              to="/latex"
              className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-xl bg-indigo-500/40 px-4 py-2.5 text-sm font-semibold text-white ring-1 ring-white/30 transition hover:bg-indigo-500/60"
            >
              <Sigma className="h-4 w-4 shrink-0" />
              Mở Trợ lý viết LaTeX
            </Link>
          </div>
        </div>
      </section>

      {/* Live Stat Cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link
          to="/questions"
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-indigo-200 hover:shadow-sm"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">Tổng câu hỏi trong kho</span>
            <BookOpen className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {loadingQuestions ? "..." : (questionsData?.total ?? 0)}
          </div>
          <p className="mt-1 text-xs text-slate-500">Bấm để tìm kiếm và quản lý kho</p>
        </Link>

        <Link
          to="/exams"
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-indigo-200 hover:shadow-sm"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">Đề thi đã tạo</span>
            <FileText className="h-4 w-4 text-blue-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {loadingExams ? "..." : exams.length}
          </div>
          <p className="mt-1 text-xs text-slate-500">Bao gồm đề gốc và các mã đề trộn</p>
        </Link>

        <Link
          to="/collections"
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-indigo-200 hover:shadow-sm"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">Tuyển tập đề thi</span>
            <BookCopy className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {loadingCollections ? "..." : collections.length}
          </div>
          <p className="mt-1 text-xs text-slate-500">Ghép nhiều đề có trang bìa & mục lục</p>
        </Link>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500">Trạng thái công cụ phụ</span>
            <Sparkles className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-2.5 space-y-1.5 text-xs">
            <div className="flex items-center gap-1.5 font-medium text-slate-700">
              <CheckCircle2
                className={`h-3.5 w-3.5 ${
                  ocrHealth?.available ? "text-emerald-600" : "text-slate-400"
                }`}
              />
              OCR PDF/Ảnh: {ocrHealth?.available ? "Đang sẵn sàng" : "Chưa bật"}
            </div>
            <div className="flex items-center gap-1.5 font-medium text-slate-700">
              <CheckCircle2
                className={`h-3.5 w-3.5 ${aiStatus?.enabled ? "text-indigo-600" : "text-slate-400"}`}
              />
              Trợ lý AI: {aiStatus?.enabled ? "Đang bật" : "Đang tắt (không bắt buộc)"}
            </div>
          </div>
        </div>
      </section>

      {/* Quick Actions */}
      <section className="space-y-3">
        <div>
          <h3 className="text-base font-bold text-slate-900">Bạn muốn làm gì hôm nay?</h3>
          <p className="text-sm text-slate-500">
            Chọn một tác vụ phổ biến bên dưới để bắt đầu ngay.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {quickActions.map((card) => {
            const Icon = card.icon;
            return (
              <Link
                key={card.title}
                to={card.to}
                className="group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md"
              >
                <div className="flex items-start gap-4">
                  <div
                    className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ring-1 ${card.accent}`}
                  >
                    <Icon className="h-6 w-6" />
                  </div>
                  <div className="space-y-1">
                    <h4 className="text-base font-bold text-slate-900 group-hover:text-indigo-700">
                      {card.title}
                    </h4>
                    <p className="text-sm leading-relaxed text-slate-600">{card.description}</p>
                  </div>
                </div>
                <div className="mt-4 flex items-center gap-1.5 text-xs font-semibold text-indigo-600">
                  {card.cta}
                  <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Support Strip */}
      <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-indigo-200 bg-indigo-50/70 p-5">
          <div className="space-y-1">
            <h4 className="text-sm font-bold text-indigo-950">
              Không nhớ mã LaTeX phân số, tích phân hay hệ phương trình?
            </h4>
            <p className="text-xs text-indigo-800">
              Dùng Phòng soạn LaTeX trực quan — bấm nút ký hiệu hoặc điền ô rồi chuyển thẳng thành câu hỏi.
            </p>
          </div>
          <Link
            to="/latex"
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            Mở Trợ lý LaTeX
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5">
          <div className="space-y-1">
            <h4 className="text-sm font-bold text-slate-900">
              Cần xem lại cách nhập Word, OCR hay trộn đề 7991?
            </h4>
            <p className="text-xs text-slate-600">
              Trang Hướng dẫn có từng bước rõ ràng, bảng tra cứu công thức chép 1 chạm và phần Hỏi – Đáp.
            </p>
          </div>
          <Link
            to="/guide"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100"
          >
            Đọc hướng dẫn
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </section>
    </div>
  );
}
