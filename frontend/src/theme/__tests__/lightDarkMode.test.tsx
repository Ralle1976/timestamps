import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';

import { VrStage } from '../../components/cockpit/VrStage';
import { ThemeModeToggle } from '../../components/common/ThemeModeToggle';
import { PublicHeader } from '../../components/layout/PublicHeader';
import { I18nProvider } from '../../i18n';
import type { BrandingSettings } from '../../types';
import {
  COLOR_MODE_STORAGE_KEY,
  contrastRatio,
  DEFAULT_BRANDING,
  readStoredColorMode,
  THEME_PRESETS,
  TenantThemeContext,
  type ColorMode,
  type TenantThemeContextValue,
} from '..';

const AA_TEXT = 4.5;
const NON_TEXT_MIN = 3;
const MODES: ColorMode[] = ['light', 'dark'];
const read = (...segments: string[]) =>
  fs.readFileSync(path.resolve(import.meta.dirname, '../../..', ...segments), 'utf8');

interface Preference {
  stored: string | null;
  osDark: boolean;
  blocked?: boolean;
}

const storage = (pref: Preference) => ({
  getItem: () => {
    if (pref.blocked) throw new Error('blocked');
    return pref.stored;
  },
});

/** What a pre-paint script sets on <html> and on the theme-color meta. */
function paintedTheme(script: string, pref: Preference): { theme: string | undefined; meta: string } {
  const attrs: Record<string, string> = {};
  let metaContent = '#047857';
  const meta = {
    setAttribute(name: string, value: string) {
      if (name === 'content') metaContent = value;
    },
  };
  const scope: Record<string, unknown> = {
    localStorage: storage(pref),
    matchMedia: () => ({ matches: pref.osDark }),
    document: {
      documentElement: {
        setAttribute(name: string, value: string) { attrs[name] = value; },
        style: {},
      },
      querySelector: (selector: string) => (selector === 'meta[name="theme-color"]' ? meta : null),
    },
  };
  scope.window = scope;
  vm.runInNewContext(script, scope);
  return { theme: attrs['data-theme'], meta: metaContent };
}

function appTheme(pref: Preference, noMatchMedia = false): ColorMode {
  const windowStub: Record<string, unknown> = { localStorage: storage(pref) };
  if (!noMatchMedia) windowStub.matchMedia = () => ({ matches: pref.osDark });
  vi.stubGlobal('window', windowStub);
  return readStoredColorMode();
}

/** getStoredColorMode() of the sandbox's theme.js, executed in isolation. */
function sandboxTheme(pref: Preference): string {
  const source = read('../api-showcase/static/theme.js');
  // The function reads the key from the surrounding IIFE constant: carry both into the scope.
  const storageKey = /const STORAGE_KEY = '([^']+)';/.exec(source)?.[1];
  const getStoredColorMode = /function getStoredColorMode\(\) \{[\s\S]*?\n {2}\}/.exec(source)?.[0];
  if (!storageKey || !getStoredColorMode) throw new Error('getStoredColorMode missing in theme.js');
  const scope: Record<string, unknown> = {
    STORAGE_KEY: storageKey,
    localStorage: storage(pref),
    matchMedia: () => ({ matches: pref.osDark }),
  };
  scope.window = scope;
  return vm.runInNewContext(`${getStoredColorMode}\ngetStoredColorMode()`, scope);
}

function inlineScript(html: string): string {
  const script = /<script>\s*([\s\S]*?)<\/script>/.exec(html)?.[1];
  if (!script) throw new Error('pre-paint script missing');
  return script;
}

const contextValue: TenantThemeContextValue = {
  branding: DEFAULT_BRANDING,
  activeBranding: DEFAULT_BRANDING,
  colorMode: 'light',
  setColorMode: vi.fn(),
  toggleColorMode: vi.fn(),
  previewBranding: vi.fn(),
  resetPreview: vi.fn(),
  saveBranding: vi.fn(async (draft) => draft),
  isPreviewing: false,
  isSaving: false,
  brandName: 'TimeStamps',
};

function renderUi(
  node: ReactNode,
  colorMode: ColorMode = 'light',
  locale: 'de' | 'en' = 'de',
  activeBranding: BrandingSettings = DEFAULT_BRANDING
): string {
  return renderToStaticMarkup(
    <MemoryRouter>
      <I18nProvider initialLocale={locale}>
        <TenantThemeContext.Provider value={{ ...contextValue, colorMode, activeBranding }}>{node}</TenantThemeContext.Provider>
      </I18nProvider>
    </MemoryRouter>
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Light/Dark mode — storage, OS scheme and pre-paint', () => {
  const precedence: Array<[string, Preference, ColorMode]> = [
    ['stored dark wins over a light OS', { stored: 'dark', osDark: false }, 'dark'],
    ['stored light wins over a dark OS', { stored: 'light', osDark: true }, 'light'],
    ['no choice follows a dark OS', { stored: null, osDark: true }, 'dark'],
    ['no choice follows a light OS', { stored: null, osDark: false }, 'light'],
    ['an invalid stored value falls back to the OS', { stored: 'auto', osDark: true }, 'dark'],
    ['blocked storage falls back to the OS scheme', { stored: null, osDark: true, blocked: true }, 'dark'],
  ];
  const scripts = {
    app: inlineScript(read('index.html')),
    sandbox: inlineScript(read('../api-showcase/static/index.html')),
  };

  it.each(precedence)('%s', (name, preference, expected) => {
    expect(appTheme(preference), name).toBe(expected);
    expect(sandboxTheme(preference), `${name} (sandbox theme.js)`).toBe(expected);
    for (const [surface, script] of Object.entries(scripts)) {
      expect(paintedTheme(script, preference).theme, `${name} (${surface} pre-paint)`).toBe(expected);
    }
  });

  it('pre-paint scripts move the theme-color meta with the mode', () => {
    const metas = (stored: ColorMode) =>
      Object.values(scripts).map((script) => paintedTheme(script, { stored, osDark: false }).meta);
    expect(metas('dark')).toEqual(['#111513', '#111513']);
    expect(metas('light')).toEqual(['#047857', '#047857']);
  });

  it('falls back to light without matchMedia or without a window', () => {
    expect(appTheme({ stored: null, osDark: true }, true)).toBe('light');
    vi.unstubAllGlobals();
    expect(readStoredColorMode()).toBe('light');
  });

  it('reads the shared storage key in both pre-paint scripts and the sandbox script', () => {
    for (const script of [...Object.values(scripts), read('../api-showcase/static/theme.js')]) {
      expect(script).toContain(COLOR_MODE_STORAGE_KEY);
      expect(script).toContain('(prefers-color-scheme: dark)');
    }
    // app.js no longer knows about the theme.
    expect(read('../api-showcase/static/app.js')).not.toContain(COLOR_MODE_STORAGE_KEY);
  });
});

describe('ThemeModeToggle', () => {
  it('keeps one stable name and reports the dark mode as pressed', () => {
    const light = renderUi(<ThemeModeToggle />);
    expect(light).toContain('data-testid="color-mode-toggle"');
    expect(light).toContain('aria-label="Hell / Dunkel"');
    expect(light).toContain('aria-pressed="false"');
    expect(light).toContain('title="Auf Nachtschicht-Dark-Mode wechseln"');
    expect(light).toContain('lucide-moon');
    expect(light).not.toContain('lucide-sun');
    expect(light).toMatch(/border-current font-bold">Hell</);
    expect(light).toMatch(/border-transparent text-ink-muted">Dunkel/);

    const dark = renderUi(<ThemeModeToggle />, 'dark');
    expect(dark).toContain('aria-label="Hell / Dunkel"');
    expect(dark).toContain('aria-pressed="true"');
    expect(dark).toContain('title="Auf helles Design wechseln"');
    expect(dark).toContain('lucide-sun');
    expect(dark).toMatch(/border-transparent text-ink-muted">Hell</);
    expect(dark).toMatch(/border-current font-bold">Dunkel</);
  });

  it('names itself in the active locale', () => {
    expect(renderUi(<ThemeModeToggle />, 'dark', 'en')).toContain('aria-label="Light / Dark"');
  });

  it('hides the words on phones only where the header asks for it', () => {
    expect(renderUi(<ThemeModeToggle />)).toContain('hidden sm:inline');
    expect(renderUi(<ThemeModeToggle showLabelOnMobile />)).not.toContain('hidden sm:inline');
  });

  it('offers a 44px target and AA contrast for the label in both modes', () => {
    const html = renderUi(<ThemeModeToggle />);
    expect(html).toContain('min-h-[44px]');
    expect(html).toContain('min-w-[44px]');

    const bau = THEME_PRESETS.bau_orange;
    for (const mode of MODES) {
      const { canvas, text, textMuted, borderStrong } = bau[mode];
      expect(contrastRatio(text, canvas), `${mode} active word`).toBeGreaterThanOrEqual(AA_TEXT);
      expect(contrastRatio(textMuted, canvas), `${mode} inactive word`).toBeGreaterThanOrEqual(AA_TEXT);
      expect(contrastRatio(borderStrong, canvas), `${mode} border`).toBeGreaterThanOrEqual(NON_TEXT_MIN);
    }
  });
});

describe('Headers', () => {
  const headerFiles = [
    'src/pages/LandingPage.tsx', 'src/pages/LoginPage.tsx', 'src/pages/AdminLoginPage.tsx',
    'src/pages/RechtskompassPage.tsx', 'src/pages/DemoVideosPage.tsx', 'src/layouts/Header.tsx',
  ];

  it.each(headerFiles)('%s mounts the shared switch and no local copy', (file) => {
    const source = read(file);
    expect(source).toMatch(/<(ThemeModeToggle|PublicHeader)\b/);
    expect(source).not.toContain('aria-pressed');
  });

  it('PublicHeader renders the brand link and the switch without raw colors', () => {
    const html = renderUi(<PublicHeader tagline="Open-Source Zeiterfassung" />);
    expect(html).toContain('href="/landing"');
    expect(html).toContain('TimeStamps');
    expect(html).toContain('Open-Source Zeiterfassung');
    expect(html).toContain('data-testid="color-mode-toggle"');
    // Brand and switch share the row: the words fit on phones too.
    expect(html).not.toContain('hidden sm:inline');
    expect(html).not.toContain('bg-[#');
  });

  it('DemoQuickstartPanel has no hard-coded dark surface left', () => {
    const source = read('src/components/auth/DemoQuickstartPanel.tsx');
    expect(source).not.toContain('darkSurface');
    expect(source).not.toMatch(/\[#[0-9A-Fa-f]{6}\]/);
  });

  // Raw palette classes keep their light values in dark mode (pale ground behind dark text).
  it.each([
    'src/components/hilfe/RechtsKompassSection.tsx',
    'src/data/legalCompassContent.ts',
    'src/components/auth/MfaSetupFlow.tsx',
    'src/components/common/VideoGuidesSection.tsx',
    'src/components/layout/PublicHeader.tsx',
    'src/components/layout/BrandMark.tsx',
    'src/components/common/ThemeModeToggle.tsx',
    'src/components/cockpit/VrStage.tsx',
    'src/components/cockpit/VrQuickPortals.tsx',
  ])('%s uses signal tokens instead of raw palette classes', (file) => {
    expect(read(file)).not.toMatch(
      /\b(bg|text|border|ring)-(amber|yellow|red|green|blue|orange|emerald|rose|sky|slate|gray|zinc|neutral|stone)-\d{2,3}/
    );
  });
});

describe('Dark island', () => {
  const blau: BrandingSettings = { ...DEFAULT_BRANDING, theme_preset: 'industrie_blau' };

  it('VR stage stays dark with the tokens of the tenant preset', () => {
    const html = renderUi(
      <VrStage
        mountRef={{ current: null }}
        steuerung="Ziehen = Drehen"
        modus="BILDSCHIRM"
        ziel={null}
        flaeche="Ressourcenplaner Pro"
        ladet={false}
        modelle={5}
        stationen={[]}
      />,
      'light',
      'de',
      blau
    );
    expect(html).toContain('data-theme="dark"');
    expect(html).toContain('3D-Bühne');
    expect(html).toContain(`--zr-accent:${THEME_PRESETS.industrie_blau.dark.accent}`);
    expect(html).toContain(`--zr-surface:${THEME_PRESETS.industrie_blau.dark.surface}`);
    // The static default block must not win against the tenant preset.
    expect(html).not.toContain('--zr-accent:#FB923C');
  });

  it('VrAdminCockpitPage mounts the stage and the 2D portals without raw colors', () => {
    const source = read('src/pages/VrAdminCockpitPage.tsx');
    expect(source).toContain('<VrStage');
    expect(source).toContain('<VrQuickPortals');
    expect(source).not.toContain('data-theme=');
    expect(source).not.toMatch(/\b(slate|gray|zinc|neutral|stone)-\d{2,3}/);
  });
});
