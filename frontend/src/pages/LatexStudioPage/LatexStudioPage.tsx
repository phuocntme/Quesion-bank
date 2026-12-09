import { useState } from "react";
import { ArrowRight, HelpCircle, RotateCcw, Sigma } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { LatexComposerPanel } from "../../components/math/LatexComposerPanel";
import { PageHeader } from "../../components/ui";

const STARTER_EXAMPLES = [
  {
    id: "cubic",
    label: "Hàm bậc 3",
    text: String.raw`Cho hàm số $y = x^3 - 3x^2 + 2$. Tìm giá trị cực tiểu của hàm số đã cho.`,
  },
  {
    id: "integral",
    label: "Tích phân",
    text: String.raw`Tính tích phân $I = \int_{0}^{1} \frac{2x + 1}{x^2 + x + 1} \, dx$.`,
  },
  {
    id: "system",
    label: "Hệ phương trình",
    text: String.raw`Giải hệ phương trình sau trên tập số thực: $$\begin{cases} 2x + y = 5 \\ x - 3y = -1 \end{cases}$$`,
  },
  {
    id: "oxyz",
    label: "Hình học Oxyz",
    text: String.raw`Trong không gian $Oxyz$, cho hai điểm $A(1; -2; 3)$ và $B(3; 0; 1)$. Tính tọa độ vectơ $\overrightarrow{AB}$.`,
  },
  {
    id: "prob",
    label: "Xác suất",
    text: String.raw`Một hộp có $5$ viên bi xanh và $4$ viên bi đỏ. Lấy ngẫu nhiên $3$ viên bi, tính xác suất $P(A)$ để lấy được đúng $2$ bi xanh.`,
  },
];

export function LatexStudioPage() {
  const navigate = useNavigate();
  const [draft, setDraft] = useState(STARTER_EXAMPLES[0].text);

  function handleCreateQuestion() {
    if (!draft.trim()) return;
    navigate("/questions/new", {
      state: { initialStemText: draft },
    });
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <PageHeader
        icon={<Sigma className="h-5 w-5" />}
        title="Trợ lý viết LaTeX trực quan"
        badge="Không cần nhớ mã"
        description="Bấm phím ký hiệu có hình công thức thật hoặc điền ô tạo nhanh, xem trước ngay và chuyển thẳng thành câu hỏi."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/guide"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <HelpCircle className="h-4 w-4 text-indigo-600" />
              Bảng tra cứu công thức
            </Link>
            <button
              type="button"
              disabled={!draft.trim()}
              onClick={handleCreateQuestion}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-indigo-700 disabled:opacity-50"
            >
              Tạo câu hỏi mới từ nội dung này
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        }
      />

      {/* Starter Practice Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-slate-600">Nạp nhanh đề mẫu để tập sửa:</span>
          {STARTER_EXAMPLES.map((ex) => (
            <button
              key={ex.id}
              type="button"
              onClick={() => setDraft(ex.text)}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
            >
              {ex.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setDraft("")}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Làm trắng
        </button>
      </div>

      {/* Main Composer Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <LatexComposerPanel value={draft} onChange={setDraft} showCopyButton />

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
          <p className="text-xs text-slate-500">
            Mẹo: Khi chèn công thức bằng nút bấm ở ngoài vùng{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5">$...$</code>, hệ thống tự động thêm
            cặp dấu <code className="rounded bg-slate-100 px-1 py-0.5">$</code> chuẩn giúp bạn.
          </p>

          <button
            type="button"
            disabled={!draft.trim()}
            onClick={handleCreateQuestion}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
          >
            Tạo câu hỏi mới từ nội dung này
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
