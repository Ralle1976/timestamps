/**
 * Nachkorrektur-Service (MS3)
 * Contract: /korrekturen/* aus routers/korrekturen.py und
 * routers/korrekturen_entscheidung.py. Original-Stempel bleiben unveraendert;
 * die Freigabe erzeugt einen neuen Eintrag und storniert das Original.
 */

import apiClient from './api';
import type {
  KorrekturAntrag,
  KorrekturCreatePayload,
  KorrekturListe,
  KorrekturStatus,
} from '../types';

export async function createKorrektur(
  payload: KorrekturCreatePayload
): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>('/korrekturen', payload);
  return response.data;
}

export async function getEigeneKorrekturen(
  status?: KorrekturStatus
): Promise<KorrekturListe> {
  const response = await apiClient.get<KorrekturListe>('/korrekturen', {
    params: status ? { status } : undefined,
  });
  return response.data;
}

export async function getKorrektur(id: string): Promise<KorrekturAntrag> {
  const response = await apiClient.get<KorrekturAntrag>(`/korrekturen/${id}`);
  return response.data;
}

export async function getKorrekturInbox(): Promise<KorrekturListe> {
  const response = await apiClient.get<KorrekturListe>('/korrekturen/inbox');
  return response.data;
}

export async function getKorrekturZaehler(): Promise<{
  offen: number;
  rueckfrage: number;
  gesamt_offen: number;
}> {
  const response = await apiClient.get('/korrekturen/inbox/zaehler');
  return response.data;
}

export async function freigebenKorrektur(
  id: string,
  notiz?: string
): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/freigeben`,
    { notiz }
  );
  return response.data;
}

export async function ablehnenKorrektur(
  id: string,
  begruendung: string
): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/ablehnen`,
    { begruendung }
  );
  return response.data;
}

export async function rueckfrageKorrektur(
  id: string,
  frage: string
): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/rueckfrage`,
    { frage }
  );
  return response.data;
}

export async function antworteKorrektur(
  id: string,
  antwort: string
): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/antwort`,
    { antwort }
  );
  return response.data;
}

export async function zieheKorrekturZurueck(id: string): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/zurueckziehen`
  );
  return response.data;
}

export async function proposeKorrekturGegenvorschlag(
  id: string,
  payload: { vorgeschlagener_wert: string; grund: string }
): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/gegenvorschlag`,
    payload
  );
  return response.data;
}

export async function acceptKorrekturGegenvorschlag(id: string): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/gegenvorschlag-annehmen`
  );
  return response.data;
}

export async function rejectKorrekturGegenvorschlag(
  id: string,
  grund: string
): Promise<KorrekturAntrag> {
  const response = await apiClient.post<KorrekturAntrag>(
    `/korrekturen/${id}/gegenvorschlag-ablehnen`,
    { grund }
  );
  return response.data;
}
