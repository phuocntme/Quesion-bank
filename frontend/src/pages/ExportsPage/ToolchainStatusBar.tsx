import { CheckCircle2, RefreshCw, Terminal, XCircle } from "lucide-react";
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
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center gap-2.5 text-xs">
        <div className="flex items-center gap-1.5 font-semibold text-slate-800">
          <Terminal className="h-4 w-4 text-blue-600" />
          <span>Toolchain:</span>
          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-slate-700">
            {toolchain?.mode ?? "—"}
            {toolchain?.container ? ` (${toolchain.container})` : ""}
          </span>
        </div>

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

      <button
        type="button"
        onClick={onRefresh}
        disabled={isFetching}
        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
      >
        <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
        Kiểm tra lại
      </button>
    </div>
  );
}
