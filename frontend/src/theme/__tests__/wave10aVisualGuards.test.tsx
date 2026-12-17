import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';

import { LandingPillars } from '../../components/landing/LandingPillars';

const read = (...segments: string[]) =>
  fs.readFileSync(path.resolve(import.meta.dirname, '../../..', ...segments), 'utf8');

/** Declarations of one selector, so a later block of the same file cannot hide them. */
function rule(css: string, selector: string): string {
  const body = new RegExp(`${selector.replace('.', '\\.')}\\s*\\{([^}]*)\\}`).exec(css)?.[1];
  if (body === undefined) throw new Error(`${selector} missing`);
  return body;
}

const RAW_PALETTE = /\b(bg|text|border|ring)-(amber|yellow|red|green|blue|orange|slate|gray|zinc|neutral|stone)-\d{2,3}/;

describe('Wave 10A — surfaces and layout guards', () => {
  it('keeps the sandbox quickstart as one rail instead of three equal boxes', () => {
    const css = read('../api-showcase/static/styles.css');
    const step = rule(css, '.guide-step');
    expect(step).toContain('border-top: 2px solid var(--border)');
    expect(step).not.toMatch(/border-radius|background/);
    expect(rule(css, '.guide-step::before')).toContain('background: var(--accent)');
  });

  it('writes the sandbox labels in sentence case', () => {
    const css = read('../api-showcase/static/styles.css');
    expect(rule(css, '.sub-label')).not.toContain('text-transform');
    expect(css).not.toMatch(/text-transform:\s*uppercase/);
  });

  it('frames unloaded videos with a token surface and counts them from the data', () => {
    const source = read('src/components/common/VideoGuidesSection.tsx');
    expect(source).toContain('bg-surface-sunken');
    expect(source).not.toContain('bg-black');
    expect(source).toContain('{DEMO_STEP_VIDEOS.length} Praxis-Szenarien');
    // A failing <source> child never reaches the video element's error handler.
    expect(source).not.toMatch(/<source\s+src=/);
    // Nothing loads before the user asks: a themed start surface stands in for the dark player.
    expect(source).toContain('Video abspielen');
    expect(source).not.toMatch(/<video[\s\S]*?preload="auto"/);
  });

  it('lays the landing modules out asymmetrically without raw colors', () => {
    const html = renderToStaticMarkup(<LandingPillars openingKey={null} onOpen={() => {}} />);
    expect(html).toContain('md:grid-cols-12');
    expect(html.match(/md:col-span-7/g)).toHaveLength(2);
    expect(html.match(/md:col-span-5/g)).toHaveLength(2);
    expect(html).toContain('data-testid="landing-pillar-erfassung"');
    expect(html).not.toMatch(RAW_PALETTE);
  });

  it('dresses the sandbox and the app header like one product', () => {
    const theme = read('../api-showcase/static/theme.css');
    expect(theme).toContain("--font-sans: Barlow, 'Segoe UI', system-ui, -apple-system, sans-serif;");
    expect(read('tailwind.config.js')).toContain("sans: ['Barlow', 'Segoe UI', 'system-ui', '-apple-system', 'sans-serif']");

    const html = read('../api-showcase/static/index.html');
    expect(html).toContain('<span class="brand-badge" aria-hidden="true">TS</span>');
    expect(html).toContain('href="./theme.css"');
    // Same "TS" tile as BrandMark, on public pages and in the signed-in header.
    expect(read('src/layouts/Header.tsx')).toMatch(/rounded-lg bg-primary-600[^"]*">\s*TS\s*<\/span>/);

    const page = read('../api-showcase/static/styles.css');
    expect(rule(page, 'body')).toContain('font-family: var(--font-sans)');
    expect(rule(page, '.dsgvo-strip')).toContain('border-left: 3px solid var(--zr-warning)');
    expect(rule(page, '.guide-band')).toContain('padding: 1.1rem 1rem 0');
    expect(rule(read('../api-showcase/static/controls.css'), '.btn')).toContain('text-decoration: none');
  });

  it('gives the active word of the sandbox switch an edge on every theme path', () => {
    const css = read('../api-showcase/static/controls.css');
    // Light default, JS dark, no-JS dark: three active and three inactive rules.
    expect(css.match(/border-bottom-color: currentColor/g)).toHaveLength(3);
    expect(css.match(/border-bottom-color: transparent/g)).toHaveLength(3);
  });

  it('gives every landing band the same left edge as the header', () => {
    const source = read('src/pages/LandingPage.tsx');
    const bands = [...source.matchAll(/<section className="([^"]*)"/g)].map((match) => match[1]);
    expect(bands.length).toBeGreaterThan(2);
    // Side padding belongs to the centered box. On a full-width band it sits at
    // the viewport edge and the content starts 16px left of every other band.
    for (const band of bands) {
      if (/\bpx-4\b/.test(band)) expect(band, band).toContain('max-w-6xl');
    }
    // The header sets the edge: centered box with padding inside.
    expect(source).toContain('mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3');
  });
});
