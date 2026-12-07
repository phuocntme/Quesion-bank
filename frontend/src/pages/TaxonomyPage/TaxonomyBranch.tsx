import { Edit2, FolderPlus, Trash2 } from "lucide-react";
import type { TaxonomyNode } from "../../api/types";
import { LEVEL_KIND_LABELS } from "../../utils/labels";

interface TaxonomyBranchProps {
  node: TaxonomyNode;
  depth: number;
  onAddChild: (parentId: string) => void;
  onEdit: (node: TaxonomyNode) => void;
  onDelete: (node: TaxonomyNode) => void;
}

export function TaxonomyBranch({
  node,
  depth,
  onAddChild,
  onEdit,
  onDelete,
}: TaxonomyBranchProps) {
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
