/**
 * Auftrag & Leistung Service
 * Backoffice-CRUD für Aufträge und deren Leistungen — Pfade gemäß
 * routers/auftraege.py und leistungen.py. Responses sind plain Arrays
 * bzw. Objekte (kein Envelope).
 */

import apiClient from './api';
import type {
  Auftrag,
  AuftragCreatePayload,
  AuftragLeistung,
  AuftragStatusPayload,
  LeistungCreatePayload,
} from '../types';

/** Alle Aufträge des Mandanten (inkl. interner Sammelauftrag, typ: "intern"). */
export async function getAuftraege(): Promise<Auftrag[]> {
  const response = await apiClient.get<Auftrag[]>('/auftraege');
  return response.data;
}

export async function getAuftrag(id: string): Promise<Auftrag> {
  const response = await apiClient.get<Auftrag>(`/auftraege/${id}`);
  return response.data;
}

/** Neuer Abrechnungsauftrag (typ "kunde" wird serverseitig gesetzt). */
export async function createAuftrag(payload: AuftragCreatePayload): Promise<Auftrag> {
  const response = await apiClient.post<Auftrag>('/auftraege', payload);
  return response.data;
}

export async function updateAuftrag(
  id: string,
  payload: Partial<AuftragCreatePayload>
): Promise<Auftrag> {
  const response = await apiClient.patch<Auftrag>(`/auftraege/${id}`, payload);
  return response.data;
}

/** Status wechseln — für den internen Auftrag lehnt das Backend alles außer "aktiv" ab. */
export async function setAuftragStatus(id: string, status: AuftragStatusPayload['status']): Promise<Auftrag> {
  const response = await apiClient.patch<Auftrag>(`/auftraege/${id}/status`, { status });
  return response.data;
}

/** Löschen (GoBD-Quote im Audit-Log) — für den internen Auftrag 409. */
export async function deleteAuftrag(id: string): Promise<void> {
  await apiClient.delete(`/auftraege/${id}`);
}

/**
 * Leistungen eines Auftrags (Standard-Leistungen zuerst).
 * nur_aktive=true blendet deaktivierte Leistungen aus.
 */
export async function getLeistungen(auftragId: string, nurAktive = true): Promise<AuftragLeistung[]> {
  const response = await apiClient.get<AuftragLeistung[]>(`/auftraege/${auftragId}/leistungen`, {
    params: { nur_aktive: nurAktive },
  });
  return response.data;
}

export async function createLeistung(
  auftragId: string,
  payload: LeistungCreatePayload
): Promise<AuftragLeistung> {
  const response = await apiClient.post<AuftragLeistung>(
    `/auftraege/${auftragId}/leistungen`,
    payload
  );
  return response.data;
}

export async function updateLeistung(
  leistungId: string,
  payload: Partial<LeistungCreatePayload>
): Promise<AuftragLeistung> {
  const response = await apiClient.patch<AuftragLeistung>(`/leistungen/${leistungId}`, payload);
  return response.data;
}

export async function deleteLeistung(leistungId: string): Promise<void> {
  await apiClient.delete(`/leistungen/${leistungId}`);
}

export interface AuftragKurz {
  id: string;
  name: string;
  adresse?: string | null;
  status: string;
  is_active: boolean;
  kolonne_id?: string | null;
}

export async function listAuftraege(): Promise<AuftragKurz[]> {
  const { data } = await apiClient.get<AuftragKurz[]>('/auftraege');
  return data;
}
