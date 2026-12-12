export {
  DEFAULT_THEME_PRESET,
  DEFAULT_BRAND_NAME,
  DEFAULT_BRANDING,
  THEME_PRESETS,
  THEME_PRESET_LIST,
  isThemePresetKey,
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
