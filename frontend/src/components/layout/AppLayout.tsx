import { Suspense, useState } from "react";
import {
  BookCopy,
  BookOpen,
  Download,
  FileText,
  FileUp,
  FolderTree,
  HelpCircle,
  Home,
  LogOut,
  Menu,
  Palette,
  Plus,
  Sigma,
  SlidersHorizontal,
  Sparkles,
  Wand2,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  useAccessStatus,
  useAiStatus,
  useLogoutAccess,
  useOcrHealth,
} from "../../api/hooks";

interface NavItem {
  to: string;
  label: string;
  icon: typeof BookOpen;
  end?: boolean;
}

interface NavGroup {
  title: string;
  items: NavItem[];
}

const navGroups: NavGroup[] = [
  {
    title: "Bắt đầu",
    items: [
      { to: "/", label: "Tổng quan", icon: Home, end: true },
      { to: "/guide", label: "Hướng dẫn sử dụng", icon: HelpCircle },
      { to: "/latex", label: "Trợ lý viết LaTeX", icon: Sigma },
    ],
  },
  {
    title: "Ngân hàng câu hỏi",
    items: [
      { to: "/questions", label: "Kho câu hỏi", icon: BookOpen },
      { to: "/import", label: "Nhập tài liệu", icon: FileUp },
      { to: "/taxonomy", label: "Quản lý thư mục", icon: FolderTree },
    ],
  },
  {
    title: "Soạn & Xuất đề thi",
    items: [
      { to: "/exams", label: "Đề thi & Trộn mã đề", icon: FileText },
      { to: "/blueprints", label: "Khung đề & Ma trận", icon: SlidersHorizontal },
      { to: "/collections", label: "Tuyển tập đề", icon: BookCopy },
      { to: "/exports", label: "Xuất PDF / Word", icon: Download },
    ],
  },
  {
    title: "Nâng cao & Cài đặt",
    items: [
      { to: "/templates", label: "Mẫu câu tự sinh", icon: Wand2 },
      { to: "/branding", label: "Giao diện & Tiêu đề", icon: Palette },
      { to: "/settings/ai", label: "Trợ lý AI (tùy chọn)", icon: Sparkles },
    ],
  },
];

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { data: access } = useAccessStatus();
  const { data: ocrHealth } = useOcrHealth();
  const { data: aiStatus } = useAiStatus();
  const logout = useLogoutAccess();

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
        <Link
          to="/"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2.5"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-xs">
            <Sigma className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-sm font-bold text-slate-900">Ngân hàng đề THPT</h1>
            <p className="text-[11px] font-medium text-slate-500">Chuẩn Công văn 7991</p>
          </div>
        </Link>

        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          aria-label="Đóng menu"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {navGroups.map((group) => (
          <div key={group.title}>
            <div className="mb-1.5 px-3 text-[11px] font-bold tracking-wider text-slate-400 uppercase">
              {group.title}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition-all ${
                        isActive
                          ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200/80"
                          : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900"
                      }`
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {access?.auth_required && access.authenticated && (
        <div className="border-t border-slate-200 p-3">
          <button
            type="button"
            onClick={() => logout.mutate()}
            className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-slate-600 hover:bg-red-50 hover:text-red-700"
          >
            <LogOut className="h-4 w-4" />
            Khóa phiên truy cập
          </button>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/45 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 h-full w-72 max-w-[85vw] border-r border-slate-200 bg-white shadow-2xl">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Mở menu điều hướng"
              className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-2 text-slate-700 hover:bg-slate-50 lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>

            <div className="hidden items-center gap-2 text-xs sm:flex">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium ${
                  ocrHealth?.available
                    ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/70"
                    : "bg-slate-100 text-slate-600"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    ocrHealth?.available ? "bg-emerald-500" : "bg-slate-400"
                  }`}
                />
                {ocrHealth?.available ? "OCR sẵn sàng" : "OCR ngoại tuyến"}
              </span>

              <Link
                to="/settings/ai"
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium transition-colors ${
                  aiStatus?.enabled
                    ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200/70 hover:bg-indigo-100"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                <Sparkles className="h-3 w-3" />
                {aiStatus?.enabled ? "AI đang bật" : "AI đang tắt (chạy offline)"}
              </Link>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Link
              to="/guide"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <HelpCircle className="h-3.5 w-3.5 text-indigo-600" />
              <span className="hidden sm:inline">Hướng dẫn</span>
            </Link>
            <Link
              to="/latex"
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
            >
              <Sigma className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Trợ lý LaTeX</span>
            </Link>
            <Link
              to="/questions/new"
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-indigo-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Soạn câu hỏi
            </Link>
          </div>
        </header>

        <main className="min-w-0 flex-1 p-4 sm:p-6">
          <Suspense
            fallback={
              <div className="flex min-h-[40vh] items-center justify-center p-8 text-sm font-medium text-slate-500">
                Đang tải trang...
              </div>
            }
          >
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  );
}
