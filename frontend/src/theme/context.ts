/**
 * Tenant Theme Context & Storage Helpers
 * Kept separate from ThemeProvider.tsx to satisfy react-refresh/only-export-components.
 */

import { createContext, useContext } from 'react';
import type { BrandingSettings, BrandingSettingsRequest } from '../types';
import {
  DEFAULT_BRANDING,
  DEFAULT_BRAND_NAME,
  sanitizeBranding,
  type ColorMode,
} from './presets';

export const COLOR_MODE_STORAGE_KEY = 'timestamps_color_mode';
export const BRANDING_CACHE_PREFIX = 'timestamps_tenant_branding:';

export function getBrandingCacheKey(tenantId: string): string {
  return `${BRANDING_CACHE_PREFIX}${tenantId}`;
}

export function readStoredColorMode(): ColorMode {
  if (typeof window === 'undefined') return 'light';
  let stored: string | null = null;
  try {
    stored = window.localStorage.getItem(COLOR_MODE_STORAGE_KEY);
  } catch {
    // storage blocked (privacy mode): the OS scheme decides
  }
  if (stored === 'dark' || stored === 'light') return stored;
  // No explicit choice: follow the OS scheme. index.html runs the same
  // precedence before the first paint, keep both in sync.
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function writeStoredColorMode(mode: ColorMode): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(COLOR_MODE_STORAGE_KEY, mode);
  } catch {
    // ignore storage quota / privacy mode errors
  }
}

export function readCachedTenantBranding(
  tenantId: string | null | undefined
): BrandingSettings | null {
  if (typeof window === 'undefined' || !tenantId) return null;
  try {
    const raw = window.localStorage.getItem(getBrandingCacheKey(tenantId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<BrandingSettings>;
    return sanitizeBranding(parsed);
  } catch {
    return null;
  }
}

export function writeCachedTenantBranding(
  tenantId: string | null | undefined,
  branding: BrandingSettings
): void {
  if (typeof window === 'undefined' || !tenantId) return;
  try {
    window.localStorage.setItem(
      getBrandingCacheKey(tenantId),
      JSON.stringify(sanitizeBranding(branding))
    );
  } catch {
    // ignore storage quota / privacy mode errors
  }
}

export interface TenantThemeContextValue {
  branding: BrandingSettings;
  activeBranding: BrandingSettings;
  colorMode: ColorMode;
  setColorMode: (mode: ColorMode) => void;
  toggleColorMode: () => void;
  previewBranding: (draft: BrandingSettingsRequest) => void;
  resetPreview: () => void;
  saveBranding: (draft: BrandingSettingsRequest) => Promise<BrandingSettings>;
  isPreviewing: boolean;
  isSaving: boolean;
  brandName: string;
}

const DEFAULT_CONTEXT_VALUE: TenantThemeContextValue = {
  branding: DEFAULT_BRANDING,
  activeBranding: DEFAULT_BRANDING,
  colorMode: 'light',
  setColorMode: () => undefined,
  toggleColorMode: () => undefined,
  previewBranding: () => undefined,
  resetPreview: () => undefined,
  saveBranding: async (draft) => sanitizeBranding(draft),
  isPreviewing: false,
  isSaving: false,
  brandName: DEFAULT_BRAND_NAME,
};

export const TenantThemeContext = createContext<TenantThemeContextValue>(DEFAULT_CONTEXT_VALUE);

export function useTenantTheme(): TenantThemeContextValue {
  return useContext(TenantThemeContext);
}
