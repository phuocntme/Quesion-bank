import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  RefreshCw,
  Terminal,
  XCircle,
} from "lucide-react";
import type { ToolchainStatus } from "../../api/types";

const TOOL_LABELS: Array<{ key: string; label: string }> = [
  { key: "xelatex", label: "xelatex" },
  { key: "dvisvgm", label: "dvisvgm" },
  { key: "pandoc", label: "pandoc" },
  { key: "rsvg_convert", label: "rsvg-convert" },
];

function isToolAvailable(toolchain: ToolchainStatus | undefined, key: string): boolean {
  if (toolchain?.tools && key in toolchain.tools) {
    return Boolean(toolchain.tools[key]?.available);
  }
  if (key === "xelatex") return Boolean(toolchain?.xelatex);
  if (key === "dvisvgm") return Boolean(toolchain?.dvisvgm);
  if (key === "pandoc") return Boolean(toolchain?.pandoc);
  if (key === "rsvg_convert") return Boolean(toolchain?.rsvg_convert);
  return false;
}

interface ToolchainStatusBarProps {
  toolchain: ToolchainStatus | undefined;
  isFetching: boolean;
  onRefresh: () => void;
}

export function ToolchainStatusBar({
  toolchain,
  isFetching,
  onRefresh,
}: ToolchainStatusBarProps) {
  const [showDetails, setShowDetails] = useState(false);

  const hasXelatex = isToolAvailable(toolchain, "xelatex");
  const hasPandoc = isToolAvailable(toolchain, "pandoc");
  const allCoreReady = Boolean(toolchain) && hasXelatex && hasPandoc;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          {!toolchain && isFetching ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 font-medium text-slate-600">
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              Đang kiểm tra hệ thống xuất bản...
            </span>
          ) : allCoreReady ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 font-semibold text-emerald-700 ring-1 ring-emerald-200/80">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Hệ thống xuất PDF / Word đã sẵn sàng
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 font-semibold text-amber-800 ring-1 ring-amber-200/80">
              <AlertTriangle className="h-3.5 w-3.5" />
              Một số công cụ xuất bản cần kiểm tra (bấm Chi tiết kỹ thuật hoặc Kiểm tra lại)
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onRefresh}
            disabled={isFetching}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
            Kiểm tra lại
          </button>
          <button
            type="button"
            aria-expanded={showDetails}
            onClick={() => setShowDetails((v) => !v)}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <Terminal className="h-3.5 w-3.5 text-slate-500" />
            Chi tiết kỹ thuật
            <ChevronDown
              className={`h-3.5 w-3.5 text-slate-500 transition-transform ${
                showDetails ? "rotate-180" : ""
              }`}
            />
          </button>
        </div>
      </div>

      {showDetails && (
        <div className="flex flex-wrap items-center gap-2.5 border-t border-slate-200 bg-slate-50/70 px-4 py-3 text-xs">
          <span className="font-semibold text-slate-700">Môi trường xử lý:</span>
          <span className="rounded bg-white px-2 py-0.5 font-mono text-slate-700 ring-1 ring-slate-200">
            {toolchain?.mode ?? "—"}
            {toolchain?.container ? ` (${toolchain.container})` : ""}
          </span>

          {TOOL_LABELS.map((t) => {
            const ok = isToolAvailable(toolchain, t.key);
            return (
              <span
                key={t.key}
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono font-medium ${
                  ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"
                }`}
              >
                {ok ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                {t.label}
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}
