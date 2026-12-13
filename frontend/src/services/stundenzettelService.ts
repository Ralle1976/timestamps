/**
 * Stundenzettel Service (MS 13)
 * Wochenbogen Auftrag x Mo-So: Liste, Detail, Positionen, Workflow und der
 * Kunden-Stundennachweis als PDF. Die Fehler traegt der Aufrufer ueber
 * getErrorMessage nach aussen; der 409 der Abgabe nennt die Stempeltage.
 */

import { apiClient } from './api';
import type {
  StundenzettelAnlegenRequest,
  StundenzettelDetail,
  StundenzettelGrundRequest,
  StundenzettelKopf,
  StundenzettelNotizRequest,
  StundenzettelPositionenRequest,
} from '../types';

const BASIS = '/stundenzettel';

export function fetchStundenzettel(jahr: number, userId?: string): Promise<StundenzettelKopf[]> {
  return apiClient
    .get<StundenzettelKopf[]>(`${BASIS}/`, { params: { jahr, user_id: userId } })
    .then((res) => res.data);
}

export function fetchStundenzettelInbox(): Promise<StundenzettelKopf[]> {
  return apiClient.get<StundenzettelKopf[]>(`${BASIS}/inbox`).then((res) => res.data);
}

export function fetchStundenzettelDetail(id: string): Promise<StundenzettelDetail> {
  return apiClient.get<StundenzettelDetail>(`${BASIS}/${id}`).then((res) => res.data);
}

export function createStundenzettel(request: StundenzettelAnlegenRequest): Promise<StundenzettelDetail> {
  return apiClient.post<StundenzettelDetail>(`${BASIS}/`, request).then((res) => res.data);
}

export function setStundenzettelPositionen(
  id: string,
  request: StundenzettelPositionenRequest
): Promise<StundenzettelDetail> {
  return apiClient
    .put<StundenzettelDetail>(`${BASIS}/${id}/positionen`, request)
    .then((res) => res.data);
}

export function submitStundenzettel(
  id: string,
  request: StundenzettelNotizRequest
): Promise<StundenzettelDetail> {
  return apiClient
    .post<StundenzettelDetail>(`${BASIS}/${id}/abgeben`, request)
    .then((res) => res.data);
}

export function approveStundenzettel(
  id: string,
  request: StundenzettelNotizRequest
): Promise<StundenzettelDetail> {
  return apiClient
    .post<StundenzettelDetail>(`${BASIS}/${id}/freigeben`, request)
    .then((res) => res.data);
}

export function returnStundenzettel(
  id: string,
  request: StundenzettelGrundRequest
): Promise<StundenzettelDetail> {
  return apiClient
    .post<StundenzettelDetail>(`${BASIS}/${id}/zurueckgeben`, request)
    .then((res) => res.data);
}

export function cancelStundenzettel(
  id: string,
  request: StundenzettelGrundRequest
): Promise<StundenzettelDetail> {
  return apiClient
    .post<StundenzettelDetail>(`${BASIS}/${id}/storno`, request)
    .then((res) => res.data);
}

/** Kunden-Stundennachweis (PDF) aus freigegebenen Stunden eines Auftrags. */
export function downloadKundennachweis(
  auftragId: string,
  von: string,
  bis: string
): Promise<Blob> {
  return apiClient
    .get<Blob>(`${BASIS}/kundennachweis`, {
      params: { auftrag_id: auftragId, von, bis },
      responseType: 'blob',
    })
    .then((res) => res.data);
}
