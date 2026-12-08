import { useRef, useState } from "react";
import { Crop, Eraser, FunctionSquare, ScanText } from "lucide-react";

export interface NormalizedBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export function clampNormalized(v: number): number {
  if (Number.isNaN(v)) return 0;
  return Math.max(0, Math.min(1, Math.round(v * 10000) / 10000));
}

export function computeNormalizedBox(
  startX: number,
  startY: number,
  endX: number,
  endY: number,
  width: number,
  height: number,
): NormalizedBox | null {
  if (width <= 0 || height <= 0) return null;
  const x1 = clampNormalized(Math.min(startX, endX) / width);
  const y1 = clampNormalized(Math.min(startY, endY) / height);
  const x2 = clampNormalized(Math.max(startX, endX) / width);
  const y2 = clampNormalized(Math.max(startY, endY) / height);
  if (x2 - x1 < 0.01 || y2 - y1 < 0.01) return null;
  return { x1, y1, x2, y2 };
}

interface RegionCropCanvasProps {
  imageUrl: string;
  pageNumber: number;
  busy?: boolean;
  onAction: (action: "crop_figure" | "ocr_formula" | "ocr_text", box: NormalizedBox) => void;
}

export function RegionCropCanvas({
  imageUrl,
  pageNumber,
  busy = false,
  onAction,
}: RegionCropCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(null);
  const [box, setBox] = useState<NormalizedBox | null>(null);

  function getLocalCoords(clientX: number, clientY: number) {
    const el = containerRef.current;
    if (!el) return null;
    const rect = el.getBoundingClientRect();
    return {
      x: Math.max(0, Math.min(rect.width, clientX - rect.left)),
      y: Math.max(0, Math.min(rect.height, clientY - rect.top)),
      width: rect.width,
      height: rect.height,
    };
  }

  function handlePointerDown(e: React.PointerEvent<HTMLDivElement>) {
    if (e.button !== 0) return;
    const coords = getLocalCoords(e.clientX, e.clientY);
    if (!coords) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    setDragStart({ x: coords.x, y: coords.y });
    setBox(null);
  }

  function handlePointerMove(e: React.PointerEvent<HTMLDivElement>) {
    if (!dragStart) return;
    const coords = getLocalCoords(e.clientX, e.clientY);
    if (!coords) return;
    const next = computeNormalizedBox(
      dragStart.x,
      dragStart.y,
      coords.x,
      coords.y,
      coords.width,
      coords.height,
    );
    if (next) setBox(next);
  }

  function handlePointerUp(e: React.PointerEvent<HTMLDivElement>) {
    if (!dragStart) return;
    const coords = getLocalCoords(e.clientX, e.clientY);
    if (coords) {
      const next = computeNormalizedBox(
        dragStart.x,
        dragStart.y,
        coords.x,
        coords.y,
        coords.width,
        coords.height,
      );
      setBox(next);
    }
    setDragStart(null);
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
  }

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
        <span className="font-medium text-slate-700">
          Kéo chuột trực tiếp trên ảnh Trang {pageNumber} để khoanh vùng cắt hình 300-DPI hoặc OCR vùng
        </span>
        {box && (
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              disabled={busy}
              onClick={() => onAction("crop_figure", box)}
              className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <Crop className="h-3.5 w-3.5" />
              Cắt hình 300-DPI
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => onAction("ocr_formula", box)}
              className="inline-flex items-center gap-1 rounded bg-blue-600 px-2.5 py-1 font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <FunctionSquare className="h-3.5 w-3.5" />
              OCR công thức
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => onAction("ocr_text", box)}
              className="inline-flex items-center gap-1 rounded bg-indigo-600 px-2.5 py-1 font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <ScanText className="h-3.5 w-3.5" />
              OCR văn bản
            </button>
            <button
              type="button"
              onClick={() => setBox(null)}
              className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 text-slate-600 hover:bg-slate-100"
              title="Xóa vùng chọn"
            >
              <Eraser className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </div>

      <div
        ref={containerRef}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        className="relative cursor-crosshair select-none overflow-hidden rounded-lg border border-slate-300 bg-white touch-none"
      >
        <img
          src={imageUrl}
          alt={`Trang ${pageNumber}`}
          draggable={false}
          className="block h-auto w-full pointer-events-none"
        />
        {box && (
          <div
            className="pointer-events-none absolute border-2 border-blue-600 bg-blue-500/15 shadow-xs"
            style={{
              left: `${box.x1 * 100}%`,
              top: `${box.y1 * 100}%`,
              width: `${(box.x2 - box.x1) * 100}%`,
              height: `${(box.y2 - box.y1) * 100}%`,
            }}
          />
        )}
      </div>
    </div>
  );
}
