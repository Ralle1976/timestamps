import fs from 'node:fs';
import path from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import type { AxiosResponse } from 'axios';

import { I18nProvider } from '../../i18n';
import { apiClient } from '../../services/api';
import {
  fetchAdminBranding,
  fetchTenantBranding,
  saveAdminBranding,
} from '../../services/settingsService';
import { DesignBrandingCard } from '../../components/settings/DesignBrandingCard';
import { Header } from '../../layouts/Header';
import { EinstellungenPage } from '../../pages/EinstellungenPage';
import {
  applyTenantThemeToDom,
  buildThemeVariables,
  contrastRatio,
  DEFAULT_BRANDING,
  deriveAccentScale,
  getBrandingCacheKey,
  hexToRgbTuple,
  isValidHex,
  normalizeHex,
  readCachedTenantBranding,
  readStoredColorMode,
  relativeLuminance,
  resolveBrandName,
  rgbString,
  TenantThemeContext,
  THEME_PRESET_LIST,
  THEME_PRESETS,
  ThemeProvider,
  UI_VARIANTS,
  type TenantThemeContextValue,
} from '..';
import type { BrandingSettings, ThemePresetKey } from '../../types';

const { mockAuth } = vi.hoisted(() => ({
  mockAuth: {
    user: {
      id: 'u-admin-1',
      email: 'admin@timestamps.local',
      vorname: 'Sabine',
      nachname: 'Muster',
      rolle: 'admin' as const,
      tenant_id: 'tenant-demo-1',
      erfasst_eigene_zeit: false,
      preferred_locale: 'de' as const,
    },
    isAuthenticated: true,
    isLoading: false,
    isAdmin: true,
    isKolonnenführer: false,
    isBackoffice: true,
    isReadOnly: false,
    canStampTime: false,
    canToggleOwnStamping: false,
    startroute: '/cockpit',
    checkAuth: vi.fn(),
    logout: vi.fn(),
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => mockAuth,
  };
});

function axiosOk<T>(data: T): AxiosResponse<T> {
  return { data } as unknown as AxiosResponse<T>;
}

function createThemeCtx(
  overrides: Partial<TenantThemeContextValue> = {}
): TenantThemeContextValue {
  const activeBranding = overrides.activeBranding ?? overrides.branding ?? DEFAULT_BRANDING;
  return {
    branding: DEFAULT_BRANDING,
    activeBranding,
    colorMode: 'light',
    setColorMode: vi.fn(),
    toggleColorMode: vi.fn(),
    previewBranding: vi.fn(),
    resetPreview: vi.fn(),
    saveBranding: vi.fn(async (draft) => draft),
    isPreviewing: false,
    isSaving: false,
    brandName: resolveBrandName(activeBranding.brand_name_override),
    ...overrides,
  };
}

const originalDocument = globalThis.document;
const originalWindow = globalThis.window;

afterEach(() => {
  vi.restoreAllMocks();
  if (originalDocument === undefined) {
    // @ts-expect-error restoring undefined document in node env
    delete globalThis.document;
  } else {
    globalThis.document = originalDocument;
  }
  if (originalWindow === undefined) {
    // @ts-expect-error restoring undefined window in node env
    delete globalThis.window;
  } else {
    globalThis.window = originalWindow;
  }
});

describe('Tenant Theme Presets, Color Math & WCAG AA Compliance', () => {
  it('defines all 5 backend-matching presets with >= 4.5:1 WCAG contrast on white and dark surfaces', () => {
    const expectedKeys: ThemePresetKey[] = [
      'bau_orange',
      'industrie_blau',
      'buero_smaragd',
      'obsidian_gold',
      'alpin_graphit',
    ];
    expect(THEME_PRESET_LIST.map((p) => p.key)).toEqual(expectedKeys);

    for (const key of expectedKeys) {
      const preset = THEME_PRESETS[key];
      expect(preset.light.surface).toBe('#FFFFFF');

      // Light mode accent on #FFFFFF and on light canvas
      expect(
        contrastRatio(preset.light.accent, '#FFFFFF'),
        `${key} light accent vs white`
      ).toBeGreaterThanOrEqual(4.5);
      expect(
        contrastRatio(preset.light.accent, preset.light.canvas),
        `${key} light accent vs canvas`
      ).toBeGreaterThanOrEqual(4.5);

      // Light mode primary & muted text
      expect(contrastRatio(preset.light.text, preset.light.surface)).toBeGreaterThanOrEqual(12);
      expect(contrastRatio(preset.light.textMuted, preset.light.canvas)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(preset.light.accentText, preset.light.surface)).toBeGreaterThanOrEqual(5.5);
      expect(contrastRatio(preset.light.accentText, preset.light.accentSubtle)).toBeGreaterThanOrEqual(5.5);

      // Dark mode accent on dark canvas and dark surface
      expect(
        contrastRatio(preset.dark.accent, preset.dark.canvas),
        `${key} dark accent vs canvas`
      ).toBeGreaterThanOrEqual(4.5);
      expect(
        contrastRatio(preset.dark.accent, preset.dark.surface),
        `${key} dark accent vs surface`
      ).toBeGreaterThanOrEqual(4.5);
      expect(
        contrastRatio(preset.dark.accentText, preset.dark.surface),
        `${key} dark accentText vs surface`
      ).toBeGreaterThanOrEqual(6.5);
      expect(
        contrastRatio(preset.dark.accentText, preset.dark.accentSubtle),
        `${key} dark accentText vs accentSubtle`
      ).toBeGreaterThanOrEqual(5.5);
      const darkScaleForPreset = deriveAccentScale(preset.dark.accent, true);
      const bg100Hex =
        '#' +
        darkScaleForPreset[100]
          .slice(1)
          .toUpperCase();
      expect(
        contrastRatio(preset.dark.accentText, bg100Hex),
        `${key} dark accentText vs primary-100`
      ).toBeGreaterThanOrEqual(5.5);

      // Dark mode primary & muted text
      expect(contrastRatio(preset.dark.text, preset.dark.surface)).toBeGreaterThanOrEqual(12);
      expect(contrastRatio(preset.dark.textMuted, preset.dark.canvas)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('derives signal contrasts >= 10:1 in Dark Mode and boosts contrast for kontrast_barrierefrei', () => {
    const dark = buildThemeVariables(DEFAULT_BRANDING, 'dark').variables;
    expect(contrastRatio(dark['--zr-success'], dark['--zr-success-contrast'])).toBeGreaterThanOrEqual(10);
    expect(contrastRatio(dark['--zr-warning'], dark['--zr-warning-contrast'])).toBeGreaterThanOrEqual(10);
    expect(contrastRatio(dark['--zr-danger'], dark['--zr-danger-contrast'])).toBeGreaterThanOrEqual(10);

    const hcLight = buildThemeVariables(
      { ...DEFAULT_BRANDING, ui_variant: 'kontrast_barrierefrei' },
      'light'
    ).variables;
    expect(hcLight['--zr-text-muted']).toBe('#3F3C35');
    expect(hcLight['--zr-border']).toBe(THEME_PRESETS.buero_smaragd.light.borderStrong);

    const hcDark = buildThemeVariables(
      { ...DEFAULT_BRANDING, ui_variant: 'kontrast_barrierefrei' },
      'dark'
    ).variables;
    expect(hcDark['--zr-text-muted']).toBe('#D4D3CC');
    expect(hcDark['--zr-border']).toBe(THEME_PRESETS.buero_smaragd.dark.borderStrong);

    expect(UI_VARIANTS.saas_modern.label).toBe('Modernes Glas-Studio');
    expect(UI_VARIANTS.saas_modern.badge).toBe('Standard · Glas-Studio');
  });

  it('implements hex normalization, RGB tuple conversion, relative luminance and contrast ratio', () => {
    expect(normalizeHex(' #c2410c ')).toBe('#C2410C');
    expect(normalizeHex('abc')).toBe('#AABBCC');
    expect(normalizeHex('#ZZZZZZ')).toBeNull();
    expect(isValidHex('#1D4ED8')).toBe(true);
    expect(isValidHex('not-a-color')).toBe(false);

    expect(hexToRgbTuple('#C2410C')).toEqual([194, 65, 12]);
    expect(rgbString('#1D4ED8')).toBe('29 78 216');

    expect(relativeLuminance('#000000')).toBeCloseTo(0, 5);
    expect(relativeLuminance('#FFFFFF')).toBeCloseTo(1, 5);
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 2);
  });

  it('derives complete 50..900 accent scales and lifts dark brand hexes for Dark Mode readability', () => {
    const lightScale = deriveAccentScale('#C2410C', false);
    expect(lightScale[600]).toBe('#C2410C');
    expect(lightScale.accent).toBe('#C2410C');
    expect(lightScale.contrast).toBe('#FFFFFF');
    expect(contrastRatio(lightScale.hover, '#FFFFFF')).toBeGreaterThan(contrastRatio('#C2410C', '#FFFFFF'));
    expect(relativeLuminance(lightScale[50])).toBeGreaterThan(0.85);

    // Custom dark-toned brand hex (#1D4ED8) passed into Dark Mode must be automatically lifted
    const darkScale = deriveAccentScale('#1D4ED8', true);
    expect(contrastRatio(darkScale.accent, '#1B1E23')).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(darkScale.hover, '#1B1E23')).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(darkScale.contrast, darkScale.accent)).toBeGreaterThanOrEqual(4.5);
    expect(relativeLuminance(darkScale[50])).toBeLessThan(0.05);
  });

  it('updates document.documentElement data-theme and all --zr-* CSS variables via applyTenantThemeToDom', () => {
    const styleProps = new Map<string, string>();
    const attrs = new Map<string, string>();
    const metaTheme = { setAttribute: vi.fn() };
    const fakeRoot = {
      setAttribute: (k: string, v: string) => attrs.set(k, v),
      style: {
        colorScheme: '',
        setProperty: (k: string, v: string) => styleProps.set(k, v),
      },
    };
    globalThis.document = {
      documentElement: fakeRoot,
      querySelector: () => metaTheme,
    } as unknown as Document;

    applyTenantThemeToDom(
      {
        theme_preset: 'industrie_blau',
        brand_accent_hex: null,
        brand_name_override: 'Nordbau GmbH',
      },
      'light'
    );

    expect(attrs.get('data-theme')).toBe('light');
    expect(fakeRoot.style.colorScheme).toBe('light');
    expect(styleProps.get('--zr-canvas')).toBe('#F4F7FA');
    expect(styleProps.get('--zr-surface')).toBe('#FFFFFF');
    expect(styleProps.get('--zr-accent')).toBe('#1D4ED8');
    expect(styleProps.get('--zr-accent-rgb')).toBe('29 78 216');
    expect(styleProps.get('--zr-accent-100-rgb')).toBeTruthy();
    expect(styleProps.get('--zr-accent-900-rgb')).toBeTruthy();
    expect(metaTheme.setAttribute).toHaveBeenCalledWith('content', '#1D4ED8');

    // Switch to dark mode with custom accent override
    applyTenantThemeToDom(
      {
        theme_preset: 'buero_smaragd',
        brand_accent_hex: '#0F766E',
        brand_name_override: null,
      },
      'dark'
    );

    expect(attrs.get('data-theme')).toBe('dark');
    expect(fakeRoot.style.colorScheme).toBe('dark');
    expect(styleProps.get('--zr-canvas')).toBe('#111513');
    expect(styleProps.get('--zr-surface')).toBe('#171D1A');
    const appliedDarkAccent = styleProps.get('--zr-accent')!;
    expect(contrastRatio(appliedDarkAccent, '#171D1A')).toBeGreaterThanOrEqual(4.5);
  });
});

describe('Branding Services, Storage Cache & Dynamic Tailwind/CSS Config', () => {
  it('calls GET /branding, GET /settings/branding, and PUT /settings/branding', async () => {
    const sample: BrandingSettings = {
      theme_preset: 'industrie_blau',
      brand_accent_hex: '#1D4ED8',
      brand_name_override: 'Musterbau AG',
    };
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue(axiosOk(sample));
    const putSpy = vi.spyOn(apiClient, 'put').mockResolvedValue(axiosOk(sample));

    const tenantRes = await fetchTenantBranding();
    expect(getSpy).toHaveBeenNthCalledWith(1, '/branding');
    expect(tenantRes).toEqual(sample);

    const adminRes = await fetchAdminBranding();
    expect(getSpy).toHaveBeenNthCalledWith(2, '/settings/branding');
    expect(adminRes).toEqual(sample);

    const saved = await saveAdminBranding({
      theme_preset: 'obsidian_gold',
      brand_accent_hex: null,
      brand_name_override: 'Leitstand Süd',
    });
    expect(putSpy).toHaveBeenCalledWith('/settings/branding', {
      theme_preset: 'obsidian_gold',
      brand_accent_hex: null,
      brand_name_override: 'Leitstand Süd',
    });
    expect(saved).toEqual(sample);
  });

  it('reads per-tenant cached branding and color mode safely from localStorage', () => {
    const storage = new Map<string, string>();
    storage.set('timestamps_color_mode', 'dark');
    storage.set(
      getBrandingCacheKey('tenant-42'),
      JSON.stringify({
        theme_preset: 'alpin_graphit',
        brand_accent_hex: '#334155',
        brand_name_override: 'Alpin Bau',
      })
    );
    globalThis.window = {
      localStorage: {
        getItem: (k: string) => storage.get(k) ?? null,
        setItem: (k: string, v: string) => {
          storage.set(k, v);
        },
      },
    } as unknown as Window & typeof globalThis;

    expect(readStoredColorMode()).toBe('dark');
    expect(readCachedTenantBranding('tenant-42')).toEqual({
      theme_preset: 'alpin_graphit',
      brand_accent_hex: '#334155',
      brand_name_override: 'Alpin Bau',
      ui_variant: 'saas_modern',
    });
    expect(resolveBrandName('  ')).toBe('TimeStamps');
    expect(resolveBrandName('Musterbau GmbH')).toBe('Musterbau GmbH');
  });

  it('wires all tailwind primary 50..900 shades to dynamic CSS RGB variables and protects Dark Mode in index.css', () => {
    const frontendRoot = path.resolve(import.meta.dirname, '../../..');
    const tailwindCfg = fs.readFileSync(path.join(frontendRoot, 'tailwind.config.js'), 'utf8');
    const indexCss = fs.readFileSync(path.join(frontendRoot, 'src/index.css'), 'utf8');

    expect(tailwindCfg).not.toContain('#FCE0CE');
    expect(tailwindCfg).not.toContain('#7C2D12');
    expect(tailwindCfg).toContain('var(--zr-accent-subtle-rgb)');
    expect(tailwindCfg).toContain('var(--zr-accent-100-rgb)');
    expect(tailwindCfg).toContain('var(--zr-accent-500-rgb)');
    expect(tailwindCfg).toContain('var(--zr-accent-rgb)');
    expect(tailwindCfg).toContain('var(--zr-accent-hover-rgb)');
    expect(tailwindCfg).toContain('var(--zr-accent-900-rgb)');

    expect(indexCss).toContain('[data-theme="dark"]');
    expect(indexCss).toContain('.bg-white');
    expect(indexCss).toContain('.bg-gray-50');
    expect(indexCss).toContain('.bg-\\[\\#F7F5F0\\]');
    expect(indexCss).toContain('.bg-\\[\\#EFEBE3\\]');
    expect(indexCss).toContain('.border-\\[\\#D8D2C6\\]');
    expect(indexCss).toContain('.text-\\[\\#1C1B18\\]');
    expect(indexCss).toContain('.text-\\[\\#5E5A50\\]');
    expect(indexCss).toContain('.border-l-\\[\\#C2410C\\]');
    expect(indexCss).not.toContain('transition: all');
  });
});

describe('DesignBrandingCard, Header Integration & EinstellungenPage', () => {
  it('renders all 5 presets, swatches, contrast badge, and inputs cleanly', () => {
    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TenantThemeContext.Provider value={createThemeCtx()}>
          <DesignBrandingCard />
        </TenantThemeContext.Provider>
      </I18nProvider>
    );

    expect(html).toContain('data-testid="design-branding-card"');
    expect(html).toContain('Design &amp; Kunden-Branding');
    expect(html).toContain('data-testid="theme-preset-bau_orange"');
    expect(html).toContain('data-testid="theme-preset-industrie_blau"');
    expect(html).toContain('data-testid="theme-preset-buero_smaragd"');
    expect(html).toContain('data-testid="theme-preset-obsidian_gold"');
    expect(html).toContain('data-testid="theme-preset-alpin_graphit"');
    expect(html).toContain('data-testid="theme-accent-color-picker"');
    expect(html).toContain('data-testid="theme-accent-hex-input"');
    expect(html).toContain('data-testid="theme-brand-name-input"');
    expect(html).toContain('data-testid="theme-contrast-badge"');
    expect(html).toContain('WCAG AA 5.48:1');
    expect(html).not.toContain('data-testid="theme-preview-active-badge"');
  });

  it('reflects live preview state across DesignBrandingCard and Header brandName', () => {
    const previewDraft: BrandingSettings = {
      theme_preset: 'industrie_blau',
      brand_accent_hex: '#0F766E',
      brand_name_override: 'Nordbau AG',
    };
    const ctx = createThemeCtx({
      branding: DEFAULT_BRANDING,
      activeBranding: previewDraft,
      isPreviewing: true,
      colorMode: 'dark',
      brandName: 'Nordbau AG',
    });

    const html = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <TenantThemeContext.Provider value={ctx}>
            <Header />
            <DesignBrandingCard />
          </TenantThemeContext.Provider>
        </I18nProvider>
      </MemoryRouter>
    );

    expect(html).toContain('Nordbau AG');
    expect(html).toContain('data-testid="theme-preview-active-badge"');
    expect(html).toContain('aria-pressed="true"');
    expect(html).toContain('#0F766E');
    expect(html).toContain('WCAG AA');
    expect(html).toContain('Vorschau verwerfen');
  });

  it('disables save when custom accent fails WCAG AA 4.5:1 contrast', () => {
    const lowContrastCtx = createThemeCtx({
      activeBranding: {
        theme_preset: 'bau_orange',
        brand_accent_hex: '#FACC15',
        brand_name_override: null,
      },
      isPreviewing: true,
    });

    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TenantThemeContext.Provider value={lowContrastCtx}>
          <DesignBrandingCard />
        </TenantThemeContext.Provider>
      </I18nProvider>
    );

    expect(html).toContain('data-testid="theme-contrast-badge"');
    expect(html).toContain('Geringer Kontrast');
    expect(html).toMatch(
      /<button[^>]*(?:disabled[^>]*data-testid="theme-save-btn"|data-testid="theme-save-btn"[^>]*disabled)/
    );
  });

  it('renders DesignBrandingCard inside EinstellungenPage', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <TenantThemeContext.Provider value={createThemeCtx()}>
            <EinstellungenPage />
          </TenantThemeContext.Provider>
        </I18nProvider>
      </MemoryRouter>
    );

    expect(html).toContain('Design &amp; Kunden-Branding');
    expect(html).toContain('data-testid="design-branding-card"');
  });

  it('mounts ThemeProvider cleanly around Header and DesignBrandingCard', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <ThemeProvider>
            <Header />
            <DesignBrandingCard />
          </ThemeProvider>
        </I18nProvider>
      </MemoryRouter>
    );

    expect(html).toContain('TimeStamps');
    expect(html).toContain('data-testid="color-mode-toggle"');
    expect(html).toContain('data-testid="design-branding-card"');
  });

  it('#135 keeps hints and fallbacks aligned with buero_smaragd without stale bau_orange hex literals', () => {
    const frontendRoot = path.resolve(import.meta.dirname, '../../..');
    const cardSrc = fs.readFileSync(
      path.join(frontendRoot, 'src/components/settings/DesignBrandingCard.tsx'),
      'utf8'
    );
    const presetsSrc = fs.readFileSync(path.join(frontendRoot, 'src/theme/presets.ts'), 'utf8');
    const localesDir = path.join(frontendRoot, 'src/locales');
    const localeFiles = fs.readdirSync(localesDir).filter((f) => f.endsWith('.json'));

    for (const [label, content] of [
      ['DesignBrandingCard.tsx', cardSrc],
      ['presets.ts', presetsSrc],
      ...localeFiles.map((f) => [f, fs.readFileSync(path.join(localesDir, f), 'utf8')] as const),
    ]) {
      expect(content.toUpperCase(), `${label} must not reference #C2410C`).not.toContain('#C2410C');
      expect(content.toUpperCase(), `${label} must not reference #EA580C`).not.toContain('#EA580C');
    }
    expect(cardSrc).not.toContain('THEME_PRESETS.bau_orange');
    expect(presetsSrc).not.toContain('THEME_PRESETS.bau_orange');

    expect(hexToRgbTuple('invalid')).toEqual(hexToRgbTuple(THEME_PRESETS.buero_smaragd.light.accent));
    expect(deriveAccentScale('invalid', false).accent).toBe(THEME_PRESETS.buero_smaragd.light.accent);
    expect(deriveAccentScale('invalid', true).accent).toBe(THEME_PRESETS.buero_smaragd.dark.accent);

    const defaultHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TenantThemeContext.Provider value={createThemeCtx()}>
          <DesignBrandingCard />
        </TenantThemeContext.Provider>
      </I18nProvider>
    );
    const hintSection = defaultHtml.slice(defaultHtml.indexOf('Eigene Akzentfarbe'));
    expect(hintSection).toContain(`z. B. ${THEME_PRESETS.buero_smaragd.light.accent}`);
    expect(hintSection.toUpperCase()).not.toContain('#C2410C');
    expect(hintSection.toUpperCase()).not.toContain('#EA580C');

    const blueHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TenantThemeContext.Provider
          value={createThemeCtx({
            activeBranding: {
              theme_preset: 'industrie_blau',
              brand_accent_hex: null,
              brand_name_override: null,
            },
          })}
        >
          <DesignBrandingCard />
        </TenantThemeContext.Provider>
      </I18nProvider>
    );
    expect(blueHtml).toContain('z. B. #1D4ED8');
  });

  it('#132 #133 & uiVariants guard: responsive simulator time inputs, unwrapped onboarding heading, opaque dialogs/sticky bars', () => {
    const frontendRoot = path.resolve(import.meta.dirname, '../../..');
    const simSrc = fs.readFileSync(
      path.join(frontendRoot, 'src/components/zeitmodelle/RegelSimulatorD2Panel.tsx'),
      'utf8'
    );
    expect(simSrc).toContain('grid-cols-1 gap-3 text-xs sm:grid-cols-2');
    expect(simSrc).toContain('flex min-w-0 flex-wrap gap-1.5');
    expect(simSrc).not.toContain('grid-cols-2 gap-3 text-xs sm:grid-cols-4');

    const dialogSrc = fs.readFileSync(
      path.join(frontendRoot, 'src/components/branchen/PresetOnboardingDialog.tsx'),
      'utf8'
    );
    const headingMatch = dialogSrc.match(/<h2[\s\S]*?id="branchen-onboarding-titel"[\s\S]*?>/);
    expect(headingMatch?.[0]).toBeTruthy();
    expect(headingMatch?.[0]).not.toContain('truncate');

    const uiVariantsCss = fs.readFileSync(path.join(frontendRoot, 'src/theme/uiVariants.css'), 'utf8');
    expect(uiVariantsCss).toContain('[role="dialog"]:not(.inset-0)');
    expect(uiVariantsCss).toContain('.sticky.bg-surface');
    expect(uiVariantsCss).toContain('nav.fixed.bg-surface');
    expect(uiVariantsCss).toContain('background-color: rgb(var(--zr-surface-rgb));');
  });
});
