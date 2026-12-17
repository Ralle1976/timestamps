import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { HelpWizardOverlay } from '../HelpWizardOverlay';
import { ScenarioPickerLauncher } from '../ScenarioPickerLauncher';
import {
  computeWizardCalloutAndArrow,
  routesMatch,
  suggestCategoryForPath,
} from '../helpWizardUtils';
import { BUILTIN_HELP_SCENARIOS_FALLBACK } from '../../../services/helpScenarioService';

vi.mock('../../../hooks', () => ({
  useAuth: () => ({
    user: { id: 'u1', rolle: 'admin', is_active: true },
    isAuthenticated: true,
  }),
  useModuleFlags: () => ({
    geladen: true,
    istAktiv: () => true,
  }),
}));

describe('HelpWizardOverlay & SVG-Arrow Geometry (Pillar 4)', () => {
  it('berechnet SVG-Richtungspfeil und Callout-Position fuer alle Platzierungen ohne Offscreen-Ueberlauf', () => {
    const desktopSpot = {
      top: 120,
      left: 340,
      width: 220,
      height: 44,
      viewportW: 1280,
      viewportH: 800,
    };

    const bottomLayout = computeWizardCalloutAndArrow(desktopSpot, 'bottom', 1280, 800);
    expect(bottomLayout.resolvedPlacement).toBe('bottom');
    expect(bottomLayout.cardTop).toBeGreaterThan(desktopSpot.top + desktopSpot.height);
    expect(bottomLayout.arrow).not.toBeNull();
    expect(bottomLayout.arrow?.pathD).toMatch(/^M \d+ \d+ Q -?\d+ -?\d+ \d+ \d+$/);
    expect(bottomLayout.arrow!.endY).toBeLessThan(bottomLayout.arrow!.startY);

    const rightLayout = computeWizardCalloutAndArrow(
      { top: 240, left: 40, width: 240, height: 180, viewportW: 1280, viewportH: 800 },
      'right',
      1280,
      800
    );
    expect(rightLayout.resolvedPlacement).toBe('right');
    expect(rightLayout.cardLeft).toBeGreaterThan(280);
    expect(rightLayout.arrow!.endX).toBeLessThan(rightLayout.arrow!.startX);

    // Große Zielfläche (z. B. komplette Tafel) behält sichtbaren Richtungspfeil
    const largeTarget = computeWizardCalloutAndArrow(
      { top: 180, left: 260, width: 1000, height: 640, viewportW: 1440, viewportH: 900 },
      'top',
      1440,
      900
    );
    expect(largeTarget.arrow).not.toBeNull();
    expect(largeTarget.cardTop).toBeGreaterThanOrEqual(12);

    // Keine Markierung wenn placement === 'none'
    const noArrow = computeWizardCalloutAndArrow(desktopSpot, 'none', 1280, 800);
    expect(noArrow.arrow).toBeNull();
    expect(noArrow.resolvedPlacement).toBe('center');
  });

  it('rendert Spotlight-Maske, animierten SVG-Pfeil (<marker id="wizard-arrow">) und Mobile-Hint bei < 768px', () => {
    const scenario = BUILTIN_HELP_SCENARIOS_FALLBACK[0];
    const mobileHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/planer']}>
        <HelpWizardOverlay
          initialScenario={scenario}
          initialStepIndex={0}
          initialSpot={{
            top: 140,
            left: 24,
            width: 300,
            height: 44,
            viewportW: 390,
            viewportH: 844,
          }}
        />
      </MemoryRouter>
    );

    expect(mobileHtml).toContain('data-testid="help-wizard-overlay"');
    expect(mobileHtml).toContain('data-testid="help-wizard-spotlight"');
    expect(mobileHtml).toContain('data-testid="help-wizard-arrow-svg"');
    expect(mobileHtml).toContain('id="wizard-arrow"');
    expect(mobileHtml).toContain('data-testid="help-wizard-arrow-path"');
    expect(mobileHtml).toContain('zr-wizard-arrow-path');
    expect(mobileHtml).toContain('data-testid="help-wizard-mobile-hint"');
    expect(mobileHtml).toContain('65% / 80% / 100%');

    const desktopHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/planer']}>
        <HelpWizardOverlay
          initialScenario={scenario}
          initialStepIndex={0}
          initialSpot={{
            top: 140,
            left: 260,
            width: 240,
            height: 44,
            viewportW: 1280,
            viewportH: 800,
          }}
        />
      </MemoryRouter>
    );
    expect(desktopHtml).not.toContain('data-testid="help-wizard-mobile-hint"');
  });

  it('erkennt Routenwechsel und Kontext-Kategorien korrekt', () => {
    expect(routesMatch('/planer', '', '/planer')).toBe(true);
    expect(routesMatch('/hilfe', '?wizard=planer-wochenplaner', '/planer')).toBe(false);
    expect(routesMatch('/planer', '', '/planer/ressourcen')).toBe(false);
    expect(routesMatch('/dashboard', '?modus=auftrag', '/dashboard?modus=auftrag')).toBe(true);
    expect(routesMatch('/dashboard', '?modus=zeit', '/dashboard?modus=auftrag')).toBe(false);

    expect(suggestCategoryForPath('/planer')).toBe('planer');
    expect(suggestCategoryForPath('/schichtplan')).toBe('planer');
    expect(suggestCategoryForPath('/monatsabschluss')).toBe('lohn_datev');
    expect(suggestCategoryForPath('/auswertung')).toBe('lohn_datev');
    expect(suggestCategoryForPath('/auftraege')).toBe('auftraege');
    expect(suggestCategoryForPath('/regieberichte')).toBe('auftraege');
    expect(suggestCategoryForPath('/dashboard')).toBe('zeiterfassung');
    expect(suggestCategoryForPath('/abwesenheiten')).toBe('zeiterfassung');
    expect(suggestCategoryForPath('/urlaubskonto')).toBe('zeiterfassung');
    expect(suggestCategoryForPath('/antraege')).toBe('zeiterfassung');
    expect(suggestCategoryForPath('/einstellungen')).toBe('admin');
    expect(suggestCategoryForPath('/audit')).toBe('admin');
  });

  it('spiegelt alle eingebauten DB-Szenarien im Offline-Fallback und rendert neue Wizards', () => {
    const slugs = new Set(BUILTIN_HELP_SCENARIOS_FALLBACK.map((s) => s.slug));
    expect(BUILTIN_HELP_SCENARIOS_FALLBACK).toHaveLength(13);
    expect(slugs).toEqual(
      new Set([
        'planer-wochenplaner',
        'planer-phasenplanung',
        'planer-serientermine',
        'planer-ressourcenplaner',
        'planer-auftragsplaner',
        'mitarbeiter-stempeln',
        'datev-monatsabschluss',
        'schichtplan-zyklus-einrichten',
        'schichtplan-zyklus-zuschlaege',
        'auswertung-feldzeit-betrieb-dsgvo',
        'auftraege-bauakte-pruefprotokoll',
        'urlaub-abwesenheit-efzg',
        'admin-bmf-zeitquelle-sicherheit',
      ])
    );

    const schichtplanScenario = BUILTIN_HELP_SCENARIOS_FALLBACK.find(
      (s) => s.slug === 'schichtplan-zyklus-zuschlaege'
    );
    expect(schichtplanScenario).toBeDefined();
    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/schichtplan']}>
        <HelpWizardOverlay
          initialScenario={schichtplanScenario!}
          initialStepIndex={0}
          initialSpot={{
            top: 120,
            left: 340,
            width: 240,
            height: 44,
            viewportW: 1280,
            viewportH: 800,
          }}
        />
      </MemoryRouter>
    );
    expect(html).toContain('data-testid="help-wizard-overlay"');
    expect(html).toContain('data-testid="help-wizard-arrow-svg"');
    expect(html).toContain('Schichtplan-Zeitraum');
  });

  it('rendert ScenarioPickerLauncher in beiden Varianten (compact + panel)', () => {
    const compactHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/planer']}>
        <ScenarioPickerLauncher variant="compact" />
      </MemoryRouter>
    );
    expect(compactHtml).toContain('data-testid="scenario-picker-trigger"');
    expect(compactHtml).toContain('Szenario-Assistent');

    const panelHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/hilfe']}>
        <ScenarioPickerLauncher variant="panel" />
      </MemoryRouter>
    );
    expect(panelHtml).toContain('data-testid="scenario-picker-panel"');
    expect(panelHtml).toContain('Was möchten Sie tun?');
  });
});
