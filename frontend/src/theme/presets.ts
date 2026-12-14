/**
 * Tenant Theme Presets, Color Math & DOM Token Synchronizer
 *
 * Keeps CSS custom properties (--zr-*) and RGB channels synchronized with
 * Tailwind's dynamic `primary.*`, `surface.*`, and `ink.*` tokens across
 * Light (daylight) and Dark (night-shift) modes.
 */

import type {
  BrandingPresetMeta,
  BrandingSettings,
  ThemePresetKey,
  UiVariantKey,
  UiVariantMeta,
} from '../types';

export type ColorMode = 'light' | 'dark';

export const DEFAULT_THEME_PRESET: ThemePresetKey = 'bau_orange';
export const DEFAULT_UI_VARIANT: UiVariantKey = 'werkbank_klar';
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
    badge: 'Standard',
    radiusLabel: '8px Klassisch',
    densityLabel: 'Ausgewogen',
  },
  saas_modern: {
    key: 'saas_modern',
    label: 'Modernes SaaS-Studio',
    description: 'Weiche 14px-Radien, sanfte Schatten und luftige Karten für Büro & Agentur.',
    badge: 'Modern',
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
};

export const UI_VARIANT_LIST: UiVariantMeta[] = [
  UI_VARIANTS.werkbank_klar,
  UI_VARIANTS.saas_modern,
  UI_VARIANTS.leitstand_kompakt,
  UI_VARIANTS.kontrast_barrierefrei,
];

export const THEME_PRESETS: Record<ThemePresetKey, BrandingPresetMeta> = {
  bau_orange: {
    key: 'bau_orange',
    label: 'Bau-Orange',
    description: 'Kräftiges Sicherheitsorange für Baustelle, Handwerk & Außendienst',
    light: {
      canvas: '#F7F5F0',
      surface: '#FFFFFF',
      surfaceSunken: '#EFEBE3',
      border: '#D8D2C6',
      borderStrong: '#8A8375',
      text: '#1C1B18',
      textMuted: '#5E5A50',
      accent: '#C2410C',
      accentHover: '#9A3412',
      accentSubtle: '#FDF0E7',
    },
    dark: {
      canvas: '#14161A',
      surface: '#1B1E23',
      surfaceSunken: '#101216',
      border: '#2E333A',
      borderStrong: '#6B7484',
      text: '#ECEBE6',
      textMuted: '#A8A69E',
      accent: '#FB923C',
      accentHover: '#F97316',
      accentSubtle: '#2A1B12',
    },
  },
  industrie_blau: {
    key: 'industrie_blau',
    label: 'Industrie-Blau',
    description: 'Technisches Kobaltblau für Produktion, Logistik & Werkstätten',
    light: {
      canvas: '#F4F7FA',
      surface: '#FFFFFF',
      surfaceSunken: '#E8EEF5',
      border: '#CBD5E1',
      borderStrong: '#64748B',
      text: '#0F172A',
      textMuted: '#475569',
      accent: '#1D4ED8',
      accentHover: '#1E40AF',
      accentSubtle: '#EFF6FF',
    },
    dark: {
      canvas: '#151619',
      surface: '#1D1F24',
      surfaceSunken: '#0F1012',
      border: '#2F333D',
      borderStrong: '#6E7787',
      text: '#ECECE8',
      textMuted: '#A6ACB8',
      accent: '#60A5FA',
      accentHover: '#3B82F6',
      accentSubtle: '#1A2436',
    },
  },
  buero_smaragd: {
    key: 'buero_smaragd',
    label: 'Büro-Smaragd',
    description: 'Ruhiges Smaragdgrün für Verwaltung, Dienstleistung & Kanzleien',
    light: {
      canvas: '#F4F8F6',
      surface: '#FFFFFF',
      surfaceSunken: '#E6EFEA',
      border: '#C7DBD0',
      borderStrong: '#6B8577',
      text: '#111C17',
      textMuted: '#445B50',
      accent: '#047857',
      accentHover: '#065F46',
      accentSubtle: '#ECFDF5',
    },
    dark: {
      canvas: '#101715',
      surface: '#16201D',
      surfaceSunken: '#0B100E',
      border: '#273832',
      borderStrong: '#5E7C71',
      text: '#E6F0EC',
      textMuted: '#99B0A6',
      accent: '#34D399',
      accentHover: '#10B981',
      accentSubtle: '#122B22',
    },
  },
  obsidian_gold: {
    key: 'obsidian_gold',
    label: 'Obsidian-Gold',
    description: 'Kontraststarkes Bernstein-Gold auf tiefem Schiefer für Nachtschicht & Leitstand',
    light: {
      canvas: '#F9F7F2',
      surface: '#FFFFFF',
      surfaceSunken: '#EFEBE0',
      border: '#DCD5C4',
      borderStrong: '#827A66',
      text: '#1A1813',
      textMuted: '#5C5546',
      accent: '#92600A',
      accentHover: '#784E06',
      accentSubtle: '#FEF7E6',
    },
    dark: {
      canvas: '#141311',
      surface: '#1D1B18',
      surfaceSunken: '#0E0D0B',
      border: '#343028',
      borderStrong: '#7A7365',
      text: '#EFECE4',
      textMuted: '#AFA89B',
      accent: '#EAB308',
      accentHover: '#CA8A04',
      accentSubtle: '#2C230D',
    },
  },
  alpin_graphit: {
    key: 'alpin_graphit',
    label: 'Alpin-Graphit',
    description: 'Neutrales Schiefer-Graphit für maximale Sachlichkeit und Barrierefreiheit',
    light: {
      canvas: '#F6F7F9',
      surface: '#FFFFFF',
      surfaceSunken: '#EAEDF2',
      border: '#D1D5DB',
      borderStrong: '#6B7280',
      text: '#111827',
      textMuted: '#4B5563',
      accent: '#334155',
      accentHover: '#1E293B',
      accentSubtle: '#F1F5F9',
    },
    dark: {
      canvas: '#161617',
      surface: '#1F1F21',
      surfaceSunken: '#101011',
      border: '#333438',
      borderStrong: '#757780',
      text: '#ECECEB',
      textMuted: '#A8AAB0',
      accent: '#A1A8B3',
      accentHover: '#D1D5DB',
      accentSubtle: '#232428',
    },
  },
};

export const THEME_PRESET_LIST: BrandingPresetMeta[] = [
  THEME_PRESETS.bau_orange,
  THEME_PRESETS.industrie_blau,
  THEME_PRESETS.buero_smaragd,
  THEME_PRESETS.obsidian_gold,
  THEME_PRESETS.alpin_graphit,
];

const SHORT_HEX_RE = /^#?([0-9a-fA-F]{3})$/;
const FULL_HEX_RE = /^#?([0-9a-fA-F]{6})$/;

export function isThemePresetKey(value: unknown): value is ThemePresetKey {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(THEME_PRESETS, value);
}

export function isUiVariantKey(value: unknown): value is UiVariantKey {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(UI_VARIANTS, value);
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
  const normalized = normalizeHex(hex) ?? '#C2410C';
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
}

const DARK_SURFACE_REF = '#1B1E23';
const DARK_CANVAS_REF = '#14161A';
const DARK_INK_REF = '#111215';

/**
 * Computes an accessible 50..900 accent scale from a base hex color.
 * In dark mode, automatically lifts dark/saturated brand colors so contrast
 * against dark surfaces stays >= 5.2:1 (well above WCAG AA 4.5:1).
 */
export function deriveAccentScale(hex: string, isDark: boolean): AccentScale {
  const fallback = isDark ? THEME_PRESETS.bau_orange.dark.accent : THEME_PRESETS.bau_orange.light.accent;
  const safeBase = normalizeHex(hex) ?? fallback;

  if (!isDark) {
    const subtle = mixHex(safeBase, '#FFFFFF', 0.9);
    const hover = mixHex(safeBase, '#000000', 0.22);
    const contrast =
      contrastRatio('#FFFFFF', safeBase) >= contrastRatio(DARK_INK_REF, safeBase)
        ? '#FFFFFF'
        : DARK_INK_REF;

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
  const darkerHover = mixHex(accent, '#000000', 0.12);
  const hover =
    contrastRatio(darkerHover, DARK_SURFACE_REF) >= 4.8
      ? darkerHover
      : mixHex(accent, '#FFFFFF', 0.18);
  const contrast =
    contrastRatio(DARK_INK_REF, accent) >= contrastRatio('#FFFFFF', accent)
      ? DARK_INK_REF
      : '#FFFFFF';

  return {
    50: subtle,
    100: mixHex(accent, DARK_CANVAS_REF, 0.76),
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

const SIGNAL_TOKENS = {
  light: {
    success: '#15803D',
    successSubtle: '#F0FDF4',
    warning: '#A16207',
    warningSubtle: '#FEFCE8',
    danger: '#B91C1C',
    dangerSubtle: '#FEF2F2',
  },
  dark: {
    success: '#86EFAC',
    successSubtle: '#12261A',
    warning: '#FCD34D',
    warningSubtle: '#2B220F',
    danger: '#FCA5A5',
    dangerSubtle: '#2E1515',
  },
} as const;

export function applyTenantThemeToDom(
  branding: Pick<BrandingSettings, 'theme_preset' | 'brand_accent_hex' | 'brand_name_override' | 'ui_variant'>,
  colorMode: ColorMode
): void {
  if (typeof document === 'undefined' || !document.documentElement) {
    return;
  }

  const root = document.documentElement;
  const presetKey = isThemePresetKey(branding.theme_preset)
    ? branding.theme_preset
    : DEFAULT_THEME_PRESET;
  const variantKey = isUiVariantKey(branding.ui_variant)
    ? branding.ui_variant
    : DEFAULT_UI_VARIANT;
  const preset = THEME_PRESETS[presetKey];
  const isDark = colorMode === 'dark';
  const palette = isDark ? preset.dark : preset.light;
  const customHex = normalizeHex(branding.brand_accent_hex);
  const derived = deriveAccentScale(customHex ?? palette.accent, isDark);

  const effectiveAccent = customHex ? derived.accent : palette.accent;
  const effectiveHover = customHex ? derived.hover : palette.accentHover;
  const effectiveSubtle = customHex ? derived.subtle : palette.accentSubtle;
  const effectiveContrast =
    contrastRatio(DARK_INK_REF, effectiveAccent) >= contrastRatio('#FFFFFF', effectiveAccent)
      ? DARK_INK_REF
      : '#FFFFFF';
  const signals = isDark ? SIGNAL_TOKENS.dark : SIGNAL_TOKENS.light;

  root.setAttribute('data-theme', colorMode);
  root.setAttribute('data-ui-variant', variantKey);
  if (root.style) {
    root.style.colorScheme = colorMode;

    const setVar = (name: string, value: string) => {
      root.style.setProperty(name, value);
    };

    // Surface & Typography tokens
    setVar('--zr-canvas', palette.canvas);
    setVar('--zr-surface', palette.surface);
    setVar('--zr-surface-sunken', palette.surfaceSunken);
    setVar('--zr-border', palette.border);
    setVar('--zr-border-strong', palette.borderStrong);
    setVar('--zr-text', palette.text);
    setVar('--zr-text-muted', palette.textMuted);
    setVar('--zr-focus', palette.text);

    // Accent tokens
    setVar('--zr-accent', effectiveAccent);
    setVar('--zr-accent-hover', effectiveHover);
    setVar('--zr-accent-subtle', effectiveSubtle);
    setVar('--zr-accent-contrast', effectiveContrast);

    // Status tokens
    setVar('--zr-success', signals.success);
    setVar('--zr-warning', signals.warning);
    setVar('--zr-danger', signals.danger);

    // RGB channels for Tailwind opacity modifiers (e.g. bg-primary-600/20)
    setVar('--zr-canvas-rgb', rgbString(palette.canvas));
    setVar('--zr-surface-rgb', rgbString(palette.surface));
    setVar('--zr-surface-sunken-rgb', rgbString(palette.surfaceSunken));
    setVar('--zr-border-rgb', rgbString(palette.border));
    setVar('--zr-border-strong-rgb', rgbString(palette.borderStrong));
    setVar('--zr-text-rgb', rgbString(palette.text));
    setVar('--zr-text-muted-rgb', rgbString(palette.textMuted));

    setVar('--zr-accent-rgb', rgbString(effectiveAccent));
    setVar('--zr-accent-hover-rgb', rgbString(effectiveHover));
    setVar('--zr-accent-subtle-rgb', rgbString(effectiveSubtle));
    setVar('--zr-accent-100-rgb', rgbString(derived[100]));
    setVar('--zr-accent-200-rgb', rgbString(derived[200]));
    setVar('--zr-accent-300-rgb', rgbString(derived[300]));
    setVar('--zr-accent-400-rgb', rgbString(derived[400]));
    setVar('--zr-accent-500-rgb', rgbString(derived[500]));
    setVar('--zr-accent-800-rgb', rgbString(derived[800]));
    setVar('--zr-accent-900-rgb', rgbString(derived[900]));

    setVar('--zr-success-rgb', rgbString(signals.success));
    setVar('--zr-success-subtle-rgb', rgbString(signals.successSubtle));
    setVar('--zr-warning-rgb', rgbString(signals.warning));
    setVar('--zr-warning-subtle-rgb', rgbString(signals.warningSubtle));
    setVar('--zr-danger-rgb', rgbString(signals.danger));
    setVar('--zr-danger-subtle-rgb', rgbString(signals.dangerSubtle));
  }

  if (typeof document.querySelector === 'function') {
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute('content', isDark ? palette.canvas : effectiveAccent);
    }
  }
}
