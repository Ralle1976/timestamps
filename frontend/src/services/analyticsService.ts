/**
 * Analytics-Service
 * Laedt die Wochen-/Monatsauswertung und die CSV/DATEV/PDF-Exporte.
 * Die Exporte kommen als Blob mit serverseitigem Content-Disposition;
 * der Dateiname wird daraus gelesen (kein Client-Raten).
 */

import { apiClient } from './api';
import type {
  AnalyticsQuery,
  AnalyticsUebersicht,
  DatevEncoding,
  ExportArt,
  ZeitkarteDaten,
  ZeitraumTyp,
} from '../types/analytics';

export async function fetchUebersicht(
  query: AnalyticsQuery
): Promise<AnalyticsUebersicht> {
  const { data } = await apiClient.get<AnalyticsUebersicht>(
    '/analytics/uebersicht',
    { params: query }
  );
  return data;
}

export async function fetchZeitkarte(query: {
  zeitraum: ZeitraumTyp;
  stichtag?: string;
  user_id?: string;
}): Promise<ZeitkarteDaten> {
  const { data } = await apiClient.get<ZeitkarteDaten>(
    '/analytics/zeitkarte',
    { params: query }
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
      return decodeURIComponent(utf8[1].trim());
    } catch {
      // Defekte Prozentkodierung: ASCII-Fallback unten versuchen
    }
  }
  const ascii = /filename="?([^";]+)"?/i.exec(header);
  return ascii?.[1]?.trim() ?? null;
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

export interface BmfAktualitaetInfo {
  stand_jahr: number;
  bmf_schreiben_datum: string;
  gueltig_ab: string;
  quelle_url: string;
  veraltet: boolean;
  warnung: string;
}

export interface LeistungsnachweisResponse {
  zeitraum: { von: string; bis: string };
  bereich: string;
  modus: string;
  finanzen_sichtbar: boolean;
  bmf_aktualitaet: BmfAktualitaetInfo;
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

export interface VmaPauschaleLand {
  code: string;
  land: string;
  stadt: string | null;
  vma_24h_eur: string;
  vma_8h_eur: string;
  uebernachtung_eur: string;
  waehrung: string;
}

export async function fetchLeistungsnachweis(
  query: PortfolioExportQuery
): Promise<LeistungsnachweisResponse> {
  const { data } = await apiClient.get<LeistungsnachweisResponse>('/analytics/leistungsnachweis', {
    params: { ...query, format: 'json' },
  });
  return data;
}

export async function fetchFehlzeitenstatistik(
  query: PortfolioExportQuery
): Promise<FehlzeitenResponse> {
  const { data } = await apiClient.get<FehlzeitenResponse>('/analytics/fehlzeiten', {
    params: { ...query, format: 'json' },
  });
  return data;
}

export async function fetchVmaPauschalen(): Promise<{
  bmf_aktualitaet: BmfAktualitaetInfo;
  pauschalen: VmaPauschaleLand[];
}> {
  const { data } = await apiClient.get('/aussendienst/vma-pauschalen');
  return data;
}

export async function savePortfolioExport(
  endpoint: '/analytics/arbeitsnachweis' | '/analytics/leistungsnachweis' | '/analytics/fehlzeiten',
  fmt: 'csv' | 'xlsx' | 'pdf',
  query: PortfolioExportQuery
): Promise<string> {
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
}
