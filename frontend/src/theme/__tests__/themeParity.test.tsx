import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it, vi } from 'vitest';

import {
  applyTenantThemeToDom,
  buildThemeVariables,
  DEFAULT_BRANDING,
  hexToRgbTuple,
  THEME_PRESETS,
  type ColorMode,
} from '..';

const MODES: ColorMode[] = ['light', 'dark'];
const root = path.resolve(import.meta.dirname, '../../..');
const read = (...segments: string[]) => fs.readFileSync(path.join(root, ...segments), 'utf8');
const indexCss = read('src/index.css');
const sandboxTheme = read('../api-showcase/static/theme.css');
const sandboxControls = read('../api-showcase/static/controls.css');

/** Component sources below `directory` (tests excluded) that contain `pattern`. */
async function sourceHits(directory: string, pattern: RegExp): Promise<string[]> {
  const entries = await fs.promises.readdir(path.join(root, directory), { withFileTypes: true });
  const files = entries.filter((entry) => entry.isFile() && /\.tsx$/.test(entry.name));
  const contents = await Promise.all(files.map((entry) => fs.promises.readFile(path.join(root, directory, entry.name), 'utf8')));
  const hit = files.filter((_, index) => pattern.test(contents[index])).map((entry) => `${directory}/${entry.name}`);
  const folders = entries.filter((entry) => entry.isDirectory() && entry.name !== '__tests__');
  const nested = await Promise.all(folders.map((entry) => sourceHits(`${directory}/${entry.name}`, pattern)));
  return [...hit, ...nested.flat()];
}

/** --zr-* declarations of the first `selector {` block in a stylesheet. */
function cssVars(css: string, selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`${selector} block missing`);
  const body = css.slice(start, css.indexOf('}', start));
  return Object.fromEntries(
    Array.from(body.matchAll(/(--zr-[a-z0-9-]+):\s*([^;]+);/g), (m) => [m[1], m[2].trim()])
  );
}

/** What applyTenantThemeToDom writes for the default branding. */
function runtimeVars(mode: ColorMode): Record<string, string> {
  const vars: Record<string, string> = {};
  vi.stubGlobal('document', {
    documentElement: {
      setAttribute: vi.fn(),
      style: { setProperty(name: string, value: string) { vars[name] = value; } },
    },
  });
  applyTenantThemeToDom(DEFAULT_BRANDING, mode);
  vi.unstubAllGlobals();
  return vars;
}

function rgb(value: string): number[] {
  return value.startsWith('#') ? hexToRgbTuple(value) : value.split(' ').map(Number);
}

describe('Theme parity — static CSS, runtime tokens, API sandbox', () => {
  it('static index.css blocks mirror the runtime tokens of the default preset', () => {
    const staticBlocks = { light: cssVars(indexCss, ':root'), dark: cssVars(indexCss, '[data-theme="dark"]') };
    for (const mode of MODES) {
      const runtime = runtimeVars(mode);
      expect(Object.keys(runtime).length).toBeGreaterThan(30);
      for (const [name, value] of Object.entries(runtime)) {
        expect(staticBlocks[mode][name], `${mode} ${name}`).toBe(value);
      }
    }
  });

  it('defines a scrim for both modes and exposes it as bg-scrim', () => {
    expect(cssVars(indexCss, ':root')['--zr-scrim']).toMatch(/^rgb\(/);
    expect(cssVars(indexCss, '[data-theme="dark"]')['--zr-scrim']).toMatch(/^rgb\(/);
    expect(read('tailwind.config.js')).toContain("scrim: 'var(--zr-scrim)'");

    for (const file of ['src/pages/KioskVerwaltungPage.tsx', 'src/pages/MerkmalePage.tsx']) {
      const source = read(file);
      expect(source).toContain('bg-scrim');
      expect(source).not.toMatch(/bg-black\//);
    }
  });

  it('sandbox tokens equal the default preset and the no-JS fallback equals the dark block', () => {
    const blocks = { light: cssVars(sandboxTheme, ':root'), dark: cssVars(sandboxTheme, '[data-theme="dark"]') };
    expect(cssVars(sandboxTheme, ':root:not([data-theme])')).toEqual(blocks.dark);
    for (const mode of MODES) {
      const runtime = runtimeVars(mode);
      const literals = Object.entries(blocks[mode]).filter(([, value]) => /^[0-9A#]/i.test(value));
      expect(literals.length).toBeGreaterThan(15);
      for (const [name, value] of literals) {
        const live = runtime[name] ?? runtime[`${name}-rgb`];
        expect(live, `${mode} ${name}`).toBeDefined();
        expect(rgb(value), `${mode} ${name}`).toEqual(rgb(live!));
      }
    }
  });

  it('sandbox toggle follows the shared semantics and secondary buttons keep a hover', () => {
    const html = read('../api-showcase/static/index.html');
    expect(html).toContain('aria-label="Hell / Dunkel"');
    expect(html).toContain('aria-pressed=');

    const firstRule = (css: string, selector: string) => css.slice(css.indexOf(selector)).split('}')[0];
    expect(firstRule(sandboxControls, '.btn-secondary:hover')).toContain('background: var(--surface-hover)');
    for (const selector of [':root', '[data-theme="dark"]', ':root:not([data-theme])']) {
      expect(firstRule(sandboxTheme, selector), selector).toMatch(/--surface-hover:\s*#[0-9A-F]{6}/);
    }
  });

  it('the dark variable set follows the tenant preset instead of the static block', () => {
    const blau = buildThemeVariables({ ...DEFAULT_BRANDING, theme_preset: 'industrie_blau' }, 'dark');
    expect(blau.isDark).toBe(true);
    expect(blau.variables['--zr-accent']).toBe(THEME_PRESETS.industrie_blau.dark.accent);
    expect(blau.variables['--zr-surface']).toBe(THEME_PRESETS.industrie_blau.dark.surface);
    expect(Object.keys(blau.variables)).toEqual(Object.keys(runtimeVars('dark')));
  });

  it('no component uses var() colors with an alpha modifier Tailwind cannot compile', async () => {
    const offenders = await sourceHits('src', /var\(--zr-[a-z0-9-]+\)\]\/\d+/);
    expect(offenders).toEqual([]);
  });

  it('exposes accentText/contrast tokens in Tailwind and pill/dark-safety-net classes in index.css', () => {
    const tw = read('tailwind.config.js');
    expect(tw).toContain("contrast: 'rgb(var(--zr-accent-contrast-rgb) / <alpha-value>)'");
    expect(tw).toContain("ink: 'rgb(var(--zr-accent-text-rgb) / <alpha-value>)'");
    expect(tw).toContain("contrast: 'rgb(var(--zr-success-contrast-rgb) / <alpha-value>)'");
    expect(tw).toContain("contrast: 'rgb(var(--zr-warning-contrast-rgb) / <alpha-value>)'");
    expect(tw).toContain("contrast: 'rgb(var(--zr-danger-contrast-rgb) / <alpha-value>)'");

    for (const pill of [
      '.zr-pill-success',
      '.zr-pill-warning',
      '.zr-pill-danger',
      '.zr-pill-info',
      '.zr-pill-violet',
      '.zr-pill-neutral',
      '.zr-pill-accent',
    ]) {
      expect(indexCss).toContain(pill);
    }
    expect(indexCss).toContain('[data-theme="dark"] .text-primary-700');
    expect(indexCss).toContain('[data-theme="dark"] .bg-warning-600.text-white');
    expect(indexCss).toContain('[data-theme="dark"] .bg-amber-100');
    expect(indexCss).toContain('[data-theme="dark"] .bg-emerald-100');
    expect(indexCss).toContain('[data-theme="dark"] .bg-sky-100');
    expect(indexCss).toContain('[data-theme="dark"] .bg-violet-100');
  });
});
