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
