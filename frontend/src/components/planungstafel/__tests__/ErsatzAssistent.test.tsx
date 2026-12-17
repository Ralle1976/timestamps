import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { KonfliktOut } from '../../../services/planungstafelService';
import type { ErsatzKandidat, ErsatzVorschlag } from '../../../services/planungstafelAssistentService';
import { ersatzPayload } from '../../../services/planungstafelAssistentService';
import { konfliktEinsaetze } from '../workbench/ersatzKonflikte';
import { ErsatzAnsicht } from '../workbench/ErsatzAssistent';
import { einsatz, zeile } from './planerHelfer';

const TAG = '2026-12-14';

describe('Ersatz-Assistent (Slice 2) — Ansicht', () => {
  const vorschlag: ErsatzVorschlag = {
    einsatz_id: 'e1',
    konflikte: ['Doppelbelegung — Anna ist doppelt eingeplant'],
    vorschlaege: [
      {
        mitarbeiter_id: 'm-clara', name: 'Clara', kolonne_id: 'k-a', kolonne_name: 'A',
        gleiche_kolonne: true, entfernung_m: 1250, hinweise: ['Wegezeit knapp'],
      },
      {
        mitarbeiter_id: 'm-ben', name: 'Ben', kolonne_id: null, kolonne_name: null,
        gleiche_kolonne: false, entfernung_m: null, hinweise: [],
      },
      {
        mitarbeiter_id: 'm-dan', name: 'Dan', kolonne_id: null, kolonne_name: null,
        gleiche_kolonne: false, entfernung_m: 900, hinweise: [],
      },
    ],
  };

  it('nennt die Gründe und jeden Kandidaten mit Kolonne, Luftlinie und Hinweisen', () => {
    const html = renderToStaticMarkup(
      <ErsatzAnsicht name="Anna" vorschlag={vorschlag} disabled={false} onUebertragen={() => {}} />,
    );
    expect(html).toContain('Anna kann nicht bleiben:');
    expect(html).toContain('Doppelbelegung — Anna ist doppelt eingeplant');
    expect(html).toContain('data-testid="planer-ersatz-kandidat"');
    expect(html).toContain('data-mitarbeiter-id="m-clara"');
    expect(html).toContain('Clara');
    expect(html).toContain('Kolonne A');
    expect(html).toContain('gleiche Kolonne');
    expect(html).toContain('Luftlinie ca. 1,3 km');
    expect(html).toContain('Wegezeit knapp');
    expect(html).toContain('Ben');
    expect(html).toContain('ohne Kolonne');
    expect(html).toContain('Luftlinie unter 1 km');
    expect(html).toContain('data-testid="planer-ersatz-uebertragen"');
    expect(html).not.toContain('disabled=""');
  });

  it('sperrt die Übertragen-Knöpfe, während ein Kandidat übertragen wird', () => {
    const html = renderToStaticMarkup(
      <ErsatzAnsicht name="Anna" vorschlag={vorschlag} disabled onUebertragen={() => {}} />,
    );
    expect(html).toContain('disabled=""');
  });

  it('zeigt ohne Kandidaten den klaren Text statt einer leeren Liste', () => {
    const leer: ErsatzVorschlag = { einsatz_id: 'e1', konflikte: ['Abwesend'], vorschlaege: [] };
    const html = renderToStaticMarkup(
      <ErsatzAnsicht name="Anna" vorschlag={leer} disabled={false} onUebertragen={() => {}} />,
    );
    expect(html).toContain('data-testid="planer-ersatz-leer"');
    expect(html).toContain('Kein freier Mitarbeiter mit passender Qualifikation gefunden.');
    expect(html).not.toContain('data-testid="planer-ersatz-kandidat"');
  });

  it('stuerzt bei formwidriger Antwort ohne konflikte/vorschlaege nicht ab (#79)', () => {
    const kaputt = {} as unknown as ErsatzVorschlag;
    const html = renderToStaticMarkup(
      <ErsatzAnsicht name="Anna" vorschlag={kaputt} disabled={false} onUebertragen={() => {}} />,
    );
    expect(html).toContain('Anna kann nicht bleiben:');
    expect(html).toContain('data-testid="planer-ersatz-leer"');
  });
});

describe('Ersatz-Assistent (Slice 2) — Umhängen', () => {
  const alter = einsatz('e1', TAG, 'frueh', 'a1', 'Baustelle Nord', {
    kolonne_id: 'k-a', maschine_id: 'm-1', start_zeit: '07:00', end_zeit: '15:00', notiz: 'Tor 3',
  });

  it('wechselt nur den Mitarbeiter — Tag, Schicht, Auftrag, Maschine und Notiz bleiben', () => {
    const kandidat: ErsatzKandidat = {
      mitarbeiter_id: 'm-clara', name: 'Clara', kolonne_id: 'k-b', kolonne_name: 'B',
      gleiche_kolonne: false, entfernung_m: null, hinweise: [],
    };
    expect(ersatzPayload(alter, kandidat)).toEqual({
      mitarbeiter_id: 'm-clara',
      ressource_id: null,
      datum: TAG,
      slot: 'frueh',
      status: 'geplant',
      auftrag_id: 'a1',
      kolonne_id: 'k-b',
      maschine_id: 'm-1',
      start_zeit: '07:00',
      end_zeit: '15:00',
      notiz: 'Tor 3',
    });
  });

  it('nimmt die Kolonne des Kandidaten — ohne eigene bleibt der Einsatz ohne', () => {
    const ohne: ErsatzKandidat = {
      mitarbeiter_id: 'm-ben', name: 'Ben', kolonne_id: null, kolonne_name: null,
      gleiche_kolonne: false, entfernung_m: null, hinweise: [],
    };
    // Die Kolonne des bisherigen Mitarbeiters waere falsch — sie gehoert Ben nicht.
    expect(ersatzPayload(alter, ohne).kolonne_id).toBeNull();
  });
});

describe('Konflikt-Banner (Slice 2) — Einsätze für den Ersatz', () => {
  function konflikt(typ: KonfliktOut['typ'], datum: string, slot: string, text: string, hart?: boolean): KonfliktOut {
    return { typ, mitarbeiter_id: 'm-anna', datum, slot, text, hart };
  }

  it('nimmt nur harte Mitarbeiter-Konflikte, die ein anderer Mitarbeiter löst', () => {
    const frueh = einsatz('e1', TAG, 'frueh', null, null);
    const spaet = einsatz('e2', TAG, 'spaet', null, null);
    const z = zeile('m-anna', 'Anna', {
      einsaetze: [frueh, spaet],
      konflikte: [
        konflikt('doppelbelegung', TAG, 'frueh', 'Doppelt', true),
        konflikt('wegezeit', TAG, 'spaet', 'Wegezeit', false),
        konflikt('maschinenkonflikt', TAG, 'spaet', 'Maschine', true),
      ],
    });
    const liste = konfliktEinsaetze([z]);
    expect(liste).toHaveLength(1);
    expect(liste[0].einsatz.id).toBe('e1');
    expect(liste[0].name).toBe('Anna');
    expect(liste[0].text).toBe('Doppelt');
  });

  it('zählt einen Einsatz nur einmal — auch mit mehreren harten Konflikten', () => {
    const e1 = einsatz('e1', TAG, 'frueh', null, null);
    const z = zeile('m-anna', 'Anna', {
      einsaetze: [e1],
      konflikte: [
        konflikt('doppelbelegung', TAG, 'frueh', 'Doppelt', true),
        konflikt('abwesenheit', TAG, 'frueh', 'Abwesend'),
      ],
    });
    const liste = konfliktEinsaetze([z]);
    expect(liste).toHaveLength(1);
    expect(liste[0].text).toBe('Doppelt');
  });

  it('sortiert nach Tag, dann nach Schicht', () => {
    const davor = einsatz('davor', '2026-12-11', 'nacht', null, null);
    const frueh = einsatz('frueh', TAG, 'frueh', null, null);
    const tag = einsatz('tag-e', TAG, 'tag', null, null);
    const z = zeile('m-anna', 'Anna', {
      einsaetze: [tag, frueh, davor],
      konflikte: [
        konflikt('doppelbelegung', TAG, 'tag', 'T'),
        konflikt('doppelbelegung', TAG, 'frueh', 'F'),
        konflikt('doppelbelegung', '2026-12-11', 'nacht', 'N'),
      ],
    });
    expect(konfliktEinsaetze([z]).map((k) => k.einsatz.id)).toEqual(['davor', 'frueh', 'tag-e']);
  });

  it('übergeht Maschinen-Zeilen — dort hilft kein anderer Mitarbeiter', () => {
    const e1 = einsatz('e1', TAG, 'frueh', null, null);
    const maschine = zeile('mas-1', 'Bagger 3t', {
      ressource_typ: 'maschine', mitarbeiter_id: null,
      einsaetze: [e1],
      konflikte: [konflikt('doppelbelegung', TAG, 'frueh', 'Doppelt', true)],
    });
    expect(konfliktEinsaetze([maschine])).toHaveLength(0);
  });
});