/**
 * Tests für Issue #19 — Planer 2.0 Smartphone-Kombi:
 * MobilePlanerHinweis (Zukünftig nicht mehr anzeigen + Persistenz) und MobilTagesPlan.
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { MobilePlanerHinweis } from '../workbench/MobilePlanerHinweis';
import { MobilTagesPlan } from '../workbench/MobilTagesPlan';
import {
  MOBIL_HINWEIS_STORAGE_KEY,
  formatTagTitel,
  istMobileHinweisUnterdrueckt,
  speichereMobileHinweisUnterdrueckt,
  waehleStartTag,
} from '../workbench/mobilPlanerHelpers';
import type { Spur } from '../workbench/spuren';

function makeMemoryStorage() {
  const map = new Map<string, string>();
  return {
    getItem: (k: string) => map.get(k) ?? null,
    setItem: (k: string, v: string) => {
      map.set(k, v);
    },
  };
}

describe('MobilePlanerHinweis & Persistenz', () => {
  it('speichert Zukünftig-nicht-mehr-anzeigen nur bei Zustimmung', () => {
    const store = makeMemoryStorage();
    expect(istMobileHinweisUnterdrueckt(store)).toBe(false);

    speichereMobileHinweisUnterdrueckt(false, store);
    expect(istMobileHinweisUnterdrueckt(store)).toBe(false);

    speichereMobileHinweisUnterdrueckt(true, store);
    expect(store.getItem(MOBIL_HINWEIS_STORAGE_KEY)).toBe('1');
    expect(istMobileHinweisUnterdrueckt(store)).toBe(true);
  });

  it('rendert Smartphone-Hinweis mit Checkbox, Öffnen- und Leitstellen-Button (min 44px)', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <MobilePlanerHinweis offen onBestaetigen={() => undefined} />
      </MemoryRouter>,
    );
    expect(html).toContain('Tablet oder Desktop für den Planer empfohlen');
    expect(html).toContain('Zukünftig nicht mehr anzeigen');
    expect(html).toContain('Trotzdem mobil öffnen');
    expect(html).toContain('href="/cockpit"');
    expect(html).toContain('min-h-[44px]');
  });

  it('rendert nichts, wenn geschlossen', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <MobilePlanerHinweis offen={false} onBestaetigen={() => undefined} />
      </MemoryRouter>,
    );
    expect(html).toBe('');
  });
});

describe('MobilTagesPlan', () => {
  it('wählt heute wenn im Horizont, sonst den ersten Tag, und formatiert deutsch', () => {
    expect(waehleStartTag(['2026-12-14', '2026-12-16'], '2026-12-16')).toBe('2026-12-16');
    expect(waehleStartTag(['2026-12-14', '2026-12-15'], '2026-12-16')).toBe('2026-12-14');
    expect(formatTagTitel('2026-12-16')).toBe('Mi, 16.12.2026');
  });

  it('rendert Tageskarten mit Einsätzen, Abwesenheit, Konflikt und 44px Tap-Buttons', () => {
    const spuren: Spur[] = [
      {
        id: 'ma-1',
        typ: 'mitarbeiter',
        name: 'Max Mustermann',
        untertitel: 'Montage · MHB',
        zielId: 'ma-1',
        mitglieder: [],
        ausgeblendet: 0,
        zeile: {
          zeile_id: 'ma-1',
          ressource_typ: 'mitarbeiter',
          mitarbeiter_id: 'ma-1',
          kennzeichen: null,
          kategorie: null,
          name: 'Max Mustermann',
          abteilung: 'Montage',
          kolonne_id: null,
          kolonne_name: null,
          qualifikation_id: null,
          qualifikation_name: null,
          abwesenheiten: [],
          einsaetze: [
            {
              id: 'ein-1',
              datum: '2026-12-16',
              slot: 'tag',
              start_zeit: '07:00:00',
              end_zeit: '16:00:00',
              status: 'bestaetigt',
              notiz: null,
              mitarbeiter_id: 'ma-1',
              ressource_id: null,
              ressource_name: null,
              auftrag_id: 'auf-1',
              kolonne_id: null,
              maschine_id: 'masch-1',
              auftrag_name: 'Logistikhalle Nord',
              maschine_name: 'Mobilkran LTM',
            },
          ],
          konflikte: [
            {
              typ: 'wegezeit',
              mitarbeiter_id: 'ma-1',
              datum: '2026-12-16',
              slot: 'tag',
              text: 'Fahrzeitpuffer knapp (18 Min.)',
              hart: false,
            },
          ],
        },
      },
      {
        id: 'ma-2',
        typ: 'mitarbeiter',
        name: 'Anna Beispiel',
        untertitel: 'Elektro',
        zielId: 'ma-2',
        mitglieder: [],
        ausgeblendet: 0,
        zeile: {
          zeile_id: 'ma-2',
          ressource_typ: 'mitarbeiter',
          mitarbeiter_id: 'ma-2',
          kennzeichen: null,
          kategorie: null,
          name: 'Anna Beispiel',
          abteilung: 'Elektro',
          kolonne_id: null,
          kolonne_name: null,
          qualifikation_id: null,
          qualifikation_name: null,
          abwesenheiten: [
            {
              von_datum: '2026-12-15',
              bis_datum: '2026-12-18',
              typ: 'urlaub',
              typ_label: 'Urlaub (genehmigt)',
              genehmigt: true,
            },
          ],
          einsaetze: [],
          konflikte: [],
        },
      },
    ];

    const html = renderToStaticMarkup(
      <MobilTagesPlan
        tage={['2026-12-15', '2026-12-16', '2026-12-17']}
        heute="2026-12-16"
        spuren={spuren}
        onEinsatzKlick={() => undefined}
        onNeuEinsatz={() => undefined}
      />,
    );

    expect(html).toContain('Mi, 16.12.2026');
    expect(html).toContain('Heute');
    expect(html).toContain('Logistikhalle Nord');
    expect(html).toContain('Mobilkran LTM');
    expect(html).toContain('Fahrzeitpuffer knapp (18 Min.)');
    expect(html).toContain('Urlaub (genehmigt)');
    expect(html).toContain('1 Einsätze');
    expect(html).toContain('1 Abwesend');
    expect(html).toContain('min-h-[44px]');
  });
});
