/**
 * Konto-Bewegungen Service (Wave 5)
 * GoBD-konformes Ledger fuer Ueberstundenkonto & Urlaubskonto (+/- Buchungen & Gegenbuchung-Storno).
 */

import apiClient from './api';

export type KontoTyp = 'ueberstunden' | 'urlaub';
export type KontoVorgangsart = 'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall' | 'storno';

export interface KontoBewegung {
  id: string;
  tenant_id: string;
  user_id: string;
  konto_typ: KontoTyp;
  vorgangsart: KontoVorgangsart;
  betrag: number;
  periode_jahr: number;
  periode_monat?: number | null;
  gueltig_am: string;
  grund: string;
  storniert_bewegung_id?: string | null;
  lohn_export_batch_id?: string | null;
  actor_user_id?: string | null;
  created_at: string;
}

export interface ArbeitszeitkontoMonatSummary {
  monat: string;
  soll_stunden: number;
  ist_stunden: number;
  saldo_stunden: number;
  urlaub_stunden: number;
  krank_stunden: number;
}

export interface ArbeitszeitkontoUebersicht {
  user_id: string;
  jahr?: number | null;
  soll_stunden_gesamt: number;
  ist_stunden_gesamt: number;
  erarbeitet_saldo_stunden: number;
  bewegungen_summe_stunden: number;
  aktueller_saldo_stunden: number;
  monate: ArbeitszeitkontoMonatSummary[];
  bewegungen: KontoBewegung[];
}

export interface ArbeitszeitkontoBewegungCreate {
  user_id: string;
  vorgangsart: 'auszahlung' | 'korrektur';
  betrag: number;
  gueltig_am: string;
  periode_jahr?: number;
  periode_monat?: number;
  grund: string;
}

export interface UrlaubskontoBewegungCreate {
  user_id: string;
  vorgangsart: 'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall';
  betrag: number;
  gueltig_am: string;
  periode_jahr?: number;
  periode_monat?: number;
  grund: string;
}

export async function getArbeitszeitkontoUebersicht(params?: {
  user_id?: string;
  jahr?: number;
}): Promise<ArbeitszeitkontoUebersicht> {
  const { data } = await apiClient.get<ArbeitszeitkontoUebersicht>(
    '/arbeitszeitkonto/uebersicht',
    { params }
  );
  return data;
}

export async function listArbeitszeitkontoBewegungen(params?: {
  user_id?: string;
  jahr?: number;
}): Promise<KontoBewegung[]> {
  const { data } = await apiClient.get<KontoBewegung[]>(
    '/arbeitszeitkonto/bewegungen',
    { params }
  );
  return data;
}

export async function createArbeitszeitkontoBewegung(
  payload: ArbeitszeitkontoBewegungCreate
): Promise<KontoBewegung> {
  const { data } = await apiClient.post<KontoBewegung>(
    '/arbeitszeitkonto/bewegungen',
    payload
  );
  return data;
}

export async function stornoArbeitszeitkontoBewegung(
  bewegungId: string,
  grund: string
): Promise<KontoBewegung> {
  const { data } = await apiClient.post<KontoBewegung>(
    `/arbeitszeitkonto/bewegungen/${bewegungId}/storno`,
    { grund }
  );
  return data;
}

export async function listUrlaubBewegungen(params?: {
  user_id?: string;
  jahr?: number;
}): Promise<KontoBewegung[]> {
  const { data } = await apiClient.get<KontoBewegung[]>(
    '/urlaubskonten/bewegungen',
    { params }
  );
  return data;
}

export async function createUrlaubBewegung(
  payload: UrlaubskontoBewegungCreate
): Promise<KontoBewegung> {
  const { data } = await apiClient.post<KontoBewegung>(
    '/urlaubskonten/bewegungen',
    payload
  );
  return data;
}

export async function stornoUrlaubBewegung(
  bewegungId: string,
  grund: string
): Promise<KontoBewegung> {
  const { data } = await apiClient.post<KontoBewegung>(
    `/urlaubskonten/bewegungen/${bewegungId}/storno`,
    { grund }
  );
  return data;
}
