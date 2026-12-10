import { useMemo, useState } from "react";
import { FolderPlus, Loader2, X } from "lucide-react";
import { useCreateTaxonomy } from "../../api/hooks";
import type { TaxonomyNode } from "../../api/types";
import { flattenTaxonomyTree } from "../../utils/labels";

interface QuickFolderSelectorProps {
  value: string;
  onChange: (folderId: string) => void;
  tree: TaxonomyNode[];
  emptyLabel?: string;
  allowCreate?: boolean;
  compact?: boolean;
  label?: string;
}

export function QuickFolderSelector({
  value,
  onChange,
  tree,
  emptyLabel = "Chưa phân thư mục",
  allowCreate = true,
  compact = false,
  label,
}: QuickFolderSelectorProps) {
  const flatFolders = useMemo(() => flattenTaxonomyTree(tree), [tree]);
  const createTaxonomy = useCreateTaxonomy();

  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState("");
  const [parentId, setParentId] = useState<string>(value || "");
  const [errMsg, setErrMsg] = useState<string | null>(null);

  function openCreate() {
    setParentId(value || "");
    setNewName("");
    setErrMsg(null);
    setCreating(true);
  }

  async function handleCreateSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = newName.trim();
    if (!trimmed) return;
    setErrMsg(null);
    try {
      const created = await createTaxonomy.mutateAsync({
        parent_id: parentId || null,
        name: trimmed,
        level_kind: parentId ? "topic" : "chapter",
        sort_order: 0,
      });
      onChange(created.id);
      setCreating(false);
      setNewName("");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Không thể tạo thư mục.");
    }
  }

  return (
    <div className="relative inline-flex flex-wrap items-center gap-1.5">
      {label && <span className="text-xs font-medium text-slate-600">{label}</span>}
      <select
        aria-label={label ?? "Thư mục lưu"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`rounded-lg border border-slate-300 bg-white text-slate-800 ${
          compact ? "max-w-[200px] px-2 py-1 text-xs" : "max-w-[240px] px-2.5 py-1.5 text-xs"
        }`}
      >
        <option value="">{emptyLabel}</option>
        {flatFolders.map((f) => (
          <option key={f.id} value={f.id}>
            {f.label} ({f.total_question_count})
          </option>
        ))}
      </select>

      {allowCreate && (
        <button
          type="button"
          onClick={() => (creating ? setCreating(false) : openCreate())}
          title="Tạo thư mục mới ngay tại đây"
          className={`inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 font-semibold text-indigo-700 hover:bg-indigo-100 ${
            compact ? "px-2 py-1 text-[11px]" : "px-2.5 py-1.5 text-xs"
          }`}
        >
          <FolderPlus className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Thư mục mới</span>
        </button>
      )}

      {creating && (
        <div className="absolute top-full right-0 z-40 mt-1.5 w-72 rounded-xl border border-slate-200 bg-white p-3 shadow-lg">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-bold text-slate-800">Tạo thư mục mới</span>
            <button
              type="button"
              onClick={() => setCreating(false)}
              className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <form onSubmit={(e) => void handleCreateSubmit(e)} className="space-y-2">
            <div>
              <label className="mb-0.5 block text-[11px] font-medium text-slate-600">
                Tên thư mục *
              </label>
              <input
                type="text"
                autoFocus
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="VD: Đề thi thử Sở 2026"
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="mb-0.5 block text-[11px] font-medium text-slate-600">
                Nằm trong thư mục cha
              </label>
              <select
                value={parentId}
                onChange={(e) => setParentId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
              >
                <option value="">(Thư mục gốc)</option>
                {flatFolders.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.label}
                  </option>
                ))}
              </select>
            </div>
            {errMsg && <p className="text-[11px] text-rose-600">{errMsg}</p>}
            <div className="flex justify-end gap-1.5 pt-1">
              <button
                type="button"
                onClick={() => setCreating(false)}
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={createTaxonomy.isPending || !newName.trim()}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1 text-[11px] font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {createTaxonomy.isPending && <Loader2 className="h-3 w-3 animate-spin" />}
                Tạo & Chọn
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
