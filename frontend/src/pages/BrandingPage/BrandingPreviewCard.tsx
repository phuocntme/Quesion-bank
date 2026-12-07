import { FONT_FAMILY_LABELS } from "../../utils/labels";
import type { BrandingFormState } from "./formUtils";

interface BrandingPreviewCardProps {
  previewTarget: BrandingFormState;
}

export function BrandingPreviewCard({ previewTarget }: BrandingPreviewCardProps) {
  return (
    <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="mb-3 text-xs font-bold tracking-wide text-slate-500 uppercase">
        Xem trước mẫu trang in (full_solution)
      </div>

      {previewTarget.watermark_text && (
        <div
          className="pointer-events-none absolute inset-0 flex items-center justify-center overflow-hidden select-none"
          style={{ opacity: previewTarget.watermark_opacity }}
        >
          <span className="-rotate-25 text-2xl font-extrabold tracking-widest text-slate-900 uppercase">
            {previewTarget.watermark_text}
          </span>
        </div>
      )}

      <div className="relative space-y-4 rounded-lg border border-slate-200 p-4 text-xs">
        <div
          className="flex items-center justify-between border-b-2 pb-2"
          style={{ borderColor: previewTarget.primary_color_hex }}
        >
          <div className="flex items-center gap-2">
            {previewTarget.logo_preview_url && (
              <img
                src={previewTarget.logo_preview_url}
                alt="Logo"
                className="h-8 w-8 rounded object-contain"
              />
            )}
            <div>
              <div className="font-bold" style={{ color: previewTarget.primary_color_hex }}>
                {previewTarget.org_name || "TRƯỜNG THPT CHUYÊN / TỔ TOÁN"}
              </div>
              <div className="text-[11px] text-slate-500">
                {previewTarget.author_name || "Giáo viên biên soạn"}
                {previewTarget.contact_info ? ` • ${previewTarget.contact_info}` : ""}
              </div>
            </div>
          </div>
          <span className="font-mono text-[10px] text-slate-400">
            {FONT_FAMILY_LABELS[previewTarget.font_family] ?? previewTarget.font_family}
          </span>
        </div>

        <div className="space-y-2">
          <div className="font-semibold text-slate-800">
            Câu 1 (MCQ): Nghiệm của phương trình 2x - 4 = 0 là:
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            <div className="rounded border border-slate-200 px-2 py-1">A. x = 1</div>
            <div
              className="flex items-center gap-1.5 rounded border px-2 py-1 font-bold"
              style={{ borderColor: previewTarget.accent_color_hex }}
            >
              <span
                className="inline-flex h-4 w-4 items-center justify-center rounded text-[10px] text-white"
                style={{ backgroundColor: previewTarget.accent_color_hex }}
              >
                B
              </span>
              <span style={{ color: previewTarget.accent_color_hex }}>x = 2</span>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between border-t border-slate-100 pt-2">
          <span>Câu 2 (Đúng/Sai): a) Hàm số đồng biến trên (0; 2)</span>
          <span
            className="rounded px-2 py-0.5 text-[11px] font-bold text-white"
            style={{ backgroundColor: previewTarget.accent_color_hex }}
          >
            Đúng
          </span>
        </div>

        <div className="flex items-center gap-2 border-t border-slate-100 pt-2">
          <span className="font-medium">Trả lời ngắn:</span>
          {["-", "1", ",", "2"].map((ch, idx) => (
            <span
              key={idx}
              className="inline-flex h-6 w-6 items-center justify-center rounded border-2 font-mono font-bold"
              style={{
                borderColor: previewTarget.accent_color_hex,
                color: previewTarget.accent_color_hex,
              }}
            >
              {ch}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
