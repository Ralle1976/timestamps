/**
 * Tenant Theme Provider
 *
 * Manages Light/Dark preference (`timestamps_color_mode`) and tenant branding
 * (`GET /api/v1/branding` + per-tenant cache `timestamps_tenant_branding:<tenant_id>`),
 * exposing live preview, reset, and tenant-wide save via `useTenantTheme()`.
 */

import React, { useCallback, useEffect, useLayoutEffect, useMemo, useState } from 'react';
import { useAuth } from '../hooks';
import { fetchTenantBranding, saveAdminBranding } from '../services';
import type { BrandingSettings, BrandingSettingsRequest } from '../types';
import {
  TenantThemeContext,
  readCachedTenantBranding,
  readStoredColorMode,
  writeCachedTenantBranding,
  writeStoredColorMode,
  type TenantThemeContextValue,
} from './context';
import { applyTenantThemeToDom } from './domTheme';
import {
  DEFAULT_BRANDING,
  isSameBranding,
  resolveBrandName,
  sanitizeBranding,
  type ColorMode,
} from './presets';

const useIsomorphicLayoutEffect = typeof window !== 'undefined' ? useLayoutEffect : useEffect;

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const auth = useAuth();
  const isAuthenticated = Boolean(auth?.isAuthenticated);
  const tenantId = auth?.user?.tenant_id ?? null;

  const [colorMode, setColorModeState] = useState<ColorMode>(() => readStoredColorMode());
  const [branding, setBranding] = useState<BrandingSettings>(() => {
    const cached = readCachedTenantBranding(tenantId);
    return cached ?? DEFAULT_BRANDING;
  });
  const [previewDraft, setPreviewDraft] = useState<BrandingSettings | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  // Sync cached branding immediately on tenant switch, then fetch authoritative server branding
  useEffect(() => {
    if (!isAuthenticated || !tenantId) {
      setBranding(DEFAULT_BRANDING);
      setPreviewDraft(null);
      return;
    }

    const cached = readCachedTenantBranding(tenantId);
    if (cached) {
      setBranding(cached);
    }

    let cancelled = false;
    void fetchTenantBranding()
      .then((remote) => {
        if (cancelled) return;
        const normalized = sanitizeBranding(remote);
        setBranding(normalized);
        writeCachedTenantBranding(tenantId, normalized);
      })
      .catch(() => {
        // Non-blocking fallback to cached/default branding
      });

    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, tenantId]);

  const activeBranding = useMemo(
    () => previewDraft ?? branding,
    [previewDraft, branding]
  );

  const isPreviewing = useMemo(
    () => previewDraft !== null && !isSameBranding(previewDraft, branding),
    [previewDraft, branding]
  );

  const brandName = useMemo(
    () => resolveBrandName(activeBranding.brand_name_override),
    [activeBranding.brand_name_override]
  );

  // Apply CSS custom properties & document title synchronously before first paint
  useIsomorphicLayoutEffect(() => {
    applyTenantThemeToDom(activeBranding, colorMode);
  }, [activeBranding, colorMode]);

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.title = `${brandName} - Zeiterfassung`;
    }
  }, [brandName]);

  const setColorMode = useCallback((mode: ColorMode) => {
    setColorModeState(mode);
    writeStoredColorMode(mode);
  }, []);

  const toggleColorMode = useCallback(() => {
    setColorModeState((prev) => {
      const next: ColorMode = prev === 'dark' ? 'light' : 'dark';
      writeStoredColorMode(next);
      return next;
    });
  }, []);

  const previewBranding = useCallback((draft: BrandingSettingsRequest) => {
    const normalized = sanitizeBranding(draft);
    setPreviewDraft(normalized);
  }, []);

  const resetPreview = useCallback(() => {
    setPreviewDraft(null);
  }, []);

  const saveBranding = useCallback(
    async (draft: BrandingSettingsRequest): Promise<BrandingSettings> => {
      const normalizedDraft = sanitizeBranding(draft);
      const payload: BrandingSettingsRequest = {
        theme_preset: normalizedDraft.theme_preset,
        brand_accent_hex: normalizedDraft.brand_accent_hex,
        brand_name_override: normalizedDraft.brand_name_override,
        ui_variant: normalizedDraft.ui_variant,
      };
      setIsSaving(true);
      try {
        const saved = await saveAdminBranding(payload);
        const normalized = sanitizeBranding(saved);
        setBranding(normalized);
        setPreviewDraft(null);
        writeCachedTenantBranding(tenantId, normalized);
        return normalized;
      } finally {
        setIsSaving(false);
      }
    },
    [tenantId]
  );

  const value = useMemo<TenantThemeContextValue>(
    () => ({
      branding,
      activeBranding,
      colorMode,
      setColorMode,
      toggleColorMode,
      previewBranding,
      resetPreview,
      saveBranding,
      isPreviewing,
      isSaving,
      brandName,
    }),
    [
      branding,
      activeBranding,
      colorMode,
      setColorMode,
      toggleColorMode,
      previewBranding,
      resetPreview,
      saveBranding,
      isPreviewing,
      isSaving,
      brandName,
    ]
  );

  return <TenantThemeContext.Provider value={value}>{children}</TenantThemeContext.Provider>;
};
