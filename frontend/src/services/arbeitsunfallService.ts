/**
 * Arbeitsunfall-Service (MS 15)
 * Contract: /arbeitsunfaelle/* aus routers/arbeitsunfaelle.py und
 * routers/arbeitsunfall_meldung.py. Meldepflicht, Meldefrist und Status
 * setzt der Server; nach der BG-Meldung ist der Eintrag unveränderlich
 * (Korrektur: Storno + Neuanlage).
 */

import { apiClient } from './api';
import type {
  Arbeitsunfall,
  ArbeitsunfallCreatePayload,
  ArbeitsunfallMeldungPayload,
  ArbeitsunfallStatus,
  ArbeitsunfallUpdatePayload,
} from '../types';

export function fetchArbeitsunfaelle(
  filter?: { status?: ArbeitsunfallStatus; mitarbeiterId?: string }
): Promise<Arbeitsunfall[]> {
  return apiClient
    .get<Arbeitsunfall[]>('/arbeitsunfaelle', {
      params: filter?.status || filter?.mitarbeiterId
        ? { status: filter.status, mitarbeiter_id: filter.mitarbeiterId }
        : undefined,
    })
    .then((res) => res.data);
}

export function fetchArbeitsunfall(id: string): Promise<Arbeitsunfall> {
  return apiClient
    .get<Arbeitsunfall>(`/arbeitsunfaelle/${id}`)
    .then((res) => res.data);
}

export function createArbeitsunfall(
  payload: ArbeitsunfallCreatePayload
): Promise<Arbeitsunfall> {
  return apiClient
    .post<Arbeitsunfall>('/arbeitsunfaelle', payload)
    .then((res) => res.data);
}

/** Nur im Status 'erfasst' — danach: Storno + Neuanlage. */
export function updateArbeitsunfall(
  id: string,
  payload: ArbeitsunfallUpdatePayload
): Promise<Arbeitsunfall> {
  return apiClient
    .put<Arbeitsunfall>(`/arbeitsunfaelle/${id}`, payload)
    .then((res) => res.data);
}

/** BG-Meldung: erfasst -> gemeldet (unveränderlich). */
export function meldeArbeitsunfall(
  id: string,
  payload: ArbeitsunfallMeldungPayload
): Promise<Arbeitsunfall> {
  return apiClient
    .post<Arbeitsunfall>(`/arbeitsunfaelle/${id}/meldung`, payload)
    .then((res) => res.data);
}

/** Abschluss der Doku: erfasst|gemeldet -> abgeschlossen. */
export function abschliesseArbeitsunfall(id: string): Promise<Arbeitsunfall> {
  return apiClient
    .post<Arbeitsunfall>(`/arbeitsunfaelle/${id}/abschluss`)
    .then((res) => res.data);
}

/** Melde-PDF (Blob) — Dateiname aus der Unfall-Nummer. */
export function fetchArbeitsunfallPdf(id: string): Promise<Blob> {
  return apiClient
    .get<Blob>(`/arbeitsunfaelle/${id}/pdf`, { responseType: 'blob' })
    .then((res) => res.data);
}

/** Storno statt Löschung (GoBD) — Grund ist Pflicht (min. 5 Zeichen). */
export function stornoArbeitsunfall(id: string, grund: string): Promise<void> {
  return apiClient
    .delete(`/arbeitsunfaelle/${id}`, { params: { grund } })
    .then(() => undefined);
}
