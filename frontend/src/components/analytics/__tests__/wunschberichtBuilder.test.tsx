import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type {
  WunschberichtAntwort,
  WunschberichtFilter,
  WunschberichtKatalog,
  WunschberichtSpec,
} from '../../../services/analyticsService';
import { WunschberichtAnsicht } from '../WunschberichtAnsicht';
import { WunschberichtErgebnis, VORSCHAU_ZEILEN } from '../WunschberichtErgebnis';
import { WunschberichtFilterZeile } from '../WunschberichtFilterZeile';
import {
  anfrageSpec,
  gleicheSpec,
  neuerFilter,
  passeQuelleAn,
  pruefeSpec,
  ersterOperator,
  verfuegbareSpalten,
  vorgabeSpalten,
} from '../wunschberichtUtils';

const PALETTE = /(?:bg|text|border)-(?:red|amber|blue|green|purple|indigo|orange|teal|cyan|gray|slate)-\d{2,3}\b/;

const KATALOG: WunschberichtKatalog = {
  spalten: [
    { key: 'mitarbeiter', label: 'Mitarbeiter', art: 'text', quellen: ['buchungen', 'stempelungen'], aggregate: false },
    { key: 'personalnummer', label: 'Personalnummer', art: 'text', quellen: ['buchungen', 'stempelungen'], aggregate: false },
    { key: 'abteilung', label: 'Abteilung', art: 'text', quellen: ['buchungen', 'stempelungen'], aggregate: false },
    { key: 'kolonne', label: 'Kolonne', art: 'text', quellen: ['buchungen', 'stempelungen'], aggregate: false },
    { key: 'auftrag', label: 'Auftrag', art: 'text', quellen: ['buchungen', 'stempelungen'], aggregate: false },
    { key: 'kunde', label: 'Kunde', art: 'text', quellen: ['buchungen'], aggregate: false },
    { key: 'leistung', label: 'Leistung', art: 'text', quellen: ['buchungen'], aggregate: false },
    { key: 'dauer_stunden', label: 'Stunden', art: 'stunden', quellen: ['buchungen'], aggregate: false },
    { key: 'tag', label: 'Tag', art: 'datum', quellen: ['buchungen', 'stempelungen'], aggregate: false },
    { key: 'zeit', label: 'Stempelzeit', art: 'zeit', quellen: ['stempelungen'], aggregate: false },
    { key: 'herkunft', label: 'Herkunft', art: 'text', quellen: ['stempelungen'], aggregate: false },
    { key: 'typ', label: 'Stempelart', art: 'text', quellen: ['stempelungen'], aggregate: false },
    { key: 'storniert', label: 'Storniert', art: 'bool', quellen: ['buchungen', 'stempelungen'], aggregate: false },
    { key: 'anzahl', label: 'Anzahl', art: 'zahl', quellen: ['buchungen', 'stempelungen'], aggregate: true },
  ],
  operatoren: [
    { key: 'eq', label: 'ist', werte: 1 },
    { key: 'contains', label: 'enthält', werte: 1 },
    { key: 'between', label: 'zwischen', werte: 2 },
    { key: 'in', label: 'ist eines von', werte: 3 },
    { key: 'ist_null', label: 'ist leer', werte: 0 },
  ],
  operatoren_je_art: {
    text: ['eq', 'contains', 'in', 'ist_null'],
    stunden: ['eq', 'between', 'ist_null'],
    bool: ['eq'],
  },
  max_zeitraum_tage: 366,
  max_zeilen: 5000,
};

const SPEC: WunschberichtSpec = {
  quelle: 'buchungen',
  spalten: ['mitarbeiter', 'kunde'],
  filter: [],
  gruppiere_nach: [],
  von: '2026-11-16',
  bis: '2026-12-16',
};

const OHNE = () => undefined;

function ansicht(ueberschreibung: Record<string, unknown> = {}): string {
  return renderToStaticMarkup(
    <WunschberichtAnsicht
      katalog={KATALOG}
      ladt={false}
      fehler={null}
      fehlerQuelle={null}
      spec={SPEC}
      ergebnis={null}
      loadingErgebnis={false}
      exporting={null}
      geaendert={false}
      onSpec={OHNE}
      onBerechnen={OHNE}
      onExport={OHNE}
      onNeuLaden={OHNE}
      {...ueberschreibung}
    />
  );
}

describe('wunschberichtUtils', () => {
  it('entfernt beim Quellenwechsel alles, was es in der neuen Quelle nicht gibt', () => {
    const spec: WunschberichtSpec = {
      ...SPEC,
      spalten: ['mitarbeiter', 'leistung', 'dauer_stunden'],
      gruppiere_nach: ['leistung'],
      filter: [
        { spalte: 'leistung', operator: 'eq', wert: 'Malerarbeiten' },
        { spalte: 'mitarbeiter', operator: 'contains', wert: 'Ana' },
      ],
    };

    const angepasst = passeQuelleAn({ ...spec, quelle: 'stempelungen' }, KATALOG);

    expect(angepasst.spalten).toEqual(['mitarbeiter']);
    expect(angepasst.gruppiere_nach).toEqual([]);
    expect(angepasst.filter).toEqual([{ spalte: 'mitarbeiter', operator: 'contains', wert: 'Ana' }]);
    expect(angepasst.quelle).toBe('stempelungen');
  });

  it('nimmt die Vorgabespalten der Quelle, wenn nichts uebrig bleibt', () => {
    const spec: WunschberichtSpec = {
      ...SPEC,
      spalten: ['leistung', 'dauer_stunden', 'kunde'],
      gruppiere_nach: ['kunde'],
    };

    const angepasst = passeQuelleAn({ ...spec, quelle: 'stempelungen' }, KATALOG);

    expect(angepasst.spalten).toEqual(['mitarbeiter', 'tag', 'typ', 'zeit', 'herkunft']);
    expect(angepasst.gruppiere_nach).toEqual([]);
    expect(vorgabeSpalten(KATALOG, 'buchungen')).toEqual([
      'mitarbeiter',
      'tag',
      'auftrag',
      'kunde',
      'dauer_stunden',
    ]);
    expect(vorgabeSpalten(KATALOG, 'stempelungen')).toEqual(['mitarbeiter', 'tag', 'typ', 'zeit', 'herkunft']);
  });

  it('listet nur Spalten und Operatoren, die zur Quelle und zur Spaltenart passen', () => {
    expect(verfuegbareSpalten(KATALOG, 'stempelungen').map((s) => s.key)).not.toContain('leistung');
    expect(ersterOperator(KATALOG, 'storniert')).toBe('eq');
    expect(ersterOperator(KATALOG, 'dauer_stunden')).toBe('eq');
    expect(ersterOperator(KATALOG, 'unbekannt')).toBe('eq');
    expect(neuerFilter(KATALOG, 'buchungen')).toEqual({ spalte: 'mitarbeiter', operator: 'eq' });
  });

  it('meldet eine ungueltige Spezifikation in Klartext, bevor eine Anfrage rausgeht', () => {
    const meldung = (abweichung: Partial<WunschberichtSpec>) =>
      pruefeSpec({ ...SPEC, ...abweichung }, KATALOG);

    expect(meldung({})).toBeNull();
    expect(meldung({ spalten: [] })).toBe('Mindestens eine Spalte wählen.');
    expect(meldung({ bis: '2026-11-01' })).toBe('Das Von-Datum liegt nach dem Bis-Datum.');
    expect(meldung({ spalten: ['mitarbeiter', 'anzahl'] })).toBe(
      'Anzahl, Summen und Mittelwerte brauchen eine Gruppierung („Gruppieren nach“).'
    );
    expect(meldung({ spalten: ['mitarbeiter', 'kunde', 'anzahl'], gruppiere_nach: ['mitarbeiter'] })).toBe(
      'Bei einer Gruppierung müssen diese Spalten auch zur Gruppierung gehören: Kunde.'
    );
    expect(meldung({ filter: [{ spalte: '', operator: 'eq' }] })).toBe('Filter 1: Spalte wählen.');
    expect(meldung({ filter: [{ spalte: 'kunde', operator: 'contains', wert: '' }] })).toBe(
      'Filter 1 (Kunde enthält): Wert eingeben.'
    );
    expect(meldung({ filter: [{ spalte: 'dauer_stunden', operator: 'between', wert: '1' }] })).toBe(
      'Filter 1 (Stunden zwischen): zweite Grenze eingeben.'
    );
    expect(meldung({ filter: [{ spalte: 'kunde', operator: 'in', wert: [] }] })).toBe(
      'Filter 1 (Kunde ist eines von): Wert eingeben.'
    );
    expect(meldung({ filter: [{ spalte: 'kunde', operator: 'ist_null' }] })).toBeNull();
  });
});

describe('anfrageSpec', () => {
  it('bringt die Gruppierung in Klick-Reihenfolge, die Zusammenfassungen in Katalogreihenfolge', () => {
    const anfrage = anfrageSpec(
      { ...SPEC, spalten: ['anzahl', 'kunde', 'mitarbeiter'], gruppiere_nach: ['kunde', 'mitarbeiter'] },
      KATALOG
    );

    // Die Stufen bleiben in der gewaehlten Reihenfolge, nur die Summen folgen dem Katalog
    expect(anfrage.spalten).toEqual(['kunde', 'mitarbeiter', 'anzahl']);
    expect(anfrage.gruppiere_nach).toEqual(['kunde', 'mitarbeiter']);
    expect(pruefeSpec(anfrage, KATALOG)).toBeNull();
  });

  it('trennt Listenwerte erst fuer die Anfrage und laesst leere Teile weg', () => {
    const [regel] = anfrageSpec(
      { ...SPEC, filter: [{ spalte: 'kunde', operator: 'in', wert: 'Bau, Hoefe ,,' }] },
      KATALOG
    ).filter;

    expect(regel.wert).toEqual(['Bau', 'Hoefe']);
  });

  it('unterscheidet eine geaenderte Auswahl von der gerechneten Anfrage', () => {
    const gerechnet = anfrageSpec(SPEC, KATALOG);

    expect(gleicheSpec(anfrageSpec(SPEC, KATALOG), gerechnet)).toBe(true);
    expect(gleicheSpec(anfrageSpec({ ...SPEC, spalten: ['mitarbeiter', 'kunde', 'tag'] }, KATALOG), gerechnet)).toBe(
      false
    );
  });
});

describe('WunschberichtAnsicht', () => {
  it('zeigt einen Fehler ohne vorheriges Ergebnis, mit erneutem Laden bei Katalogfehlern', () => {
    const html = ansicht({ fehler: 'Spaltenkatalog nicht erreichbar', fehlerQuelle: 'katalog', katalog: null });

    expect(html).toContain('Spaltenkatalog nicht erreichbar');
    expect(html).toContain('role="alert"');
    expect(html).toContain('Erneut laden');
    expect(html).not.toMatch(/<button[^>]*>[\s\S]*?Berechnen[\s\S]*?<\/button>/);
  });

  it('sperrt Berechnen bei ungueltiger Spezifikation und nennt den Grund', () => {
    const html = ansicht({ spec: { ...SPEC, spalten: [] } });

    expect(html).toContain('Mindestens eine Spalte wählen.');
    const berechnen = html.match(/<button[^>]*type="submit"[^>]*>/)?.[0];
    expect(berechnen).toContain('disabled=""');
  });

  it('beschriftet die Einstiegsfelder und fuehrt Tasten mit Zustand', () => {
    const html = ansicht();

    expect(html).toContain('for="wb-quelle"');
    expect(html).toContain('for="wb-von"');
    expect(html).toContain('for="wb-bis"');
    expect(html).toContain('aria-pressed="true"');
    expect(html).toContain('Spalten (2/11)');
    expect(html).not.toContain('0 Roh-SQL');
    expect(html).not.toContain('NaN');
  });

  it('zeigt bei fehlendem Zeitraum keinen Rechenschrott', () => {
    expect(ansicht({ spec: { ...SPEC, bis: '' } })).not.toContain('NaN');
    expect(ansicht({ spec: { ...SPEC, bis: '' } })).toContain('Von- und Bis-Datum angeben.');
  });

  it('nutzt nur Design-Tokens', () => {
    const html = ansicht({
      spec: { ...SPEC, filter: [{ spalte: 'kunde', operator: 'contains', wert: 'Bau' }] },
      ergebnis: { spalten: ['Mitarbeiter'], zeilen: [['Ana']], zeilen_anzahl: 1, zeitraum: 'x', gruppiert_nach: [] },
      geaendert: true,
      exporting: 'csv',
    });

    expect(html).not.toMatch(PALETTE);
    expect(html).not.toMatch(/text-red-/);
  });

  it('erlaubt den Zeitraum-Knoepfen bei schmalen Viewports den Umbruch (#279)', () => {
    const html = ansicht();

    expect(html).toContain('flex max-w-full flex-wrap gap-2');
    expect(html).not.toContain('flex shrink-0 gap-2');
  });
});

describe('WunschberichtFilterZeile', () => {
  const zeile = (filter: WunschberichtFilter) =>
    renderToStaticMarkup(
      <WunschberichtFilterZeile
        katalog={KATALOG}
        zeile={filter}
        nr={2}
        spalten={KATALOG.spalten}
        onAendern={OHNE}
        onEntfernen={OHNE}
      />
    );

  it('beschriftet jedes Feld und die Entfernen-Taste', () => {
    const html = zeile({ spalte: 'kunde', operator: 'contains', wert: 'Bau' });

    expect(html).toContain('aria-label="Filter 2 entfernen"');
    expect(html).toMatch(/<label[^>]*>Filter 2: Spalte<\/label>/);
    expect(html).toMatch(/<label[^>]*>Filter 2: Operator<\/label>/);
    expect(html).toMatch(/<label[^>]*>Filter 2: Wert<\/label>/);
    expect(html).toContain('placeholder="Wert"');
    expect(html).not.toMatch(PALETTE);
  });

  it('bietet bei Ja/Nein-Spalten eine Auswahl statt freiem Text', () => {
    const html = zeile({ spalte: 'storniert', operator: 'eq', wert: 'ja' });

    expect(html).toMatch(/<option[^>]*>ja<\/option>/);
    expect(html).toMatch(/<option[^>]*>nein<\/option>/);
    expect(html).not.toContain('placeholder="Wert"');
  });

  it('verlangt bei „ist leer“ keinen Wert und bei „zwischen“ zwei', () => {
    expect(zeile({ spalte: 'kunde', operator: 'ist_null' })).toContain('kein Wert erforderlich');
    expect(zeile({ spalte: 'kunde', operator: 'ist_null' })).not.toContain('placeholder="Wert"');
    expect(zeile({ spalte: 'dauer_stunden', operator: 'between', wert: '1' })).toContain('placeholder="Wert bis"');
    expect(zeile({ spalte: 'kunde', operator: 'in', wert: ['a', 'b'] })).toContain('Wert 1, Wert 2, …');
  });
});

describe('WunschberichtErgebnis', () => {
  const ergebnis = (zeilen: string[][]): WunschberichtAntwort => ({
    spalten: ['Mitarbeiter', 'Anzahl'],
    zeilen,
    zeilen_anzahl: zeilen.length,
    zeitraum: '16.11.2026 – 16.12.2026',
    gruppiert_nach: ['Mitarbeiter'],
  });

  it('gibt den drei Exporten unterschiedliche Symbole und eine Beschriftung', () => {
    const html = renderToStaticMarkup(
      <WunschberichtErgebnis
        ergebnis={ergebnis([['Ana', '2']])}
        exporting={null}
        fehler={null}
        onExport={OHNE}
      />
    );

    expect(html).toContain('lucide-table');
    expect(html).toContain('lucide-file-spreadsheet');
    expect(html).toContain('lucide-file-text');
    expect(html).toContain('scope="col"');
    expect(html).toContain('1 Zeile · 16.11.2026 – 16.12.2026');
    expect(html).not.toContain('max-h-[50vh]');
    expect(html).not.toMatch(PALETTE);
  });

  it('kuerzt lange Ergebnisse auf eine Vorschau und sagt das dazu', () => {
    const viele = Array.from({ length: VORSCHAU_ZEILEN + 40 }, () => ['Ana', '2']);
    const html = renderToStaticMarkup(
      <WunschberichtErgebnis ergebnis={ergebnis(viele)} exporting={null} fehler={null} onExport={OHNE} />
    );

    expect((html.match(/<tr/g) ?? []).length).toBe(VORSCHAU_ZEILEN + 1);
    expect(html).toContain('Vorschau');
    expect(html).toContain('40 weitere');
  });
});
