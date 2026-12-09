import { useMemo, useState } from "react";
import {
  ArrowRight,
  BookOpenCheck,
  Check,
  ChevronDown,
  Copy,
  HelpCircle,
  Lightbulb,
  Search,
  Sigma,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { MathText } from "../../components/math/MathText";
import { PageHeader } from "../../components/ui";
import {
  GUIDE_FAQS,
  GUIDE_TABS,
  MATH_CHEATSHEET,
  WORKFLOW_OVERVIEW,
} from "./guideData";

export function UserGuidePage() {
  const [search, setSearch] = useState("");
  const [activeTabId, setActiveTabId] = useState(GUIDE_TABS[0].id);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [openFaqIds, setOpenFaqIds] = useState<Record<string, boolean>>({
    [GUIDE_FAQS[0].id]: true,
  });

  const normalizedQuery = search.trim().toLowerCase();

  const filteredTabs = useMemo(() => {
    if (!normalizedQuery) return GUIDE_TABS;
    return GUIDE_TABS.filter((tab) => {
      const haystack = [
        tab.label,
        tab.summary,
        tab.tip,
        ...tab.steps.map((s) => `${s.title} ${s.detail}`),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(normalizedQuery);
    });
  }, [normalizedQuery]);

  const activeTab = useMemo(() => {
    const inFiltered = filteredTabs.find((t) => t.id === activeTabId);
    return inFiltered ?? filteredTabs[0] ?? GUIDE_TABS[0];
  }, [filteredTabs, activeTabId]);

  const filteredCheatsheet = useMemo(() => {
    if (!normalizedQuery) return MATH_CHEATSHEET;
    return MATH_CHEATSHEET.filter((item) =>
      `${item.label} ${item.tex} ${item.note}`.toLowerCase().includes(normalizedQuery),
    );
  }, [normalizedQuery]);

  const filteredFaqs = useMemo(() => {
    if (!normalizedQuery) return GUIDE_FAQS;
    return GUIDE_FAQS.filter((faq) =>
      `${faq.question} ${faq.answer}`.toLowerCase().includes(normalizedQuery),
    );
  }, [normalizedQuery]);

  async function handleCopyFormula(id: string, tex: string) {
    try {
      await navigator.clipboard.writeText(tex);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1800);
    } catch {
      // Clipboard unavailable in restricted browser context
    }
  }

  function toggleFaq(id: string) {
    setOpenFaqIds((prev) => ({ ...prev, [id]: !prev[id] }));
  }

  const noSearchMatches =
    Boolean(normalizedQuery) &&
    filteredTabs.length === 0 &&
    filteredCheatsheet.length === 0 &&
    filteredFaqs.length === 0;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        icon={<BookOpenCheck className="h-5 w-5" />}
        title="Hướng dẫn sử dụng"
        badge="Dành cho giáo viên"
        description="Quy trình từng bước bằng ngôn ngữ dễ hiểu, bảng công thức Toán bấm chép 1 chạm và giải đáp nhanh."
        actions={
          <Link
            to="/latex"
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Sigma className="h-4 w-4" />
            Mở Trợ lý LaTeX
          </Link>
        }
      />

      {/* Instant Search */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="relative">
          <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tìm nhanh hướng dẫn, ví dụ: tích phân, trộn đề, OCR, Word, JSON..."
            className="w-full rounded-xl border border-slate-300 bg-slate-50/50 py-2.5 pr-10 pl-10 text-sm text-slate-900 focus:border-indigo-500 focus:bg-white focus:ring-2 focus:ring-indigo-100 focus:outline-none"
          />
          {search && (
            <button
              type="button"
              onClick={() => setSearch("")}
              aria-label="Xóa từ khóa tìm kiếm"
              className="absolute top-2.5 right-3 rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
        {normalizedQuery && (
          <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-500">
            <span>
              Kết quả cho <strong className="text-slate-800">“{search}”</strong>:
            </span>
            <span>{filteredTabs.length} quy trình</span>
            <span>•</span>
            <span>{filteredCheatsheet.length} công thức mẫu</span>
            <span>•</span>
            <span>{filteredFaqs.length} hỏi đáp</span>
          </div>
        )}
      </div>

      {noSearchMatches && (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <p className="text-sm font-semibold text-slate-800">
            Không tìm thấy nội dung khớp từ khóa “{search}”.
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Thử từ khóa khác ngắn hơn (ví dụ: Word, OCR, phân số, trộn đề) hoặc xóa bộ lọc.
          </p>
          <button
            type="button"
            onClick={() => setSearch("")}
            className="mt-3 rounded-xl bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            Xem lại toàn bộ hướng dẫn
          </button>
        </div>
      )}

      {/* 4-Step Visual Workflow */}
      {!normalizedQuery && (
        <section className="space-y-3">
          <h3 className="text-base font-bold text-slate-900">
            Sơ đồ 4 bước làm việc chính (từ đề thô đến bản in đẹp)
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW_OVERVIEW.map((item) => (
              <div
                key={item.step}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
              >
                <div>
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white">
                    {item.step}
                  </span>
                  <h4 className="mt-2.5 text-sm font-bold text-slate-900">{item.title}</h4>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">{item.description}</p>
                </div>
                <Link
                  to={item.to}
                  className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                >
                  {item.cta}
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 5 Tabbed Step-by-Step Guides */}
      {filteredTabs.length > 0 && (
        <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-base font-bold text-slate-900">Hướng dẫn chi tiết từng quy trình</h3>

          <div role="tablist" aria-label="Quy trình sử dụng" className="flex flex-wrap gap-2">
            {filteredTabs.map((tab) => {
              const selected = activeTab.id === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setActiveTabId(tab.id)}
                  className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                    selected
                      ? "bg-indigo-600 text-white shadow-xs"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          <div
            role="tabpanel"
            className="mt-4 space-y-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="max-w-3xl text-sm leading-relaxed text-slate-700">{activeTab.summary}</p>
              <Link
                to={activeTab.targetRoute}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                {activeTab.targetLabel}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {activeTab.steps.map((step, idx) => (
                <div
                  key={step.title}
                  className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                >
                  <div className="flex items-center gap-2">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-xs font-bold text-indigo-700">
                      {idx + 1}
                    </span>
                    <h4 className="text-sm font-bold text-slate-900">{step.title}</h4>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-slate-600">{step.detail}</p>
                </div>
              ))}
            </div>

            <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
              <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <div>
                <strong>Mẹo nhỏ:</strong> {activeTab.tip}
              </div>
            </div>
          </div>
        </section>
      )}

      {/* KaTeX Cheatsheet */}
      {filteredCheatsheet.length > 0 && (
        <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold text-slate-900">
                Bảng tra cứu nhanh công thức Toán THPT
              </h3>
              <p className="text-xs text-slate-500">
                Bấm nút “Chép” để sao chép ngay vào bộ nhớ tạm và dán vào đề bài hoặc lời giải.
              </p>
            </div>
            <Link
              to="/latex"
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline"
            >
              Hoặc dùng Trợ lý ghép công thức tự động
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {filteredCheatsheet.map((item) => (
              <div
                key={item.id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/60 p-3.5"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-slate-800">{item.label}</span>
                    <button
                      type="button"
                      onClick={() => void handleCopyFormula(item.id, item.tex)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-700 hover:border-indigo-300 hover:text-indigo-700"
                    >
                      {copiedId === item.id ? (
                        <>
                          <Check className="h-3 w-3 text-emerald-600" />
                          Đã chép
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3" />
                          Chép
                        </>
                      )}
                    </button>
                  </div>

                  <div className="my-2 flex min-h-12 items-center justify-center rounded-lg border border-slate-200/80 bg-white px-2 py-2">
                    <MathText text={item.tex} className="text-sm" />
                  </div>
                </div>

                <div>
                  <code className="block truncate rounded bg-slate-200/60 px-2 py-1 text-[11px] text-slate-700">
                    {item.tex}
                  </code>
                  <p className="mt-1 text-[11px] text-slate-500">{item.note}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* FAQ Accordion */}
      {filteredFaqs.length > 0 && (
        <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-2">
            <HelpCircle className="h-5 w-5 text-indigo-600" />
            <h3 className="text-base font-bold text-slate-900">Câu hỏi thường gặp (Hỏi – Đáp)</h3>
          </div>

          <div className="divide-y divide-slate-200 rounded-xl border border-slate-200">
            {filteredFaqs.map((faq) => {
              const isOpen = Boolean(openFaqIds[faq.id]) || Boolean(normalizedQuery);
              return (
                <div key={faq.id} className="bg-white first:rounded-t-xl last:rounded-b-xl">
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => toggleFaq(faq.id)}
                    className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left text-sm font-semibold text-slate-900 hover:bg-slate-50"
                  >
                    <span>{faq.question}</span>
                    <ChevronDown
                      className={`h-4 w-4 shrink-0 text-slate-500 transition-transform ${
                        isOpen ? "rotate-180" : ""
                      }`}
                    />
                  </button>
                  {isOpen && (
                    <div className="border-t border-slate-100 bg-slate-50/70 px-4 py-3 text-sm leading-relaxed text-slate-600">
                      {faq.answer}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
