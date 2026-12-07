import { History, RotateCcw } from "lucide-react";
import type { QuestionVersion } from "../../api/types";

interface VersionHistoryPanelProps {
  versions: QuestionVersion[];
  isRestoring: boolean;
  onRestore: (versionId: string) => void;
}

export function VersionHistoryPanel({
  versions,
  isRestoring,
  onRestore,
}: VersionHistoryPanelProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="mb-3 flex items-center gap-2">
        <History className="h-4 w-4 text-slate-600" />
        <h3 className="text-sm font-bold tracking-wide text-slate-700 uppercase">
          Lịch sử phiên bản ({versions.length})
        </h3>
      </div>
      {versions.length === 0 ? (
        <p className="text-xs text-slate-500">Chưa có lịch sử phiên bản.</p>
      ) : (
        <div className="space-y-2">
          {versions.map((ver) => (
            <div
              key={ver.id}
              className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
            >
              <div>
                <span className="font-bold text-slate-900">v{ver.version_number}</span>
                {ver.change_note && <span className="ml-2 text-slate-600">{ver.change_note}</span>}
                <div className="text-[11px] text-slate-400">
                  {new Date(ver.created_at).toLocaleString("vi-VN")}
                </div>
              </div>
              <button
                type="button"
                onClick={() => onRestore(ver.id)}
                disabled={isRestoring}
                className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
              >
                <RotateCcw className="h-3 w-3" />
                Khôi phục
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
