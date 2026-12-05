import { Plus, Trash2 } from "lucide-react";
import type {
  GroupedStatsGroup,
  GroupedStatsSeries,
  GroupedStatsTableBlock,
} from "../../api/types";
import { GroupedStatsTableView } from "./GroupedStatsTableView";

interface GroupedStatsTableEditorProps {
  value: GroupedStatsTableBlock;
  onChange: (next: GroupedStatsTableBlock) => void;
}

function formatBoundVi(n: number): string {
  return Number.isInteger(n) ? String(n) : String(n).replace(".", ",");
}

function buildGroupLabel(g: Pick<GroupedStatsGroup, "lower" | "upper" | "lower_closed" | "upper_closed">): string {
  const left = g.lower_closed ? "[" : "(";
  const right = g.upper_closed ? "]" : ")";
  return `${left}${formatBoundVi(g.lower)}; ${formatBoundVi(g.upper)}${right}`;
}

export function GroupedStatsTableEditor({ value, onChange }: GroupedStatsTableEditorProps) {
  function updateGroup(idx: number, patch: Partial<GroupedStatsGroup>) {
    const groups = value.groups.map((g, i) => {
      if (i !== idx) return g;
      const updated = { ...g, ...patch };
      return {
        ...updated,
        label: buildGroupLabel(updated),
      };
    });
    const midpoints = value.show_midpoints
      ? groups.map((g) => Math.round(((g.lower + g.upper) / 2) * 1_000_000) / 1_000_000)
      : value.midpoints;
    onChange({ ...value, groups, midpoints });
  }

  function addGroup() {
    const last = value.groups[value.groups.length - 1];
    const lower = last ? last.upper : 0;
    const step = last ? Math.max(1, last.upper - last.lower) : 2;
    const upper = lower + step;
    const newGroup: GroupedStatsGroup = {
      lower,
      upper,
      lower_closed: true,
      upper_closed: false,
      label: buildGroupLabel({ lower, upper, lower_closed: true, upper_closed: false }),
    };
    const groups = [...value.groups, newGroup];
    const series = value.series.map((s) => ({
      ...s,
      values: [...s.values, 0],
    }));
    const midpoints = value.show_midpoints
      ? groups.map((g) => Math.round(((g.lower + g.upper) / 2) * 1_000_000) / 1_000_000)
      : value.midpoints;
    onChange({ ...value, groups, series, midpoints });
  }

  function removeGroup(idx: number) {
    if (value.groups.length <= 1) return;
    const groups = value.groups.filter((_, i) => i !== idx);
    const series = value.series.map((s) => ({
      ...s,
      values: s.values.filter((_, i) => i !== idx),
    }));
    const midpoints = value.show_midpoints
      ? groups.map((g) => Math.round(((g.lower + g.upper) / 2) * 1_000_000) / 1_000_000)
      : value.midpoints;
    onChange({ ...value, groups, series, midpoints });
  }

  function updateSeries(idx: number, patch: Partial<GroupedStatsSeries>) {
    onChange({
      ...value,
      series: value.series.map((s, i) => (i === idx ? { ...s, ...patch } : s)),
    });
  }

  function updateSeriesValue(sIdx: number, gIdx: number, rawVal: string) {
    const num = rawVal === "" ? 0 : Number(rawVal);
    onChange({
      ...value,
      series: value.series.map((s, i) => {
        if (i !== sIdx) return s;
        const values = value.groups.map((_, gi) =>
          gi === gIdx ? (Number.isFinite(num) ? num : 0) : (s.values[gi] ?? 0),
        );
        return { ...s, values };
      }),
    });
  }

  function addSeries() {
    onChange({
      ...value,
      series: [
        ...value.series,
        {
          label: `Nhóm mẫu ${value.series.length + 1}`,
          values: value.groups.map(() => 0),
          summary_label: "",
        },
      ],
    });
  }

  function removeSeries(idx: number) {
    if (value.series.length <= 1) return;
    onChange({
      ...value,
      series: value.series.filter((_, i) => i !== idx),
    });
  }

  return (
    <div className="space-y-4">
      {/* General configuration */}
      <div className="grid grid-cols-1 gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs sm:grid-cols-4">
        <label className="space-y-1">
          <span className="block font-medium text-slate-700">Hướng bảng</span>
          <select
            value={value.orientation}
            onChange={(e) =>
              onChange({
                ...value,
                orientation: e.target.value as "horizontal" | "vertical",
              })
            }
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          >
            <option value="horizontal">Ngang</option>
            <option value="vertical">Dọc</option>
          </select>
        </label>

        <label className="space-y-1">
          <span className="block font-medium text-slate-700">Loại giá trị</span>
          <select
            value={value.value_kind}
            onChange={(e) => {
              const kind = e.target.value as GroupedStatsTableBlock["value_kind"];
              const unit_suffix =
                kind === "relative_frequency_pct"
                  ? value.unit_suffix || "%"
                  : value.unit_suffix === "%"
                    ? ""
                    : value.unit_suffix;
              onChange({ ...value, value_kind: kind, unit_suffix });
            }}
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          >
            <option value="frequency">Tần số</option>
            <option value="relative_frequency_pct">Tần số tương đối (%)</option>
          </select>
        </label>

        <label className="space-y-1">
          <span className="block font-medium text-slate-700">Tiêu đề nhóm</span>
          <input
            type="text"
            value={value.group_header}
            onChange={(e) => onChange({ ...value, group_header: e.target.value })}
            placeholder="VD: Điểm thi"
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          />
        </label>

        <label className="space-y-1">
          <span className="block font-medium text-slate-700">Tiêu đề cột/hàng tổng</span>
          <input
            type="text"
            value={value.summary_col_header ?? ""}
            onChange={(e) => onChange({ ...value, summary_col_header: e.target.value })}
            placeholder="VD: Tổng"
            className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          />
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-slate-700">
        <label className="inline-flex items-center gap-1.5">
          <input
            type="checkbox"
            checked={Boolean(value.show_midpoints)}
            onChange={(e) => {
              const checked = e.target.checked;
              onChange({
                ...value,
                show_midpoints: checked,
                midpoints: checked
                  ? value.groups.map(
                      (g) => Math.round(((g.lower + g.upper) / 2) * 1_000_000) / 1_000_000,
                    )
                  : null,
              });
            }}
          />
          Hiển thị giá trị đại diện
        </label>

        <label className="inline-flex items-center gap-1.5">
          <input
            type="checkbox"
            checked={Boolean(value.show_cumulative)}
            onChange={(e) => onChange({ ...value, show_cumulative: e.target.checked })}
          />
          Hiển thị tần số tích lũy
        </label>
      </div>

      {/* Groups */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-700 uppercase">Các nhóm khoảng</span>
          <button
            type="button"
            onClick={addGroup}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" /> Thêm nhóm
          </button>
        </div>

        <div className="space-y-1.5">
          {value.groups.map((g, idx) => (
            <div
              key={idx}
              className="flex flex-wrap items-center gap-2 rounded border border-slate-200 bg-slate-50 p-2 text-xs"
            >
              <button
                type="button"
                onClick={() => updateGroup(idx, { lower_closed: !g.lower_closed })}
                className="w-7 rounded border border-slate-300 bg-white py-1 font-mono font-bold text-slate-800 hover:bg-blue-50"
                title="Đóng/mở cận dưới"
              >
                {g.lower_closed ? "[" : "("}
              </button>
              <input
                type="number"
                step="any"
                value={g.lower}
                onChange={(e) => updateGroup(idx, { lower: Number(e.target.value) })}
                className="w-20 rounded border border-slate-300 bg-white px-2 py-1"
              />
              <span>;</span>
              <input
                type="number"
                step="any"
                value={g.upper}
                onChange={(e) => updateGroup(idx, { upper: Number(e.target.value) })}
                className="w-20 rounded border border-slate-300 bg-white px-2 py-1"
              />
              <button
                type="button"
                onClick={() => updateGroup(idx, { upper_closed: !g.upper_closed })}
                className="w-7 rounded border border-slate-300 bg-white py-1 font-mono font-bold text-slate-800 hover:bg-blue-50"
                title="Đóng/mở cận trên"
              >
                {g.upper_closed ? "]" : ")"}
              </button>
              <span className="rounded bg-white px-2 py-1 font-mono text-slate-600">{g.label}</span>
              <button
                type="button"
                disabled={value.groups.length <= 1}
                onClick={() => removeGroup(idx)}
                className="ml-auto text-red-500 hover:text-red-700 disabled:opacity-30"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Series */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-700 uppercase">Chuỗi số liệu</span>
          <button
            type="button"
            onClick={addSeries}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" /> Thêm chuỗi
          </button>
        </div>

        <div className="space-y-2">
          {value.series.map((s, sIdx) => (
            <div key={sIdx} className="space-y-2 rounded border border-slate-200 bg-slate-50 p-2.5 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  value={s.label}
                  onChange={(e) => updateSeries(sIdx, { label: e.target.value })}
                  placeholder="Tên chuỗi (VD: Số học sinh)"
                  className="min-w-36 flex-1 rounded border border-slate-300 bg-white px-2 py-1 font-medium"
                />
                <input
                  type="text"
                  value={s.summary_label ?? ""}
                  onChange={(e) => updateSeries(sIdx, { summary_label: e.target.value })}
                  placeholder="Tổng (VD: n = 45)"
                  className="w-32 rounded border border-slate-300 bg-white px-2 py-1"
                />
                <button
                  type="button"
                  disabled={value.series.length <= 1}
                  onClick={() => removeSeries(sIdx)}
                  className="text-red-500 hover:text-red-700 disabled:opacity-30"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="flex flex-wrap gap-2">
                {value.groups.map((g, gIdx) => (
                  <label key={gIdx} className="flex items-center gap-1 rounded bg-white px-2 py-1 border border-slate-200">
                    <span className="font-mono text-[11px] text-slate-500">{g.label}:</span>
                    <input
                      type="number"
                      step="any"
                      value={s.values[gIdx] ?? 0}
                      onChange={(e) => updateSeriesValue(sIdx, gIdx, e.target.value)}
                      className="w-16 rounded border border-slate-300 px-1.5 py-0.5 text-center"
                    />
                  </label>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Live Preview */}
      <div className="rounded-xl border border-slate-200 bg-white p-3">
        <div className="mb-1 text-xs font-semibold text-slate-500 uppercase">Xem trước bảng</div>
        <GroupedStatsTableView block={value} />
      </div>
    </div>
  );
}
