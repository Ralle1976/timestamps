import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import EinsatzDialog from '../EinsatzDialog';
import AktionsLeiste, { type AktionsLeisteAktionen } from '../workbench/AktionsLeiste';
import SpurFilter from '../workbench/SpurFilter';
import TafelLegende from '../workbench/TafelLegende';
import type { WorkbenchState } from '../workbench/zuweisung';
import type { VorschauKonflikt, ZuweisungVorschau } from '../workbench/zuweisungVorschau';
import { FEHLZEIT_LEGENDE } from '../../../utils/fehlzeiten';
import type { BoardResponse, ZeileOut } from '../../../services/planungstafelService';

function zeile(over: Partial<ZeileOut> & Pick<ZeileOut, 'zeile_id' | 'ressource_typ' | 'name'>): ZeileOut {
  return {
    mitarbeiter_id: null,
    kennzeichen: null,
    kategorie: null,
    abteilung: null,
    kolonne_id: null,
    kolonne_name: null,
    qualifikation_id: null,
    qualifikation_name: null,
    abwesenheiten: [],
    einsaetze: [],
    konflikte: [],
    ...over,
  };
}

const BOARD: BoardResponse = {
  von: '2026-12-14',
  bis: '2026-12-18',
  optionen: {
    abteilungen: [],
    kolonnen: [],
    auftraege: [],
    maschinen: [{ id: 'm-1', name: 'Bagger 1' }],
    qualifikationen: [],
  },
  zeilen: [zeile({ zeile_id: 'ma-1', ressource_typ: 'mitarbeiter', mitarbeiter_id: 'ma-1', name: 'Anna Schmitt' })],
  ressourcen_zeilen: [
    zeile({ zeile_id: 'fz-1', ressource_typ: 'fahrzeug', name: 'Sprinter', kennzeichen: 'TS-BA 123', kategorie: 'Transportfahrzeug' }),
    zeile({ zeile_id: 'ms-1', ressource_typ: 'maschine', name: 'Bagger 1', kennzeichen: 'BG-01' }),
  ],
};

const LEERE_OPTIONEN = { abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] };

const LEER_AKTIONEN: AktionsLeisteAktionen = {
  auftrag: vi.fn(), spurRaus: vi.fn(), bereich: vi.fn(), wochentag: vi.fn(), slot: vi.fn(),
  rueckgaengig: vi.fn(), abbrechen: vi.fn(), bestaetigen: vi.fn(), einzelEinsatz: vi.fn(), notizLoeschen: vi.fn(),
};

/** Text der Live-Region bis zum Ende der Konfliktliste — Titel, Umfang und gemeldete Konflikte. */
function liveText(html: string): string {
  const region = html.slice(html.indexOf('role="status"'));
  const liste = region.indexOf('</ul>');
  return region.slice(0, liste === -1 ? region.indexOf('</p>') : liste);
}

describe('SpurFilter: Ressourcentyp der Tafel', () => {
  it('bietet Alle, Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen als Radiogroup', () => {
    const html = renderToStaticMarkup(<SpurFilter filter="mitarbeiter" onFilter={vi.fn()} />);
    expect(html).toContain('data-testid="planer-ressourcentyp"');
    expect(html).toContain('role="radiogroup"');
    for (const id of ['alle', 'mitarbeiter', 'kolonne', 'fahrzeug', 'maschine']) {
      expect(html).toContain(`data-testid="planer-ressourcentyp-${id}"`);
    }
    expect(html).toContain('aria-checked="true" data-testid="planer-ressourcentyp-mitarbeiter"');
    expect(html).not.toContain('aria-checked="true" data-testid="planer-ressourcentyp-fahrzeug"');
  });
});

describe('AktionsLeiste: ohne laufende Auswahl', () => {
  it('erklärt das Planen und bietet den einzelnen Einsatz an', () => {
    const html = renderToStaticMarkup(
      <AktionsLeiste
        state={{ modus: 'leer' }}
        spuren={[]}
        auftraege={[]}
        vorschau={null}
        verschieben={null}
        bestand={{ hart: 1, weich: 2 }}
        kannRueckgaengig={false}
        speichert={false}
        fehler={null}
        hinweis={null}
        zeitraum={{ von: '2026-12-14', bis: '2026-12-18' }}
        aktionen={LEER_AKTIONEN}
      />,
    );
    expect(html).toContain('data-testid="planer-aktionsleiste"');
    expect(html).toContain('So wird geplant');
    expect(html).toContain('3 harte Konflikte im Zeitraum');
    expect(html).toContain('data-testid="planer-neuer-einsatz"');
    // Ohne Auswahl gibt es nichts zu bestätigen
    expect(html).not.toContain('data-testid="planer-bestaetigen"');
    // Genau eine Live-Region, schon ohne Auswahl — Screenreader hören den Bestand.
    expect(html.match(/role="status"/g)).toHaveLength(1);
    expect(liveText(html)).toContain('3 harte Konflikte im Zeitraum');
  });
});

describe('AktionsLeiste: laufende Zuweisung', () => {
  const ZUWEISEN: WorkbenchState = {
    modus: 'zuweisen', auftragId: 'a-1', zellen: ['fz-1|2026-12-14'],
    von: '2026-12-14', bis: '2026-12-14', wochentage: [0], slot: 'tag',
  };
  const DOPPELT: VorschauKonflikt = {
    spurId: 'fz-1', name: 'Sprinter', regel: 'Doppelbelegung', text: '2026-12-14 (tag)', hart: true, datum: '2026-12-14',
  };
  const vorschau = (konflikte: VorschauKonflikt[], posten = 1): ZuweisungVorschau => ({
    posten: Array.from({ length: posten }, (_, i) => ({ spurId: `fz-${i}`, name: 'Sprinter', datum: '2026-12-14', slot: 'tag' })),
    uebersprungen: [], konflikte, anfragen: [], blockiert: konflikte.some((k) => k.hart),
    stunden: posten * 8, kolonneHinweis: null,
  });
  const render = (v: ZuweisungVorschau) => renderToStaticMarkup(
    <AktionsLeiste
      state={ZUWEISEN}
      spuren={[]}
      auftraege={[{ id: 'a-1', nummer: 'B-1', name: 'Baustelle' }]}
      vorschau={v}
      verschieben={null}
      bestand={{ hart: 0, weich: 0 }}
      kannRueckgaengig
      speichert={false}
      fehler={null}
      hinweis={null}
      zeitraum={{ von: '2026-12-14', bis: '2026-12-18' }}
      aktionen={LEER_AKTIONEN}
    />,
  );
  const bestaetigen = (html: string) => html.match(/<button[^>]*data-testid="planer-bestaetigen"[^>]*>/)?.[0] ?? '';

  it('sperrt bei hartem Konflikt der Vorschau und nennt ihn', () => {
    const html = render(vorschau([DOPPELT]));
    expect(html).toContain('Nicht möglich — 1 harter Konflikt');
    expect(html).toContain('Sprinter: 2026-12-14 (tag) · 14.12');
    expect(html).toContain('1 Einsatz · 8 h');
    // Die Live-Region ist der sichtbare Statusblock: Titel, Umfang und erster Konflikt — nur einmal im Markup.
    expect(html.match(/role="status"/g)).toHaveLength(1);
    expect(html.match(/Auftrag fehlt|Nicht möglich/g)).toHaveLength(1);
    expect(liveText(html)).toContain('Nicht möglich — 1 harter Konflikt');
    expect(liveText(html)).toContain('1 Einsatz');
    expect(liveText(html)).toContain('Sprinter: 2026-12-14 (tag) · 14.12');
    // Die Datumsfelder enden am Horizont der Tafel.
    expect(html).toContain('min="2026-12-14"');
    expect(html).toContain('max="2026-12-18"');
    expect(bestaetigen(html)).toContain('disabled=""');
  });

  it('lässt Hinweise bewusst bestätigen', () => {
    const html = render(vorschau([{ ...DOPPELT, regel: 'Reststunden', text: 'Rest 4 h, geplant werden 8 h', hart: false, datum: null }], 2));
    expect(html).toContain('Hinweise — Bestätigen ist möglich');
    expect(html).toContain('2 Einsätze · 16 h');
    expect(bestaetigen(html)).not.toContain('disabled=""');
  });

  it('sperrt, wenn jede gewählte Zelle in einer Abwesenheit liegt', () => {
    const html = render({ ...vorschau([]), posten: [], stunden: 0, uebersprungen: [{ name: 'Anna', grund: 'Krankheit', datum: '2026-12-14' }] });
    expect(html).toContain('Nichts zu planen');
    expect(html).toContain('1 Tag wegen Abwesenheit übersprungen');
    expect(bestaetigen(html)).toContain('disabled=""');
  });
});

describe('TafelLegende', () => {
  it('zeigt die Fehlzeiten-Kürzel nur, wo es Fehlzeiten gibt', () => {
    // Das Badge-Markup, nicht der Buchstabe allein: "U" steckt auch in "Urlaub ansehen".
    const badges = FEHLZEIT_LEGENDE.map((e) => `>${e.kuerzel}</span>`);
    const mit = renderToStaticMarkup(<TafelLegende farbmodus="status" mitFehlzeiten onFehlzeiten={vi.fn()} />);
    const ohne = renderToStaticMarkup(<TafelLegende farbmodus="status" mitFehlzeiten={false} onFehlzeiten={vi.fn()} />);
    for (const badge of badges) {
      expect(mit).toContain(badge);
      expect(ohne).not.toContain(badge);
    }
    expect(ohne).toContain('bestätigt');
  });
});

describe('EinsatzDialog: Haupt-Ressourcewahl mit Fahrzeugen', () => {
  it('listet Fahrzeug- und Maschinen-Zeilen im Auswahl-Select und blendet das Maschinen-Nebenfeld aus', () => {
    const html = renderToStaticMarkup(
      <EinsatzDialog
        zelle={{ zeile: null, datum: '2026-12-14', slot: null, einsatz: null }}
        optionen={BOARD.optionen}
        alleZeilen={BOARD.zeilen}
        ressourcenZeilen={BOARD.ressourcen_zeilen}
        defaultTyp="fahrzeug"
        land="DE"
        range={null}
        onRessourceAnlegen={vi.fn()}
        onSpeichern={vi.fn()}
        onStorno={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    expect(html).toContain('data-testid="einsatz-dialog"');
    expect(html).toContain('data-testid="einsatz-haupttyp"');
    expect(html).toContain('data-testid="einsatz-haupttyp-mitarbeiter"');
    expect(html).toContain('data-testid="einsatz-haupttyp-fahrzeug"');
    expect(html).toContain('data-testid="einsatz-haupttyp-maschine"');
    expect(html).toContain('data-testid="einsatz-ressource-neu"');
    expect(html).toContain('value="fz-1"');
    expect(html).toContain('Sprinter');
    // Haupt-Ressource Fahrzeug: kein Maschinen-Nebenfeld (Bagger nur als Maschinen-Option erlaubt)
    expect(html).not.toContain('value="m-1"');
  });

  it('zeigt bei Mitarbeiter als Haupt-Ressource das Maschinen-Nebenfeld', () => {
    const html = renderToStaticMarkup(
      <EinsatzDialog
        zelle={{
          zeile: BOARD.zeilen[0],
          datum: '2026-12-14',
          slot: 'tag',
          einsatz: null,
        }}
        optionen={BOARD.optionen}
        alleZeilen={BOARD.zeilen}
        ressourcenZeilen={BOARD.ressourcen_zeilen}
        defaultTyp="mitarbeiter"
        land="DE"
        range={null}
        onRessourceAnlegen={vi.fn()}
        onSpeichern={vi.fn()}
        onStorno={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    expect(html).toContain('value="m-1"');
    expect(html).toContain('value="ma-1"');
    expect(html).not.toContain('Einsatz ändern');
  });

  it('oeffnet das Anlege-Formular automatisch, wenn der Typ noch keine Ressource hat', () => {
    const html = renderToStaticMarkup(
      <EinsatzDialog
        zelle={{ zeile: null, datum: '2026-12-14', slot: null, einsatz: null }}
        optionen={LEERE_OPTIONEN}
        alleZeilen={[]}
        ressourcenZeilen={[BOARD.ressourcen_zeilen[1]]}
        defaultTyp="fahrzeug"
        land="DE"
        range={null}
        onRessourceAnlegen={vi.fn()}
        onSpeichern={vi.fn()}
        onStorno={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    expect(html).toContain('Noch keine Fahrzeuge vorhanden');
    expect(html).toContain('data-testid="einsatz-ressource-name"');
    expect(html).toContain('data-testid="einsatz-ressource-kennzeichen"');
    expect(html).toContain('data-testid="einsatz-ressource-kategorie"');
    expect(html).toContain('data-testid="einsatz-ressource-anlegen"');
    expect(html).toContain('data-testid="einsatz-speichern"');
  });
});
