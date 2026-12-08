import {
  BookCopy,
  BookOpen,
  Download,
  FileText,
  FileUp,
  FolderTree,
  LogOut,
  Palette,
  ScanText,
  Sigma,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { useAccessStatus, useLogoutAccess } from "../../api/hooks";

const navItems = [
  { to: "/questions", label: "Kho câu hỏi", icon: BookOpen },
  { to: "/imports", label: "Import DOCX", icon: FileUp },
  { to: "/ocr", label: "OCR PDF / Ảnh", icon: ScanText },
  { to: "/taxonomy", label: "Cây phân loại", icon: FolderTree },
  { to: "/blueprints", label: "Khung đề & Ma trận", icon: SlidersHorizontal },
  { to: "/templates", label: "Template SymPy", icon: Sigma },
  { to: "/exams", label: "Đề thi", icon: FileText },
  { to: "/collections", label: "Tuyển tập", icon: BookCopy },
  { to: "/branding", label: "Thương hiệu", icon: Palette },
  { to: "/exports", label: "Xuất bản", icon: Download },
  { to: "/settings/ai", label: "Cấu hình AI", icon: Sparkles },
];

export function AppLayout() {
  const { data: access } = useAccessStatus();
  const logout = useLogoutAccess();

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="flex w-60 shrink-0 flex-col border-r border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-5 py-4">
          <h1 className="text-base font-bold text-slate-900">Ngân hàng đề THPT</h1>
          <p className="mt-0.5 text-xs text-slate-500">Chuẩn Công văn 7991</p>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-blue-50 text-blue-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        {access?.auth_required && access.authenticated && (
          <div className="border-t border-slate-200 p-3">
            <button
              type="button"
              onClick={() => logout.mutate()}
              className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-red-50 hover:text-red-700"
            >
              <LogOut className="h-4 w-4" />
              Khóa phiên truy cập
            </button>
          </div>
        )}
      </aside>

      <main className="min-w-0 flex-1 p-6">
        <Outlet />
      </main>
    </div>
  );
}
