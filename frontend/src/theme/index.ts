export {
  DEFAULT_THEME_PRESET,
  DEFAULT_UI_VARIANT,
  DEFAULT_BRAND_NAME,
  DEFAULT_BRANDING,
  THEME_PRESETS,
  THEME_PRESET_LIST,
  UI_VARIANTS,
  UI_VARIANT_LIST,
  isThemePresetKey,
  isUiVariantKey,
  normalizeHex,
  isValidHex,
  hexToRgbTuple,
  rgbString,
  relativeLuminance,
  contrastRatio,
  deriveAccentScale,
  resolveBrandName,
  sanitizeBranding,
  isSameBranding,
  applyTenantThemeToDom,
  type ColorMode,
  type AccentScale,
} from './presets';

export {
  COLOR_MODE_STORAGE_KEY,
  BRANDING_CACHE_PREFIX,
  getBrandingCacheKey,
  readStoredColorMode,
  readCachedTenantBranding,
  TenantThemeContext,
  useTenantTheme,
  type TenantThemeContextValue,
} from './context';

export { ThemeProvider } from './ThemeProvider';
