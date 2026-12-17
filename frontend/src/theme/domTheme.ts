/**
 * DOM Theme Synchronizer
 *
 * Resolves the --zr-* CSS custom properties and RGB channels of one branding and
 * color mode and writes them to the DOM: onto <html> by applyTenantThemeToDom,
 * onto the nested dark island of the VR stage as inline style.
 */
import { GRAPHITE_SIGNALS, type SignalTokens } from './brushedGraphite';
import {
  contrastRatio,
  DARK_INK_REF,
  DEFAULT_THEME_PRESET,
  DEFAULT_UI_VARIANT,
  deriveAccentScale,
  isDarkBase,
  isThemePresetKey,
  isUiVariantKey,
  normalizeHex,
  resolveSurfaces,
  rgbString,
  type ColorMode,
} from './presets';
import type { BrandingSettings, UiVariantKey } from '../types';

const SIGNAL_TOKENS: Record<ColorMode, SignalTokens> = {
  light: {
    success: '#15803D',
    successSubtle: '#F0FDF4',
    warning: '#A16207',
    warningSubtle: '#FEFCE8',
    danger: '#B91C1C',
    dangerSubtle: '#FEF2F2',
    info: '#1D4ED8',
    infoSubtle: '#EFF6FF',
    violet: '#6D28D9',
    violetSubtle: '#F5F3FF',
  },
  dark: {
    success: '#86EFAC',
    successSubtle: '#12261A',
    warning: '#FCD34D',
    warningSubtle: '#2B220F',
    danger: '#FCA5A5',
    dangerSubtle: '#2E1515',
    info: '#93C5FD',
    infoSubtle: '#132033',
    violet: '#C4B5FD',
    violetSubtle: '#211836',
  },
};

const DARK_SIGNAL_INK_REF = '#0C0D10';
const GRAPHITE_SIGNAL_INK_REF = '#090A0D';

function resolveSignalContrast(signalHex: string, isDark: boolean, isGraphite: boolean): string {
  if (isGraphite) return GRAPHITE_SIGNAL_INK_REF;
  if (isDark) return DARK_SIGNAL_INK_REF;
  return contrastRatio('#FFFFFF', signalHex) >= 4.5 ? '#FFFFFF' : DARK_INK_REF;
}

export interface ThemeTokens {
  /** CSS custom properties, painted onto <html> or onto a nested island. */
  variables: Record<string, string>;
  isDark: boolean;
  variantKey: UiVariantKey;
  canvas: string;
  accent: string;
}

/**
 * CSS custom properties of one color mode. applyTenantThemeToDom paints them onto
 * <html>; the VR stage paints the dark set onto its nested island, so a tenant
 * preset also holds inside the island instead of the static default block.
 */
export function buildThemeVariables(
  branding: Pick<BrandingSettings, 'theme_preset' | 'brand_accent_hex' | 'ui_variant'>,
  colorMode: ColorMode
): ThemeTokens {
  const presetKey = isThemePresetKey(branding.theme_preset)
    ? branding.theme_preset
    : DEFAULT_THEME_PRESET;
  const variantKey = isUiVariantKey(branding.ui_variant)
    ? branding.ui_variant
    : DEFAULT_UI_VARIANT;
  const isGraphite = variantKey === 'brushed_graphite';
  const isHighContrast = variantKey === 'kontrast_barrierefrei';
  const isDark = isDarkBase(variantKey, colorMode);
  const { palette, base } = resolveSurfaces(variantKey, presetKey, colorMode);
  const customHex = normalizeHex(branding.brand_accent_hex);
  const derived = deriveAccentScale(customHex ?? palette.accent, isDark);

  const effectiveBorder = isHighContrast ? base.borderStrong : base.border;
  const effectiveTextMuted = isHighContrast ? (isDark ? '#D4D3CC' : '#3F3C35') : base.textMuted;

  const effectiveAccent = customHex ? derived.accent : palette.accent;
  const effectiveHover = customHex ? derived.hover : palette.accentHover;
  const effectiveSubtle = customHex ? derived.subtle : palette.accentSubtle;
  const effectiveAccentText = customHex ? derived.accentText : palette.accentText;
  const effectiveContrast =
    contrastRatio(DARK_INK_REF, effectiveAccent) >= contrastRatio('#FFFFFF', effectiveAccent)
      ? DARK_INK_REF
      : '#FFFFFF';
  const signals = isGraphite ? GRAPHITE_SIGNALS : isDark ? SIGNAL_TOKENS.dark : SIGNAL_TOKENS.light;
  const successContrast = resolveSignalContrast(signals.success, isDark, isGraphite);
  const warningContrast = resolveSignalContrast(signals.warning, isDark, isGraphite);
  const dangerContrast = resolveSignalContrast(signals.danger, isDark, isGraphite);

  return {
    isDark,
    variantKey,
    canvas: base.canvas,
    accent: effectiveAccent,
    variables: {
      // Surface & Typography tokens
      '--zr-canvas': base.canvas,
      '--zr-surface': base.surface,
      '--zr-surface-sunken': base.surfaceSunken,
      '--zr-border': effectiveBorder,
      '--zr-border-strong': base.borderStrong,
      '--zr-text': base.text,
      '--zr-text-muted': effectiveTextMuted,
      '--zr-focus': base.text,

      // Accent tokens
      '--zr-accent': effectiveAccent,
      '--zr-accent-hover': effectiveHover,
      '--zr-accent-subtle': effectiveSubtle,
      '--zr-accent-contrast': effectiveContrast,
      '--zr-accent-text': effectiveAccentText,

      // Status tokens
      '--zr-success': signals.success,
      '--zr-warning': signals.warning,
      '--zr-danger': signals.danger,
      '--zr-info': signals.info,
      '--zr-info-subtle': signals.infoSubtle,
      '--zr-violet': signals.violet,
      '--zr-violet-subtle': signals.violetSubtle,
      '--zr-success-contrast': successContrast,
      '--zr-warning-contrast': warningContrast,
      '--zr-danger-contrast': dangerContrast,

      // RGB channels for Tailwind opacity modifiers (e.g. bg-primary-600/20)
      '--zr-canvas-rgb': rgbString(base.canvas),
      '--zr-surface-rgb': rgbString(base.surface),
      '--zr-surface-sunken-rgb': rgbString(base.surfaceSunken),
      '--zr-border-rgb': rgbString(effectiveBorder),
      '--zr-border-strong-rgb': rgbString(base.borderStrong),
      '--zr-text-rgb': rgbString(base.text),
      '--zr-text-muted-rgb': rgbString(effectiveTextMuted),

      '--zr-accent-rgb': rgbString(effectiveAccent),
      '--zr-accent-hover-rgb': rgbString(effectiveHover),
      '--zr-accent-subtle-rgb': rgbString(effectiveSubtle),
      '--zr-accent-contrast-rgb': rgbString(effectiveContrast),
      '--zr-accent-text-rgb': rgbString(effectiveAccentText),
      '--zr-accent-100-rgb': rgbString(derived[100]),
      '--zr-accent-200-rgb': rgbString(derived[200]),
      '--zr-accent-300-rgb': rgbString(derived[300]),
      '--zr-accent-400-rgb': rgbString(derived[400]),
      '--zr-accent-500-rgb': rgbString(derived[500]),
      '--zr-accent-800-rgb': rgbString(derived[800]),
      '--zr-accent-900-rgb': rgbString(derived[900]),

      '--zr-success-rgb': rgbString(signals.success),
      '--zr-success-subtle-rgb': rgbString(signals.successSubtle),
      '--zr-success-contrast-rgb': rgbString(successContrast),
      '--zr-warning-rgb': rgbString(signals.warning),
      '--zr-warning-subtle-rgb': rgbString(signals.warningSubtle),
      '--zr-warning-contrast-rgb': rgbString(warningContrast),
      '--zr-danger-rgb': rgbString(signals.danger),
      '--zr-danger-subtle-rgb': rgbString(signals.dangerSubtle),
      '--zr-danger-contrast-rgb': rgbString(dangerContrast),
      '--zr-info-rgb': rgbString(signals.info),
      '--zr-info-subtle-rgb': rgbString(signals.infoSubtle),
      '--zr-violet-rgb': rgbString(signals.violet),
      '--zr-violet-subtle-rgb': rgbString(signals.violetSubtle),
    },
  };
}

export function applyTenantThemeToDom(
  branding: Pick<BrandingSettings, 'theme_preset' | 'brand_accent_hex' | 'brand_name_override' | 'ui_variant'>,
  colorMode: ColorMode
): void {
  if (typeof document === 'undefined' || !document.documentElement) {
    return;
  }

  const root = document.documentElement;
  const { variables, isDark, variantKey, canvas, accent } = buildThemeVariables(branding, colorMode);

  root.setAttribute('data-theme', isDark ? 'dark' : 'light');
  root.setAttribute('data-ui-variant', variantKey);
  if (root.style) {
    root.style.colorScheme = isDark ? 'dark' : 'light';
    for (const [name, value] of Object.entries(variables)) {
      root.style.setProperty(name, value);
    }
  }

  if (typeof document.querySelector === 'function') {
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute('content', isDark ? canvas : accent);
    }
  }
}
