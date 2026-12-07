import type { BrandingProfile } from "../../api/types";

export interface BrandingFormState {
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

export function emptyForm(): BrandingFormState {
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

export function formFromProfile(p: BrandingProfile): BrandingFormState {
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
