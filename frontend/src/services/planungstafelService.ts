/**
 * Planungstafel Service (MS 10 Leitstand)
 * API-Calls fuer Board, Einsaetze, Maschinen, Ansichten und den
 * DSGVO-maskierten Zweitmonitor. Pfade gem. routers/planungstafel*.py.
 * Monitor-Calls gehen ueber einen eigenen Client mit X-Monitor-Token
 * (kein JWT, keine Benutzer-Session am Monitor).
 */
import axios from 'axios';
import apiClient from './api';

export type Slot = 'tag' | 'frueh' | 'spaet' | 'nacht';
export type EinsatzStatus = 'geplant' | 'bestaetigt' | 'abgesagt';

export interface EinsatzOut {
  id: string;
  datum: string;
  slot: Slot;
  start_zeit: string | null;
  end_zeit: string | null;
  status: EinsatzStatus;
  notiz: string | null;
  mitarbeiter_id: string;
  auftrag_id: string | null;
  kolonne_id: string | null;
  maschine_id: string | null;
  auftrag_name: string | null;
  maschine_name: string | null;
}

export interface AbwesenheitOut {
  von_datum: string;
  bis_datum: string;
  typ: string;
  typ_label: string;
}

export interface KonfliktOut {
  typ: 'doppelbelegung' | 'abwesenheit' | 'maschinenkonflikt' | 'auftrag_inaktiv' | 'ruhezeit';
  mitarbeiter_id: string;
  datum: string;
  slot: string;
  text: string;
}

export interface ZeileOut {
  mitarbeiter_id: string;
  name: string;
  abteilung: string | null;
  kolonne_id: string | null;
  kolonne_name: string | null;
  qualifikation_id: string | null;
  qualifikation_name: string | null;
  soll_stunden?: number;
  plan_stunden?: number;
  abwesenheiten: AbwesenheitOut[];
  einsaetze: EinsatzOut[];
  konflikte: KonfliktOut[];
}

export interface Option {
  id: string;
  name: string;
  nummer?: string | null;
  status?: string;
}

export interface BoardOptionen {
  abteilungen: string[];
  kolonnen: Option[];
  auftraege: Option[];
  maschinen: Option[];
  qualifikationen: Option[];
}

export interface BoardResponse {
  von: string;
  bis: string;
  feiertage?: Record<string, string>;
  optionen: BoardOptionen;
  zeilen: ZeileOut[];
}

export interface BoardFilter {
  abteilung?: string;
  kolonne_id?: string;
  qualifikation_id?: string;
  maschine_id?: string;
  auftrag_id?: string;
  status?: string;
  nur_konflikte?: boolean;
}

export async function getBoard(
  von: string, bis: string, filter: BoardFilter = {},
): Promise<BoardResponse> {
  const params: Record<string, string | boolean> = { von, bis };
  for (const [k, v] of Object.entries(filter)) {
    if (v !== undefined && v !== null && v !== '') params[k] = v;
  }
  const response = await apiClient.get<BoardResponse>('/planungstafel/board', { params });
  return response.data;
}

export interface EinsatzPayload {
  mitarbeiter_id: string;
  datum: string;
  slot: Slot;
  status: EinsatzStatus;
  auftrag_id?: string | null;
  kolonne_id?: string | null;
  maschine_id?: string | null;
  start_zeit?: string | null;
  end_zeit?: string | null;
  notiz?: string | null;
}

export async function createEinsatz(data: EinsatzPayload): Promise<EinsatzOut> {
  const response = await apiClient.post<EinsatzOut>('/planungstafel/einsaetze', data);
  return response.data;
}

export async function updateEinsatz(id: string, data: EinsatzPayload): Promise<EinsatzOut> {
  const response = await apiClient.put<EinsatzOut>(`/planungstafel/einsaetze/${id}`, data);
  return response.data;
}

export async function stornoEinsatz(id: string): Promise<void> {
  await apiClient.post(`/planungstafel/einsaetze/${id}/storno`);
}

export async function listMaschinen(): Promise<Option[]> {
  const response = await apiClient.get<Option[]>('/planungstafel/maschinen');
  return response.data;
}

export async function createMaschine(data: {
  name: string; nummer?: string | null; standort?: string | null;
}): Promise<Option> {
  const response = await apiClient.post<Option>('/planungstafel/maschinen', data);
  return response.data;
}

export interface Ansicht {
  id: string;
  name: string;
  konfig: Record<string, unknown> | null;
}

export async function listAnsichten(): Promise<Ansicht[]> {
  const response = await apiClient.get<Ansicht[]>('/planungstafel/ansichten');
  return response.data;
}

export async function createAnsicht(name: string, konfig: Record<string, unknown>): Promise<Ansicht> {
  const response = await apiClient.post<Ansicht>('/planungstafel/ansichten', { name, konfig });
  return response.data;
}

export async function updateAnsicht(id: string, name: string, konfig: Record<string, unknown>): Promise<Ansicht> {
  const response = await apiClient.put<Ansicht>(`/planungstafel/ansichten/${id}`, { name, konfig });
  return response.data;
}

export async function deleteAnsicht(id: string): Promise<void> {
  await apiClient.delete(`/planungstafel/ansichten/${id}`);
}

// --- Zweitmonitor (DSGVO-maskiert, kein JWT am Geraet) ---------------------

export interface MonitorAbwesenheit {
  von_datum: string;
  bis_datum: string;
  label: string;
}

export interface MonitorEinsatz {
  datum: string;
  slot: string;
  status: string;
  auftrag_name: string | null;
  maschine_name: string | null;
}

export interface MonitorZeile {
  name: string;
  kolonne_name: string | null;
  abteilung: string | null;
  einsaetze: MonitorEinsatz[];
  abwesenheiten: MonitorAbwesenheit[];
}

export interface MonitorBoardResponse {
  von: string;
  bis: string;
  generiert_am: string;
  zeilen: MonitorZeile[];
}

const monitorClient = axios.create({
  baseURL: `${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
});

function monitorHeaders(token: string | null): Record<string, string> {
  return token ? { 'X-Monitor-Token': token } : {};
}

export async function getMonitorBoard(
  token: string | null, von: string, bis: string,
): Promise<MonitorBoardResponse> {
  const response = await monitorClient.get<MonitorBoardResponse>(
    '/planungstafel/monitor/board',
    { params: { von, bis }, headers: monitorHeaders(token) },
  );
  return response.data;
}

export async function verifyMonitorPin(token: string | null, pin: string): Promise<void> {
  await monitorClient.post('/planungstafel/monitor/pin/verify', { pin }, {
    headers: monitorHeaders(token),
  });
}

// --- Monitor-Verwaltung (JWT, nur admin) ------------------------------------

export interface MonitorGeraet {
  id: string;
  name: string;
  pruefpraefix: string | null;
  is_active: boolean;
  expires_at: string | null;
  letzter_zugriff: string | null;
}

export async function listMonitorGeraete(): Promise<MonitorGeraet[]> {
  const response = await apiClient.get<MonitorGeraet[]>('/planungstafel/monitor/geraete');
  return response.data;
}

export async function issueMonitorToken(name: string): Promise<{
  token: string; geraet_id: string; expires_at: string | null;
}> {
  const response = await apiClient.post<{
    token: string; geraet_id: string; expires_at: string | null;
  }>('/planungstafel/monitor/token?name=' + encodeURIComponent(name));
  return response.data;
}

export async function revokeMonitorGeraet(id: string): Promise<void> {
  await apiClient.post(`/planungstafel/monitor/geraete/${id}/revoke`);
}

export async function setMonitorPin(pin: string): Promise<void> {
  await apiClient.put('/planungstafel/monitor/pin', { pin });
}
