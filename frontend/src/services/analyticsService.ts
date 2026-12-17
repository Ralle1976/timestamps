/**
 * Analytics-Service
 * Laedt die Wochen-/Monatsauswertung und die CSV/DATEV/PDF-Exporte.
 * Die Exporte kommen als Blob mit serverseitigem Content-Disposition;
 * der Dateiname wird daraus gelesen (kein Client-Raten).
 */

import { apiClient, detailToMessage } from './api';
import type { BmfAktualitaetZeitraum } from './bmfService';
import type { EfzgUeberwachungBlock } from './enterpriseAnalyticsService';
import type {
  AnalyticsQuery,
  AnalyticsUebersicht,
  DatevEncoding,
  ExportArt,
  ZeitkarteDaten,
  ZeitraumTyp,
} from '../types/analytics';

export type WunschberichtQuelle = 'buchungen' | 'stempelungen';
export type WunschberichtOperator = 'eq' | 'ne' | 'in' | 'not_in' | 'lt' | 'le' | 'gt' | 'ge' | 'between' | 'contains' | 'ist_null' | 'nicht_null';
export type WunschberichtFormat = 'csv' | 'xlsx' | 'pdf';

export interface WunschberichtFilter {
  spalte: string;
  operator: WunschberichtOperator;
  wert?: string | number | boolean | (string | number | boolean)[] | null;
  wert_2?: string | number | null;
}

export interface WunschberichtSpec {
  quelle: WunschberichtQuelle;
  spalten: string[];
  filter: WunschberichtFilter[];
  gruppiere_nach: string[];
  von: string;
  bis: string;
}

export interface WunschberichtExport extends WunschberichtSpec {
  format: WunschberichtFormat;
}

export interface WunschberichtSpalteInfo {
  key: string;
  label: string;
  art: string;
  quellen: string[];
  aggregate: boolean;
}

export interface WunschberichtOperatorInfo {
  key: string;
  label: string;
  werte: number;
}

export interface WunschberichtKatalog {
  spalten: WunschberichtSpalteInfo[];
  operatoren: WunschberichtOperatorInfo[];
  operatoren_je_art: Record<string, string[]>;
  max_zeitraum_tage: number;
  max_zeilen: number;
}

export interface WunschberichtAntwort {
  spalten: string[];
  zeilen: (string | null)[][];
  zeilen_anzahl: number;
  zeitraum: string;
  gruppiert_nach: string[];
}

export async function fetchWunschberichtKatalog(): Promise<WunschberichtKatalog> {
  const { data } = await apiClient.get<WunschberichtKatalog>('/analytics/wunschbericht/spalten');
  return data;
}

export async function postWunschbericht(spec: WunschberichtSpec): Promise<WunschberichtAntwort> {
  const { data } = await apiClient.post<WunschberichtAntwort>('/analytics/wunschbericht', spec);
  return data;
}

export async function downloadWunschberichtExport(spec: WunschberichtExport): Promise<{ blob: Blob; filename: string }> {
  const response = await apiClient.post<Blob>('/analytics/wunschbericht/export', spec, {
    responseType: 'blob',
    timeout: 60000,
  });
  const header = response.headers?.['content-disposition'] as string | undefined;
  const filename = parseContentDisposition(header) ?? `TimeStamps_Wunschbericht.${spec.format}`;
  return { blob: response.data as Blob, filename };
}

export async function saveWunschberichtExport(spec: WunschberichtExport): Promise<string> {
  const { blob, filename } = await downloadWunschberichtExport(spec);
  triggerBlobDownload(blob, filename);
  return filename;
}

export async function fetchUebersicht(
  query: AnalyticsQuery
): Promise<AnalyticsUebersicht> {
  const { data } = await apiClient.get<AnalyticsUebersicht>(
    '/analytics/uebersicht',
    { params: query }
  );
  return data;
}

export async function fetchZeitkarte(
  query: {
    zeitraum: ZeitraumTyp;
    stichtag?: string;
    user_id?: string;
  },
  options?: { signal?: AbortSignal }
): Promise<ZeitkarteDaten> {
  const { data } = await apiClient.get<ZeitkarteDaten>(
    '/analytics/zeitkarte',
    {
      params: query,
      ...(options?.signal ? { signal: options.signal } : {}),
    }
  );
  return data;
}

/**
 * Liest den Dateinamen aus Content-Disposition.
 * Bevorzugt filename* (RFC 5987, UTF-8), faellt auf filename= zurueck.
 */
export function parseContentDisposition(header?: string | null): string | null {
  if (!header) return null;
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(header);
  if (utf8?.[1]) {
    try {
      return ohnePfadanteile(decodeURIComponent(utf8[1].trim()));
    } catch {
      // Defekte Prozentkodierung: ASCII-Fallback unten versuchen
    }
  }
  const name = /filename="?([^";]+)"?/i.exec(header)?.[1]?.trim();
  return name ? ohnePfadanteile(name) : null;
}

/** Keine Pfade vom Server-Header ins Download-Attribut: uebrig bleibt nur das letzte Segment. */
function ohnePfadanteile(name: string): string | null {
  return name.split(/[\\/]+/).filter(Boolean).pop() ?? null;
}

function fallbackDateiname(art: ExportArt, query: AnalyticsQuery): string {
  const basis = query.zeitraum === 'woche' ? 'Wochenbericht' : 'Monatsbericht';
  if (art === 'datev') return `TimeStamps_DATEV_Lohnarten_${basis}.csv`;
  return `TimeStamps_${basis}.${art}`;
}

export interface ExportErgebnis {
  blob: Blob;
  filename: string;
}

export async function downloadAnalyticsExport(
  art: ExportArt,
  query: AnalyticsQuery,
  optionen: { encoding?: DatevEncoding } = {}
): Promise<ExportErgebnis> {
  const params: Record<string, unknown> = { ...query };
  if (art === 'datev') {
    params.encoding = optionen.encoding ?? 'utf-8-sig';
  }

  const response = await apiClient.get(`/analytics/export/${art}`, {
    params,
    responseType: 'blob',
    timeout: 60000,
  });
  const header = response.headers?.['content-disposition'] as string | undefined;
  return {
    blob: response.data as Blob,
    filename: parseContentDisposition(header) ?? fallbackDateiname(art, query),
  };
}

/** Startet den Browser-Download eines Blobs (ohne externe Bibliothek). */
export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.rel = 'noopener';
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Objekt-URL erst nach dem Klick freigeben (Firefox braucht den Tick)
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

/** Laedt den Export und startet ihn direkt. */
export async function saveAnalyticsExport(
  art: ExportArt,
  query: AnalyticsQuery,
  optionen: { encoding?: DatevEncoding } = {}
): Promise<string> {
  const { blob, filename } = await downloadAnalyticsExport(art, query, optionen);
  triggerBlobDownload(blob, filename);
  return filename;
}

export async function saveZeitkartePdf(query: {
  zeitraum: ZeitraumTyp;
  stichtag?: string;
  user_id?: string;
  modus: 'bewertet' | 'rohstempel';
}): Promise<string> {
  const response = await apiClient.get('/analytics/zeitkarte/pdf', {
    params: query,
    responseType: 'blob',
    timeout: 60000,
  });
  const header = response.headers?.['content-disposition'] as string | undefined;
  const filename =
    parseContentDisposition(header) ??
    `TimeStamps_Zeitkarte_${query.stichtag ?? 'aktuell'}_${query.modus}.pdf`;
  triggerBlobDownload(response.data as Blob, filename);
  return filename;
}

export interface PortfolioExportQuery {
  von_datum?: string;
  bis_datum?: string;
  user_id?: string;
  kolonne_id?: string;
  auftrag_id?: string;
  bereich?: 'laufend' | 'abgeschlossen' | 'alle';
  modus?: 'kompakt' | 'detail';
  perspektive?: 'auftrag' | 'mitarbeiter';
  kategorie?: 'alle' | 'urlaub' | 'krank' | 'ausgleich' | 'sonstige';
}

export interface LeistungsnachweisOrderItem {
  auftrag_id: string;
  nummer: string | null;
  name: string;
  kunde: string | null;
  status: string;
  typ: string;
  kolonne_name: string | null;
  budget_stunden: number | null;
  ist_stunden: number;
  produktiv_stunden: number;
  unproduktiv_stunden: number;
  produktivitaet_prozent: number;
  rest_stunden: number | null;
  auslastung_prozent: number | null;
  soll_ist_status: 'im_plan' | 'achtung' | 'ueberschritten';
  buchungen_anzahl: number;
  regieberichte_gesamt: number;
  regieberichte_signiert: number;
  vma_eur: number;
  uebernachtungen: number;
  uebernachtung_eur: number;
  kilometer: number;
  lohnkosten_eur?: number;
  leistungen?: { bezeichnung: string; ist_stunden: number; produktiv_stunden: number; buchungen: number }[];
  mitarbeiter?: { name: string; ist_stunden: number; buchungen: number }[];
  bautagesberichte?: { nummer: string; titel: string | null; status: string }[];
}

export interface LeistungsnachweisResponse {
  zeitraum: { von: string; bis: string };
  bereich: string;
  modus: string;
  finanzen_sichtbar: boolean;
  bmf_aktualitaet: BmfAktualitaetZeitraum;
  auswaehlbare_mitarbeiter: { user_id: string; name: string; personalnummer: string | null }[];
  auftraege: LeistungsnachweisOrderItem[];
  summe: {
    auftraege: number;
    budget_stunden: number;
    ist_stunden: number;
    produktiv_stunden: number;
    unproduktiv_stunden: number;
    produktivitaet_prozent: number;
    vma_eur: number;
    uebernachtung_eur: number;
    lohnkosten_eur: number | null;
  };
}

export interface FehlzeitenEmpItem {
  user_id: string;
  name: string;
  personalnummer: string | null;
  soll_stunden: number;
  urlaub_tage: number;
  urlaub_stunden: number;
  krank_lfz_tage: number;
  krank_lfz_stunden: number;
  krank_ohne_lfz_tage: number;
  krank_ohne_lfz_stunden: number;
  fza_tage: number;
  fza_stunden: number;
  sonstige_tage: number;
  sonstige_stunden: number;
  krank_episoden: number;
  gesamt_tage: number;
  gesamt_stunden: number;
  krank_quote_prozent: number;
  ausfall_quote_prozent: number;
  bradford_faktor: number;
}

export interface FehlzeitenResponse {
  zeitraum: { von: string; bis: string };
  kategorie: string;
  auswaehlbare_mitarbeiter: { user_id: string; name: string; personalnummer: string | null }[];
  mitarbeiter: FehlzeitenEmpItem[];
  zeitreihe: {
    label: string;
    urlaub_tage: number;
    krank_tage: number;
    fza_tage: number;
    sonstige_tage: number;
  }[];
  efzg_ueberwachung?: EfzgUeberwachungBlock | null;
  summe: {
    mitarbeiter: number;
    urlaub_tage: number;
    krank_lfz_tage: number;
    krank_ohne_lfz_tage: number;
    fza_tage: number;
    sonstige_tage: number;
    gesamt_tage: number;
    krank_quote_prozent: number;
    ausfall_quote_prozent: number;
  };
}

export interface ArbeitsnachweisMitarbeiter {
  user_id: string;
  name: string;
  personalnummer: string | null;
  kolonne_id: string | null;
  tage: number;
  soll_stunden: number;
  ist_stunden: number;
  saldo_stunden: number;
  pause_minuten: number;
  urlaub_stunden: number;
  krank_stunden: number;
  nacht_stunden: number;
  sonntag_stunden: number;
  feiertag_stunden: number;
  pausen_verstoesse: number;
  tages_verstoesse: number;
  ruhezeit_verstoesse: number;
  compliance_status: string;
}

export interface EfzgHinweisItem {
  user_id: string;
  name: string;
  krank_kalendertage: number;
  ueber_42_tage: boolean;
  hinweis?: string | null;
}

export interface ArbeitsnachweisResponse {
  zeitraum: { von: string; bis: string };
  rolle_hinweis?: string | null;
  auswaehlbare_mitarbeiter: { user_id: string; name: string; personalnummer: string | null }[];
  mitarbeiter: ArbeitsnachweisMitarbeiter[];
  summe: {
    mitarbeiter: number;
    soll_stunden: number;
    ist_stunden: number;
    saldo_stunden: number;
    urlaub_stunden: number;
    krank_stunden: number;
    nacht_stunden: number;
    sonntag_stunden: number;
    feiertag_stunden: number;
    arbzg_verstoesse: number;
    compliance_status: string;
  };
  efzg_hinweise?: EfzgHinweisItem[];
}

export async function fetchArbeitsnachweis(
  query: PortfolioExportQuery,
  options?: { signal?: AbortSignal }
): Promise<ArbeitsnachweisResponse> {
  const { data } = await apiClient.get<ArbeitsnachweisResponse>('/analytics/arbeitsnachweis', {
    params: { ...query, format: 'json' },
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

export async function fetchLeistungsnachweis(
  query: PortfolioExportQuery,
  options?: { signal?: AbortSignal }
): Promise<LeistungsnachweisResponse> {
  const { data } = await apiClient.get<LeistungsnachweisResponse>('/analytics/leistungsnachweis', {
    params: { ...query, format: 'json' },
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

export async function fetchFehlzeitenstatistik(
  query: PortfolioExportQuery,
  options?: { signal?: AbortSignal }
): Promise<FehlzeitenResponse> {
  const { data } = await apiClient.get<FehlzeitenResponse>('/analytics/fehlzeiten', {
    params: { ...query, format: 'json' },
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

/** Auch 4xx kommen als Blob (responseType 'blob'): detail bliebe unsichtbar, der Nutzer saehe "Request failed with status code 422". */
async function leseBlobDetail(error: unknown): Promise<unknown> {
  const daten = (error as { response?: { data?: unknown } } | null)?.response?.data;
  if (!(daten instanceof Blob)) return error;
  try {
    const text = detailToMessage((JSON.parse(await daten.text()) as { detail?: unknown }).detail);
    if (text) return new Error(text);
  } catch {
    // Blob ohne lesbares JSON: Original-Fehler weiterreichen
  }
  return error;
}

export async function savePortfolioExport(
  endpoint: '/analytics/arbeitsnachweis' | '/analytics/leistungsnachweis' | '/analytics/fehlzeiten',
  fmt: 'csv' | 'xlsx' | 'pdf',
  query: PortfolioExportQuery
): Promise<string> {
  try {
    const response = await apiClient.get(endpoint, {
      params: { ...query, format: fmt },
      responseType: 'blob',
      timeout: 60000,
    });
    const header = response.headers?.['content-disposition'] as string | undefined;
    const fallback = `TimeStamps_Bericht.${fmt}`;
    const filename = parseContentDisposition(header) ?? fallback;
    triggerBlobDownload(response.data as Blob, filename);
    return filename;
  } catch (error) {
    throw await leseBlobDetail(error);
  }
}
