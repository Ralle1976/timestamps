import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { ForensikEreignis } from '../../../services/auditService';
import { ForensikEreignisCard } from '../ForensikEreignisCard';
import { ForensikZeitachse } from '../ForensikZeitachse';
import { gruppierenNachTag, hoechsterGrad, type ForensikFilter, type TagGruppe } from '../forensikUtils';

const PALETTE = /(?:bg|text|border)-(?:red|amber|blue|green|purple|indigo|orange|teal|cyan|gray|slate)-\d{2,3}\b/;

const EREIGNIS: ForensikEreignis = {
  id: 'storno:11111111-1111-1111-1111-111111111111',
  typ: 'storno',
  zeitpunkt: '2026-12-15T12:10:00Z',
  titel: 'Stempel storniert (Gehen)',
  mitarbeiter_name: 'Petra Baumann',
  akteur_name: 'Rita Sachbearbeitung',
  wirksam_ab: '2026-12-08',
  details: { Grund: 'Falscher Stempel' },
  anomalien: [],
};

const FUND = (code: string, grad: 'hoch' | 'mittel' | 'niedrig', text = 'Fund') => ({ code, grad, text });

const MIT_ALLEN_GRADEN: ForensikEreignis = {
  ...EREIGNIS,
  anomalien: [
    FUND('NACHTSTEMPEL', 'niedrig', 'Stempel um 23:01 Uhr'),
    FUND('NACH_FESTSCHREIBUNG', 'hoch', 'Danach erfasst'),
    FUND('RUECKWIRKEND', 'mittel', 'Erst 40 Tage spaeter'),
  ],
};

const FILTER: ForensikFilter = {
  von: '2026-11-16',
  bis: '2026-12-16',
  mitarbeiterId: '',
  typen: [],
  nurAnomalien: false,
};

const OHNE = () => undefined;

function ansicht(ueberschreibung: Record<string, unknown> = {}): string {
  return renderToStaticMarkup(
    <ForensikZeitachse
      filter={FILTER}
      mitarbeiterOptionen={[]}
      mitarbeiterFehler={false}
      geaendert={false}
      loading={false}
      fehler={null}
      daten={null}
      onFilter={OHNE}
      onSuchen={OHNE}
      {...ueberschreibung}
    />
  );
}

describe('ForensikEreignisCard', () => {
  it('zeigt das Gewicht eines Funds als Form, Farbe und Text', () => {
    const html = renderToStaticMarkup(<ForensikEreignisCard ereignis={MIT_ALLEN_GRADEN} />);

    expect(html).toContain('lucide-alert-octagon');
    expect(html).toContain('lucide-alert-triangle');
    expect((html.match(/lucide-info/g) ?? []).length).toBe(1);
    for (const text of ['Nach Festschreibung', 'Schweregrad hoch', 'Schweregrad mittel', 'Schweregrad niedrig']) {
      expect(html).toContain(text);
    }
    // hoch zuerst: der wichtigste Fund steht oben
    expect(html.indexOf('Nach Festschreibung')).toBeLessThan(html.indexOf('Nachtstempel'));
    expect(html.indexOf('Rückwirkend')).toBeLessThan(html.indexOf('Nachtstempel'));
  });

  it('nutzt nur Design-Tokens: keine Palette, keine undefinierten Variablen', () => {
    const html = renderToStaticMarkup(<ForensikEreignisCard ereignis={MIT_ALLEN_GRADEN} />);

    expect(html).not.toMatch(/--zr-(?:bg|border)-anomaly-subtle/);
    expect(html).not.toMatch(PALETTE);
    expect(html).toContain('zr-schichtkante-blockiert');
  });

  it('nennt die Erfassungszeit als solche und haelt die Kennung in den Details', () => {
    const html = renderToStaticMarkup(<ForensikEreignisCard ereignis={EREIGNIS} />);

    expect(html).toContain('Erfasst 15.12.2026');
    expect(html).toContain('Wirksam ab');
    expect(html).toContain('08.12.2026');
    const details = html.slice(html.indexOf('<details'));
    // Sichtbarer Text vor den Details: die Kennung darf dort nicht stehen (das data-testid der Karte schon)
    const sichtbar = html.slice(0, html.indexOf('<details')).replace(/<[^>]*>/g, '');
    expect(details).toContain('11111111-1111-1111-1111-111111111111');
    expect(sichtbar).not.toContain('11111111');
  });
});

describe('ForensikZeitachse (Ansicht)', () => {
  it('zeigt einen Fehler beim ersten Laden statt endlos zu laden', () => {
    const html = ansicht({ fehler: 'Forensik konnte nicht geladen werden' });

    expect(html).toContain('Forensik konnte nicht geladen werden');
    expect(html).toContain('role="alert"');
    expect(html).not.toContain('animate-spin');
  });

  it('zeigt ohne Daten und ohne Fehler den Ladezustand', () => {
    const html = ansicht({ loading: true });

    expect(html).toContain('animate-spin');
  });

  it('meldet einen zu langen Zeitraum in Klartext und sperrt die Suche', () => {
    const html = ansicht({ filter: { ...FILTER, von: '2025-01-01', bis: '2026-01-02' } });

    expect(html).toContain('höchstens sind 366 Tage möglich');
    const suchen = html.match(/<button[^>]*type="submit"[^>]*>/)?.[0];
    expect(suchen).toContain('disabled=""');
  });

  it('bedient die Ereignistypen ausschliesslich ueber Tasten mit Zustand', () => {
    const html = ansicht({ filter: { ...FILTER, typen: ['storno', 'korrektur'] } });

    expect(html).not.toContain('id="forensik-typen"');
    expect(html).not.toContain('Mitarbeiter-ID');
    expect((html.match(/aria-pressed="true"/g) ?? []).length).toBe(2);
    expect((html.match(/aria-pressed="false"/g) ?? []).length).toBe(9);
  });

  it('beschriftet Symbol-Schaltflaechen und Eingabefelder', () => {
    const html = ansicht();

    expect(html).toContain('aria-label="30 Tage zurück"');
    expect(html).toContain('aria-label="30 Tage vor"');
    expect(html).toContain('flex max-w-full flex-wrap gap-2');
    expect(html).not.toContain('flex shrink-0 gap-2');
    for (const id of ['forensik-von', 'forensik-bis', 'forensik-mitarbeiter', 'forensik-nur-anomalien']) {
      expect(html).toContain(`id="${id}"`);
      expect(html).toMatch(new RegExp(`for="${id}"`));
    }
  });

  it('uebersetzt Schwellenwerte und Fundarten fuer Pruefer', () => {
    const html = ansicht({
      daten: {
        von: '2026-11-16',
        bis: '2026-12-16',
        ereignisse: [],
        gesamt: 0,
        limit_erreicht: false,
        anzahl_nach_typ: {},
        anzahl_nach_anomalie: { HAEUFUNG_STORNO: 2 },
        schwellen: { rueckwirkend_tage: 31, drift_sec: 300, haeufung_storno_anzahl: 3 },
      },
    });

    expect(html).toContain('Rückwirkend ab');
    expect(html).toContain('Uhrenabweichung');
    expect(html).not.toContain('rueckwirkend_tage');
    expect(html).not.toContain('rueckwirkend tage');
    expect(html).toContain('Storno-Häufung');
    expect(html).not.toContain('HAEUFUNG_STORNO');
  });

  it('warnt, wenn die Liste wegen des Limits unvollständig ist', () => {
    const html = ansicht({
      daten: {
        von: '2026-11-16',
        bis: '2026-12-16',
        ereignisse: [EREIGNIS],
        gesamt: 200,
        limit_erreicht: true,
        anzahl_nach_typ: { storno: 200 },
        anzahl_nach_anomalie: {},
        schwellen: {},
      },
    });

    expect(html).toContain('unvollständig');
    expect(html).toContain('200 Ereignisse');
    // die Liste scrollt im Seitenfluss, nicht in einem eigenen Fenster
    expect(html).not.toContain('max-h-[70vh]');
    expect(html).toContain('Dienstag, 15.12.2026');
  });

  it('nutzt nur Design-Tokens', () => {
    expect(ansicht({ daten: null })).not.toMatch(PALETTE);
    expect(
      renderToStaticMarkup(
        <ForensikZeitachse
          filter={FILTER}
          mitarbeiterOptionen={[]}
          mitarbeiterFehler={false}
          geaendert
          loading={false}
          fehler={null}
          daten={{
            von: '2026-11-16',
            bis: '2026-12-16',
            ereignisse: [MIT_ALLEN_GRADEN],
            gesamt: 1,
            limit_erreicht: true,
            anzahl_nach_typ: { storno: 1 },
            anzahl_nach_anomalie: { NACH_FESTSCHREIBUNG: 1 },
            schwellen: { drift_sec: 300 },
          }}
          onFilter={OHNE}
          onSuchen={OHNE}
        />
      )
    ).not.toMatch(PALETTE);
  });
});

describe('forensikUtils', () => {
  it('nennt das hoechste Gewicht eines Ereignisses', () => {
    expect(hoechsterGrad([])).toBeNull();
    expect(hoechsterGrad([FUND('NACHTSTEMPEL', 'niedrig')])).toBe('niedrig');
    expect(hoechsterGrad([FUND('NACHTSTEMPEL', 'niedrig'), FUND('RUECKWIRKEND', 'mittel')])).toBe('mittel');
    expect(hoechsterGrad([FUND('NACHTSTEMPEL', 'niedrig'), FUND('NACH_FESTSCHREIBUNG', 'hoch')])).toBe('hoch');
  });

  it('gruppiert die Zeitachse nach Erfassungstag, neuester zuerst', () => {
    const ereignisse = ['2026-12-14T09:00:00Z', '2026-12-15T15:00:00Z', '2026-12-15T10:00:00Z'].map(
      (zeitpunkt, i) => ({ ...EREIGNIS, id: `storno:${i}`, zeitpunkt })
    );

    const gruppen: TagGruppe[] = gruppierenNachTag(ereignisse);

    expect(gruppen.map((g) => g.label)).toEqual(['Dienstag, 15.12.2026', 'Montag, 14.12.2026']);
    expect(gruppen[0].ereignisse.map((e) => e.id)).toEqual(['storno:1', 'storno:2']);
  });
});
