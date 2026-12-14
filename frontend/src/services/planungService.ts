/**
 * Planung-API (MS 9) unter /planung — Vertragsdokument:
 * timestamps/docs/features/ms9-ressourcenplaner.md, Abschnitt 5.
 * Termine, Konflikte, Kapazität, Sichtbarkeit der Mitarbeitende, Horizont
 * und Serien. Stammdaten: planungRessourcenService.ts, Maschinenzeiten:
 * planungMaschinenzeitService.ts.
 * Blockierende Konflikte antwortet die API mit HTTP 409 und
 * {detail: {message, konflikte}} — Auswertung über getKonfliktFehler().
 */

import axios from 'axios';
import apiClient from './api';
import type {
  Horizont,
  Kapazitaet,
  KapazitaetFilter,
  Konflikt,
  KonfliktFehler,
  PlanungEinstellung,
  PlanungEinstellungIn,
  Ressource,
  Serie,
  SerieGeneriert,
  SerieGenerierenIn,
  SerieIn,
  SerienVorschau,
  SerienZeitraum,
  Termin,
  TerminAntwort,
  TerminErsetzenIn,
  TerminFilter,
  TerminIn,
  TerminStatusIn,
  Zeitfenster,
} from '../types/planung';

const BASE = '/planung';

export type QueryWert = string | number | boolean | Date | readonly (string | number)[] | null | undefined;

/**
 * Query-String ohne leere Parameter: Date-Werte (von/bis) werden ISO-8601 UTC,
 * Listen kommasepariert. Ohne Werte entsteht ein leerer String.
 */
export function buildQuery(params: Record<string, QueryWert>): string {
  const teile = Object.entries(params).flatMap(([schluessel, wert]) => {
    if (wert === null || wert === undefined || wert === '') return [];
    const text = Array.isArray(wert)
      ? wert.join(',')
      : String(wert instanceof Date ? wert.toISOString() : wert);
    return text === '' ? [] : [`${encodeURIComponent(schluessel)}=${encodeURIComponent(text)}`];
  });
  return teile.length > 0 ? `?${teile.join('&')}` : '';
}

/**
 * Meldung und Konflikte einer 409-Antwort ({detail: {message, konflikte}}).
 * null bei jedem anderen Fehler — auch bei einer 409 mit reinem Text-Detail
 * (z. B. überschneidende Stundensätze), die getErrorMessage() anzeigt.
 */
export function getKonfliktFehler(error: unknown): KonfliktFehler | null {
  if (!axios.isAxiosError(error) || error.response?.status !== 409) return null;
  const detail: unknown = error.response.data?.detail;
  if (typeof detail !== 'object' || detail === null) return null;
  const { message, konflikte } = detail as Partial<KonfliktFehler>;
  if (typeof message !== 'string' || !Array.isArray(konflikte)) return null;
  return { message, konflikte };
}

// ===== Termine (Planer) =====

export async function listEintraege(filter: TerminFilter): Promise<Termin[]> {
  const { data } = await apiClient.get<Termin[]>(`${BASE}/eintraege${buildQuery(filter)}`);
  return data;
}

/** Wird immer gespeichert (als entwurf), auch mit blockierenden Konflikten — diese stehen in der Antwort. */
export async function createEintrag(data: TerminIn): Promise<TerminAntwort> {
  const { data: antwort } = await apiClient.post<TerminAntwort>(`${BASE}/eintraege`, data);
  return antwort;
}

export async function getEintrag(id: string): Promise<Termin> {
  const { data } = await apiClient.get<Termin>(`${BASE}/eintraege/${id}`);
  return data;
}

/**
 * Ein entwurf wird immer gespeichert; in jedem anderen Status antwortet ein
 * blockierender Konflikt mit 409 (getKonfliktFehler). force = true speichert
 * trotzdem — der Audit-Trail hält das fest.
 */
export async function patchEintrag(
  id: string,
  data: Partial<TerminIn>,
  force = false
): Promise<TerminAntwort> {
  const { data: antwort } = await apiClient.patch<TerminAntwort>(
    `${BASE}/eintraege/${id}${buildQuery({ force: force || undefined })}`,
    data
  );
  return antwort;
}

export async function eintragStatusAendern(id: string, data: TerminStatusIn): Promise<TerminAntwort> {
  const { data: antwort } = await apiClient.post<TerminAntwort>(`${BASE}/eintraege/${id}/status`, data);
  return antwort;
}

export async function eintragKonflikte(id: string): Promise<Konflikt[]> {
  const { data } = await apiClient.get<Konflikt[]>(`${BASE}/eintraege/${id}/konflikte`);
  return data;
}

/** Ressourcen, die eine belegte Ressource vertreten könnten (Ersatz-Vorschläge). */
export async function eintragErsatz(id: string, ressourceId: string): Promise<Ressource[]> {
  const { data } = await apiClient.get<Ressource[]>(
    `${BASE}/eintraege/${id}/ersatz${buildQuery({ ressource_id: ressourceId })}`
  );
  return data;
}

export async function eintragErsetzen(id: string, data: TerminErsetzenIn): Promise<TerminAntwort> {
  const { data: antwort } = await apiClient.post<TerminAntwort>(`${BASE}/eintraege/${id}/ersetzen`, data);
  return antwort;
}

export async function listKonflikte(filter: Zeitfenster): Promise<Konflikt[]> {
  const { data } = await apiClient.get<Konflikt[]>(`${BASE}/konflikte${buildQuery(filter)}`);
  return data;
}

export async function getKapazitaet(filter: KapazitaetFilter): Promise<Kapazitaet> {
  const { data } = await apiClient.get<Kapazitaet>(`${BASE}/kapazitaet${buildQuery(filter)}`);
  return data;
}

// ===== Sichtbarkeit der Mitarbeitenden =====

/** Nur eigene, freigegebene Termine innerhalb des Sichtbarkeits-Horizonts. */
export async function getMeineTermine(filter: Zeitfenster): Promise<Termin[]> {
  const { data } = await apiClient.get<Termin[]>(`${BASE}/meine-termine${buildQuery(filter)}`);
  return data;
}

export async function bestaetigeTermin(id: string): Promise<Termin> {
  const { data } = await apiClient.post<Termin>(`${BASE}/meine-termine/${id}/bestaetigen`);
  return data;
}

export async function getHorizont(): Promise<Horizont> {
  const { data } = await apiClient.get<Horizont>(`${BASE}/horizont`);
  return data;
}

// ===== Einstellungen (Planer) =====

/** Ohne kolonneId der Mandantenwert; sonst der Wert der Kolonne (geerbt = folgt dem Mandanten). */
export async function getEinstellungen(kolonneId?: string | null): Promise<PlanungEinstellung> {
  const { data } = await apiClient.get<PlanungEinstellung>(
    `${BASE}/einstellungen${buildQuery({ kolonne_id: kolonneId ?? undefined })}`
  );
  return data;
}

export async function putEinstellungen(data: PlanungEinstellungIn): Promise<PlanungEinstellung> {
  const { data: antwort } = await apiClient.put<PlanungEinstellung>(`${BASE}/einstellungen`, data);
  return antwort;
}

// ===== Serien (Planer) =====

export async function listSerien(filter: { ist_aktiv?: boolean } = {}): Promise<Serie[]> {
  const { data } = await apiClient.get<Serie[]>(`${BASE}/serien${buildQuery(filter)}`);
  return data;
}

export async function createSerie(data: SerieIn): Promise<Serie> {
  const { data: antwort } = await apiClient.post<Serie>(`${BASE}/serien`, data);
  return antwort;
}

export async function getSerie(id: string): Promise<Serie> {
  const { data } = await apiClient.get<Serie>(`${BASE}/serien/${id}`);
  return data;
}

export async function patchSerie(
  id: string,
  data: Partial<SerieIn> & { ist_aktiv?: boolean }
): Promise<Serie> {
  const { data: antwort } = await apiClient.patch<Serie>(`${BASE}/serien/${id}`, data);
  return antwort;
}

/** Vorschau der Serientermine bis zum Kalendertag `bis`, ohne etwas anzulegen. */
export async function serieVorschau(id: string, zeitraum: SerienZeitraum): Promise<SerienVorschau> {
  const { data } = await apiClient.post<SerienVorschau>(`${BASE}/serien/${id}/vorschau`, zeitraum);
  return data;
}

export async function serieGenerieren(id: string, data: SerieGenerierenIn): Promise<SerieGeneriert> {
  const { data: antwort } = await apiClient.post<SerieGeneriert>(`${BASE}/serien/${id}/generieren`, data);
  return antwort;
}
