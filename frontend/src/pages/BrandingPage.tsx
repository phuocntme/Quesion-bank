import { useState } from "react";
import { AlertCircle, Check, Edit2, ImagePlus, Palette, Plus, Trash2 } from "lucide-react";
import {
  uploadAssetFile,
  useBrandingProfiles,
  useCreateBranding,
  useDeleteBranding,
  useUpdateBranding,
} from "../api/hooks";
import type { BrandingProfile } from "../api/types";
import { FONT_FAMILY_LABELS } from "../utils/labels";

interface BrandingFormState {
  mode: "create" | "edit";
  id?: string;
  name: string;
  is_default: boolean;
  org_name: string;
  author_name: string;
  contact_info: string;
  website: string;
  font_family: string;
  primary_color_hex: string;
  accent_color_hex: string;
  logo_asset_id: string | null;
  logo_preview_url: string | null;
  watermark_text: string;
  watermark_logo_asset_id: string | null;
  watermark_logo_preview_url: string | null;
  watermark_opacity: number;
  header_template: string;
  footer_template: string;
}

function emptyForm(): BrandingFormState {
  return {
    mode: "create",
    name: "",
    is_default: false,
    org_name: "",
    author_name: "",
    contact_info: "",
    website: "",
    font_family: "tex_gyre_termes",
    primary_color_hex: "#1E3A8A",
    accent_color_hex: "#C62828",
    logo_asset_id: null,
    logo_preview_url: null,
    watermark_text: "",
    watermark_logo_asset_id: null,
    watermark_logo_preview_url: null,
    watermark_opacity: 0.06,
    header_template: "",
    footer_template: "",
  };
}

function formFromProfile(p: BrandingProfile): BrandingFormState {
  return {
    mode: "edit",
    id: p.id,
    name: p.name,
    is_default: p.is_default,
    org_name: p.org_name ?? "",
    author_name: p.author_name ?? "",
    contact_info: p.contact_info ?? "",
    website: p.website ?? "",
    font_family: p.font_family,
    primary_color_hex: p.primary_color_hex,
    accent_color_hex: p.accent_color_hex,
    logo_asset_id: p.logo_asset_id ?? null,
    logo_preview_url: null,
    watermark_text: p.watermark_text ?? "",
    watermark_logo_asset_id: p.watermark_logo_asset_id ?? null,
    watermark_logo_preview_url: null,
    watermark_opacity: p.watermark_opacity,
    header_template: p.header_template ?? "",
    footer_template: p.footer_template ?? "",
  };
}

export function BrandingPage() {
  const { data: profiles = [], isLoading } = useBrandingProfiles();
  const createProfile = useCreateBranding();
  const updateProfile = useUpdateBranding();
  const deleteProfile = useDeleteBranding();

  const [form, setForm] = useState<BrandingFormState | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const previewTarget = form ?? (profiles[0] ? formFromProfile(profiles[0]) : emptyForm());

  async function handleUploadLogo(kind: "logo" | "watermark", input: HTMLInputElement) {
    const file = input.files?.[0];
    if (!file || !form) return;
    setErrorMsg(null);
    try {
      const asset = await uploadAssetFile(file);
      if (kind === "logo") {
        setForm({ ...form, logo_asset_id: asset.id, logo_preview_url: asset.url });
      } else {
        setForm({
          ...form,
          watermark_logo_asset_id: asset.id,
          watermark_logo_preview_url: asset.url,
        });
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Tải ảnh logo thất bại.");
    } finally {
      input.value = "";
    }
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    setStatusMsg(null);
    setErrorMsg(null);
    const payload = {
      name: form.name.trim(),
      is_default: form.is_default,
      org_name: form.org_name.trim() || null,
      author_name: form.author_name.trim() || null,
      contact_info: form.contact_info.trim() || null,
      website: form.website.trim() || null,
      font_family: form.font_family,
      primary_color_hex: form.primary_color_hex,
      accent_color_hex: form.accent_color_hex,
      logo_asset_id: form.logo_asset_id,
      watermark_text: form.watermark_text.trim() || null,
      watermark_logo_asset_id: form.watermark_logo_asset_id,
      watermark_opacity: form.watermark_opacity,
      header_template: form.header_template.trim() || null,
      footer_template: form.footer_template.trim() || null,
    };

    try {
      if (form.mode === "create") {
        await createProfile.mutateAsync(payload);
        setStatusMsg("Đã tạo hồ sơ thương hiệu mới.");
      } else if (form.id) {
        await updateProfile.mutateAsync({ id: form.id, ...payload });
        setStatusMsg("Đã cập nhật hồ sơ thương hiệu.");
      }
      setForm(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu hồ sơ thương hiệu thất bại.");
    }
  }

  async function handleDelete(p: BrandingProfile) {
    if (!window.confirm(`Bạn có chắc chắn muốn xóa hồ sơ "${p.name}"?`)) return;
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await deleteProfile.mutateAsync(p.id);
      setStatusMsg("Đã xóa hồ sơ thương hiệu.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể xóa hồ sơ thương hiệu.");
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Hồ sơ thương hiệu (Branding)</h2>
          <p className="text-sm text-slate-500">
            Tùy biến font chữ XeLaTeX tiếng Việt, màu nhấn đáp án, tiêu đề, logo và watermark khi xuất PDF/DOCX.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            setErrorMsg(null);
            setStatusMsg(null);
            setForm(emptyForm());
          }}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          Tạo hồ sơ mới
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {statusMsg}
        </div>
      )}

      {errorMsg && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-7">
          {form ? (
            <form
              onSubmit={handleSave}
              className="space-y-4 rounded-xl border border-blue-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                <h3 className="text-sm font-bold text-slate-900 uppercase">
                  {form.mode === "create" ? "Thêm hồ sơ thương hiệu" : "Chỉnh sửa hồ sơ"}
                </h3>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        primary_color_hex: "#1E3A8A",
                        accent_color_hex: "#C62828",
                      })
                    }
                    className="rounded border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-800 hover:bg-rose-100"
                  >
                    Đỏ chuẩn (#C62828)
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        primary_color_hex: "#1F2937",
                        accent_color_hex: "#1F2937",
                      })
                    }
                    className="rounded border border-slate-300 bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-800 hover:bg-slate-200"
                  >
                    In đen trắng (#1F2937)
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Tên hồ sơ *
                  </label>
                  <input
                    type="text"
                    required
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="VD: Tổ Toán THPT - Mẫu chuẩn"
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Đơn vị / Trường
                  </label>
                  <input
                    type="text"
                    value={form.org_name}
                    onChange={(e) => setForm({ ...form, org_name: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Tác giả / Tổ bộ môn
                  </label>
                  <input
                    type="text"
                    value={form.author_name}
                    onChange={(e) => setForm({ ...form, author_name: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Liên hệ</label>
                  <input
                    type="text"
                    value={form.contact_info}
                    onChange={(e) => setForm({ ...form, contact_info: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Website</label>
                  <input
                    type="text"
                    value={form.website}
                    onChange={(e) => setForm({ ...form, website: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Phông chữ OpenType (XeLaTeX)
                  </label>
                  <select
                    value={form.font_family}
                    onChange={(e) => setForm({ ...form, font_family: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  >
                    {Object.entries(FONT_FAMILY_LABELS).map(([k, label]) => (
                      <option key={k} value={k}>
                        {label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Màu chủ đạo (Header / Bảng)
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      value={form.primary_color_hex}
                      onChange={(e) => setForm({ ...form, primary_color_hex: e.target.value })}
                      className="h-8 w-10 cursor-pointer rounded border border-slate-300 p-0.5"
                    />
                    <input
                      type="text"
                      value={form.primary_color_hex}
                      onChange={(e) => setForm({ ...form, primary_color_hex: e.target.value })}
                      className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Màu nhấn đáp án (full_solution)
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      value={form.accent_color_hex}
                      onChange={(e) => setForm({ ...form, accent_color_hex: e.target.value })}
                      className="h-8 w-10 cursor-pointer rounded border border-slate-300 p-0.5"
                    />
                    <input
                      type="text"
                      value={form.accent_color_hex}
                      onChange={(e) => setForm({ ...form, accent_color_hex: e.target.value })}
                      className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Logo chính</label>
                  <div className="flex items-center gap-2">
                    <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs hover:bg-slate-50">
                      <ImagePlus className="h-3.5 w-3.5" /> Tải logo
                      <input
                        type="file"
                        accept="image/*,.svg"
                        className="hidden"
                        onChange={(e) => void handleUploadLogo("logo", e.currentTarget)}
                      />
                    </label>
                    {form.logo_asset_id && (
                      <button
                        type="button"
                        onClick={() =>
                          setForm({ ...form, logo_asset_id: null, logo_preview_url: null })
                        }
                        className="text-xs text-red-600 hover:underline"
                      >
                        Gỡ logo
                      </button>
                    )}
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Logo chìm (Watermark)
                  </label>
                  <div className="flex items-center gap-2">
                    <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs hover:bg-slate-50">
                      <ImagePlus className="h-3.5 w-3.5" /> Tải ảnh chìm
                      <input
                        type="file"
                        accept="image/*,.svg"
                        className="hidden"
                        onChange={(e) => void handleUploadLogo("watermark", e.currentTarget)}
                      />
                    </label>
                    {form.watermark_logo_asset_id && (
                      <button
                        type="button"
                        onClick={() =>
                          setForm({
                            ...form,
                            watermark_logo_asset_id: null,
                            watermark_logo_preview_url: null,
                          })
                        }
                        className="text-xs text-red-600 hover:underline"
                      >
                        Gỡ ảnh chìm
                      </button>
                    )}
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Chữ chìm (Watermark Text)
                  </label>
                  <input
                    type="text"
                    value={form.watermark_text}
                    onChange={(e) => setForm({ ...form, watermark_text: e.target.value })}
                    placeholder="VD: TOÁN THPT - IRIS MATH"
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Độ mờ Watermark ({Math.round(form.watermark_opacity * 100)}%)
                  </label>
                  <input
                    type="range"
                    min={0}
                    max={0.4}
                    step={0.01}
                    value={form.watermark_opacity}
                    onChange={(e) =>
                      setForm({ ...form, watermark_opacity: Number(e.target.value) })
                    }
                    className="w-full"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Mẫu đầu trang (Header)
                  </label>
                  <input
                    type="text"
                    value={form.header_template}
                    onChange={(e) => setForm({ ...form, header_template: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Mẫu chân trang (Footer)
                  </label>
                  <input
                    type="text"
                    value={form.footer_template}
                    onChange={(e) => setForm({ ...form, footer_template: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                  />
                </div>
              </div>

              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={form.is_default}
                  onChange={(e) => setForm({ ...form, is_default: e.target.checked })}
                />
                Đặt làm hồ sơ thương hiệu mặc định
              </label>

              <div className="flex justify-end gap-2 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={() => setForm(null)}
                  className="rounded-lg border border-slate-300 px-4 py-1.5 text-sm text-slate-700"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={createProfile.isPending || updateProfile.isPending}
                  className="rounded-lg bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  Lưu hồ sơ
                </button>
              </div>
            </form>
          ) : isLoading ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              Đang tải danh sách hồ sơ thương hiệu...
            </div>
          ) : (
            <div className="space-y-3">
              {profiles.map((p) => (
                <div
                  key={p.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <Palette className="h-4 w-4 text-slate-600" />
                      <span className="font-semibold text-slate-900">{p.name}</span>
                      {p.is_default && (
                        <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                          <Check className="h-3 w-3" /> Mặc định
                        </span>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
                      <span>Font: {FONT_FAMILY_LABELS[p.font_family] ?? p.font_family}</span>
                      <span className="inline-flex items-center gap-1">
                        Chính:
                        <span
                          className="inline-block h-3 w-3 rounded border border-slate-300"
                          style={{ backgroundColor: p.primary_color_hex }}
                        />
                        {p.primary_color_hex}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        Nhấn:
                        <span
                          className="inline-block h-3 w-3 rounded border border-slate-300"
                          style={{ backgroundColor: p.accent_color_hex }}
                        />
                        {p.accent_color_hex}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setErrorMsg(null);
                        setStatusMsg(null);
                        setForm(formFromProfile(p));
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                      Chỉnh sửa
                    </button>
                    <button
                      type="button"
                      disabled={p.is_default || deleteProfile.isPending}
                      onClick={() => void handleDelete(p)}
                      title={
                        p.is_default ? "Không thể xóa hồ sơ mặc định" : "Xóa hồ sơ thương hiệu"
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-500 hover:bg-red-50 hover:text-red-700 disabled:opacity-40"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Xóa
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Live Visual Preview */}
        <div className="lg:col-span-5">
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
                    <div
                      className="font-bold"
                      style={{ color: previewTarget.primary_color_hex }}
                    >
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
        </div>
      </div>
    </div>
  );
}
