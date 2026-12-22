/**
 * Board-, KPI- und Dienst-Fixtures der VR-Leitstand-Tests (S-VR-Planer).
 */
import { vi } from 'vitest';
import type { BoardResponse, EinsatzOut, KonfliktOut, ZeileOut } from '../../../services/planungstafelService';
import type { CockpitKpi } from '../../../types';
import type { ApiKeySummary } from '../../../types/integration';
import { VrRoomController, type VrRoomDienste } from '../vrRoomController';

export const MIT = 'mit-1';
export const MIT_B = 'mit-2';
export const KOL_A = 'kol-a';
export const KOL_B = 'kol-b';
export const AUF_NORD = 'auf-nord';
export const AUF_SUED = 'auf-sued';
export const MASCHINE_1 = 'mas-1';
export const MASCHINE_2 = 'mas-2';
export const FAHRZEUG = 'fzg-1';
export const MASCHINE_ZEILE = 'mas-z-1';
export const HEUTE = '2026-12-09'; // Mittwoch

export function zeile(teil: Partial<ZeileOut>): ZeileOut {
  return {
    zeile_id: 'x', ressource_typ: 'mitarbeiter', mitarbeiter_id: null, kennzeichen: null,
    kategorie: null, name: '', abteilung: null, kolonne_id: null, kolonne_name: null,
    qualifikation_id: null, qualifikation_name: null, abwesenheiten: [], einsaetze: [], konflikte: [],
    ...teil,
  };
}

export function einsatz(teil: Partial<EinsatzOut> = {}): EinsatzOut {
  return {
    id: 'e-alt', datum: '2026-12-07', slot: 'frueh', start_zeit: null, end_zeit: null,
    status: 'geplant', notiz: null, mitarbeiter_id: MIT, ressource_id: null, ressource_name: null,
    auftrag_id: AUF_NORD, kolonne_id: KOL_A, maschine_id: MASCHINE_1, auftrag_name: null, maschine_name: null,
    ...teil,
  };
}

export function konflikt(teil: Partial<KonfliktOut> = {}): KonfliktOut {
  return { typ: 'doppelbelegung', mitarbeiter_id: MIT, datum: '2026-12-08', slot: 'spaet', text: 'Doppelbelegung', ...teil };
}

export function board(einsaetze: EinsatzOut[] = [einsatz()], konflikte: KonfliktOut[] = []): BoardResponse {
  return {
    von: '2026-12-07', bis: '2026-12-13',
    optionen: {
      abteilungen: [],
      kolonnen: [{ id: KOL_A, name: 'Kolonne A' }, { id: KOL_B, name: 'Kolonne B' }],
      auftraege: [{ id: AUF_NORD, name: 'Baustelle Nord' }, { id: AUF_SUED, name: 'Baustelle Süd' }],
      maschinen: [{ id: MASCHINE_1, name: 'Bagger 1' }, { id: MASCHINE_2, name: 'Radlader' }],
      qualifikationen: [],
    },
    zeilen: [
      zeile({ zeile_id: MIT, mitarbeiter_id: MIT, name: 'Anna Schmitt', kolonne_id: KOL_A, einsaetze, konflikte }),
      zeile({ zeile_id: MIT_B, mitarbeiter_id: MIT_B, name: 'Ben Weber', kolonne_id: KOL_B }),
    ],
    ressourcen_zeilen: [
      zeile({ zeile_id: FAHRZEUG, ressource_typ: 'fahrzeug', name: 'Sprinter Kastenwagen', kennzeichen: 'HH-AB 12' }),
      zeile({ zeile_id: MASCHINE_ZEILE, ressource_typ: 'maschine', name: 'Bagger 1', einsaetze: [einsatz({ id: 'e-mas', mitarbeiter_id: null, ressource_id: MASCHINE_ZEILE })] }),
    ],
  };
}

export function controller(antwort = board()) {
  const dienste: VrRoomDienste = {
    getBoard: vi.fn(async () => antwort),
    createEinsatz: vi.fn(async (p) => einsatz({ id: 'e-neu', ...p })),
    updateEinsatz: vi.fn(async (_id, p) => einsatz({ ...p })),
    stornoEinsatz: vi.fn(() => Promise.resolve()),
  };
  const c = new VrRoomController(dienste, HEUTE);
  return { c, dienste };
}

export function kpi(teil: Partial<CockpitKpi> = {}): CockpitKpi {
  return {
    stand: '2026-12-09T09:30:00+01:00',
    mitarbeiter: { gesamt: 42, aktiv: 38, heute_im_dienst: 30, heute_offen: 2 },
    heute: { gekommen: 28, gegangen: 3, offene_schichten: 2 },
    antraege: { offen: 4, krank: 1 },
    korrekturen: { offen: 1, rueckfrage: 2 },
    monatsabschluss: { stufe: 'Freigegeben', stufe_nummer: 3, abgeschlossen: 38, gesamt: 42 },
    audit: { integritaet_prozent: 100, eintraege: 1204 },
    ueberstunden_stunden: 12.5,
    urlaub: { offene_antraege_tage: 3, resturlaub_tage: 18.5 },
    export: { gesperrt: false, letzter_lauf: '2026-12-01T06:00:00+01:00' },
    hinweise: { offen: 0 },
    fehler: [],
    ...teil,
  };
}

export function apiKey(teil: Partial<ApiKeySummary> = {}): ApiKeySummary {
  return {
    id: 'key-1', tenant_id: 'tenant-1', name: 'Buchhaltung', prefix: 'zk_7f3a', scope: 'read',
    letzte_nutzung_am: null, gueltig_bis: null, is_active: true, created_at: '2026-11-01T10:00:00+01:00',
    ...teil,
  };
}
