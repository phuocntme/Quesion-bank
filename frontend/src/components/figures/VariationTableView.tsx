import { useId } from "react";
import type { VariationPoint, VariationTableSpec } from "../../api/types";

export function formatVariationToken(raw: string): string {
  let s = raw.trim();
  if (!s) return "";
  if (s.startsWith("$") && s.endsWith("$") && s.length >= 2) {
    s = s.slice(1, -1).trim();
  }
  s = s.replace(/\\left|\\right/g, "");
  s = s.replace(/\\frac\{([^{}]+)\}\{([^{}]+)\}/g, "$1/$2");
  s = s.replace(/\\sqrt\{([^{}]+)\}/g, "√$1");
  s = s.replace(/-\s*\\infty/g, "-∞");
  s = s.replace(/\+\s*\\infty/g, "+∞");
  s = s.replace(/\\infty/g, "∞");
  s = s.replace(/\\pi/g, "π");
  s = s.replace(/\\le(?:q)?/g, "≤");
  s = s.replace(/\\ge(?:q)?/g, "≥");
  s = s.replace(/\\ne(?:q)?/g, "≠");
  s = s.replace(/\\cdot/g, "·");
  s = s.replace(/\\,/g, " ");
  return s;
}

function getStartYKey(pt: VariationPoint): "top" | "mid" | "bot" {
  if (pt.y_pos === "d_both") {
    return pt.y_right_pos ?? "top";
  }
  return pt.y_pos;
}

function getEndYKey(pt: VariationPoint): "top" | "mid" | "bot" {
  if (pt.y_pos === "d_both") {
    return pt.y_left_pos ?? "bot";
  }
  return pt.y_pos;
}

export function VariationTableView({ spec }: { spec: VariationTableSpec }) {
  const rawUid = useId();
  const uid = rawUid.replace(/:/g, "");
  const arrowMarkerId = `vt-arrow-${uid}`;
  const hatchPatternId = `vt-hatch-${uid}`;

  const points = spec.points.length >= 2 ? spec.points : [];
  if (points.length < 2) {
    return (
      <div className="rounded border border-dashed border-slate-300 bg-slate-50 px-3 py-2 text-xs text-slate-500">
        Bảng biến thiên cần ít nhất 2 mốc giá trị.
      </div>
    );
  }

  const width = Math.max(420, spec.width_px ?? 640);
  const labelColW = 76;
  const sidePad = 38;
  const xRowH = 42;
  const derivRowH = spec.show_deriv_row ? 42 : 0;
  const funcRowH = 122;
  const totalH = xRowH + derivRowH + funcRowH;

  const usableW = width - labelColW - sidePad * 2;
  const colPositions = points.map((_, idx) =>
    points.length === 1
      ? labelColW + sidePad + usableW / 2
      : labelColW + sidePad + (usableW * idx) / (points.length - 1),
  );

  const yXTop = 0;
  const yDerivTop = xRowH;
  const yFuncTop = xRowH + derivRowH;

  const yPosToPixel = (pos: "top" | "mid" | "bot"): number => {
    if (pos === "top") return yFuncTop + 26;
    if (pos === "bot") return yFuncTop + funcRowH - 20;
    return yFuncTop + funcRowH / 2 + 5;
  };

  const arrowYFromPos = (pos: "top" | "mid" | "bot"): number => {
    if (pos === "top") return yFuncTop + 22;
    if (pos === "bot") return yFuncTop + funcRowH - 22;
    return yFuncTop + funcRowH / 2;
  };

  return (
    <div className="my-2 overflow-x-auto">
      {spec.title && (
        <div className="mb-1 text-center text-xs font-semibold text-slate-700">{spec.title}</div>
      )}
      <svg
        viewBox={`0 0 ${width} ${totalH}`}
        className="mx-auto block h-auto w-full max-w-2xl select-none"
        role="img"
        aria-label={spec.title || "Bảng biến thiên"}
      >
        <defs>
          <marker
            id={arrowMarkerId}
            markerWidth="8"
            markerHeight="8"
            refX="7"
            refY="4"
            orient="auto"
          >
            <path d="M 0 1 L 7 4 L 0 7 z" fill="#1e293b" />
          </marker>
          <pattern
            id={hatchPatternId}
            width="8"
            height="8"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <line x1="0" y1="0" x2="0" y2="8" stroke="#cbd5e1" strokeWidth="1.5" />
          </pattern>
        </defs>

        <rect
          x={0.75}
          y={0.75}
          width={width - 1.5}
          height={totalH - 1.5}
          fill="#ffffff"
          stroke="#334155"
          strokeWidth={1.5}
        />

        {/* Label column separator */}
        <line x1={labelColW} y1={0} x2={labelColW} y2={totalH} stroke="#334155" strokeWidth={1.25} />

        {/* Horizontal row separators */}
        <line x1={0} y1={yDerivTop} x2={width} y2={yDerivTop} stroke="#334155" strokeWidth={1.25} />
        {spec.show_deriv_row && (
          <line x1={0} y1={yFuncTop} x2={width} y2={yFuncTop} stroke="#334155" strokeWidth={1.25} />
        )}

        {/* Row headers */}
        <text
          x={labelColW / 2}
          y={yXTop + xRowH / 2 + 5}
          textAnchor="middle"
          fontSize="14"
          fontStyle="italic"
          fontWeight="600"
          fill="#0f172a"
        >
          {formatVariationToken(spec.x_label || "x")}
        </text>

        {spec.show_deriv_row && (
          <text
            x={labelColW / 2}
            y={yDerivTop + derivRowH / 2 + 5}
            textAnchor="middle"
            fontSize="14"
            fontStyle="italic"
            fontWeight="600"
            fill="#0f172a"
          >
            {formatVariationToken(spec.deriv_label || "f'(x)")}
          </text>
        )}

        <text
          x={labelColW / 2}
          y={yFuncTop + funcRowH / 2 + 5}
          textAnchor="middle"
          fontSize="14"
          fontStyle="italic"
          fontWeight="600"
          fill="#0f172a"
        >
          {formatVariationToken(spec.func_label || "f(x)")}
        </text>

        {/* Hatched intervals ("h") */}
        {points.slice(0, -1).map((_, idx) => {
          const sign = spec.interval_signs[idx] ?? "";
          if (sign !== "h") return null;
          const xStart = idx === 0 ? labelColW + 1 : colPositions[idx] + 4;
          const xEnd = idx === points.length - 2 ? width - 1 : colPositions[idx + 1] - 4;
          const hatchW = Math.max(0, xEnd - xStart);
          return (
            <g key={`hatch-${idx}`}>
              {spec.show_deriv_row && (
                <rect
                  x={xStart}
                  y={yDerivTop + 1}
                  width={hatchW}
                  height={derivRowH - 2}
                  fill={`url(#${hatchPatternId})`}
                />
              )}
              <rect
                x={xStart}
                y={yFuncTop + 1}
                width={hatchW}
                height={funcRowH - 2}
                fill={`url(#${hatchPatternId})`}
              />
            </g>
          );
        })}

        {/* x row values */}
        {points.map((pt, idx) => (
          <text
            key={`x-${idx}`}
            x={colPositions[idx]}
            y={yXTop + xRowH / 2 + 5}
            textAnchor="middle"
            fontSize="14"
            fontWeight="500"
            fill="#0f172a"
          >
            {formatVariationToken(pt.x)}
          </text>
        ))}

        {/* f'(x) marks & signs */}
        {spec.show_deriv_row && (
          <g>
            {points.map((pt, idx) => {
              const cx = colPositions[idx];
              if (pt.deriv_mark === "0") {
                return (
                  <text
                    key={`dm-${idx}`}
                    x={cx}
                    y={yDerivTop + derivRowH / 2 + 5}
                    textAnchor="middle"
                    fontSize="14"
                    fill="#0f172a"
                  >
                    0
                  </text>
                );
              }
              if (pt.deriv_mark === "d") {
                return (
                  <g key={`dm-${idx}`}>
                    <line
                      x1={cx - 2.5}
                      y1={yDerivTop + 3}
                      x2={cx - 2.5}
                      y2={yDerivTop + derivRowH - 3}
                      stroke="#0f172a"
                      strokeWidth={1.3}
                    />
                    <line
                      x1={cx + 2.5}
                      y1={yDerivTop + 3}
                      x2={cx + 2.5}
                      y2={yDerivTop + derivRowH - 3}
                      stroke="#0f172a"
                      strokeWidth={1.3}
                    />
                  </g>
                );
              }
              return null;
            })}

            {points.slice(0, -1).map((_, idx) => {
              const sign = spec.interval_signs[idx] ?? "";
              if (!sign || sign === "h") return null;
              const midX = (colPositions[idx] + colPositions[idx + 1]) / 2;
              return (
                <text
                  key={`sign-${idx}`}
                  x={midX}
                  y={yDerivTop + derivRowH / 2 + 6}
                  textAnchor="middle"
                  fontSize="16"
                  fontWeight="600"
                  fill="#0f172a"
                >
                  {sign}
                </text>
              );
            })}
          </g>
        )}

        {/* f(x) values & vertical double-bars */}
        {points.map((pt, idx) => {
          const cx = colPositions[idx];
          if (pt.y_pos === "d_both") {
            const leftPos = pt.y_left_pos ?? "bot";
            const rightPos = pt.y_right_pos ?? "top";
            return (
              <g key={`fx-${idx}`}>
                <line
                  x1={cx - 2.5}
                  y1={yFuncTop + 4}
                  x2={cx - 2.5}
                  y2={yFuncTop + funcRowH - 4}
                  stroke="#0f172a"
                  strokeWidth={1.3}
                />
                <line
                  x1={cx + 2.5}
                  y1={yFuncTop + 4}
                  x2={cx + 2.5}
                  y2={yFuncTop + funcRowH - 4}
                  stroke="#0f172a"
                  strokeWidth={1.3}
                />
                {pt.y_left && (
                  <text
                    x={cx - 10}
                    y={yPosToPixel(leftPos)}
                    textAnchor="end"
                    fontSize="14"
                    fill="#0f172a"
                  >
                    {formatVariationToken(pt.y_left)}
                  </text>
                )}
                {pt.y_right && (
                  <text
                    x={cx + 10}
                    y={yPosToPixel(rightPos)}
                    textAnchor="start"
                    fontSize="14"
                    fill="#0f172a"
                  >
                    {formatVariationToken(pt.y_right)}
                  </text>
                )}
              </g>
            );
          }

          return (
            <text
              key={`fx-${idx}`}
              x={cx}
              y={yPosToPixel(pt.y_pos)}
              textAnchor="middle"
              fontSize="14"
              fill="#0f172a"
            >
              {formatVariationToken(pt.y_text)}
            </text>
          );
        })}

        {/* Variation arrows between points */}
        {points.slice(0, -1).map((pt, idx) => {
          const nextPt = points[idx + 1];
          const sign = spec.interval_signs[idx] ?? "";
          const explicitArrow = spec.interval_arrows?.[idx];
          if (sign === "h" || explicitArrow === "none") return null;

          const startPad = pt.y_pos === "d_both" ? 36 : 22;
          const endPad = nextPt.y_pos === "d_both" ? 36 : 22;
          const x1 = colPositions[idx] + startPad;
          const x2 = colPositions[idx + 1] - endPad;
          if (x2 <= x1 + 8) return null;

          let y1 = arrowYFromPos(getStartYKey(pt));
          let y2 = arrowYFromPos(getEndYKey(nextPt));

          if (explicitArrow === "up" && y2 >= y1) {
            y1 = arrowYFromPos("bot");
            y2 = arrowYFromPos("top");
          } else if (explicitArrow === "down" && y2 <= y1) {
            y1 = arrowYFromPos("top");
            y2 = arrowYFromPos("bot");
          }

          return (
            <line
              key={`arrow-${idx}`}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke="#1e293b"
              strokeWidth={1.5}
              markerEnd={`url(#${arrowMarkerId})`}
            />
          );
        })}
      </svg>
    </div>
  );
}
