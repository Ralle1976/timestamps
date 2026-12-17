/**
 * Zweitmonitor und Monitor-Verwaltung (MS 10 Leitstand). Aus planungstafelService
 * ausgelagert; die Funktionen sind von dort unverändert re-exportiert.
 * Monitor-Calls gehen ueber einen eigenen Client mit X-Monitor-Token
 * (kein JWT, keine Benutzer-Session am Monitor).
 */
import axios from 'axios';
import apiClient from './api';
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
