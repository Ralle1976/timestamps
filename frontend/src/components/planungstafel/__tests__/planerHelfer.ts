import type { BoardResponse, EinsatzOut, ZeileOut } from '../../../services/planungstafelService';

export const WOCHE = { von: '2026-12-14', bis: '2026-12-18' };
export const WOCHENTAGE = ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18'];

export function einsatz(
  id: string, datum: string, slot: EinsatzOut['slot'], auftragId: string | null,
  auftragName: string | null, extra: Partial<EinsatzOut> = {},
): EinsatzOut {
  return {
    id, datum, slot, start_zeit: null, end_zeit: null, status: 'geplant', notiz: null,
    mitarbeiter_id: 'm-anna', ressource_id: null, ressource_name: null, auftrag_id: auftragId,
    kolonne_id: null, maschine_id: null, auftrag_name: auftragName, maschine_name: null,
    ...extra,
  };
}

export function zeile(id: string, name: string, extra: Partial<ZeileOut> = {}): ZeileOut {
  return {
    zeile_id: id, ressource_typ: 'mitarbeiter', mitarbeiter_id: id, kennzeichen: null,
    kategorie: null, name, abteilung: null, kolonne_id: null, kolonne_name: null,
    qualifikation_id: null, qualifikation_name: null, abwesenheiten: [], einsaetze: [],
    konflikte: [], ...extra,
  };
}

export function board(extra: Partial<BoardResponse> = {}): BoardResponse {
  return {
    von: WOCHE.von, bis: WOCHE.bis, feiertage: {}, optionen: {
      abteilungen: [], kolonnen: [{ id: 'k-a', name: 'Kolonne A' }], auftraege: [],
      maschinen: [], qualifikationen: [],
    },
    zeilen: [], ressourcen_zeilen: [], ...extra,
  };
}
