import fs from 'node:fs';
import path from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';

import { UiVariantSelector } from '../../components/settings/UiVariantSelector';
import type { ThemePresetKey, UiVariantKey } from '../../types';
import {
  DEFAULT_UI_VARIANT,
  GRAPHITE_DEEP,
  GRAPHITE_SATIN,
  GRAPHITE_SIGNALS,
  THEME_PRESET_LIST,
  THEME_PRESETS,
  UI_VARIANT_LIST,
  applyTenantThemeToDom,
  contrastRatio,
  isDarkBase,
  isUiVariantKey,
  sanitizeBranding,
  type ColorMode,
} from '..';

const AA_TEXT = 4.5;
const NON_TEXT_MIN = 3;
const GRAPHITE = { light: GRAPHITE_SATIN, dark: GRAPHITE_DEEP };
const SIGNALS = [
  GRAPHITE_SIGNALS.success,
  GRAPHITE_SIGNALS.warning,
  GRAPHITE_SIGNALS.danger,
  GRAPHITE_SIGNALS.info,
  GRAPHITE_SIGNALS.violet,
];
const SCOPE = '[data-ui-variant="brushed_graphite"]';

const srcRoot = path.resolve(import.meta.dirname, '../..');
const graphiteCss = fs.readFileSync(path.join(srcRoot, 'theme/brushedGraphite.css'), 'utf8');

function cssVar(name: string): string {
  const match = new RegExp(`${name}:\\s*(#[0-9A-F]{6})`).exec(graphiteCss);
  if (!match) throw new Error(`${name} missing in brushedGraphite.css`);
  return match[1];
}

const originalDocument = globalThis.document;

afterEach(() => {
  if (originalDocument === undefined) {
    delete (globalThis as { document?: unknown }).document;
  } else {
    globalThis.document = originalDocument;
  }
});

function applyTheme(
  uiVariant: UiVariantKey,
  preset: ThemePresetKey,
  colorMode: ColorMode,
  accent: string | null = null
) {
  const vars = new Map<string, string>();
  const attrs = new Map<string, string>();
  const root = {
    setAttribute: (key: string, value: string) => attrs.set(key, value),
    style: {
      colorScheme: '',
      setProperty: (key: string, value: string) => vars.set(key, value),
    },
  };
  globalThis.document = { documentElement: root, querySelector: () => null } as unknown as Document;
  applyTenantThemeToDom(
    {
      theme_preset: preset,
      brand_accent_hex: accent,
      brand_name_override: null,
      ui_variant: uiVariant,
    },
    colorMode
  );
  return { vars, attrs, colorScheme: root.style.colorScheme };
}

describe('Brushed Graphite (5th optical variant, opt-in)', () => {
  it('is registered without moving the default', () => {
    expect(UI_VARIANT_LIST.map((v) => v.key)).toEqual([
      'werkbank_klar',
      'saas_modern',
      'leitstand_kompakt',
      'kontrast_barrierefrei',
      'brushed_graphite',
    ]);
    expect(isUiVariantKey('brushed_graphite')).toBe(true);
    expect(DEFAULT_UI_VARIANT).toBe('werkbank_klar');
    expect(sanitizeBranding({ theme_preset: 'bau_orange' }).ui_variant).toBe('werkbank_klar');
    expect(
      sanitizeBranding({ theme_preset: 'bau_orange', ui_variant: 'brushed_graphite' }).ui_variant
    ).toBe('brushed_graphite');
  });

  it('always renders on the dark base; Hell/Dunkel only switches the depth', () => {
    expect(isDarkBase('brushed_graphite', 'light')).toBe(true);
    expect(isDarkBase('brushed_graphite', 'dark')).toBe(true);
    expect(isDarkBase('werkbank_klar', 'light')).toBe(false);
    expect(isDarkBase('kontrast_barrierefrei', 'dark')).toBe(true);

    const satin = applyTheme('brushed_graphite', 'bau_orange', 'light');
    expect(satin.attrs.get('data-theme')).toBe('dark');
    expect(satin.attrs.get('data-ui-variant')).toBe('brushed_graphite');
    expect(satin.colorScheme).toBe('dark');
    expect(satin.vars.get('--zr-canvas')).toBe(GRAPHITE_SATIN.canvas);
    expect(satin.vars.get('--zr-surface')).toBe(GRAPHITE_SATIN.surface);
    expect(satin.vars.get('--zr-canvas-rgb')).toBe('19 21 25');

    const deep = applyTheme('brushed_graphite', 'bau_orange', 'dark');
    expect(deep.attrs.get('data-theme')).toBe('dark');
    expect(deep.vars.get('--zr-canvas')).toBe(GRAPHITE_DEEP.canvas);
    expect(deep.vars.get('--zr-surface')).toBe(GRAPHITE_DEEP.surface);

    // Harmonized neutral-graphite status accents
    expect(satin.vars.get('--zr-success')).toBe(GRAPHITE_SIGNALS.success);
    expect(satin.vars.get('--zr-danger')).toBe(GRAPHITE_SIGNALS.danger);
    expect(satin.vars.get('--zr-info')).toBe(GRAPHITE_SIGNALS.info);
    expect(satin.vars.get('--zr-violet')).toBe(GRAPHITE_SIGNALS.violet);
    expect(deep.vars.get('--zr-warning')).toBe(GRAPHITE_SIGNALS.warning);
  });

  it('leaves the four default variants unchanged', () => {
    const light = applyTheme('werkbank_klar', 'bau_orange', 'light');
    expect(light.attrs.get('data-theme')).toBe('light');
    expect(light.colorScheme).toBe('light');
    expect(light.vars.get('--zr-canvas')).toBe(THEME_PRESETS.bau_orange.light.canvas);
    expect(light.vars.get('--zr-success')).toBe('#15803D');
    expect(light.vars.get('--zr-danger')).toBe('#B91C1C');

    const dark = applyTheme('kontrast_barrierefrei', 'bau_orange', 'dark');
    expect(dark.attrs.get('data-theme')).toBe('dark');
    expect(dark.vars.get('--zr-canvas')).toBe(THEME_PRESETS.bau_orange.dark.canvas);
    expect(dark.vars.get('--zr-success')).toBe('#86EFAC');
    expect(dark.vars.get('--zr-danger')).toBe('#FCA5A5');
  });

  it.each(['light', 'dark'] as const)(
    'keeps text, signals and brand accents >= 4.5:1 on graphite (%s)',
    (mode) => {
      const base = GRAPHITE[mode];
      const grounds = [base.canvas, base.surface, base.surfaceSunken];
      for (const ground of grounds) {
        expect(contrastRatio(base.text, ground)).toBeGreaterThanOrEqual(AA_TEXT);
        expect(contrastRatio(base.textMuted, ground)).toBeGreaterThanOrEqual(AA_TEXT);
        expect(contrastRatio(base.borderStrong, ground)).toBeGreaterThanOrEqual(NON_TEXT_MIN);
        for (const signal of SIGNALS) {
          expect(contrastRatio(signal, ground)).toBeGreaterThanOrEqual(AA_TEXT);
        }
      }

      expect(contrastRatio(GRAPHITE_SIGNALS.success, GRAPHITE_SIGNALS.successSubtle)).toBeGreaterThanOrEqual(AA_TEXT);
      expect(contrastRatio(GRAPHITE_SIGNALS.warning, GRAPHITE_SIGNALS.warningSubtle)).toBeGreaterThanOrEqual(AA_TEXT);
      expect(contrastRatio(GRAPHITE_SIGNALS.danger, GRAPHITE_SIGNALS.dangerSubtle)).toBeGreaterThanOrEqual(AA_TEXT);
      expect(contrastRatio(GRAPHITE_SIGNALS.info, GRAPHITE_SIGNALS.infoSubtle)).toBeGreaterThanOrEqual(AA_TEXT);
      expect(contrastRatio(GRAPHITE_SIGNALS.violet, GRAPHITE_SIGNALS.violetSubtle)).toBeGreaterThanOrEqual(AA_TEXT);

      // Filled status buttons carry dark ink >= 7:1 on signals and >= 4.5:1 on hovers
      const ink = cssVar('--zr-graphite-ink');
      for (const signal of SIGNALS) {
        expect(contrastRatio(signal, ink)).toBeGreaterThanOrEqual(7);
      }
      for (const hoverFill of [cssVar('--zr-success-hover'), cssVar('--zr-danger-hover')]) {
        expect(contrastRatio(hoverFill, ink)).toBeGreaterThanOrEqual(AA_TEXT);
      }

      for (const preset of THEME_PRESET_LIST) {
        const { vars } = applyTheme('brushed_graphite', preset.key, mode);
        expect(vars.get('--zr-accent')).toBe(preset.dark.accent);
        for (const token of ['--zr-accent', '--zr-accent-hover']) {
          for (const ground of grounds) {
            expect(contrastRatio(vars.get(token)!, ground)).toBeGreaterThanOrEqual(AA_TEXT);
          }
        }
        expect(contrastRatio(vars.get('--zr-accent-contrast')!, vars.get('--zr-accent')!)).toBeGreaterThanOrEqual(AA_TEXT);
      }

      const custom = applyTheme('brushed_graphite', 'bau_orange', mode, '#1D4ED8').vars;
      for (const ground of grounds) {
        expect(contrastRatio(custom.get('--zr-accent')!, ground)).toBeGreaterThanOrEqual(AA_TEXT);
        expect(contrastRatio(custom.get('--zr-accent-hover')!, ground)).toBeGreaterThanOrEqual(AA_TEXT);
      }
    }
  );

  it('binds every material rule to the variant and never touches focus rings', () => {
    const declarations = graphiteCss.replace(/\/\*[\s\S]*?\*\//g, '');
    const rules = declarations
      .split('}')
      .map((rule) => rule.trim())
      .filter(Boolean);
    expect(rules.length).toBeGreaterThan(5);
    for (const rule of rules) {
      // Selectors are formatted one per line; commas also occur inside :is(...)
      const selectors = rule
        .slice(0, rule.indexOf('{'))
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      for (const selector of selectors) {
        expect(selector.startsWith(SCOPE)).toBe(true);
      }
    }
    expect(declarations).not.toMatch(/box-shadow|@keyframes|animation/);

    expect(fs.readFileSync(path.join(srcRoot, 'index.css'), 'utf8')).not.toContain('brushed_graphite');
    const main = fs.readFileSync(path.join(srcRoot, 'main.tsx'), 'utf8');
    expect(main.indexOf('brushedGraphite.css')).toBeGreaterThan(main.indexOf('./index.css'));
  });

  it('moves pale raw chips and nested status text to the signal tokens', () => {
    const declarations = graphiteCss.replace(/\/\*[\s\S]*?\*\//g, '');
    const rules = declarations.split('}').map((rule) => rule.trim());
    const chips = [
      ['.bg-green-100', '.text-green-800', '--zr-success'],
      ['.bg-amber-100', '.text-amber-900', '--zr-warning'],
      ['.bg-red-100', '.text-red-700', '--zr-danger'],
      ['.bg-sky-100', '.text-sky-900', '--zr-info'],
      ['.bg-violet-100', '.text-violet-900', '--zr-violet'],
    ] as const;
    for (const [fill, ink, signal] of chips) {
      const bgRule = rules.find(
        (candidate) =>
          candidate.includes(fill) &&
          candidate.includes(`background-color: rgb(var(${signal}-subtle-rgb))`)
      );
      expect(bgRule, `${fill} bg`).toBeDefined();
      const inkRule = rules.find(
        (candidate) =>
          candidate.includes(fill) &&
          candidate.includes(ink) &&
          candidate.includes(`color: var(${signal})`)
      );
      expect(inkRule, `${fill} ${ink}`).toBeDefined();
      expect(inkRule!.slice(0, inkRule!.indexOf('{'))).toMatch(/:is\(\.bg-[^)]*\)\s*:is\(\.text-/);
    }
    // Exactly the 5 semantic signal text rules map raw palette text classes
    expect(
      declarations.match(/color: var\(--zr-(?:success|warning|danger|info|violet)\)/g)
    ).toHaveLength(5);
  });

  it('explains the dark base in the selector while the variant is active', () => {
    const onSelect = vi.fn();
    const satin = renderToStaticMarkup(
      <UiVariantSelector value="brushed_graphite" colorMode="light" onSelect={onSelect} />
    );
    // The tile description names both words in every state: pin the depth hint
    expect(satin).toContain('Bleibt dunkel');
    expect(satin).toContain('aktuell: Satin');
    expect(satin).not.toContain('aktuell: Graphit');
    expect(satin).toContain('data-testid="ui-variant-brushed_graphite"');

    const graphite = renderToStaticMarkup(
      <UiVariantSelector value="brushed_graphite" colorMode="dark" onSelect={onSelect} />
    );
    expect(graphite).toContain('aktuell: Graphit');
    expect(graphite).not.toContain('aktuell: Satin');

    const standard = renderToStaticMarkup(
      <UiVariantSelector value="werkbank_klar" colorMode="light" onSelect={onSelect} />
    );
    expect(standard).toContain('Frei mit jedem Farbschema');
    expect(standard).not.toContain('Bleibt dunkel');
  });
});
