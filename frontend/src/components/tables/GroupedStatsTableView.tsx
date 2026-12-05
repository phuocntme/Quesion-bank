import type { GroupedStatsTableBlock } from "../../api/types";

function formatNumberVi(val: number, unitSuffix: string): string {
  const rounded = Math.round(val * 1_000_000) / 1_000_000;
  const clean = Object.is(rounded, -0) ? 0 : rounded;
  const s = Number.isInteger(clean) ? String(clean) : String(clean).replace(".", ",");
  return unitSuffix ? `${s}${unitSuffix}` : s;
}

function computeCumulative(values: number[], groupCount: number): number[] {
  const out: number[] = [];
  let running = 0;
  for (let i = 0; i < groupCount; i += 1) {
    running += values[i] ?? 0;
    out.push(Math.round(running * 1_000_000) / 1_000_000);
  }
  return out;
}

export function GroupedStatsTableView({ block }: { block: GroupedStatsTableBlock }) {
  const hasSummary = block.series.some((s) => Boolean(s.summary_label));
  const unit = block.unit_suffix || (block.value_kind === "relative_frequency_pct" ? "%" : "");
  const showCumulative = Boolean(block.show_cumulative);
  const cumulativeBySeries = showCumulative
    ? block.series.map((s) => computeCumulative(s.values, block.groups.length))
    : [];

  if (block.orientation === "vertical") {
    return (
      <div className="my-2 overflow-x-auto">
        <table className="w-full max-w-2xl border-collapse border border-slate-300 bg-white text-sm">
          <thead>
            <tr className="bg-slate-100 text-slate-800">
              <th className="border border-slate-300 px-3 py-1.5 text-left font-semibold">
                {block.group_header}
              </th>
              {block.show_midpoints && (
                <th className="border border-slate-300 px-3 py-1.5 text-center font-semibold">
                  Giá trị đại diện
                </th>
              )}
              {block.series.map((s, idx) => (
                <th key={`sh-${idx}`} className="border border-slate-300 px-3 py-1.5 text-center font-semibold">
                  {s.label}
                </th>
              ))}
              {showCumulative &&
                block.series.map((s, idx) => (
                  <th key={`ch-${idx}`} className="border border-slate-300 px-3 py-1.5 text-center font-semibold">
                    {block.series.length === 1 ? "Tần số tích lũy" : `Tích lũy (${s.label})`}
                  </th>
                ))}
            </tr>
          </thead>
          <tbody>
            {block.groups.map((g, gIdx) => (
              <tr key={gIdx}>
                <td className="border border-slate-300 px-3 py-1.5 font-medium text-slate-800">
                  {g.label}
                </td>
                {block.show_midpoints && (
                  <td className="border border-slate-300 px-3 py-1.5 text-center text-slate-700">
                    {block.midpoints?.[gIdx] !== undefined
                      ? formatNumberVi(block.midpoints[gIdx], "")
                      : formatNumberVi((g.lower + g.upper) / 2, "")}
                  </td>
                )}
                {block.series.map((s, sIdx) => (
                  <td key={`sv-${sIdx}`} className="border border-slate-300 px-3 py-1.5 text-center text-slate-700">
                    {s.values[gIdx] !== undefined ? formatNumberVi(s.values[gIdx], unit) : ""}
                  </td>
                ))}
                {showCumulative &&
                  cumulativeBySeries.map((cumArr, sIdx) => (
                    <td
                      key={`cv-${sIdx}`}
                      className="border border-slate-300 bg-slate-50/60 px-3 py-1.5 text-center text-slate-700"
                    >
                      {formatNumberVi(cumArr[gIdx], unit)}
                    </td>
                  ))}
              </tr>
            ))}
            {hasSummary && (
              <tr className="bg-slate-50 font-medium">
                <td className="border border-slate-300 px-3 py-1.5">
                  {block.summary_col_header || "Tổng"}
                </td>
                {block.show_midpoints && <td className="border border-slate-300 px-3 py-1.5" />}
                {block.series.map((s, sIdx) => (
                  <td key={`ss-${sIdx}`} className="border border-slate-300 px-3 py-1.5 text-center">
                    {s.summary_label ?? ""}
                  </td>
                ))}
                {showCumulative &&
                  block.series.map((_, sIdx) => (
                    <td key={`cs-${sIdx}`} className="border border-slate-300 px-3 py-1.5" />
                  ))}
              </tr>
            )}
          </tbody>
        </table>
      </div>
    );
  }

  return (
    <div className="my-2 overflow-x-auto">
      <table className="w-full border-collapse border border-slate-300 bg-white text-sm">
        <thead>
          <tr className="bg-slate-100 text-slate-800">
            <th className="border border-slate-300 px-3 py-1.5 text-left font-semibold">
              {block.group_header}
            </th>
            {block.groups.map((g, idx) => (
              <th key={idx} className="border border-slate-300 px-3 py-1.5 text-center font-semibold">
                {g.label}
              </th>
            ))}
            {hasSummary && (
              <th className="border border-slate-300 px-3 py-1.5 text-center font-semibold">
                {block.summary_col_header || ""}
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {block.show_midpoints && (
            <tr className="bg-slate-50">
              <td className="border border-slate-300 px-3 py-1.5 font-medium text-slate-700">
                Giá trị đại diện
              </td>
              {block.groups.map((g, gIdx) => (
                <td key={gIdx} className="border border-slate-300 px-3 py-1.5 text-center text-slate-700">
                  {block.midpoints?.[gIdx] !== undefined
                    ? formatNumberVi(block.midpoints[gIdx], "")
                    : formatNumberVi((g.lower + g.upper) / 2, "")}
                </td>
              ))}
              {hasSummary && <td className="border border-slate-300 px-3 py-1.5" />}
            </tr>
          )}
          {block.series.map((s, sIdx) => (
            <tr key={`row-${sIdx}`}>
              <td className="border border-slate-300 px-3 py-1.5 font-medium text-slate-800">
                {s.label}
              </td>
              {block.groups.map((_, gIdx) => (
                <td key={gIdx} className="border border-slate-300 px-3 py-1.5 text-center text-slate-700">
                  {s.values[gIdx] !== undefined ? formatNumberVi(s.values[gIdx], unit) : ""}
                </td>
              ))}
              {hasSummary && (
                <td className="border border-slate-300 px-3 py-1.5 text-center font-medium text-slate-800">
                  {s.summary_label ?? ""}
                </td>
              )}
            </tr>
          ))}
          {showCumulative &&
            block.series.map((s, sIdx) => (
              <tr key={`cum-${sIdx}`} className="bg-slate-50/70">
                <td className="border border-slate-300 px-3 py-1.5 font-medium text-slate-700">
                  {block.series.length === 1 ? "Tần số tích lũy" : `Tích lũy (${s.label})`}
                </td>
                {block.groups.map((_, gIdx) => (
                  <td key={gIdx} className="border border-slate-300 px-3 py-1.5 text-center text-slate-700">
                    {formatNumberVi(cumulativeBySeries[sIdx][gIdx], unit)}
                  </td>
                ))}
                {hasSummary && <td className="border border-slate-300 px-3 py-1.5" />}
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}
