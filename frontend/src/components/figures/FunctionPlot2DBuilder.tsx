import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import type {
  FunctionPlot2DSpec,
  PlotAsymptote,
  PlotCurve,
  PlotHorizontalLine,
  PlotPoint,
} from "../../api/types";
import { FunctionPlot2DView } from "./FunctionPlot2DView";
import { validateMathExpr } from "./safeMathExpr";

interface FunctionPlot2DBuilderProps {
  initialSpec?: FunctionPlot2DSpec;
  onSave: (spec: FunctionPlot2DSpec) => void;
  onCancel?: () => void;
}

const PRESETS: Record<string, { label: string; spec: FunctionPlot2DSpec }> = {
  cubic: {
    label: "Bậc 3: x^3 - 3x + 1",
    spec: {
      x_min: -3,
      x_max: 3,
      y_min: -3,
      y_max: 5,
      x_step: 1,
      y_step: 1,
      x_label: "x",
      y_label: "y",
      show_grid: true,
      show_ticks: true,
      curves: [{ expr: "x^3 - 3x + 1", color: "#1d4ed8", stroke_width: 2 }],
      asymptotes: [],
      points: [
        { x: -1, y: 3, label: "CĐ(-1; 3)", project_axes: true },
        { x: 1, y: -1, label: "CT(1; -1)", project_axes: true },
      ],
      horizontal_lines: [],
    },
  },
  rational_1_1: {
    label: "Phân thức 1/1: (2x-1)/(x-1)",
    spec: {
      x_min: -4,
      x_max: 6,
      y_min: -4,
      y_max: 8,
      x_step: 1,
      y_step: 1,
      x_label: "x",
      y_label: "y",
      show_grid: true,
      show_ticks: true,
      curves: [{ expr: "(2x - 1)/(x - 1)", color: "#1d4ed8", stroke_width: 2 }],
      asymptotes: [
        { kind: "vertical", value: 1, label: "x = 1", color: "#dc2626" },
        { kind: "horizontal", value: 2, label: "y = 2", color: "#dc2626" },
      ],
      points: [],
      horizontal_lines: [],
    },
  },
  rational_oblique: {
    label: "Phân thức 2/1 có tiệm cận xiên",
    spec: {
      x_min: -4,
      x_max: 6,
      y_min: -5,
      y_max: 7,
      x_step: 1,
      y_step: 1,
      x_label: "x",
      y_label: "y",
      show_grid: true,
      show_ticks: true,
      curves: [{ expr: "(x^2 - x + 1)/(x - 1)", color: "#1d4ed8", stroke_width: 2 }],
      asymptotes: [
        { kind: "vertical", value: 1, label: "x = 1", color: "#dc2626" },
        { kind: "oblique", slope: 1, intercept: 0, label: "y = x", color: "#dc2626" },
      ],
      points: [
        { x: 0, y: -1, label: "(0; -1)", project_axes: false },
        { x: 2, y: 3, label: "(2; 3)", project_axes: true },
      ],
      horizontal_lines: [],
    },
  },
};

function cloneSpec(spec: FunctionPlot2DSpec): FunctionPlot2DSpec {
  return {
    ...spec,
    curves: spec.curves.map((c) => ({ ...c })),
    asymptotes: (spec.asymptotes ?? []).map((a) => ({ ...a })),
    points: (spec.points ?? []).map((p) => ({ ...p })),
    horizontal_lines: (spec.horizontal_lines ?? []).map((h) => ({ ...h })),
  };
}

export function FunctionPlot2DBuilder({
  initialSpec,
  onSave,
  onCancel,
}: FunctionPlot2DBuilderProps) {
  const [spec, setSpec] = useState<FunctionPlot2DSpec>(() =>
    cloneSpec(initialSpec ?? PRESETS.cubic.spec),
  );

  const curveValidationErrors = spec.curves.map((c) => validateMathExpr(c.expr));
  const hasInvalidCurve = curveValidationErrors.some((e) => e !== null);
  const invalidDomain = !(spec.x_max > spec.x_min) || !(spec.y_max > spec.y_min);

  function updateCurve(idx: number, patch: Partial<PlotCurve>) {
    setSpec((prev) => ({
      ...prev,
      curves: prev.curves.map((c, i) => (i === idx ? { ...c, ...patch } : c)),
    }));
  }

  function updateAsymptote(idx: number, patch: Partial<PlotAsymptote>) {
    setSpec((prev) => ({
      ...prev,
      asymptotes: (prev.asymptotes ?? []).map((a, i) => (i === idx ? { ...a, ...patch } : a)),
    }));
  }

  function updatePoint(idx: number, patch: Partial<PlotPoint>) {
    setSpec((prev) => ({
      ...prev,
      points: (prev.points ?? []).map((p, i) => (i === idx ? { ...p, ...patch } : p)),
    }));
  }

  function updateHLine(idx: number, patch: Partial<PlotHorizontalLine>) {
    setSpec((prev) => ({
      ...prev,
      horizontal_lines: (prev.horizontal_lines ?? []).map((h, i) =>
        i === idx ? { ...h, ...patch } : h,
      ),
    }));
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-1.5">
        {Object.entries(PRESETS).map(([key, preset]) => (
          <button
            key={key}
            type="button"
            onClick={() => setSpec(cloneSpec(preset.spec))}
            className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
          >
            {preset.label}
          </button>
        ))}
      </div>

      {/* Domain & grid */}
      <div className="grid grid-cols-2 gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs sm:grid-cols-6">
        <label className="space-y-1">
          <span className="block text-slate-600">x_min</span>
          <input
            type="number"
            step="0.5"
            value={spec.x_min}
            onChange={(e) => setSpec({ ...spec, x_min: Number(e.target.value) })}
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          />
        </label>
        <label className="space-y-1">
          <span className="block text-slate-600">x_max</span>
          <input
            type="number"
            step="0.5"
            value={spec.x_max}
            onChange={(e) => setSpec({ ...spec, x_max: Number(e.target.value) })}
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          />
        </label>
        <label className="space-y-1">
          <span className="block text-slate-600">y_min</span>
          <input
            type="number"
            step="0.5"
            value={spec.y_min}
            onChange={(e) => setSpec({ ...spec, y_min: Number(e.target.value) })}
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          />
        </label>
        <label className="space-y-1">
          <span className="block text-slate-600">y_max</span>
          <input
            type="number"
            step="0.5"
            value={spec.y_max}
            onChange={(e) => setSpec({ ...spec, y_max: Number(e.target.value) })}
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          />
        </label>
        <label className="space-y-1">
          <span className="block text-slate-600">Bước x / y</span>
          <div className="flex gap-1">
            <input
              type="number"
              min={0.1}
              step="0.5"
              value={spec.x_step ?? 1}
              onChange={(e) => setSpec({ ...spec, x_step: Number(e.target.value) || 1 })}
              className="w-1/2 rounded border border-slate-300 bg-white px-1.5 py-1"
            />
            <input
              type="number"
              min={0.1}
              step="0.5"
              value={spec.y_step ?? 1}
              onChange={(e) => setSpec({ ...spec, y_step: Number(e.target.value) || 1 })}
              className="w-1/2 rounded border border-slate-300 bg-white px-1.5 py-1"
            />
          </div>
        </label>
        <div className="flex flex-col justify-center gap-1">
          <label className="inline-flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={spec.show_grid ?? true}
              onChange={(e) => setSpec({ ...spec, show_grid: e.target.checked })}
            />
            Hiện lưới
          </label>
          <label className="inline-flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={spec.show_ticks ?? true}
              onChange={(e) => setSpec({ ...spec, show_ticks: e.target.checked })}
            />
            Hiện chia vạch
          </label>
        </div>
      </div>

      {/* Curves */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-700 uppercase">Đường cong y = f(x)</span>
          <button
            type="button"
            onClick={() =>
              setSpec((prev) => ({
                ...prev,
                curves: [...prev.curves, { expr: "x", color: "#059669", stroke_width: 2 }],
              }))
            }
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" /> Thêm đường cong
          </button>
        </div>

        {spec.curves.map((curve, idx) => {
          const exprErr = curveValidationErrors[idx];
          return (
            <div key={idx} className="space-y-1 rounded-lg border border-slate-200 bg-slate-50 p-2 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono font-semibold text-slate-600">y =</span>
                <input
                  type="text"
                  value={curve.expr}
                  onChange={(e) => updateCurve(idx, { expr: e.target.value })}
                  placeholder="VD: x^3 - 3x + 1"
                  className={`min-w-44 flex-1 rounded border bg-white px-2.5 py-1 font-mono ${
                    exprErr ? "border-red-400" : "border-slate-300"
                  }`}
                />
                <input
                  type="color"
                  value={curve.color || "#1d4ed8"}
                  onChange={(e) => updateCurve(idx, { color: e.target.value })}
                  className="h-7 w-9 cursor-pointer rounded border border-slate-300 bg-white p-0.5"
                />
                <label className="inline-flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={Boolean(curve.dashed)}
                    onChange={(e) => updateCurve(idx, { dashed: e.target.checked })}
                  />
                  Nét đứt
                </label>
                <button
                  type="button"
                  disabled={spec.curves.length <= 1}
                  onClick={() =>
                    setSpec((prev) => ({
                      ...prev,
                      curves: prev.curves.filter((_, i) => i !== idx),
                    }))
                  }
                  className="text-red-500 hover:text-red-700 disabled:opacity-30"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
              {exprErr && <p className="text-[11px] text-red-600">{exprErr}</p>}
            </div>
          );
        })}
      </div>

      {/* Asymptotes & y=m lines */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-700 uppercase">Tiệm cận</span>
            <button
              type="button"
              onClick={() =>
                setSpec((prev) => ({
                  ...prev,
                  asymptotes: [
                    ...(prev.asymptotes ?? []),
                    { kind: "vertical", value: 1, label: "x = 1", color: "#dc2626" },
                  ],
                }))
              }
              className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-xs hover:bg-slate-50"
            >
              <Plus className="h-3 w-3" /> Thêm tiệm cận
            </button>
          </div>
          {(spec.asymptotes ?? []).map((asym, idx) => (
            <div key={idx} className="flex flex-wrap items-center gap-1.5 rounded border border-slate-200 bg-slate-50 p-2 text-xs">
              <select
                value={asym.kind}
                onChange={(e) =>
                  updateAsymptote(idx, { kind: e.target.value as PlotAsymptote["kind"] })
                }
                className="rounded border border-slate-300 bg-white px-1.5 py-1"
              >
                <option value="vertical">Đứng (x=)</option>
                <option value="horizontal">Ngang (y=)</option>
                <option value="oblique">Xiên (ax+b)</option>
              </select>
              {asym.kind === "oblique" ? (
                <>
                  <input
                    type="number"
                    step="0.5"
                    value={asym.slope ?? 1}
                    onChange={(e) => updateAsymptote(idx, { slope: Number(e.target.value) })}
                    className="w-14 rounded border border-slate-300 bg-white px-1.5 py-1"
                    title="Hệ số góc a"
                  />
                  <input
                    type="number"
                    step="0.5"
                    value={asym.intercept ?? 0}
                    onChange={(e) => updateAsymptote(idx, { intercept: Number(e.target.value) })}
                    className="w-14 rounded border border-slate-300 bg-white px-1.5 py-1"
                    title="Tung độ gốc b"
                  />
                </>
              ) : (
                <input
                  type="number"
                  step="0.5"
                  value={asym.value ?? 0}
                  onChange={(e) => updateAsymptote(idx, { value: Number(e.target.value) })}
                  className="w-16 rounded border border-slate-300 bg-white px-1.5 py-1"
                />
              )}
              <input
                type="text"
                value={asym.label ?? ""}
                onChange={(e) => updateAsymptote(idx, { label: e.target.value })}
                placeholder="Nhãn"
                className="min-w-16 flex-1 rounded border border-slate-300 bg-white px-1.5 py-1"
              />
              <button
                type="button"
                onClick={() =>
                  setSpec((prev) => ({
                    ...prev,
                    asymptotes: (prev.asymptotes ?? []).filter((_, i) => i !== idx),
                  }))
                }
                className="text-red-500 hover:text-red-700"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-700 uppercase">Đường y = m</span>
            <button
              type="button"
              onClick={() =>
                setSpec((prev) => ({
                  ...prev,
                  horizontal_lines: [
                    ...(prev.horizontal_lines ?? []),
                    { y: 1, label: "y = m", color: "#059669", dashed: true },
                  ],
                }))
              }
              className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-xs hover:bg-slate-50"
            >
              <Plus className="h-3 w-3" /> Thêm đường y = m
            </button>
          </div>
          {(spec.horizontal_lines ?? []).map((line, idx) => (
            <div key={idx} className="flex items-center gap-1.5 rounded border border-slate-200 bg-slate-50 p-2 text-xs">
              <span>y =</span>
              <input
                type="number"
                step="0.5"
                value={line.y}
                onChange={(e) => updateHLine(idx, { y: Number(e.target.value) })}
                className="w-16 rounded border border-slate-300 bg-white px-1.5 py-1"
              />
              <input
                type="text"
                value={line.label ?? ""}
                onChange={(e) => updateHLine(idx, { label: e.target.value })}
                placeholder="Nhãn"
                className="flex-1 rounded border border-slate-300 bg-white px-1.5 py-1"
              />
              <button
                type="button"
                onClick={() =>
                  setSpec((prev) => ({
                    ...prev,
                    horizontal_lines: (prev.horizontal_lines ?? []).filter((_, i) => i !== idx),
                  }))
                }
                className="text-red-500 hover:text-red-700"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Points */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-700 uppercase">Điểm đặc biệt</span>
          <button
            type="button"
            onClick={() =>
              setSpec((prev) => ({
                ...prev,
                points: [...(prev.points ?? []), { x: 0, y: 0, label: "O", project_axes: false }],
              }))
            }
            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-xs hover:bg-slate-50"
          >
            <Plus className="h-3 w-3" /> Thêm điểm
          </button>
        </div>
        {(spec.points ?? []).map((pt, idx) => (
          <div key={idx} className="flex flex-wrap items-center gap-2 rounded border border-slate-200 bg-slate-50 p-2 text-xs">
            <span>x:</span>
            <input
              type="number"
              step="0.5"
              value={pt.x}
              onChange={(e) => updatePoint(idx, { x: Number(e.target.value) })}
              className="w-16 rounded border border-slate-300 bg-white px-1.5 py-1"
            />
            <span>y:</span>
            <input
              type="number"
              step="0.5"
              value={pt.y}
              onChange={(e) => updatePoint(idx, { y: Number(e.target.value) })}
              className="w-16 rounded border border-slate-300 bg-white px-1.5 py-1"
            />
            <input
              type="text"
              value={pt.label ?? ""}
              onChange={(e) => updatePoint(idx, { label: e.target.value })}
              placeholder="Nhãn điểm"
              className="min-w-24 flex-1 rounded border border-slate-300 bg-white px-2 py-1"
            />
            <label className="inline-flex items-center gap-1">
              <input
                type="checkbox"
                checked={Boolean(pt.project_axes)}
                onChange={(e) => updatePoint(idx, { project_axes: e.target.checked })}
              />
              Gióng trục
            </label>
            <button
              type="button"
              onClick={() =>
                setSpec((prev) => ({
                  ...prev,
                  points: (prev.points ?? []).filter((_, i) => i !== idx),
                }))
              }
              className="text-red-500 hover:text-red-700"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>

      {/* Live Preview */}
      <div className="rounded-xl border border-slate-200 bg-white p-3">
        <div className="mb-1 text-xs font-semibold text-slate-500 uppercase">Xem trước SVG</div>
        <FunctionPlot2DView spec={spec} />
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
          disabled={hasInvalidCurve || invalidDomain}
          onClick={() => onSave(spec)}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          Lưu đồ thị
        </button>
      </div>
    </div>
  );
}
