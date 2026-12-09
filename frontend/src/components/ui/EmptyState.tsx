import type { ReactNode } from "react";
import { HelpCircle } from "lucide-react";
import { Link } from "react-router-dom";

interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  showGuideLink?: boolean;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  showGuideLink = true,
  className = "",
}: EmptyStateProps) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center ${className}`}
    >
      {icon && (
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-500">
          {icon}
        </div>
      )}
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="mt-1.5 max-w-lg text-sm text-slate-600">{description}</p>

      {(action || showGuideLink) && (
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5">
          {action}
          {showGuideLink && (
            <Link
              to="/guide"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
            >
              <HelpCircle className="h-4 w-4 text-indigo-600" />
              Xem hướng dẫn sử dụng
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
