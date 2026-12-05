import { useId } from "react";
import type { FunctionPlot2DSpec, PlotAsymptote } from "../../api/types";
import { compileMathExpr } from "./safeMathExpr";

function formatTickVi(val: number): string {
  const rounded = Math.round(val * 1_000_000) / 1_000_000;
  if (Object.is(rounded, -0)) return "0";
  return Number.isInteger(rounded) ? String(rounded) : String(rounded).replace(".", ",");
}

function generateTicks(minVal: number, maxVal: number, step: number): number[] {
  if (!(step > 0) || maxVal <= minVal) return [];
  const countLimit = 60;
  const start = Math.ceil(minVal / step) * step;
  const ticks: number[] = [];
  for (let v = start; v <= maxVal + step * 1e-6 && ticks.length < countLimit; v += step) {
    const clean = Math.round(v * 1_000_000) / 1_000_000;
    ticks.push(Object.is(clean, -0) ? 0 : clean);
  }
  return ticks;
}

function sampleCurveSegments(
  expr: string,
  xMin: number,
  xMax: number,
  yMin: number,
  yMax: number,
  asymptotes: PlotAsymptote[],
  toSvgX: (x: number) => number,
  toSvgY: (y: number) => number,
): { paths: string[]; error: string | null } {
  let fn: (x: number) => number;
  try {
    fn = compileMathExpr(expr);
  } catch (err) {
    return {
      paths: [],
      error: err instanceof Error ? err.message : "Lỗi cú pháp biểu thức.",
    };
  }

  const verticalAsymptotes = asymptotes
    .filter((a) => a.kind === "vertical" && typeof a.value === "number")
    .map((a) => a.value as number);

  const steps = 320;
  const ySpan = yMax - yMin;
  const boundY = Math.max(Math.abs(yMin), Math.abs(yMax), 10) * 15;
  const paths: string[] = [];
  let currentPts: Array<[number, number]> = [];
  let prevX: number | null = null;
  let prevY: number | null = null;

  const flushSegment = () => {
    if (currentPts.length >= 2) {
      const d = currentPts
        .map(([sx, sy], idx) => `${idx === 0 ? "M" : "L"}${sx.toFixed(2)},${sy.toFixed(2)}`)
        .join(" ");
      paths.push(d);
    }
    currentPts = [];
  };

  for (let i = 0; i <= steps; i += 1) {
    const x = xMin + ((xMax - xMin) * i) / steps;
    const y = fn(x);
    const valid = Number.isFinite(y) && Math.abs(y) <= boundY;

    const crossedVerticalAsymptote =
      prevX !== null &&
      verticalAsymptotes.some(
        (v) =>
          Math.abs(x - v) < 1e-6 ||
          (prevX !== null && (prevX - v) * (x - v) <= 0),
      );

    const jumpedAcrossAsymptote =
      prevY !== null &&
      valid &&
      Math.abs(y - prevY) > ySpan * 0.9 &&
      (prevY < yMin || prevY > yMax || y < yMin || y > yMax);

    if (!valid || crossedVerticalAsymptote || jumpedAcrossAsymptote) {
      flushSegment();
      prevX = x;
      prevY = valid ? y : null;
      if (valid && !crossedVerticalAsymptote) {
        currentPts.push([toSvgX(x), toSvgY(y)]);
      }
      continue;
    }

    currentPts.push([toSvgX(x), toSvgY(y)]);
    prevX = x;
    prevY = y;
  }

  flushSegment();
  return { paths, error: null };
}

export function FunctionPlot2DView({ spec }: { spec: FunctionPlot2DSpec }) {
  const rawUid = useId();
  const uid = rawUid.replace(/:/g, "");
  const clipId = `fp-clip-${uid}`;
  const axisArrowId = `fp-arrow-${uid}`;

  const xMin = spec.x_min;
  const xMax = spec.x_max;
  const yMin = spec.y_min;
  const yMax = spec.y_max;

  if (!(xMax > xMin) || !(yMax > yMin)) {
    return (
      <div className="rounded border border-dashed border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">
        Miền giá trị đồ thị không hợp lệ (cần x_max &gt; x_min và y_max &gt; y_min).
      </div>
    );
  }

  const width = Math.max(260, spec.width_px ?? 460);
  const height = Math.max(220, spec.height_px ?? 360);
  const padLeft = 36;
  const padRight = 28;
  const padTop = 26;
  const padBottom = 30;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const toSvgX = (x: number) => padLeft + ((x - xMin) / (xMax - xMin)) * plotW;
  const toSvgY = (y: number) => padTop + ((yMax - y) / (yMax - yMin)) * plotH;

  const xStep = spec.x_step && spec.x_step > 0 ? spec.x_step : 1;
  const yStep = spec.y_step && spec.y_step > 0 ? spec.y_step : 1;
  const showGrid = spec.show_grid ?? true;
  const showTicks = spec.show_ticks ?? true;

  const xTicks = generateTicks(xMin, xMax, xStep);
  const yTicks = generateTicks(yMin, yMax, yStep);

  const hasOriginX = xMin <= 0 && xMax >= 0;
  const hasOriginY = yMin <= 0 && yMax >= 0;
  const axisXPixel = hasOriginY ? toSvgY(0) : yMax < 0 ? padTop : padTop + plotH;
  const axisYPixel = hasOriginX ? toSvgX(0) : xMax < 0 ? padLeft + plotW : padLeft;

  const asymptotes = spec.asymptotes ?? [];
  const points = spec.points ?? [];
  const horizontalLines = spec.horizontal_lines ?? [];

  const curveResults = spec.curves.map((curve) => {
    const domMin = Math.max(xMin, curve.domain_min ?? xMin);
    const domMax = Math.min(xMax, curve.domain_max ?? xMax);
    if (domMax <= domMin) {
      return { curve, paths: [] as string[], error: null as string | null };
    }
    const sampled = sampleCurveSegments(
      curve.expr,
      domMin,
      domMax,
      yMin,
      yMax,
      asymptotes,
      toSvgX,
      toSvgY,
    );
    return { curve, ...sampled };
  });

  const curveErrors = curveResults.filter((r) => r.error !== null);

  return (
    <div className="my-2 space-y-1.5 overflow-x-auto">
      {curveErrors.length > 0 && (
        <div className="rounded border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
          {curveErrors.map((e, idx) => (
            <div key={idx}>
              Biểu thức <code>{e.curve.expr}</code>: {e.error}
            </div>
          ))}
        </div>
      )}

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="mx-auto block h-auto w-full max-w-lg rounded border border-slate-200 bg-white select-none"
        role="img"
        aria-label="Đồ thị hàm số 2D"
      >
        <defs>
          <clipPath id={clipId}>
            <rect x={padLeft} y={padTop} width={plotW} height={plotH} />
          </clipPath>
          <marker
            id={axisArrowId}
            markerWidth="8"
            markerHeight="8"
            refX="7"
            refY="4"
            orient="auto"
          >
            <path d="M 0 1 L 7 4 L 0 7 z" fill="#334155" />
          </marker>
        </defs>

        {/* Grid lines */}
        {showGrid && (
          <g clipPath={`url(#${clipId})`}>
            {xTicks.map((t) => (
              <line
                key={`gx-${t}`}
                x1={toSvgX(t)}
                y1={padTop}
                x2={toSvgX(t)}
                y2={padTop + plotH}
                stroke="#e2e8f0"
                strokeWidth={1}
              />
            ))}
            {yTicks.map((t) => (
              <line
                key={`gy-${t}`}
                x1={padLeft}
                y1={toSvgY(t)}
                x2={padLeft + plotW}
                y2={toSvgY(t)}
                stroke="#e2e8f0"
                strokeWidth={1}
              />
            ))}
          </g>
        )}

        {/* Ox & Oy axes */}
        <line
          x1={padLeft}
          y1={axisXPixel}
          x2={padLeft + plotW + 10}
          y2={axisXPixel}
          stroke="#334155"
          strokeWidth={1.3}
          markerEnd={`url(#${axisArrowId})`}
        />
        <line
          x1={axisYPixel}
          y1={padTop + plotH}
          x2={axisYPixel}
          y2={padTop - 10}
          stroke="#334155"
          strokeWidth={1.3}
          markerEnd={`url(#${axisArrowId})`}
        />

        {/* Axis labels */}
        <text
          x={padLeft + plotW + 14}
          y={axisXPixel + 4}
          fontSize="13"
          fontStyle="italic"
          fontWeight="600"
          fill="#0f172a"
        >
          {spec.x_label || "x"}
        </text>
        <text
          x={axisYPixel - 14}
          y={padTop - 6}
          fontSize="13"
          fontStyle="italic"
          fontWeight="600"
          fill="#0f172a"
        >
          {spec.y_label || "y"}
        </text>
        {hasOriginX && hasOriginY && (
          <text
            x={axisYPixel - 12}
            y={axisXPixel + 14}
            fontSize="12"
            fontStyle="italic"
            fill="#334155"
          >
            O
          </text>
        )}

        {/* Axis ticks */}
        {showTicks && (
          <g>
            {xTicks.map((t) => {
              if (t === 0 && hasOriginX && hasOriginY) return null;
              const px = toSvgX(t);
              return (
                <g key={`tx-${t}`}>
                  <line
                    x1={px}
                    y1={axisXPixel - 3}
                    x2={px}
                    y2={axisXPixel + 3}
                    stroke="#334155"
                    strokeWidth={1}
                  />
                  <text
                    x={px}
                    y={axisXPixel + 14}
                    textAnchor="middle"
                    fontSize="10.5"
                    fill="#475569"
                  >
                    {formatTickVi(t)}
                  </text>
                </g>
              );
            })}
            {yTicks.map((t) => {
              if (t === 0 && hasOriginX && hasOriginY) return null;
              const py = toSvgY(t);
              return (
                <g key={`ty-${t}`}>
                  <line
                    x1={axisYPixel - 3}
                    y1={py}
                    x2={axisYPixel + 3}
                    y2={py}
                    stroke="#334155"
                    strokeWidth={1}
                  />
                  <text
                    x={axisYPixel - 6}
                    y={py + 3.5}
                    textAnchor="end"
                    fontSize="10.5"
                    fill="#475569"
                  >
                    {formatTickVi(t)}
                  </text>
                </g>
              );
            })}
          </g>
        )}

        {/* Clipped geometric layer: asymptotes, y=m lines, curves, point projections */}
        <g clipPath={`url(#${clipId})`}>
          {asymptotes.map((asym, idx) => {
            const color = asym.color || "#dc2626";
            if (asym.kind === "vertical" && typeof asym.value === "number") {
              const px = toSvgX(asym.value);
              return (
                <line
                  key={`asym-${idx}`}
                  x1={px}
                  y1={padTop}
                  x2={px}
                  y2={padTop + plotH}
                  stroke={color}
                  strokeWidth={1.4}
                  strokeDasharray="6 4"
                />
              );
            }
            if (asym.kind === "horizontal" && typeof asym.value === "number") {
              const py = toSvgY(asym.value);
              return (
                <line
                  key={`asym-${idx}`}
                  x1={padLeft}
                  y1={py}
                  x2={padLeft + plotW}
                  y2={py}
                  stroke={color}
                  strokeWidth={1.4}
                  strokeDasharray="6 4"
                />
              );
            }
            if (asym.kind === "oblique") {
              const m = asym.slope ?? 0;
              const b = asym.intercept ?? 0;
              return (
                <line
                  key={`asym-${idx}`}
                  x1={toSvgX(xMin)}
                  y1={toSvgY(m * xMin + b)}
                  x2={toSvgX(xMax)}
                  y2={toSvgY(m * xMax + b)}
                  stroke={color}
                  strokeWidth={1.4}
                  strokeDasharray="6 4"
                />
              );
            }
            return null;
          })}

          {horizontalLines.map((line, idx) => {
            const py = toSvgY(line.y);
            return (
              <line
                key={`hline-${idx}`}
                x1={padLeft}
                y1={py}
                x2={padLeft + plotW}
                y2={py}
                stroke={line.color || "#059669"}
                strokeWidth={1.5}
                strokeDasharray={line.dashed === false ? undefined : "5 4"}
              />
            );
          })}

          {curveResults.map((res, cIdx) =>
            res.paths.map((d, pIdx) => (
              <path
                key={`curve-${cIdx}-${pIdx}`}
                d={d}
                fill="none"
                stroke={res.curve.color || "#1d4ed8"}
                strokeWidth={res.curve.stroke_width ?? 2}
                strokeDasharray={res.curve.dashed ? "6 4" : undefined}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )),
          )}

          {points.map((pt, idx) => {
            if (!pt.project_axes) return null;
            const px = toSvgX(pt.x);
            const py = toSvgY(pt.y);
            const color = pt.color || "#475569";
            return (
              <g key={`proj-${idx}`}>
                <line
                  x1={px}
                  y1={py}
                  x2={px}
                  y2={axisXPixel}
                  stroke={color}
                  strokeWidth={1}
                  strokeDasharray="4 3"
                />
                <line
                  x1={px}
                  y1={py}
                  x2={axisYPixel}
                  y2={py}
                  stroke={color}
                  strokeWidth={1}
                  strokeDasharray="4 3"
                />
              </g>
            );
          })}
        </g>

        {/* Unclipped annotations: asymptote labels, horizontal line labels, points */}
        {asymptotes.map((asym, idx) => {
          if (!asym.label) return null;
          const color = asym.color || "#dc2626";
          if (asym.kind === "vertical" && typeof asym.value === "number") {
            return (
              <text
                key={`albl-${idx}`}
                x={toSvgX(asym.value) + 4}
                y={padTop + 13}
                fontSize="11"
                fill={color}
              >
                {asym.label}
              </text>
            );
          }
          if (asym.kind === "horizontal" && typeof asym.value === "number") {
            return (
              <text
                key={`albl-${idx}`}
                x={padLeft + plotW - 4}
                y={toSvgY(asym.value) - 5}
                textAnchor="end"
                fontSize="11"
                fill={color}
              >
                {asym.label}
              </text>
            );
          }
          if (asym.kind === "oblique") {
            const m = asym.slope ?? 0;
            const b = asym.intercept ?? 0;
            const lx = xMin + (xMax - xMin) * 0.85;
            const ly = Math.min(padTop + plotH - 6, Math.max(padTop + 14, toSvgY(m * lx + b) - 6));
            return (
              <text
                key={`albl-${idx}`}
                x={toSvgX(lx)}
                y={ly}
                textAnchor="end"
                fontSize="11"
                fill={color}
              >
                {asym.label}
              </text>
            );
          }
          return null;
        })}

        {curveResults.map((res, cIdx) => {
          if (!res.curve.label || res.paths.length === 0) return null;
          const lx = res.curve.label_x ?? xMin + (xMax - xMin) * 0.8;
          let lyVal = NaN;
          try {
            lyVal = compileMathExpr(res.curve.expr)(lx);
          } catch {
            return null;
          }
          if (!Number.isFinite(lyVal)) return null;
          const ly = Math.min(padTop + plotH - 6, Math.max(padTop + 14, toSvgY(lyVal) - 6));
          return (
            <text
              key={`clbl-${cIdx}`}
              x={toSvgX(lx)}
              y={ly}
              fontSize="11.5"
              fontWeight="600"
              fill={res.curve.color || "#1d4ed8"}
            >
              {res.curve.label}
            </text>
          );
        })}

        {horizontalLines.map((line, idx) => {
          if (!line.label) return null;
          return (
            <text
              key={`hlbl-${idx}`}
              x={padLeft + 6}
              y={toSvgY(line.y) - 5}
              fontSize="11"
              fill={line.color || "#059669"}
            >
              {line.label}
            </text>
          );
        })}

        {points.map((pt, idx) => {
          const px = toSvgX(pt.x);
          const py = toSvgY(pt.y);
          const color = pt.color || "#111827";
          return (
            <g key={`pt-${idx}`}>
              <circle
                cx={px}
                cy={py}
                r={3.5}
                fill={pt.filled === false ? "#ffffff" : color}
                stroke={color}
                strokeWidth={1.5}
              />
              {pt.label && (
                <text x={px + 6} y={py - 6} fontSize="11.5" fontWeight="600" fill={color}>
                  {pt.label}
                </text>
              )}
              {pt.x_tick_label && (
                <text
                  x={px}
                  y={axisXPixel + 24}
                  textAnchor="middle"
                  fontSize="10.5"
                  fill={color}
                >
                  {pt.x_tick_label}
                </text>
              )}
              {pt.y_tick_label && (
                <text
                  x={axisYPixel - 8}
                  y={py + 3.5}
                  textAnchor="end"
                  fontSize="10.5"
                  fill={color}
                >
                  {pt.y_tick_label}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
