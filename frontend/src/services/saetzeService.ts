/**
 * Saetze Service (MS 4)
 * Temporale Saetze, Vier-Augen-Freigaben und Nachkalkulation.
 *
 * Der Backend-409 bei rückwirkender Satz-Aenderung / Ueberschneidung traegt
 * ein strukturiertes Detail ({code, message, zeitraum_von?}) - parseSatzFehler
 * extrahiert es, damit die UI eine Vier-Augen-Freigabe direkt anbieten kann.
 */

import { apiClient } from './api';
import type {
  Freigabe,
  FreigabeAnfordernRequest,
  FreigabeAusfuehrungResponse,
  FreigabeEntscheidungRequest,
  MitarbeiterStundensatzCreate,
  MitarbeiterStundensatzResponse,
  NachkalkulationAnfrage,
  NachkalkulationResponse,
  Qualifikation,
  QualifikationSatzCreate,
  QualifikationSatzResponse,
  SaetzeFehler,
  SatzVersion,
  SatzZeitraumUpdate,
  VerrechnungssatzCreate,
  VerrechnungssatzResponse,
  ZuschlagssatzCreate,
  ZuschlagssatzResponse,
} from '../types';

// ===== Qualifikationen =====

export function fetchQualifikationen(): Promise<Qualifikation[]> {
  return apiClient.get<Qualifikation[]>('/saetze/qualifikationen').then((res) => res.data);
}

export function createQualifikation(data: {
  name: string;
  beschreibung?: string | null;
  is_active?: boolean;
}): Promise<Qualifikation> {
  return apiClient.post<Qualifikation>('/saetze/qualifikationen', data).then((res) => res.data);
}

export function updateQualifikation(
  id: string,
  data: { name?: string; beschreibung?: string | null; is_active?: boolean }
): Promise<Qualifikation> {
  return apiClient.put<Qualifikation>(`/saetze/qualifikationen/${id}`, data).then((res) => res.data);
}

// ===== Tarifgruppen- und Mitarbeiter-Stundensaetze =====

export function createQualifikationSatz(data: QualifikationSatzCreate): Promise<QualifikationSatzResponse> {
  return apiClient.post<QualifikationSatzResponse>('/saetze/qualifikation-saetze', data).then(
    (res) => res.data
  );
}

export function fetchQualifikationSaetze(qualifikationId: string): Promise<QualifikationSatzResponse[]> {
  return apiClient
    .get<{ versionen: QualifikationSatzResponse[] }>(`/saetze/qualifikation-saetze/${qualifikationId}`)
    .then((res) => res.data.versionen ?? []);
}

export function createMitarbeiterStundensatz(
  data: MitarbeiterStundensatzCreate
): Promise<MitarbeiterStundensatzResponse> {
  return apiClient.post<MitarbeiterStundensatzResponse>('/saetze/mitarbeiter-stundensaetze', data).then(
    (res) => res.data
  );
}

export function fetchMitarbeiterStundensaetze(
  mitarbeiterId: string
): Promise<MitarbeiterStundensatzResponse[]> {
  return apiClient
    .get<{ versionen: MitarbeiterStundensatzResponse[] }>(
      `/saetze/mitarbeiter-stundensaetze/${mitarbeiterId}`
    )
    .then((res) => res.data.versionen ?? []);
}

// ===== Verrechnungs- und Zuschlagssaetze =====

export function createVerrechnungssatz(data: VerrechnungssatzCreate): Promise<VerrechnungssatzResponse> {
  return apiClient.post<VerrechnungssatzResponse>('/saetze/verrechnungssaetze', data).then(
    (res) => res.data
  );
}

export function fetchVerrechnungssaetze(): Promise<VerrechnungssatzResponse[]> {
  return apiClient
    .get<{ versionen: VerrechnungssatzResponse[] }>('/saetze/verrechnungssaetze')
    .then((res) => res.data.versionen ?? []);
}

export function createZuschlagssatz(data: ZuschlagssatzCreate): Promise<ZuschlagssatzResponse> {
  return apiClient.post<ZuschlagssatzResponse>('/saetze/zuschlagssaetze', data).then((res) => res.data);
}

export function fetchZuschlagssaetze(): Promise<ZuschlagssatzResponse[]> {
  return apiClient
    .get<{ versionen: ZuschlagssatzResponse[] }>('/saetze/zuschlagssaetze')
    .then((res) => res.data.versionen ?? []);
}

/** gueltig_bis einer Version schliessen/aendern (saetze/{satz_typ}/{satz_id}). */
export function updateSatzZeitraum(
  satzTyp: 'mitarbeiter_stundensatz' | 'qualifikation_satz' | 'verrechnungssatz' | 'zuschlagssatz',
  satzId: string,
  data: SatzZeitraumUpdate
): Promise<SatzVersion[]> {
  return apiClient
    .put<{ versionen: SatzVersion[] }>(`/saetze/saetze/${satzTyp}/${satzId}`, data)
    .then((res) => res.data.versionen ?? []);
}

// ===== Vier-Augen-Freigaben =====

export function requestVierAugen(data: FreigabeAnfordernRequest): Promise<Freigabe> {
  return apiClient.post<Freigabe>('/vier-augen/anfordern', data).then((res) => res.data);
}

export function fetchVierAugen(nurOffen = false): Promise<Freigabe[]> {
  return apiClient
    .get<{ anforderungen: Freigabe[] }>('/vier-augen', { params: { nur_offen: nurOffen } })
    .then((res) => res.data.anforderungen ?? []);
}

export function decideVierAugen(
  freigabeId: string,
  data: FreigabeEntscheidungRequest
): Promise<Freigabe> {
  return apiClient.post<Freigabe>(`/vier-augen/${freigabeId}/entscheiden`, data).then(
    (res) => res.data
  );
}

export function executeVierAugen(freigabeId: string): Promise<FreigabeAusfuehrungResponse> {
  return apiClient.post<FreigabeAusfuehrungResponse>(`/vier-augen/${freigabeId}/ausfuehren`).then(
    (res) => res.data
  );
}

// ===== Nachkalkulation =====

export function berechnenNachkalkulation(anfrage: NachkalkulationAnfrage): Promise<NachkalkulationResponse> {
  return apiClient.post<NachkalkulationResponse>('/nachkalkulation/berechnen', anfrage).then(
    (res) => res.data
  );
}

/** PDF (application/pdf) oder CSV als Blob fuer den Download. */
export function exportNachkalkulation(
  anfrage: NachkalkulationAnfrage,
  format: 'csv' | 'pdf'
): Promise<Blob> {
  return apiClient
    .post<Blob>('/nachkalkulation/export', { ...anfrage, format }, { responseType: 'blob' })
    .then((res) => res.data);
}

// ===== Fehler-Parsing =====

/** Strukturiertes 409-Detail (vier_augen_erforderlich / satz_ueberschneidung). */
export function parseSatzFehler(error: unknown): SaetzeFehler | null {
  if (typeof error !== 'object' || error === null) return null;
  const response = (error as { response?: { data?: unknown } }).response;
  const detail = response?.data;
  if (typeof detail !== 'object' || detail === null) return null;
  const code = (detail as { code?: unknown }).code;
  if (typeof code !== 'string') return null;
  if (code !== 'vier_augen_erforderlich' && code !== 'satz_ueberschneidung') return null;
  return {
    code,
    message:
      typeof (detail as { message?: unknown }).message === 'string'
        ? (detail as { message: string }).message
        : code,
    zeitraum_von:
      typeof (detail as { zeitraum_von?: unknown }).zeitraum_von === 'string'
        ? (detail as { zeitraum_von: string }).zeitraum_von
        : undefined,
  };
}
