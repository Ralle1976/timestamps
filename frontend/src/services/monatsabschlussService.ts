/**
 * Monatsabschluss Service (MS 12)
 * 3-Stufen-Monatsabschluss: Mitarbeiter-Freigabe → Vorgesetzten-Prüfung
 * (Blocker-Checkliste) → Lohn-Festschreibung. Pfade gemäß
 * routers/monatsabschluesse.py.
 */

import apiClient from './api';
import { parseContentDisposition, triggerBlobDownload } from './analyticsService';

export type AbschlussStufe = 'keine' | 'mitarbeiter' | 'vorgesetzt' | 'lohn';
export type PeriodeStatus = 'OPEN' | 'REVIEW_LOCKED' | 'CLOSED_GOBD';

export interface PeriodenCockpitZeile {
  user_id: string;
  name: string;
  personalnummer?: string | null;
  stufe: AbschlussStufe;
  periode_status: PeriodeStatus;
  ist_festgehalt: boolean;
  employment_type: string;
  arbzg_bestaetigt: boolean;
  r8_blocker_count: number;
  r8_blocker_codes: string[];
}

export interface RetroDelta {
  id: string;
  user_id: string;
  mitarbeiter_name: string;
  ursprung_jahr: number;
  ursprung_monat: number;
  ziel_jahr: number;
  ziel_monat: number;
  datum: string;
  lohnart: string;
  stunden_delta: number;
  grund: string;
  created_at_utc: string;
}

export interface PeriodenCockpit {
  jahr: number;
  monat: number;
  zeilen: PeriodenCockpitZeile[];
  retro_deltas: RetroDelta[];
  festgehalt_schutz_anzahl: number;
}

export interface MonatsStatusZeile {
  jahr: number;
  monat: number;
  stufe: AbschlussStufe;
  festgeschrieben: boolean;
}

export interface MonatsStatus {
  jahr: number;
  monate: MonatsStatusZeile[];
}

export interface UebersichtZeile {
  user_id: string;
  name: string;
  stufe: AbschlussStufe;
  festgeschrieben: boolean;
  arbzg_bestaetigt: boolean;
}

export interface BlockerEintrag {
  code: string;
  text: string;
  details: string[];
}

export interface Checkliste {
  ok: boolean;
  blocker: BlockerEintrag[];
  arbzg_anzahl: number;
}

export interface Monatsabschluss {
  id: string;
  tenant_id: string;
  user_id: string;
  jahr: number;
  monat: number;
  stufe: AbschlussStufe;
  freigabe_am: string | null;
  freigabe_kommentar: string | null;
  geprueft_am: string | null;
  geprueft_von: string | null;
  blocker_snapshot: Record<string, unknown> | null;
  arbzg_verstoesse_bestaetigt: boolean;
  festgeschrieben_am: string | null;
  festgeschrieben_von: string | null;
}

export async function getStatus(jahr: number): Promise<MonatsStatus> {
  const response = await apiClient.get<MonatsStatus>('/monatsabschluesse/status', {
    params: { jahr },
  });
  return response.data;
}

export async function postFreigabe(
  jahr: number,
  monat: number,
  kommentar?: string
): Promise<Monatsabschluss> {
  const response = await apiClient.post<Monatsabschluss>(
    `/monatsabschluesse/${jahr}/${monat}/freigabe`,
    { kommentar: kommentar || null }
  );
  return response.data;
}

export async function getUebersicht(jahr: number, monat: number): Promise<UebersichtZeile[]> {
  const response = await apiClient.get<UebersichtZeile[]>('/monatsabschluesse/uebersicht', {
    params: { jahr, monat },
  });
  return response.data;
}

export async function getCheckliste(
  userId: string,
  jahr: number,
  monat: number
): Promise<Checkliste> {
  const response = await apiClient.get<Checkliste>(
    `/monatsabschluesse/${userId}/${jahr}/${monat}/checkliste`
  );
  return response.data;
}

export async function postPruefung(
  userId: string,
  jahr: number,
  monat: number,
  arbzg_bestaetigt = false
): Promise<Monatsabschluss> {
  const response = await apiClient.post<Monatsabschluss>(
    `/monatsabschluesse/${userId}/${jahr}/${monat}/pruefung`,
    { arbzg_bestaetigt }
  );
  return response.data;
}

export async function postFestschreibung(
  userId: string,
  jahr: number,
  monat: number
): Promise<Monatsabschluss> {
  const response = await apiClient.post<Monatsabschluss>(
    `/monatsabschluesse/${userId}/${jahr}/${monat}/festschreibung`
  );
  return response.data;
}

export async function getPeriodeCockpit(jahr: number, monat: number): Promise<PeriodenCockpit> {
  const response = await apiClient.get<PeriodenCockpit>('/monatsabschluesse/periode-cockpit', {
    params: { jahr, monat },
  });
  return response.data;
}

export async function postRetroDelta(payload: {
  user_id: string;
  ursprung_jahr: number;
  ursprung_monat: number;
  ziel_jahr: number;
  ziel_monat: number;
  datum: string;
  lohnart: string;
  stunden_delta: number;
  grund: string;
}): Promise<RetroDelta> {
  const response = await apiClient.post<RetroDelta>('/monatsabschluesse/retro-deltas', payload);
  return response.data;
}

export async function patchFestgehalt(
  userId: string,
  ist_festgehalt: boolean,
  grund = 'Lohnart-Schutz im Monatsabschluss umgeschaltet'
): Promise<{ user_id: string; ist_festgehalt: boolean }> {
  const response = await apiClient.patch<{ user_id: string; ist_festgehalt: boolean }>(
    `/monatsabschluesse/mitarbeiter/${userId}/festgehalt`,
    { ist_festgehalt, grund }
  );
  return response.data;
}

export async function downloadGobdZ1Z2Z3Zip(von: string, bis: string): Promise<string> {
  const response = await apiClient.get('/export/gobd-z1z2z3', {
    params: { von, bis },
    responseType: 'blob',
    timeout: 60000,
  });
  const header = response.headers?.['content-disposition'] as string | undefined;
  const filename =
    parseContentDisposition(header) ?? `TimeStamps_GoBD_Z1Z2Z3_${von}_${bis}.zip`;
  triggerBlobDownload(response.data as Blob, filename);
  return filename;
}
