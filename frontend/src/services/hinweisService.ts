/**
 * Hinweis- und Zertifikat-Service (MS 13)
 * Die Hinweise werden bei jedem Abruf berechnet; quittieren blendet einen
 * Hinweis sieben Tage aus. Zertifikate werden deaktiviert, nie geloescht.
 */

import { apiClient } from './api';
import type {
  Hinweis,
  HinweisMailResponse,
  HinweisQuittierenRequest,
  HinweisRegeln,
  HinweisUebersicht,
  HinweisZaehler,
  Zertifikat,
  ZertifikatPatchRequest,
  ZertifikatRequest,
} from '../types';

const BASIS = '/hinweise';

export function fetchHinweise(): Promise<HinweisUebersicht> {
  return apiClient.get<HinweisUebersicht>(BASIS).then((res) => res.data);
}

export function fetchHinweisZaehler(): Promise<HinweisZaehler> {
  return apiClient.get<HinweisZaehler>(`${BASIS}/zaehler`).then((res) => res.data);
}

export function quittiereHinweis(request: HinweisQuittierenRequest): Promise<void> {
  return apiClient.post(`${BASIS}/quittieren`, request).then(() => undefined);
}

export function fetchHinweisRegeln(): Promise<HinweisRegeln> {
  return apiClient
    .get<{ regeln: HinweisRegeln }>(`${BASIS}/einstellungen`)
    .then((res) => res.data.regeln);
}

export function saveHinweisRegeln(regeln: HinweisRegeln): Promise<HinweisRegeln> {
  return apiClient
    .put<{ regeln: HinweisRegeln }>(`${BASIS}/einstellungen`, { regeln })
    .then((res) => res.data.regeln);
}

/** Schickt die offenen Hinweise an die eigene Adresse des Admins. */
export function mailHinweisUebersicht(): Promise<HinweisMailResponse> {
  return apiClient.post<HinweisMailResponse>(`${BASIS}/uebersicht-mail`).then((res) => res.data);
}

/** Nur fuer die Glocke: Zaehler, ohne die Liste zu laden. */
export type { Hinweis };

const ZERTIFIKATE = '/zertifikate';

export function fetchZertifikate(params?: {
  mitarbeiter_id?: string;
  ablaufend_in_tage?: number;
}): Promise<Zertifikat[]> {
  return apiClient.get<Zertifikat[]>(ZERTIFIKATE, { params }).then((res) => res.data);
}

export function createZertifikat(request: ZertifikatRequest): Promise<Zertifikat> {
  return apiClient.post<Zertifikat>(ZERTIFIKATE, request).then((res) => res.data);
}

export function patchZertifikat(id: string, request: ZertifikatPatchRequest): Promise<Zertifikat> {
  return apiClient.patch<Zertifikat>(`${ZERTIFIKATE}/${id}`, request).then((res) => res.data);
}

export function deactivateZertifikat(id: string): Promise<void> {
  return apiClient.delete(`${ZERTIFIKATE}/${id}`).then(() => undefined);
}
