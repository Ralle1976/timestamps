/**
 * Handwerker-Checklisten & Prüfprotokolle Service
 * (TRBS 2121, Baustellen-Brandschutz, BGB/VOB Abnahme, DGUV V3).
 */
import { apiClient } from './api';

export type VorlageSchluessel =
  | 'geruest_trbs_2121'
  | 'brandschutz_baustelle'
  | 'abnahme_bgb_vob'
  | 'dguv_v3_pruefung';

export type KategorieTyp = 'arbeitssicherheit' | 'brandschutz' | 'abnahme' | 'elektro';
export type FeldTyp = 'text' | 'date' | 'select' | 'boolean' | 'number';
export type PunktStatus = 'ok' | 'mangel' | 'nicht_zutreffend';
export type FreigabeStatus =
  | 'freigegeben'
  | 'freigabe_unter_vorbehalt'
  | 'gesperrt'
  | 'unvollstaendig';

export interface FeldDefinition {
  feld_id: string;
  label: string;
  feld_typ: FeldTyp;
  pflicht: boolean;
  optionen: string[];
  hilfetext?: string | null;
  platzhalter?: string | null;
  bedingt_pflicht_wenn: Record<string, unknown>;
}

export interface PruefpunktDefinition {
  punkt_id: string;
  nummer: number;
  abschnitt: string;
  titel: string;
  beschreibung: string;
  norm_referenz: string;
  kritisch_sperrvermerk: boolean;
  pflicht_notiz_bei_mangel: boolean;
  erlaubte_status: PunktStatus[];
}

export interface SignaturAnforderung {
  rolle_id: string;
  label: string;
  pflicht: boolean;
  hinweis?: string | null;
}

export interface PruefprotokollVorlage {
  schluessel: VorlageSchluessel;
  titel: string;
  untertitel: string;
  rechtsgrundlage: string;
  kategorie: KategorieTyp;
  version: string;
  pruefintervall_hinweis: string;
  sperrvermerk_hinweis: string;
  pflichtfelder: FeldDefinition[];
  pruefpunkte: PruefpunktDefinition[];
  signatur_anforderungen: SignaturAnforderung[];
}

export interface PunktAntwortInput {
  punkt_id: string;
  status: PunktStatus;
  notiz?: string;
  messwert?: string;
}

export interface SignaturInput {
  rolle_id: string;
  name: string;
  rolle_titel?: string;
  signatur_data_url?: string;
  signiert_am_utc?: string;
}

export interface PruefprotokollPruefRequest {
  vorlage_schluessel: VorlageSchluessel;
  auftrag_id?: string;
  auftrag_bezeichnung?: string;
  metadaten: Record<string, unknown>;
  antworten: PunktAntwortInput[];
  signaturen: SignaturInput[];
  include_export?: boolean;
}

export interface MangelEintrag {
  punkt_id: string;
  nummer: number;
  titel: string;
  norm_referenz: string;
  kritisch_sperrvermerk: boolean;
  notiz: string;
  messwert?: string | null;
}

export interface PdfExportStruktur {
  dokument_titel: string;
  untertitel: string;
  rechtsgrundlage: string;
  mandant: string;
  auftrag_bezeichnung: string;
  freigabe_status: FreigabeStatus;
  sperrvermerk_aktiv: boolean;
  sperrvermerk_banner?: string | null;
  erstellt_am_utc: string;
  pruefsumme_sha256: string;
  abschnitte: Array<{ titel: string; zeilen: Array<{ label: string; wert: string }> }>;
  pruefpunkt_tabelle: Array<Record<string, string>>;
  maengel_tabelle: Array<Record<string, string>>;
  signaturen: Array<Record<string, string>>;
}

export interface ExportPaket {
  json_daten: Record<string, unknown>;
  markdown: string;
  pdf_struktur: PdfExportStruktur;
}

export interface PruefprotokollPruefResponse {
  protokoll_id: string;
  vorlage_schluessel: VorlageSchluessel;
  vorlage_titel: string;
  gueltig: boolean;
  freigabe_status: FreigabeStatus;
  sperrvermerk_aktiv: boolean;
  sperrvermerk_text?: string | null;
  sperrvermerk_gruende: string[];
  fehler: string[];
  warnungen: string[];
  fehlende_pflichtfelder: string[];
  fehlende_pruefpunkte: string[];
  offene_maengel: MangelEintrag[];
  erfuellte_punkte: number;
  gesamt_punkte: number;
  pruefsumme_sha256: string;
  erstellt_am_utc: string;
  exporte?: ExportPaket | null;
}

export async function listPruefprotokollVorlagen(
  kategorie?: KategorieTyp
): Promise<PruefprotokollVorlage[]> {
  const res = await apiClient.get<PruefprotokollVorlage[]>('/pruefprotokolle/vorlagen', {
    params: kategorie ? { kategorie } : undefined,
  });
  return res.data;
}

export async function getPruefprotokollVorlage(
  schluessel: VorlageSchluessel
): Promise<PruefprotokollVorlage> {
  const res = await apiClient.get<PruefprotokollVorlage>(
    `/pruefprotokolle/vorlagen/${encodeURIComponent(schluessel)}`
  );
  return res.data;
}

export async function pruefePruefprotokoll(
  payload: PruefprotokollPruefRequest
): Promise<PruefprotokollPruefResponse> {
  const res = await apiClient.post<PruefprotokollPruefResponse>(
    '/pruefprotokolle/pruefen',
    payload
  );
  return res.data;
}

export async function exportPruefprotokollPdf(
  payload: PruefprotokollPruefRequest
): Promise<Blob> {
  const res = await apiClient.post<Blob>('/pruefprotokolle/export/pdf', payload, {
    responseType: 'blob',
  });
  return res.data;
}
