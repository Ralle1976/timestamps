import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { StammdatenSektion } from '../StammdatenSektion';
import { ZuordnungForm } from '../ZuordnungForm';
import { BUILTIN_HELP_SCENARIOS_FALLBACK } from '../../../services/helpScenarioService';

describe('Schichtplan Kolonne & 4-Schritt-Wizard', () => {
  it('rendert das Kolonnen-Auswahlfeld in StammdatenSektion statt hartkodiertem null', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <StammdatenSektion
          definitionen={[
            {
              id: 'd1',
              code: 'F',
              name: 'Frühschicht',
              schichtart: 'frueh',
              start_zeit: '06:00:00',
              ende_zeit: '14:00:00',
              uebergabe_min: 0,
              kurzpausen_bezahlt_min: 0,
              kurzpausen_unbezahlt_min: 30,
              mindestbesetzung: 1,
              pflicht_qualifikation: null,
              ist_wechselschicht: true,
              ist_aktiv: true,
            },
          ]}
          zyklen={[
            {
              id: 'z1',
              name: 'Vollkonti',
              muster: '2F-2S-2N-4FREI',
              zyklus_laenge: 10,
              zyklus_startdatum: '2026-12-01',
              ist_aktiv: true,
            },
          ]}
          gruppen={[
            { id: 'g1', name: 'A', zyklus_id: 'z1', gruppen_offset: 0, kolonne_id: 'k1', ist_aktiv: true },
            { id: 'g2', name: 'B', zyklus_id: 'z1', gruppen_offset: 2, kolonne_id: null, ist_aktiv: true },
          ]}
          kolonnen={[
            { id: 'k1', name: 'Kolonne Nord' },
            { id: 'k2', name: 'Kolonne Süd' },
          ]}
          isAdmin
          onStammdatenChanged={() => undefined}
        />
      </MemoryRouter>,
    );

    expect(html).toContain('data-testid="schichtgruppe-kolonne-select"');
    expect(html).toContain('Kolonne Nord');
    expect(html).toContain('Kolonne Süd');
    expect(html).toContain('Kolonne: Kolonne Nord');
    expect(html).toContain('Ohne Kolonne');
  });

  it('verweist in ZuordnungForm auf /teams, wenn Mitarbeiter ohne Kolonne existieren', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <ZuordnungForm
          mitarbeiter={[{ id: 'u1', name: 'Max Mustermann' }]}
          mitarbeiterOhneKolonne={[{ id: 'u2', name: 'Ohne Team' }]}
          definitionen={[]}
          defaultDatum="2026-12-17"
          onSaved={() => undefined}
          isAdmin
        />
      </MemoryRouter>,
    );

    expect(html).toContain('1 Mitarbeiter ohne Kolonne');
    expect(html).toContain('href="/teams"');
  });

  it('stellt den 4-Schritt-Schichtplan-Beispiel-Wizard bereit', () => {
    const wizard = BUILTIN_HELP_SCENARIOS_FALLBACK.find(
      (s) => s.slug === 'schichtplan-zyklus-einrichten',
    );
    expect(wizard).toBeDefined();
    expect(wizard?.steps).toHaveLength(4);
    expect(wizard?.steps[2].target_selectors).toContain("[data-testid='schichtgruppe-kolonne-select']");
  });
});
