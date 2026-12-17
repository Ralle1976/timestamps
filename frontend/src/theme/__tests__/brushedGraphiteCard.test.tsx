/** Design card under Brushed Graphite: depth labels and swatches that show the real surface. */
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';

import { DesignBrandingCard } from '../../components/settings/DesignBrandingCard';
import {
  DEFAULT_BRANDING,
  DEFAULT_BRAND_NAME,
  GRAPHITE_DEEP,
  GRAPHITE_SATIN,
  THEME_PRESETS,
  TenantThemeContext,
  resolveSurfaces,
  sanitizeBranding,
  type TenantThemeContextValue,
} from '..';

const srcRoot = path.resolve(import.meta.dirname, '../..');
const graphiteCss = fs.readFileSync(path.join(srcRoot, 'theme/brushedGraphite.css'), 'utf8');
const GRAPHITE = { light: GRAPHITE_SATIN, dark: GRAPHITE_DEEP };

describe('Brushed Graphite on the design card', () => {
  it('resolves the surface the page shows: graphite base, accent from the preset', () => {
    const { light, dark } = THEME_PRESETS.bau_orange;
    for (const mode of ['light', 'dark'] as const) {
      const graphite = resolveSurfaces('brushed_graphite', 'bau_orange', mode);
      expect(graphite.base.canvas).toBe(GRAPHITE[mode].canvas);
      expect(graphite.palette.accent).toBe(dark.accent);
      expect(resolveSurfaces('werkbank_klar', 'bau_orange', mode).base).toBe(mode === 'dark' ? dark : light);
    }
  });

  it('names the depth instead of light/dark while graphite is active', () => {
    const branding = { ...DEFAULT_BRANDING, ui_variant: 'brushed_graphite' as const };
    const theme: TenantThemeContextValue = {
      branding,
      activeBranding: branding,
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
    const html = renderToStaticMarkup(
      <TenantThemeContext.Provider value={theme}>
        <DesignBrandingCard />
      </TenantThemeContext.Provider>
    );
    expect(html).toContain('<p class="text-sm font-medium text-ink">Tiefe</p>');
    expect(html).toContain('Satin (heller)');
    expect(html).toContain('Graphit (tiefer)');
    expect(html).not.toContain('Hell (Tageslicht)');

    // Swatches show the graphite surface; the accent stays the preset's dark accent
    expect(html.match(/background-color:[^;"]+/g)?.slice(0, 3)).toEqual([
      `background-color:${GRAPHITE_SATIN.canvas}`,
      `background-color:${GRAPHITE_SATIN.surface}`,
      `background-color:${THEME_PRESETS.bau_orange.dark.accent}`,
    ]);
    expect(html).toContain('data-testid="theme-custom-accent-dark-note"');
    const swatchEdge = /\[data-preset-swatch\] > span \{\s*border-color: var\(--zr-chrome-edge\)/;
    expect(graphiteCss).toMatch(swatchEdge);
  });
});
