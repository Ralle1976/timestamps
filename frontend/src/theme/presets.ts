/**
 * Tenant Theme Presets & Color Math
 *
 * Palette presets, hex/color math and branding helpers behind the dynamic
 * `primary.*`, `surface.*` and `ink.*` tokens across Light (daylight) and Dark
 * (night-shift) modes. The DOM sync lives in domTheme.ts.
 */

import { THEME_PRESETS } from './brandPresets';
import { BRUSHED_GRAPHITE, GRAPHITE_DEEP, GRAPHITE_SATIN } from './brushedGraphite';

import type {
  BrandingSettings,
  ThemePresetKey,
  UiVariantKey,
  UiVariantMeta,
} from '../types';

export type ColorMode = 'light' | 'dark';

export const DEFAULT_THEME_PRESET: ThemePresetKey = 'buero_smaragd';
export const DEFAULT_UI_VARIANT: UiVariantKey = 'saas_modern';
export const DEFAULT_BRAND_NAME = 'TimeStamps';

export const DEFAULT_BRANDING: BrandingSettings = {
  theme_preset: DEFAULT_THEME_PRESET,
  brand_accent_hex: null,
  brand_name_override: null,
  ui_variant: DEFAULT_UI_VARIANT,
};

export const UI_VARIANTS: Record<UiVariantKey, UiVariantMeta> = {
  werkbank_klar: {
    key: 'werkbank_klar',
    label: 'Werkbank Klar',
    description: 'Präzise 8px-Kanten, ruhige Papier-Flächen und ausgewogene Touch-Polsterung.',
    badge: 'Klassisch',
    radiusLabel: '8px Klassisch',
    densityLabel: 'Ausgewogen',
  },
  saas_modern: {
    key: 'saas_modern',
    label: 'Modernes Glas-Studio',
    description: 'Weiche 14px-Radien, Apple/Google-Frost-Glas-Ebenen und feine Tiefenstaffelung.',
    badge: 'Standard · Glas-Studio',
    radiusLabel: '14px Weich',
    densityLabel: 'Luftig',
  },
  leitstand_kompakt: {
    key: 'leitstand_kompakt',
    label: 'Leitstand Kompakt',
    description: 'Schmale Zeilen und kantige 4px-Boxen für Disponenten, Bauleiter & Lohnbüro.',
    badge: 'Profi-Dichte',
    radiusLabel: '4px Kantig',
    densityLabel: 'Kompakt',
  },
  kontrast_barrierefrei: {
    key: 'kontrast_barrierefrei',
    label: 'Kontrast Plus (Baustelle)',
    description: 'Verstärkte 2px-Rahmen und deutliche Fokus-Ringe für Sonnenlicht & Barrierefreiheit.',
    badge: 'Outdoor / A11y',
    radiusLabel: '6px Markant',
    densityLabel: 'Kontraststark',
  },
  brushed_graphite: BRUSHED_GRAPHITE,
};

export const UI_VARIANT_LIST: UiVariantMeta[] = [
  UI_VARIANTS.werkbank_klar,
  UI_VARIANTS.saas_modern,
  UI_VARIANTS.leitstand_kompakt,
  UI_VARIANTS.kontrast_barrierefrei,
  UI_VARIANTS.brushed_graphite,
];

export { THEME_PRESETS, THEME_PRESET_LIST } from './brandPresets';

const SHORT_HEX_RE = /^#?([0-9a-fA-F]{3})$/;
const FULL_HEX_RE = /^#?([0-9a-fA-F]{6})$/;

export function isThemePresetKey(value: unknown): value is ThemePresetKey {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(THEME_PRESETS, value);
}

export function isUiVariantKey(value: unknown): value is UiVariantKey {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(UI_VARIANTS, value);
}

/** Brushed Graphite has no light base: Hell/Dunkel only switches the depth. */
export function isDarkBase(uiVariant: UiVariantKey, colorMode: ColorMode): boolean {
  return colorMode === 'dark' || uiVariant === 'brushed_graphite';
}

// The surface a page shows. Graphite brings its own dark base and takes only the
// accent from the preset. Shared by the DOM sync and the swatches on the design card.
export function resolveSurfaces(
  uiVariant: UiVariantKey,
  presetKey: ThemePresetKey,
  colorMode: ColorMode
) {
  const preset = THEME_PRESETS[presetKey];
  const palette = isDarkBase(uiVariant, colorMode) ? preset.dark : preset.light;
  const base =
    uiVariant === 'brushed_graphite' ? (colorMode === 'dark' ? GRAPHITE_DEEP : GRAPHITE_SATIN) : palette;
  return { palette, base };
}

export function normalizeHex(input: string | null | undefined): string | null {
  if (typeof input !== 'string') return null;
  const trimmed = input.trim();
  if (!trimmed) return null;

  const fullMatch = FULL_HEX_RE.exec(trimmed);
  if (fullMatch) {
    return `#${fullMatch[1].toUpperCase()}`;
  }

  const shortMatch = SHORT_HEX_RE.exec(trimmed);
  if (shortMatch) {
    const [r, g, b] = shortMatch[1].toUpperCase().split('');
    return `#${r}${r}${g}${g}${b}${b}`;
  }

  return null;
}

export function isValidHex(input: string | null | undefined): boolean {
  return normalizeHex(input) !== null;
}

export function hexToRgbTuple(hex: string): [number, number, number] {
  const normalized = normalizeHex(hex) ?? THEME_PRESETS[DEFAULT_THEME_PRESET].light.accent;
  const raw = normalized.slice(1);
  return [
    parseInt(raw.slice(0, 2), 16),
    parseInt(raw.slice(2, 4), 16),
    parseInt(raw.slice(4, 6), 16),
  ];
}

function tupleToHex([r, g, b]: [number, number, number]): string {
  const clamp = (v: number) => Math.max(0, Math.min(255, Math.round(v)));
  return (
    '#' +
    [clamp(r), clamp(g), clamp(b)]
      .map((n) => n.toString(16).padStart(2, '0').toUpperCase())
      .join('')
  );
}

export function rgbString(hex: string): string {
  const [r, g, b] = hexToRgbTuple(hex);
  return `${r} ${g} ${b}`;
}

export function relativeLuminance(hex: string): number {
  const [r, g, b] = hexToRgbTuple(hex).map((channel) => {
    const c = channel / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(hexA: string, hexB: string): number {
  const lumA = relativeLuminance(hexA);
  const lumB = relativeLuminance(hexB);
  const lighter = Math.max(lumA, lumB);
  const darker = Math.min(lumA, lumB);
  return (lighter + 0.05) / (darker + 0.05);
}

function mixHex(hexA: string, hexB: string, weightB: number): string {
  const t = Math.max(0, Math.min(1, weightB));
  const [r1, g1, b1] = hexToRgbTuple(hexA);
  const [r2, g2, b2] = hexToRgbTuple(hexB);
  return tupleToHex([
    r1 + (r2 - r1) * t,
    g1 + (g2 - g1) * t,
    b1 + (b2 - b1) * t,
  ]);
}

export interface AccentScale {
  50: string;
  100: string;
  200: string;
  300: string;
  400: string;
  500: string;
  600: string;
  700: string;
  800: string;
  900: string;
  accent: string;
  hover: string;
  subtle: string;
  contrast: string;
  accentText: string;
}

const DARK_SURFACE_REF = THEME_PRESETS[DEFAULT_THEME_PRESET].dark.surface;
const DARK_CANVAS_REF = THEME_PRESETS[DEFAULT_THEME_PRESET].dark.canvas;
export const DARK_INK_REF = THEME_PRESETS[DEFAULT_THEME_PRESET].dark.canvas;

/**
 * Computes an accessible 50..900 accent scale from a base hex color.
 * In dark mode, automatically lifts dark/saturated brand colors so contrast
 * against dark surfaces stays >= 5.2:1 (well above WCAG AA 4.5:1).
 */
export function deriveAccentScale(hex: string, isDark: boolean): AccentScale {
  const defaultPreset = THEME_PRESETS[DEFAULT_THEME_PRESET];
  const fallback = isDark ? defaultPreset.dark.accent : defaultPreset.light.accent;
  const safeBase = normalizeHex(hex) ?? fallback;

  if (!isDark) {
    const subtle = mixHex(safeBase, '#FFFFFF', 0.9);
    const hover = mixHex(safeBase, '#000000', 0.22);
    const contrast =
      contrastRatio('#FFFFFF', safeBase) >= contrastRatio(DARK_INK_REF, safeBase)
        ? '#FFFFFF'
        : DARK_INK_REF;
    let accentText = mixHex(safeBase, '#000000', 0.58);
    for (let step = 0; step <= 0.95; step += 0.02) {
      const candidate = mixHex(safeBase, '#000000', step);
      if (contrastRatio(candidate, subtle) >= 5.5 && contrastRatio(candidate, '#FFFFFF') >= 5.5) {
        accentText = candidate;
        break;
      }
    }

    return {
      50: subtle,
      100: mixHex(safeBase, '#FFFFFF', 0.8),
      200: mixHex(safeBase, '#FFFFFF', 0.62),
      300: mixHex(safeBase, '#FFFFFF', 0.42),
      400: mixHex(safeBase, '#FFFFFF', 0.22),
      500: mixHex(safeBase, '#FFFFFF', 0.08),
      600: safeBase,
      700: hover,
      800: mixHex(safeBase, '#000000', 0.38),
      900: mixHex(safeBase, '#000000', 0.58),
      accent: safeBase,
      hover,
      subtle,
      contrast,
      accentText,
    };
  }

  let accent = safeBase;
  if (contrastRatio(accent, DARK_SURFACE_REF) < 5.2) {
    for (let step = 0.05; step <= 0.92; step += 0.03) {
      const candidate = mixHex(safeBase, '#FFFFFF', step);
      if (contrastRatio(candidate, DARK_SURFACE_REF) >= 5.2) {
        accent = candidate;
        break;
      }
    }
    if (contrastRatio(accent, DARK_SURFACE_REF) < 4.5) {
      accent = mixHex(safeBase, '#FFFFFF', 0.72);
    }
  }

  const subtle = mixHex(accent, DARK_CANVAS_REF, 0.84);
  const bg100 = mixHex(accent, DARK_CANVAS_REF, 0.76);
  const darkerHover = mixHex(accent, '#000000', 0.12);
  const hover =
    contrastRatio(darkerHover, DARK_SURFACE_REF) >= 4.8
      ? darkerHover
      : mixHex(accent, '#FFFFFF', 0.18);
  const contrast =
    contrastRatio(DARK_INK_REF, accent) >= contrastRatio('#FFFFFF', accent)
      ? DARK_INK_REF
      : '#FFFFFF';
  let accentText = mixHex(accent, '#FFFFFF', 0.75);
  for (let step = 0; step <= 0.95; step += 0.02) {
    const candidate = mixHex(accent, '#FFFFFF', step);
    if (
      contrastRatio(candidate, DARK_SURFACE_REF) >= 6.5 &&
      contrastRatio(candidate, subtle) >= 5.5 &&
      contrastRatio(candidate, bg100) >= 5.5
    ) {
      accentText = candidate;
      break;
    }
  }

  return {
    50: subtle,
    100: bg100,
    200: mixHex(accent, DARK_CANVAS_REF, 0.62),
    300: mixHex(accent, DARK_CANVAS_REF, 0.45),
    400: mixHex(accent, '#FFFFFF', 0.16),
    500: mixHex(accent, '#FFFFFF', 0.08),
    600: accent,
    700: hover,
    800: mixHex(accent, '#FFFFFF', 0.32),
    900: mixHex(accent, '#FFFFFF', 0.5),
    accent,
    hover,
    subtle,
    contrast,
    accentText,
  };
}

export function resolveBrandName(brandNameOverride: string | null | undefined): string {
  const trimmed = typeof brandNameOverride === 'string' ? brandNameOverride.trim() : '';
  return trimmed || DEFAULT_BRAND_NAME;
}

export function sanitizeBranding(
  input: Partial<BrandingSettings> | null | undefined
): BrandingSettings {
  const preset = isThemePresetKey(input?.theme_preset)
    ? input.theme_preset
    : DEFAULT_THEME_PRESET;
  const uiVariant = isUiVariantKey(input?.ui_variant)
    ? input.ui_variant
    : DEFAULT_UI_VARIANT;
  const accentHex = normalizeHex(input?.brand_accent_hex ?? null);
  const rawName = typeof input?.brand_name_override === 'string'
    ? input.brand_name_override.trim().slice(0, 64)
    : '';

  return {
    theme_preset: preset,
    brand_accent_hex: accentHex,
    brand_name_override: rawName || null,
    ui_variant: uiVariant,
    ...(input?.updated_at !== undefined ? { updated_at: input.updated_at } : {}),
  };
}

export function isSameBranding(a: BrandingSettings, b: BrandingSettings): boolean {
  const normA = sanitizeBranding(a);
  const normB = sanitizeBranding(b);
  return (
    normA.theme_preset === normB.theme_preset &&
    normA.brand_accent_hex === normB.brand_accent_hex &&
    normA.brand_name_override === normB.brand_name_override &&
    normA.ui_variant === normB.ui_variant
  );
}

