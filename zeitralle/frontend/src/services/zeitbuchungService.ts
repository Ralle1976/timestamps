/**
 * Zeitbuchung Service (MS 2, Schicht B)
 * Auftrags-/Leistungsbuchung neben der Anwesenheit (Schicht A, zeiteintrag):
 * Start in drei Modi (Einzelbuchung, Kolonne mit individuellem Ab-/Zuwählen,
 * Multikolonne), Beenden, Notiz-Korrektur und GoBD-Storno.
 */

import apiClient from './api';
import type {
  GpsCaptureFields,
  Zeitbuchung,
  ZeitbuchungBeendenPayload,
  ZeitbuchungStartPayload,
  ZeitbuchungUmstempelnPayload,
} from '../types';

/** Start einer Auftragsbuchung — Antwort: erzeugte Buchungen (Kolonne → mehrere). */
export async function startZeitbuchung(payload: ZeitbuchungStartPayload): Promise<Zeitbuchung[]> {
  const response = await apiClient.post<Zeitbuchung[]>('/zeitbuchungen', payload);
  return response.data;
}

/**
 * Buchungs-Historie. Eigene Buchungen für alle; fremde Mitarbeiter oder
 * auftragsbezogene Filter nur für admin/kolonnenführer (sonst 403).
 */
export async function listZeitbuchungen(params?: {
  mitarbeiter_id?: string;
  auftrag_id?: string;
  limit?: number;
}): Promise<Zeitbuchung[]> {
  const response = await apiClient.get<Zeitbuchung[]>('/zeitbuchungen', { params });
  return response.data;
}

/** Aktive (offene) Buchung des angemeldeten Nutzers — max. eine je Mitarbeiter. */
export async function getAktiveZeitbuchungen(): Promise<Zeitbuchung[]> {
  const response = await apiClient.get<Zeitbuchung[]>('/zeitbuchungen/aktiv');
  return response.data;
}

/** Offene Buchung beenden (end = now, optional abweichender Ende-Zeitpunkt & GPS). */
export async function beendeZeitbuchung(
  id: string,
  end?: string,
  gps?: Partial<GpsCaptureFields>
): Promise<Zeitbuchung> {
  const body: ZeitbuchungBeendenPayload = {
    end: end ?? null,
    ...(gps ?? {}),
  };
  const response = await apiClient.patch<Zeitbuchung>(`/zeitbuchungen/${id}/beenden`, body);
  return response.data;
}

/** Atomares Umstempeln auf den naechsten Auftrag (Ende + neuer Start + GPS-Wegpunkte). */
export async function umstempelnZeitbuchung(
  payload: ZeitbuchungUmstempelnPayload
): Promise<Zeitbuchung[]> {
  const response = await apiClient.post<Zeitbuchung[]>('/zeitbuchungen/umstempeln', payload);
  return response.data;
}

/** Notiz einer (offenen oder beendeten) Buchung korrigieren (unterstuetzt Intern + Kundenrelevant). */
export async function updateZeitbuchungNotiz(
  id: string,
  notizOrPayload:
    | string
    | {
        notiz?: string;
        intern_notiz?: string;
        kunden_leistungsbeschreibung?: string;
      }
): Promise<Zeitbuchung> {
  const body =
    typeof notizOrPayload === 'string'
      ? { notiz: notizOrPayload, intern_notiz: notizOrPayload }
      : notizOrPayload;
  const response = await apiClient.patch<Zeitbuchung>(`/zeitbuchungen/${id}`, body);
  return response.data;
}

/** Storno statt Löschen (GoBD) — Grund ist Pflicht (Backend: min. 5 Zeichen). */
export async function stornoZeitbuchung(id: string, grund: string): Promise<void> {
  await apiClient.delete(`/zeitbuchungen/${id}`, {
    params: { grund },
  });
}
