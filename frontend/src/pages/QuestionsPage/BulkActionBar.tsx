import { useMemo, useState } from "react";
import { Archive, CheckCircle2, FileEdit, FolderInput, Loader2, Trash2, X } from "lucide-react";
import type { TaxonomyNode } from "../../api/types";
import { flattenTaxonomyTree } from "../../utils/labels";

interface BulkActionBarProps {
  selectedCount: number;
  tree: TaxonomyNode[];
  busy: boolean;
  onClearSelection: () => void;
  onBulkPublish: () => void;
  onBulkArchive: () => void;
  onBulkDraft: () => void;
  onBulkMoveToFolder: (folderId: string | null) => void;
  onBulkDelete: () => void;
}

export function BulkActionBar({
  selectedCount,
  tree,
  busy,
  onClearSelection,
  onBulkPublish,
  onBulkArchive,
  onBulkDraft,
  onBulkMoveToFolder,
  onBulkDelete,
}: BulkActionBarProps) {
  const flatFolders = useMemo(() => flattenTaxonomyTree(tree), [tree]);
  const [targetFolderId, setTargetFolderId] = useState("");

  if (selectedCount <= 0) return null;

  return (
    <div className="sticky top-16 z-20 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50/95 px-4 py-2.5 shadow-sm backdrop-blur-xs">
      <div className="flex items-center gap-2">
        <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-xs font-bold text-white">
          Đã chọn {selectedCount} câu hỏi
        </span>
        <button
          type="button"
          onClick={onClearSelection}
          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
        >
          <X className="h-3.5 w-3.5" />
          Bỏ chọn
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={busy}
          onClick={onBulkPublish}
          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
          Xuất bản
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={onBulkArchive}
          className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
        >
          <Archive className="h-3.5 w-3.5" />
          Lưu trữ
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={onBulkDraft}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <FileEdit className="h-3.5 w-3.5" />
          Về nháp
        </button>

        <div className="flex items-center gap-1 rounded-lg border border-slate-300 bg-white p-0.5">
          <select
            aria-label="Chọn thư mục đích để chuyển"
            value={targetFolderId}
            onChange={(e) => setTargetFolderId(e.target.value)}
            className="max-w-[170px] rounded px-2 py-1 text-xs text-slate-700 focus:outline-none"
          >
            <option value="">(Gỡ khỏi thư mục)</option>
            {flatFolders.map((f) => (
              <option key={f.id} value={f.id}>
                {f.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={() => onBulkMoveToFolder(targetFolderId || null)}
            className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <FolderInput className="h-3.5 w-3.5" />
            Chuyển thư mục
          </button>
        </div>

        <button
          type="button"
          disabled={busy}
          onClick={onBulkDelete}
          className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
        >
          <Trash2 className="h-3.5 w-3.5" />
          Xóa vĩnh viễn
        </button>
      </div>
    </div>
  );
}
