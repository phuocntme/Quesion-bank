import { useMemo, useState } from "react";
import { Edit2, FolderPlus, Plus, Trash2 } from "lucide-react";
import {
  useCreateTaxonomy,
  useDeleteTaxonomy,
  useTaxonomyTree,
  useUpdateTaxonomy,
} from "../api/hooks";
import type { TaxonomyNode } from "../api/types";
import { flattenTaxonomyTree, LEVEL_KIND_LABELS } from "../utils/labels";

interface NodeFormState {
  mode: "create" | "edit";
  id?: string;
  parent_id: string | null;
  name: string;
  code: string;
  level_kind: string;
  sort_order: number;
}

function TaxonomyBranch({
  node,
  depth,
  onAddChild,
  onEdit,
  onDelete,
}: {
  node: TaxonomyNode;
  depth: number;
  onAddChild: (parentId: string) => void;
  onEdit: (node: TaxonomyNode) => void;
  onDelete: (node: TaxonomyNode) => void;
}) {
  return (
    <div>
      <div
        className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm hover:bg-slate-50"
        style={{ marginLeft: `${depth * 24}px` }}
      >
        <div className="flex items-center gap-2">
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
            {LEVEL_KIND_LABELS[node.level_kind] || node.level_kind}
          </span>
          <span className="font-medium text-slate-900">{node.name}</span>
          {node.code && <span className="text-xs text-slate-400">({node.code})</span>}
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onAddChild(node.id)}
            className="rounded p-1.5 text-slate-500 hover:bg-blue-50 hover:text-blue-700"
            title="Thêm nhánh con"
          >
            <FolderPlus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => onEdit(node)}
            className="rounded p-1.5 text-slate-500 hover:bg-amber-50 hover:text-amber-700"
            title="Sửa nút"
          >
            <Edit2 className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => onDelete(node)}
            className="rounded p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-700"
            title="Xóa nút"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {node.children.length > 0 && (
        <div className="mt-1.5 space-y-1.5">
          {node.children.map((child) => (
            <TaxonomyBranch
              key={child.id}
              node={child}
              depth={depth + 1}
              onAddChild={onAddChild}
              onEdit={onEdit}
              onDelete={onDelete}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export function TaxonomyPage() {
  const { data: tree = [], isLoading } = useTaxonomyTree();
  const createNode = useCreateTaxonomy();
  const updateNode = useUpdateTaxonomy();
  const deleteNode = useDeleteTaxonomy();
  const [form, setForm] = useState<NodeFormState | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const flatNodes = useMemo(() => flattenTaxonomyTree(tree), [tree]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    setErrorMsg(null);
    try {
      if (form.mode === "create") {
        await createNode.mutateAsync({
          parent_id: form.parent_id,
          name: form.name,
          code: form.code || null,
          level_kind: form.level_kind,
          sort_order: form.sort_order,
        });
      } else if (form.id) {
        await updateNode.mutateAsync({
          id: form.id,
          parent_id: form.parent_id,
          update_parent: true,
          name: form.name,
          code: form.code || null,
          level_kind: form.level_kind,
          sort_order: form.sort_order,
        });
      }
      setForm(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể lưu nút phân loại.");
    }
  }

  async function handleDelete(node: TaxonomyNode) {
    setErrorMsg(null);
    try {
      await deleteNode.mutateAsync({ id: node.id, cascade: false });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "";
      if (msg.includes("nhánh con") || msg.includes("409")) {
        if (window.confirm(`"${node.name}" đang có nhánh con. Bạn có muốn xóa toàn bộ nhánh con không?`)) {
          await deleteNode.mutateAsync({ id: node.id, cascade: true });
        }
      } else {
        setErrorMsg(msg || "Xóa thất bại.");
      }
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Cây phân loại tự quản lý</h2>
          <p className="text-sm text-slate-500">
            Tự do tạo Khối / Môn / Chương / Bài / Dạng toán vô cấp theo giáo trình của bạn.
          </p>
        </div>
        <button
          type="button"
          onClick={() =>
            setForm({
              mode: "create",
              parent_id: null,
              name: "",
              code: "",
              level_kind: "chapter",
              sort_order: 0,
            })
          }
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          Thêm nút gốc
        </button>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {form && (
        <form
          onSubmit={handleSave}
          className="space-y-4 rounded-xl border border-blue-200 bg-white p-5 shadow-xs"
        >
          <h3 className="font-semibold text-slate-900">
            {form.mode === "create" ? "Thêm nút phân loại mới" : "Chỉnh sửa nút phân loại"}
          </h3>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Tên nút *</label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="VD: Chương I. Ứng dụng đạo hàm"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Loại cấp</label>
              <select
                value={form.level_kind}
                onChange={(e) => setForm({ ...form, level_kind: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {Object.entries(LEVEL_KIND_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Nút cha</label>
              <select
                value={form.parent_id ?? ""}
                onChange={(e) => setForm({ ...form, parent_id: e.target.value || null })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">(Nút gốc)</option>
                {flatNodes
                  .filter((n) => n.id !== form.id)
                  .map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.label}
                    </option>
                  ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Mã / Thứ tự</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={form.code}
                  onChange={(e) => setForm({ ...form, code: e.target.value })}
                  placeholder="Mã (tùy chọn)"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="number"
                  value={form.sort_order}
                  onChange={(e) => setForm({ ...form, sort_order: Number(e.target.value) })}
                  className="w-24 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setForm(null)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={createNode.isPending || updateNode.isPending}
              className="rounded-lg bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
            >
              Lưu
            </button>
          </div>
        </form>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Đang tải cây phân loại...
        </div>
      ) : tree.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          Chưa có nút phân loại nào. Hệ thống không tạo sẵn cây sách giáo khoa — hãy bấm{" "}
          <strong>Thêm nút gốc</strong> để tự thiết lập cấu trúc của bạn.
        </div>
      ) : (
        <div className="space-y-2">
          {tree.map((root) => (
            <TaxonomyBranch
              key={root.id}
              node={root}
              depth={0}
              onAddChild={(parentId) =>
                setForm({
                  mode: "create",
                  parent_id: parentId,
                  name: "",
                  code: "",
                  level_kind: "lesson",
                  sort_order: 0,
                })
              }
              onEdit={(n) =>
                setForm({
                  mode: "edit",
                  id: n.id,
                  parent_id: n.parent_id,
                  name: n.name,
                  code: n.code ?? "",
                  level_kind: n.level_kind,
                  sort_order: n.sort_order,
                })
              }
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}
    </div>
  );
}
