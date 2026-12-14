/**
 * Kiosk Service (MS 13)
 * Das Wandterminal spricht ohne Login: /kiosk/session liefert ein kurzes
 * Kiosk-Token (5 Minuten), das nur die Kiosk-Routen oeffnet. Es liegt bewusst
 * nur im Speicher (kein localStorage) - ein gemeinsames Geraet darf die
 * Sitzung nicht ueber einen Neustart hinweg behalten.
 */

import axios from 'axios';
import type {
  KioskAuftrag,
  KioskBadgeResponse,
  KioskPinRequest,
  KioskSessionRequest,
  KioskSessionResponse,
  KioskStatus,
  KioskStempelRequest,
  KioskStempelResponse,
  KioskVerwaltungResponse,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const BASIS = `${API_BASE_URL}/api/v1/kiosk`;

/** Eigener Client: kein Bearer, kein Refresh, keine Weiterleitung zu /login. */
const terminalClient = axios.create({ headers: { 'Content-Type': 'application/json' }, timeout: 30000 });

function mitToken(token: string) {
  return { headers: { Authorization: `Bearer ${token}` } };
}

export function kioskSessionOeffnen(request: KioskSessionRequest): Promise<KioskSessionResponse> {
  return terminalClient.post<KioskSessionResponse>(`${BASIS}/session`, request).then((res) => res.data);
}

export function kioskStatus(token: string): Promise<KioskStatus> {
  return terminalClient.get<KioskStatus>(`${BASIS}/status`, mitToken(token)).then((res) => res.data);
}

export function kioskAuftraege(token: string): Promise<KioskAuftrag[]> {
  return terminalClient.get<KioskAuftrag[]>(`${BASIS}/auftraege`, mitToken(token)).then((res) => res.data);
}

export function kioskStempeln(
  token: string,
  request: KioskStempelRequest
): Promise<KioskStempelResponse> {
  return terminalClient
    .post<KioskStempelResponse>(`${BASIS}/stempeln`, request, mitToken(token))
    .then((res) => res.data);
}

export function kioskSessionBeenden(token: string): Promise<void> {
  return terminalClient.delete(`${BASIS}/session`, mitToken(token)).then(() => undefined);
}

export function fetchKioskFotoBlob(token: string): Promise<Blob> {
  return terminalClient
    .get<Blob>(`${BASIS}/mitarbeiter/foto`, {
      ...mitToken(token),
      responseType: 'blob',
    })
    .then((res) => res.data);
}

// --- Verwaltung (angemeldeter Admin, normaler apiClient) ----------------
import { apiClient } from './api';

const VERWALTUNG = '/kiosk/verwaltung';

export function fetchKioskZugaenge(): Promise<KioskVerwaltungResponse> {
  return apiClient.get<KioskVerwaltungResponse>(VERWALTUNG).then((res) => res.data);
}

export function setKioskPin(mitarbeiterId: string, request: KioskPinRequest): Promise<void> {
  return apiClient
    .put(`${VERWALTUNG}/${mitarbeiterId}/pin`, request)
    .then(() => undefined);
}

export function removeKioskPin(mitarbeiterId: string): Promise<void> {
  return apiClient.delete(`${VERWALTUNG}/${mitarbeiterId}/pin`).then(() => undefined);
}

export function issueKioskBadge(mitarbeiterId: string): Promise<KioskBadgeResponse> {
  return apiClient
    .post<KioskBadgeResponse>(`${VERWALTUNG}/${mitarbeiterId}/badge`)
    .then((res) => res.data);
}

export function revokeKioskBadge(mitarbeiterId: string): Promise<void> {
  return apiClient.delete(`${VERWALTUNG}/${mitarbeiterId}/badge`).then(() => undefined);
}

export function lockKioskZugang(mitarbeiterId: string): Promise<void> {
  return apiClient.post(`${VERWALTUNG}/${mitarbeiterId}/sperren`).then(() => undefined);
}

export function unlockKioskZugang(mitarbeiterId: string): Promise<void> {
  return apiClient.post(`${VERWALTUNG}/${mitarbeiterId}/entsperren`).then(() => undefined);
}
