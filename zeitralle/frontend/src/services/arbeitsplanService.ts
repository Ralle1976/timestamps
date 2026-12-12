/**
 * Arbeitspläne Service (Bidirektionale Mitarbeiter-/Auftragszuweisung, §12.4)
 * Contract: /api/v1/arbeitsplaene/*
 */

import apiClient from './api';

export interface ArbeitsplanSlot {
  id: string;
  titel: string;
  start: string;
  ende: string;
  auftrag_id?: string | null;
  kolonne_id?: string | null;
  status: string;
  notiz?: string | null;
  ausnahme_grund?: string | null;
  mitarbeiter_ids?: string[];
}

export interface MitarbeiterArbeitsplanResponse {
  mitarbeiter_id: string;
  name: string;
  personalnummer?: string | null;
  abteilung?: string | null;
  kolonne_id?: string | null;
  von_datum: string;
  bis_datum: string;
  gesamt_soll_stunden: string;
  gesamt_geplant_stunden: string;
  plan_eintraege: ArbeitsplanSlot[];
}

export interface AuftragArbeitsplanMitarbeiter {
  mitarbeiter_id: string;
  ressource_id: string;
  name: string;
  abteilung?: string | null;
  kolonne_id?: string | null;
  geplante_stunden: string;
}

export interface AuftragArbeitsplanResponse {
  auftrag_id: string;
  name: string;
  nummer?: string | null;
  status: string;
  von_datum: string;
  bis_datum: string;
  gesamt_geplant_stunden: string;
  zugewiesene_mitarbeiter: AuftragArbeitsplanMitarbeiter[];
  plan_eintraege: ArbeitsplanSlot[];
}

export interface WorkplanSlotIn {
  id?: string;
  titel: string;
  start: string;
  ende: string;
  auftrag_id?: string | null;
  kolonne_id?: string | null;
  status?: 'entwurf' | 'freigegeben' | 'abgesagt';
  notiz?: string | null;
  ausnahme_grund?: string | null;
}

export interface MitarbeiterWorkplanPutRequest {
  eintraege: WorkplanSlotIn[];
  grund?: string;
  force?: boolean;
}

export interface AuftragWorkplanPutRequest {
  mitarbeiter_ids: string[];
  titel: string;
  start: string;
  ende: string;
  kolonne_id?: string | null;
  status?: 'entwurf' | 'freigegeben' | 'abgesagt';
  notiz?: string | null;
  grund?: string;
  force?: boolean;
}

export interface WorkplanUpsertResponse {
  angelegt?: number;
  aktualisiert?: number;
  eintraege?: ArbeitsplanSlot[];
  konflikte?: Array<{ typ?: string; meldung?: string; text?: string }>;
}

export interface WorkplanSyncPayload {
  extern_quelle: string;
  eintraege: Array<{
    extern_id: string;
    mitarbeiter_id: string;
    titel: string;
    start: string;
    ende: string;
    auftrag_id?: string | null;
    kolonne_id?: string | null;
    status?: 'entwurf' | 'freigegeben' | 'abgesagt';
    notiz?: string | null;
  }>;
}

export interface WorkplanSyncResponse {
  extern_quelle: string;
  anzahl: { angelegt: number; aktualisiert: number; unveraendert: number };
  ergebnisse: Array<{ extern_id: string; status: string; eintrag_id: string }>;
}

export async function getMitarbeiterArbeitsplan(
  mitarbeiterId: string,
  vonDatum: string,
  bisDatum: string
): Promise<MitarbeiterArbeitsplanResponse> {
  const { data } = await apiClient.get<MitarbeiterArbeitsplanResponse>(
    `/arbeitsplaene/mitarbeiter/${mitarbeiterId}`,
    { params: { von_datum: vonDatum, bis_datum: bisDatum } }
  );
  return data;
}

export async function getAuftragArbeitsplan(
  auftragId: string,
  vonDatum: string,
  bisDatum: string
): Promise<AuftragArbeitsplanResponse> {
  const { data } = await apiClient.get<AuftragArbeitsplanResponse>(
    `/arbeitsplaene/auftraege/${auftragId}`,
    { params: { von_datum: vonDatum, bis_datum: bisDatum } }
  );
  return data;
}

export async function upsertMitarbeiterArbeitsplan(
  mitarbeiterId: string,
  payload: MitarbeiterWorkplanPutRequest
): Promise<WorkplanUpsertResponse> {
  const { data } = await apiClient.put<WorkplanUpsertResponse>(
    `/arbeitsplaene/mitarbeiter/${mitarbeiterId}`,
    payload
  );
  return data;
}

export async function upsertAuftragArbeitsplan(
  auftragId: string,
  payload: AuftragWorkplanPutRequest
): Promise<WorkplanUpsertResponse> {
  const { data } = await apiClient.put<WorkplanUpsertResponse>(
    `/arbeitsplaene/auftraege/${auftragId}`,
    payload
  );
  return data;
}

export async function syncArbeitsplaene(
  payload: WorkplanSyncPayload
): Promise<WorkplanSyncResponse> {
  const { data } = await apiClient.post<WorkplanSyncResponse>('/arbeitsplaene/sync', payload);
  return data;
}
