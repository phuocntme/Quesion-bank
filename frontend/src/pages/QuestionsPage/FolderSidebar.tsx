import { useMemo, useState } from "react";
import {
  Archive,
  ChevronDown,
  ChevronRight,
  Folder,
  FolderOpen,
  FolderPlus,
  Inbox,
  Layers,
  Pencil,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import { useCreateTaxonomy, useDeleteTaxonomy, useUpdateTaxonomy } from "../../api/hooks";
import type { TaxonomyNode, TaxonomyStats } from "../../api/types";
import { flattenTaxonomyTree } from "../../utils/labels";

export type FolderView =
  | { kind: "all" }
  | { kind: "unassigned" }
  | { kind: "archived" }
  | { kind: "folder"; folderId: string };

interface FolderSidebarProps {
  tree: TaxonomyNode[];
  stats?: TaxonomyStats;
  activeView: FolderView;
  onSelectView: (view: FolderView) => void;
  onNotify?: (msg: string) => void;
  onError?: (msg: string) => void;
}

interface InlineFolderForm {
  mode: "create" | "edit";
  id?: string;
  name: string;
  parentId: string;
}

export function FolderSidebar({
  tree,
  stats,
  activeView,
  onSelectView,
  onNotify,
  onError,
}: FolderSidebarProps) {
  const createNode = useCreateTaxonomy();
  const updateNode = useUpdateTaxonomy();
  const deleteNode = useDeleteTaxonomy();

  const flatNodes = useMemo(() => flattenTaxonomyTree(tree), [tree]);
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set());
  const [form, setForm] = useState<InlineFolderForm | null>(null);

  function toggleExpand(id: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function handleSaveForm(e: React.FormEvent) {
    e.preventDefault();
    if (!form || !form.name.trim()) return;
    onError?.("");
    try {
      if (form.mode === "create") {
        const created = await createNode.mutateAsync({
          parent_id: form.parentId || null,
          name: form.name.trim(),
          level_kind: form.parentId ? "topic" : "chapter",
          sort_order: 0,
        });
        if (form.parentId) {
          setExpanded((prev) => new Set([...prev, form.parentId]));
        }
        onSelectView({ kind: "folder", folderId: created.id });
        onNotify?.(`Đã tạo thư mục "${created.name}".`);
      } else if (form.id) {
        const updated = await updateNode.mutateAsync({
          id: form.id,
          parent_id: form.parentId || null,
          update_parent: true,
          name: form.name.trim(),
        });
        onNotify?.(`Đã cập nhật thư mục "${updated.name}".`);
      }
      setForm(null);
    } catch (err) {
      onError?.(err instanceof Error ? err.message : "Không thể lưu thư mục.");
    }
  }

  async function handleDeleteFolder(node: TaxonomyNode) {
    const confirmMsg =
      `Xóa thư mục "${node.name}"?\n` +
      `Lưu ý: Các câu hỏi bên trong sẽ KHÔNG bị mất mà chuyển về mục "Chưa phân thư mục".`;
    if (!window.confirm(confirmMsg)) return;
    onError?.("");
    try {
      await deleteNode.mutateAsync({ id: node.id, cascade: false });
      if (activeView.kind === "folder" && activeView.folderId === node.id) {
        onSelectView({ kind: "all" });
      }
      onNotify?.(`Đã xóa thư mục "${node.name}".`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "";
      if (msg.includes("nhánh con") || msg.includes("409")) {
        const cascadeConfirm = window.confirm(
          `Thư mục "${node.name}" đang chứa thư mục con.\nXóa toàn bộ thư mục con? (Câu hỏi bên trong vẫn được giữ lại và chuyển về "Chưa phân thư mục").`,
        );
        if (!cascadeConfirm) return;
        try {
          await deleteNode.mutateAsync({ id: node.id, cascade: true });
          if (activeView.kind === "folder" && activeView.folderId === node.id) {
            onSelectView({ kind: "all" });
          }
          onNotify?.(`Đã xóa thư mục "${node.name}" và các thư mục con.`);
        } catch (err2) {
          onError?.(err2 instanceof Error ? err2.message : "Xóa thư mục thất bại.");
        }
      } else {
        onError?.(msg || "Xóa thư mục thất bại.");
      }
    }
  }

  function renderNode(node: TaxonomyNode, depth = 0) {
    const hasChildren = (node.children?.length ?? 0) > 0;
    const isExpanded = expanded.has(node.id);
    const isActive = activeView.kind === "folder" && activeView.folderId === node.id;
    const count = node.total_question_count ?? 0;

    return (
      <div key={node.id}>
        <div
          className={`group flex items-center justify-between gap-1 rounded-lg px-2 py-1.5 text-xs transition-colors ${
            isActive
              ? "bg-indigo-50 font-semibold text-indigo-800 ring-1 ring-indigo-200"
              : "text-slate-700 hover:bg-slate-100"
          }`}
          style={{ paddingLeft: `${8 + depth * 14}px` }}
        >
          <div className="flex min-w-0 flex-1 items-center gap-1">
            {hasChildren ? (
              <button
                type="button"
                aria-label={isExpanded ? "Thu gọn thư mục" : "Mở rộng thư mục"}
                onClick={(e) => {
                  e.stopPropagation();
                  toggleExpand(node.id);
                }}
                className="rounded p-0.5 text-slate-400 hover:bg-slate-200/70 hover:text-slate-700"
              >
                {isExpanded ? (
                  <ChevronDown className="h-3.5 w-3.5" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5" />
                )}
              </button>
            ) : (
              <span className="inline-block w-4 shrink-0" />
            )}

            <button
              type="button"
              onClick={() => onSelectView({ kind: "folder", folderId: node.id })}
              className="flex min-w-0 flex-1 items-center gap-1.5 text-left"
            >
              {isActive ? (
                <FolderOpen className="h-3.5 w-3.5 shrink-0 text-indigo-600" />
              ) : (
                <Folder className="h-3.5 w-3.5 shrink-0 text-amber-500" />
              )}
              <span className="truncate" title={node.name}>
                {node.name}
              </span>
            </button>
          </div>

          <div className="flex shrink-0 items-center gap-0.5">
            <div
              className={`items-center gap-0.5 ${
                isActive ? "flex" : "hidden group-hover:flex"
              }`}
            >
              <button
                type="button"
                title="Thêm thư mục con"
                onClick={(e) => {
                  e.stopPropagation();
                  setForm({ mode: "create", name: "", parentId: node.id });
                }}
                className="rounded p-1 text-slate-500 hover:bg-white hover:text-indigo-600"
              >
                <Plus className="h-3 w-3" />
              </button>
              <button
                type="button"
                title="Đổi tên / Di chuyển thư mục"
                onClick={(e) => {
                  e.stopPropagation();
                  setForm({
                    mode: "edit",
                    id: node.id,
                    name: node.name,
                    parentId: node.parent_id ?? "",
                  });
                }}
                className="rounded p-1 text-slate-500 hover:bg-white hover:text-slate-800"
              >
                <Pencil className="h-3 w-3" />
              </button>
              <button
                type="button"
                title="Xóa thư mục"
                onClick={(e) => {
                  e.stopPropagation();
                  void handleDeleteFolder(node);
                }}
                className="rounded p-1 text-slate-500 hover:bg-white hover:text-rose-600"
              >
                <Trash2 className="h-3 w-3" />
              </button>
            </div>

            <span
              className={`ml-1 rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                isActive ? "bg-indigo-100 text-indigo-700" : "bg-slate-100 text-slate-500"
              }`}
            >
              {count}
            </span>
          </div>
        </div>

        {hasChildren && isExpanded && (
          <div className="mt-0.5 space-y-0.5">
            {node.children.map((ch) => renderNode(ch, depth + 1))}
          </div>
        )}
      </div>
    );
  }

  return (
    <aside className="rounded-xl border border-slate-200 bg-white p-3 shadow-2xs">
      <div className="mb-2.5 flex items-center justify-between border-b border-slate-100 pb-2">
        <span className="text-xs font-bold tracking-wide text-slate-700 uppercase">
          Thư mục kho đề
        </span>
        <button
          type="button"
          onClick={() =>
            setForm({
              mode: "create",
              name: "",
              parentId: activeView.kind === "folder" ? activeView.folderId : "",
            })
          }
          className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
        >
          <FolderPlus className="h-3.5 w-3.5" />
          Tạo thư mục
        </button>
      </div>

      {form && (
        <form
          onSubmit={(e) => void handleSaveForm(e)}
          className="mb-3 space-y-2 rounded-lg border border-indigo-200 bg-indigo-50/50 p-2.5"
        >
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-indigo-900">
              {form.mode === "create" ? "Thư mục mới" : "Sửa thư mục"}
            </span>
            <button
              type="button"
              onClick={() => setForm(null)}
              className="rounded p-0.5 text-slate-500 hover:bg-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <input
            type="text"
            required
            autoFocus
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="Tên thư mục..."
            className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs"
          />
          <select
            value={form.parentId}
            onChange={(e) => setForm({ ...form, parentId: e.target.value })}
            className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs"
          >
            <option value="">(Thư mục gốc)</option>
            {flatNodes
              .filter((n) => n.id !== form.id)
              .map((n) => (
                <option key={n.id} value={n.id}>
                  {n.label}
                </option>
              ))}
          </select>
          <div className="flex justify-end gap-1.5">
            <button
              type="button"
              onClick={() => setForm(null)}
              className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] text-slate-600 hover:bg-slate-50"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={createNode.isPending || updateNode.isPending}
              className="rounded bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              Lưu
            </button>
          </div>
        </form>
      )}

      {/* Smart Views */}
      <div className="space-y-0.5">
        <button
          type="button"
          onClick={() => onSelectView({ kind: "all" })}
          className={`flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
            activeView.kind === "all"
              ? "bg-indigo-50 font-semibold text-indigo-800 ring-1 ring-indigo-200"
              : "text-slate-700 hover:bg-slate-100"
          }`}
        >
          <span className="flex items-center gap-2">
            <Layers className="h-3.5 w-3.5 text-indigo-600" />
            Tất cả câu hỏi
          </span>
          <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
            {stats?.total_questions ?? 0}
          </span>
        </button>

        <button
          type="button"
          onClick={() => onSelectView({ kind: "unassigned" })}
          className={`flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
            activeView.kind === "unassigned"
              ? "bg-indigo-50 font-semibold text-indigo-800 ring-1 ring-indigo-200"
              : "text-slate-700 hover:bg-slate-100"
          }`}
        >
          <span className="flex items-center gap-2">
            <Inbox className="h-3.5 w-3.5 text-slate-500" />
            Chưa phân thư mục
          </span>
          <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
            {stats?.unassigned_questions ?? 0}
          </span>
        </button>

        <button
          type="button"
          onClick={() => onSelectView({ kind: "archived" })}
          className={`flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
            activeView.kind === "archived"
              ? "bg-indigo-50 font-semibold text-indigo-800 ring-1 ring-indigo-200"
              : "text-slate-700 hover:bg-slate-100"
          }`}
        >
          <span className="flex items-center gap-2">
            <Archive className="h-3.5 w-3.5 text-slate-500" />
            Kho lưu trữ
          </span>
          <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
            {stats?.archived_questions ?? 0}
          </span>
        </button>
      </div>

      {/* User Folders Tree */}
      <div className="mt-3 border-t border-slate-100 pt-2.5">
        <div className="mb-1.5 px-1 text-[11px] font-semibold text-slate-400 uppercase">
          Thư mục của bạn
        </div>
        {tree.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-200 px-3 py-4 text-center text-[11px] text-slate-400">
            Chưa có thư mục nào. Nhấn <strong>Tạo thư mục</strong> để phân loại câu hỏi.
          </div>
        ) : (
          <div className="space-y-0.5">{tree.map((node) => renderNode(node, 0))}</div>
        )}
      </div>
    </aside>
  );
}
