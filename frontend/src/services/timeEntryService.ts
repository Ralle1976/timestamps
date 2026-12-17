/**
 * Time Entry Service
 * API calls for time tracking — Pfade gemäß routers/zeiterfassung_secure.py:
 * POST /zeiterfassung/clockin, GET /zeiterfassung/history,
 * PATCH/DELETE /zeiterfassung/entries/{id}.
 *
 * Die früher aufgerufenen Pfade /zeiterfassung (POST/GET), /duration/{date}
 * und /stats existieren im Backend nicht.
 */

import apiClient from './api';
import { toDateString } from '../utils';
import type {
  ClockInRequest,
  ClockInResponse,
  ZeitEntry,
  HistoryParams,
  KlonPayload,
  KlonResponse,
  KlonVorschau,
  MeineStempelEinstellungenResponse,
  MeineZeitStatusResponse,
  KolonneStempelRequest,
  KolonneStempelResponse,
  ServerZeitInfo,
} from '../types';

/**
 * Clock in or out
 */
export async function clockIn(data: ClockInRequest): Promise<ClockInResponse> {
  const response = await apiClient.post<ClockInResponse>('/zeiterfassung/clockin', data);
  return response.data;
}

/**
 * Get time entry history (ordered by timestamp desc, paginated via limit/offset)
 */
export async function getTimeEntries(params?: HistoryParams): Promise<ZeitEntry[]> {
  const response = await apiClient.get<ZeitEntry[]>('/zeiterfassung/history', { params });
  return response.data;
}

/**
 * Get today's time entries (local timezone — Tagesgrenze ist Europe/Berlin)
 */
export async function getTodayEntries(): Promise<ZeitEntry[]> {
  const today = toDateString(new Date());
  return getTimeEntries({ von_datum: today, bis_datum: today, limit: 100 });
}

/**
 * Update the note of a time entry (only 'notiz' is editable).
 * 'notiz' ist im Backend ein Query-Parameter (skalarer Funktionsparameter),
 * kein JSON-Body.
 */
export async function updateTimeEntry(id: string, notiz: string): Promise<ZeitEntry> {
  const response = await apiClient.patch<ZeitEntry>(`/zeiterfassung/entries/${id}`, null, {
    params: { notiz },
  });
  return response.data;
}

/**
 * Delete a time entry
 */
export async function deleteTimeEntry(id: string, grund: string): Promise<void> {
  // GoBD: Storno statt physischer Löschung — Grund ist serverseitig Pflicht.
  await apiClient.delete(`/zeiterfassung/entries/${id}`, { params: { grund } });
}

/**
 * Konflikt-Vorschau fuer das Klonen (GoBD). Schreibt nichts.
 */
export async function getKlonVorschau(
  entryId: string,
  payload: KlonPayload
): Promise<KlonVorschau> {
  const response = await apiClient.post<KlonVorschau>(
    `/zeiterfassung/entries/${entryId}/klonen/vorschau`,
    { ...payload, dry_run: true }
  );
  return response.data;
}

/**
 * Eintrag GoBD-konform auf einen Kollegen/einen anderen Tag klonen.
 * Blockierende Konflikte beantwortet der Server mit 409.
 */
export async function kloneZeiteintrag(
  entryId: string,
  payload: KlonPayload
): Promise<KlonResponse> {
  const response = await apiClient.post<KlonResponse>(
    `/zeiterfassung/entries/${entryId}/klonen`,
    payload
  );
  return response.data;
}

/**
 * Eigener Stempel-Status fuer Header-Widget & Cockpit-Panel (D-R1 / K-3).
 */
export async function getMeineZeitStatus(): Promise<MeineZeitStatusResponse> {
  const response = await apiClient.get<MeineZeitStatusResponse>('/zeiterfassung/meine/status');
  return response.data;
}

/**
 * Eigenes Selbst-Stempel-Recht ein- oder ausschalten (nur fuer sich selbst, K-6).
 */
export async function setMeineStempelEinstellungen(
  erfasstEigeneZeit: boolean
): Promise<MeineStempelEinstellungenResponse> {
  const response = await apiClient.put<MeineStempelEinstellungenResponse>(
    '/zeiterfassung/meine/einstellungen',
    { erfasst_eigene_zeit: erfasstEigeneZeit }
  );
  return response.data;
}

/**
 * Kolonnen-Sammelstempeln (einzelne gewaehlte Mitglieder oder ganze Kolonne).
 */
export async function kolonneStempeln(
  payload: KolonneStempelRequest
): Promise<KolonneStempelResponse> {
  const response = await apiClient.post<KolonneStempelResponse>(
    '/zeiterfassung/kolonne-stempeln',
    payload
  );
  return response.data;
}

/**
 * Demo-Helfer: erzeugt ein offenes 'Kommen' vom letzten Werktag (Ausstempeln vergessen).
 */
export async function simulateForgottenClockout(): Promise<{
  zeiteintrag_id: string;
  datum_lokal: string;
  hinweis: string;
}> {
  const response = await apiClient.post('/zeiterfassung/demo/simulate-forgotten-clockout');
  return response.data;
}

/**
 * Laufende Serverzeit inkl. Zeitzone, Wochentag, Sommer-/Winterzeit und NTP-Status.
 */
export async function fetchServerZeit(): Promise<ServerZeitInfo> {
  const response = await apiClient.get<ServerZeitInfo>('/zeiterfassung/server-zeit');
  return response.data;
}
