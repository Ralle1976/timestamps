/**
 * PrintDokumente: Die Fahrzeug-/Maschinen-Zeilen des Boards stehen im Export
 * (eigenes Dokument, mit Kennzeichen/Kategorie), Mitarbeiter-Einsaetze wie bisher.
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { PrintDokumente } from '../PrintDokumente';
import type { BoardResponse, EinsatzOut, ZeileOut } from '../../../services/planungstafelService';

function einsatz(over: Partial<EinsatzOut> & Pick<EinsatzOut, 'id' | 'datum'>): EinsatzOut {
  return {
    slot: 'tag', start_zeit: null, end_zeit: null, status: 'geplant', notiz: null,
    mitarbeiter_id: null, ressource_id: null, ressource_name: null,
    auftrag_id: null, kolonne_id: null, maschine_id: null, auftrag_name: null, maschine_name: null,
    ...over,
  };
}

function zeile(over: Partial<ZeileOut> & Pick<ZeileOut, 'zeile_id' | 'ressource_typ' | 'name'>): ZeileOut {
  return {
    mitarbeiter_id: null, kennzeichen: null, kategorie: null, abteilung: null, kolonne_id: null, kolonne_name: null,
    qualifikation_id: null, qualifikation_name: null, abwesenheiten: [], einsaetze: [], konflikte: [],
    ...over,
  };
}

function board(ressourcenZeilen: ZeileOut[]): BoardResponse {
  return {
    von: '2026-12-07', bis: '2026-12-13',
    optionen: { abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] },
    zeilen: [zeile({ zeile_id: 'ma-1', ressource_typ: 'mitarbeiter', mitarbeiter_id: 'ma-1', name: 'Anna Schmitt' })],
    ressourcen_zeilen: ressourcenZeilen,
  };
}

const SPRINTER = zeile({
  zeile_id: 'fz-1', ressource_typ: 'fahrzeug', name: 'Sprinter Kastenwagen', kennzeichen: 'TS-BA 123', kategorie: 'Transportfahrzeug',
  einsaetze: [einsatz({ id: 'e-1', datum: '2026-12-08', ressource_id: 'fz-1', auftrag_name: 'Baustelle Nord' })],
});
const html = (b: BoardResponse) => renderToStaticMarkup(<PrintDokumente board={b} von={b.von} bis={b.bis} />);

describe('PrintDokumente: Wochen-Einsatzplan Fahrzeuge & Maschinen', () => {
  it('druckt die Fahrzeug-Zeilen mit Untertitel und Einsatz', () => {
    const markup = html(board([SPRINTER, zeile({ zeile_id: 'ms-1', ressource_typ: 'maschine', name: 'Bagger 1', kennzeichen: 'BG-01' })]));
    expect(markup).toContain('TimeStamps — Wochen-Einsatzplan Fahrzeuge &amp; Maschinen');
    expect(markup).toContain('Fahrzeug / Maschine');
    expect(markup).toContain('Sprinter Kastenwagen<span class="block whitespace-nowrap text-[9px] font-normal text-ink-muted print:text-black">TS-BA 123 · Transportfahrzeug</span>');
    expect(markup).toContain('Maschine · BG-01');
    expect(markup).toContain('Tag · Baustelle Nord');
  });

  it('laesst das Dokument weg, wenn das Board keine Ressourcen-Zeilen hat', () => {
    const markup = html(board([]));
    expect(markup).not.toContain('Fahrzeuge &amp; Maschinen');
    expect(markup).toContain('TimeStamps — Wochen-Einsatzplan');
  });
});
