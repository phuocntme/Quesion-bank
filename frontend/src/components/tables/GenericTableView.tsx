import type { GenericTableBlock } from "../../api/types";
import { MathText } from "../math/MathText";

function alignmentClass(align?: "left" | "center" | "right" | null): string {
  if (align === "center") return "text-center";
  if (align === "right") return "text-right";
  return "text-left";
}

export function GenericTableView({ block }: { block: GenericTableBlock }) {
  return (
    <div className="my-2 overflow-x-auto">
      <table className="w-full border-collapse border border-slate-300 bg-white text-sm">
        {block.headers.length > 0 && (
          <thead>
            <tr className="bg-slate-100">
              {block.headers.map((h, idx) => (
                <th
                  key={idx}
                  className={`border border-slate-300 px-3 py-1.5 font-semibold ${alignmentClass(block.alignments?.[idx])}`}
                >
                  <MathText text={h} />
                </th>
              ))}
            </tr>
          </thead>
        )}
        <tbody>
          {block.rows.map((row, rIdx) => (
            <tr key={rIdx}>
              {row.map((cell, cIdx) => (
                <td
                  key={cIdx}
                  className={`border border-slate-300 px-3 py-1.5 ${alignmentClass(block.alignments?.[cIdx])}`}
                >
                  <MathText text={cell} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
