import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import type { ReactElement } from 'react';
import { I18nProvider } from '../../i18n';
import { DemoQuickstartPanel } from '../auth/DemoQuickstartPanel';
import { DemoLandingGuide } from '../layout/DemoLandingGuide';
import { ROLE_CARDS } from '../layout/demoLandingContent';
import { SCENARIOS } from '../layout/demoScenarioContent';
import {
  demoTenantName,
  setCachedDemoMode,
  setCachedSharedTenantName,
} from '../layout/demoUtils';

// #26: Demo-Mandant und Demo-Konten kommen aus der Datenbank, nicht aus dem Repo.
// Die öffentlichen Demo-Flächen dürfen deshalb keine Person und keinen Mandanten fest nennen.
const FESTE_DEMO_NAMEN = /\b(Lukas|Anna|Markus|Becker|Weber|Mustermann|Jan)\b/;
const LIVE_MANDANT = 'SüdWerk Technik & Bau AG';

const renderImDemoModus = (node: ReactElement) => {
  setCachedDemoMode(true);
  try {
    return renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">{node}</I18nProvider>
      </MemoryRouter>
    );
  } finally {
    setCachedDemoMode(false);
    setCachedSharedTenantName(null);
  }
};

describe('Demo-Flächen nennen den gelieferten Mandanten und keine festen Personen (#26)', () => {
  it('demoTenantName nennt den geteilten Demo-Mandanten aus dem Status', () => {
    expect(demoTenantName({ sandbox_active: false, shared_tenant_name: LIVE_MANDANT })).toBe(
      LIVE_MANDANT
    );
  });

  it('demoTenantName nennt in der aktiven Sandbox keinen Mandanten', () => {
    // Die Sandbox ist eine Kopie des Templates, nicht den geteilten Mandanten — wie im DemoBanner.
    expect(demoTenantName({ sandbox_active: true, shared_tenant_name: LIVE_MANDANT })).toBeNull();
  });

  it('demoTenantName fällt auf keinen Namen zurück, wenn der Status keinen liefert', () => {
    expect(demoTenantName({ sandbox_active: false })).toBeNull();
    expect(demoTenantName({ sandbox_active: false, shared_tenant_name: null })).toBeNull();
  });

  it('DemoQuickstartPanel zeigt den Mandantennamen aus dem Status statt Mustermann Bau GmbH', () => {
    setCachedSharedTenantName(LIVE_MANDANT);
    const html = renderImDemoModus(<DemoQuickstartPanel portal="employee" />);
    expect(html).toContain('Demo-Schnellstart · SüdWerk Technik &amp; Bau AG</h3>');
    expect(html).not.toMatch(FESTE_DEMO_NAMEN);
  });

  it('DemoQuickstartPanel zeigt keinen Mandanten, wenn der Status keinen Namen liefert', () => {
    const html = renderImDemoModus(<DemoQuickstartPanel portal="employee" />);
    expect(html).toContain('Demo-Schnellstart</h3>');
    expect(html).not.toMatch(FESTE_DEMO_NAMEN);
  });

  it('Admin-Portal bleibt ohne Mandantennamen', () => {
    setCachedSharedTenantName(LIVE_MANDANT);
    const html = renderImDemoModus(<DemoQuickstartPanel portal="admin" />);
    expect(html).toContain('Demo-Vorschau · Admin-Portal</h3>');
    expect(html).not.toContain(LIVE_MANDANT);
  });

  it('Rollenkarten der Landingpage nennen Rollen statt Personen', () => {
    const html = renderImDemoModus(<DemoLandingGuide />);
    for (const label of [
      'Mitarbeiter (Zeit)',
      'Monteur (Auftrag)',
      'Kolonne (Kolonnenführer)',
      'Multikolonne (Bauleiter)',
    ]) {
      expect(html).toContain(`>${label}<`);
    }
    expect(html).not.toMatch(FESTE_DEMO_NAMEN);
    expect(JSON.stringify(ROLE_CARDS)).not.toMatch(FESTE_DEMO_NAMEN);
  });

  it('Szenario-Tutorial nennt Rollen statt Personen', () => {
    const hinweise = SCENARIOS.map((s) => s.roleHint);
    expect(hinweise).toContain('Empfohlen: Mitarbeiter');
    expect(hinweise).toContain('Rolle: Kolonnenführer');
    expect(hinweise).toContain('Rolle: Admin');
    expect(JSON.stringify(SCENARIOS)).not.toMatch(FESTE_DEMO_NAMEN);
  });
});
