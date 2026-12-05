import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import type { VariationPoint, VariationTableSpec } from "../../api/types";
import { VariationTableView } from "./VariationTableView";

interface VariationTableBuilderProps {
  initialSpec?: VariationTableSpec;
  onChange?: (spec: VariationTableSpec) => void;
  onSave: (spec: VariationTableSpec) => void;
  onCancel?: () => void;
}

const PRESETS: Record<string, { label: string; spec: VariationTableSpec }> = {
  cubic: {
    label: "Hàm bậc 3",
    spec: {
      x_label: "x",
      deriv_label: "f'(x)",
      func_label: "f(x)",
      show_deriv_row: true,
      title: "",
      points: [
        { x: "-\\infty", deriv_mark: "", y_pos: "bot", y_text: "-\\infty" },
        { x: "-1", deriv_mark: "0", y_pos: "top", y_text: "3" },
        { x: "1", deriv_mark: "0", y_pos: "bot", y_text: "-1" },
        { x: "+\\infty", deriv_mark: "", y_pos: "top", y_text: "+\\infty" },
      ],
      interval_signs: ["+", "-", "+"],
    },
  },
  rational: {
    label: "Hàm phân thức (có ||)",
    spec: {
      x_label: "x",
      deriv_label: "y'",
      func_label: "y",
      show_deriv_row: true,
      title: "",
      points: [
        { x: "-\\infty", deriv_mark: "", y_pos: "mid", y_text: "2" },
        {
          x: "1",
          deriv_mark: "d",
          y_pos: "d_both",
          y_text: "",
          y_left: "-\\infty",
          y_left_pos: "bot",
          y_right: "+\\infty",
          y_right_pos: "top",
        },
        { x: "+\\infty", deriv_mark: "", y_pos: "mid", y_text: "2" },
      ],
      interval_signs: ["-", "-"],
    },
  },
  quartic: {
    label: "Hàm bậc 4",
    spec: {
      x_label: "x",
      deriv_label: "f'(x)",
      func_label: "f(x)",
      show_deriv_row: true,
      title: "",
      points: [
        { x: "-\\infty", deriv_mark: "", y_pos: "top", y_text: "+\\infty" },
        { x: "-1", deriv_mark: "0", y_pos: "bot", y_text: "1" },
        { x: "0", deriv_mark: "0", y_pos: "top", y_text: "2" },
        { x: "1", deriv_mark: "0", y_pos: "bot", y_text: "1" },
        { x: "+\\infty", deriv_mark: "", y_pos: "top", y_text: "+\\infty" },
      ],
      interval_signs: ["-", "+", "-", "+"],
    },
  },
};

function cloneSpec(spec: VariationTableSpec): VariationTableSpec {
  return {
    ...spec,
    points: spec.points.map((p) => ({ ...p })),
    interval_signs: [...spec.interval_signs],
    interval_arrows: spec.interval_arrows ? [...spec.interval_arrows] : null,
  };
}

export function VariationTableBuilder({
  initialSpec,
  onChange,
  onSave,
  onCancel,
}: VariationTableBuilderProps) {
  const [spec, setSpec] = useState<VariationTableSpec>(() =>
    cloneSpec(initialSpec ?? PRESETS.cubic.spec),
  );

  function updateSpec(next: VariationTableSpec) {
    setSpec(next);
    onChange?.(next);
  }

  function updatePoint(idx: number, patch: Partial<VariationPoint>) {
    const points = spec.points.map((p, i) => (i === idx ? { ...p, ...patch } : p));
    updateSpec({ ...spec, points });
  }

  function addPoint() {
    const insertIdx = Math.max(1, spec.points.length - 1);
    const nextPoints = [...spec.points];
    nextPoints.splice(insertIdx, 0, {
      x: "0",
      deriv_mark: "0",
      y_pos: "mid",
      y_text: "0",
    });
    const nextSigns = [...spec.interval_signs];
    nextSigns.splice(Math.max(0, insertIdx - 1), 0, "+");
    updateSpec({
      ...spec,
      points: nextPoints,
      interval_signs: nextSigns.slice(0, nextPoints.length - 1),
    });
  }

  function removePoint(idx: number) {
    if (spec.points.length <= 2) return;
    const nextPoints = spec.points.filter((_, i) => i !== idx);
    const signRemoveIdx = Math.min(idx, spec.interval_signs.length - 1);
    const nextSigns = spec.interval_signs.filter((_, i) => i !== signRemoveIdx);
    updateSpec({
      ...spec,
      points: nextPoints,
      interval_signs: nextSigns.slice(0, nextPoints.length - 1),
    });
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(PRESETS).map(([key, preset]) => (
            <button
              key={key}
              type="button"
              onClick={() => updateSpec(cloneSpec(preset.spec))}
              className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
            >
              {preset.label}
            </button>
          ))}
        </div>

        <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={spec.show_deriv_row}
            onChange={(e) => updateSpec({ ...spec, show_deriv_row: e.target.checked })}
          />
          Hiển thị dòng đạo hàm
        </label>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-4">
        <input
          type="text"
          value={spec.title ?? ""}
          onChange={(e) => updateSpec({ ...spec, title: e.target.value })}
          placeholder="Tiêu đề (tùy chọn)"
          className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs sm:col-span-2"
        />
        <input
          type="text"
          value={spec.x_label}
          onChange={(e) => updateSpec({ ...spec, x_label: e.target.value })}
          placeholder="Nhãn x"
          className="rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
        />
        <div className="flex gap-1.5">
          <input
            type="text"
            value={spec.deriv_label}
            onChange={(e) => updateSpec({ ...spec, deriv_label: e.target.value })}
            placeholder="f'(x)"
            className="w-1/2 rounded-lg border border-slate-300 px-2 py-1.5 font-mono text-xs"
          />
          <input
            type="text"
            value={spec.func_label}
            onChange={(e) => updateSpec({ ...spec, func_label: e.target.value })}
            placeholder="f(x)"
            className="w-1/2 rounded-lg border border-slate-300 px-2 py-1.5 font-mono text-xs"
          />
        </div>
      </div>

      {/* Points editor */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-700 uppercase">Các mốc giá trị</span>
          <button
            type="button"
            onClick={addPoint}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" /> Thêm mốc
          </button>
        </div>

        <div className="space-y-2">
          {spec.points.map((pt, idx) => (
            <div
              key={idx}
              className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="w-10 font-semibold text-slate-500">Mốc {idx + 1}</span>
                <input
                  type="text"
                  value={pt.x}
                  onChange={(e) => updatePoint(idx, { x: e.target.value })}
                  placeholder="x (vd: -\infty, 1)"
                  className="w-28 rounded border border-slate-300 bg-white px-2 py-1 font-mono"
                />
                <select
                  value={pt.deriv_mark}
                  onChange={(e) =>
                    updatePoint(idx, { deriv_mark: e.target.value as VariationPoint["deriv_mark"] })
                  }
                  className="rounded border border-slate-300 bg-white px-2 py-1"
                  title="Dấu tại mốc f'(x)"
                >
                  <option value="">f&apos;(x): Trống</option>
                  <option value="0">f&apos;(x): 0</option>
                  <option value="d">f&apos;(x): || (KXĐ)</option>
                </select>
                <select
                  value={pt.y_pos}
                  onChange={(e) =>
                    updatePoint(idx, { y_pos: e.target.value as VariationPoint["y_pos"] })
                  }
                  className="rounded border border-slate-300 bg-white px-2 py-1"
                  title="Vị trí dòng f(x)"
                >
                  <option value="top">Trên (cực đại / +∞)</option>
                  <option value="mid">Giữa (tiệm cận ngang)</option>
                  <option value="bot">Dưới (cực tiểu / -∞)</option>
                  <option value="d_both">2 phía || (KXĐ)</option>
                </select>
                {pt.y_pos !== "d_both" && (
                  <input
                    type="text"
                    value={pt.y_text}
                    onChange={(e) => updatePoint(idx, { y_text: e.target.value })}
                    placeholder="Giá trị f(x)"
                    className="min-w-24 flex-1 rounded border border-slate-300 bg-white px-2 py-1 font-mono"
                  />
                )}
                <button
                  type="button"
                  disabled={spec.points.length <= 2}
                  onClick={() => removePoint(idx)}
                  className="ml-auto text-red-500 hover:text-red-700 disabled:opacity-30"
                  title="Xóa mốc"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              {pt.y_pos === "d_both" && (
                <div className="flex flex-wrap items-center gap-2 pl-12">
                  <input
                    type="text"
                    value={pt.y_left ?? ""}
                    onChange={(e) => updatePoint(idx, { y_left: e.target.value })}
                    placeholder="Giới hạn trái"
                    className="w-28 rounded border border-slate-300 bg-white px-2 py-1 font-mono"
                  />
                  <select
                    value={pt.y_left_pos ?? "bot"}
                    onChange={(e) =>
                      updatePoint(idx, { y_left_pos: e.target.value as "top" | "bot" })
                    }
                    className="rounded border border-slate-300 bg-white px-2 py-1"
                  >
                    <option value="top">Trái: Trên</option>
                    <option value="bot">Trái: Dưới</option>
                  </select>
                  <input
                    type="text"
                    value={pt.y_right ?? ""}
                    onChange={(e) => updatePoint(idx, { y_right: e.target.value })}
                    placeholder="Giới hạn phải"
                    className="w-28 rounded border border-slate-300 bg-white px-2 py-1 font-mono"
                  />
                  <select
                    value={pt.y_right_pos ?? "top"}
                    onChange={(e) =>
                      updatePoint(idx, { y_right_pos: e.target.value as "top" | "bot" })
                    }
                    className="rounded border border-slate-300 bg-white px-2 py-1"
                  >
                    <option value="top">Phải: Trên</option>
                    <option value="bot">Phải: Dưới</option>
                  </select>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Interval signs */}
      <div className="space-y-1.5">
        <span className="text-xs font-semibold text-slate-700 uppercase">Dấu trên từng khoảng</span>
        <div className="flex flex-wrap gap-2">
          {spec.points.slice(0, -1).map((pt, idx) => (
            <label
              key={idx}
              className="flex items-center gap-1.5 rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs"
            >
              <span className="font-mono text-slate-600">
                ({pt.x}; {spec.points[idx + 1].x}):
              </span>
              <select
                value={spec.interval_signs[idx] ?? ""}
                onChange={(e) => {
                  const nextSigns = [...spec.interval_signs];
                  nextSigns[idx] = e.target.value as "+" | "-" | "" | "h";
                  updateSpec({ ...spec, interval_signs: nextSigns });
                }}
                className="rounded border border-slate-300 bg-white px-1.5 py-0.5 font-semibold"
              >
                <option value="+">+</option>
                <option value="-">-</option>
                <option value="">Trống</option>
                <option value="h">Gạch chéo (KXĐ)</option>
              </select>
            </label>
          ))}
        </div>
      </div>

      {/* Live SVG Preview */}
      <div className="rounded-xl border border-slate-200 bg-white p-3">
        <div className="mb-1 text-xs font-semibold text-slate-500 uppercase">Xem trước SVG</div>
        <VariationTableView spec={spec} />
      </div>

      <div className="flex justify-end gap-2">
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
          >
            Hủy
          </button>
        )}
        <button
          type="button"
          onClick={() => onSave(spec)}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          Lưu bảng biến thiên
        </button>
      </div>
    </div>
  );
}
