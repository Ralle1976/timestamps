/**
 * Tenant Branding & Theme types.
 *
 * Split from api.ts (file-size governance); exported via types/index.ts.
 */

// ===== Tenant Branding & Theme (Contract: /branding, /settings/branding) =====
export type ThemePresetKey =
  | 'bau_orange'
  | 'industrie_blau'
  | 'buero_smaragd'
  | 'obsidian_gold'
  | 'alpin_graphit';

export type UiVariantKey =
  | 'werkbank_klar'
  | 'saas_modern'
  | 'leitstand_kompakt'
  | 'kontrast_barrierefrei'
  | 'brushed_graphite';

export interface UiVariantMeta {
  key: UiVariantKey;
  label: string;
  description: string;
  badge: string;
  radiusLabel: string;
  densityLabel: string;
}

export interface BrandingPaletteTokens {
  canvas: string;
  surface: string;
  surfaceSunken: string;
  border: string;
  borderStrong: string;
  text: string;
  textMuted: string;
  accent: string;
  accentHover: string;
  accentSubtle: string;
}

export interface BrandingPresetMeta {
  key: ThemePresetKey;
  label: string;
  description: string;
  light: BrandingPaletteTokens;
  dark: BrandingPaletteTokens;
}

export interface BrandingSettings {
  theme_preset: ThemePresetKey;
  brand_accent_hex: string | null;
  brand_name_override: string | null;
  ui_variant?: UiVariantKey;
  updated_at?: string | null;
}

export interface BrandingSettingsRequest {
  theme_preset: ThemePresetKey;
  brand_accent_hex: string | null;
  brand_name_override: string | null;
  ui_variant?: UiVariantKey;
}
