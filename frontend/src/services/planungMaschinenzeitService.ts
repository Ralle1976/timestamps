/**
 * Planung-API: Maschinenzeiten (MS 9) — Ist-Stunden einer Maschine auf
 * einem Auftrag, Korrektur nur per Storno, Nachkalkulation je Auftrag.
 * Vertragsdokument: timestamps/docs/features/ms9-ressourcenplaner.md, Abschnitt 5.
 * Ein zweiter laufender Eintrag derselben Maschine antwortet mit 409.
 */

import apiClient from './api';
import { buildQuery } from './planungService';
import type {
  Maschinenzeit,
  MaschinenzeitFilter,
  MaschinenzeitIn,
  Nachkalkulation,
} from '../types/planung';

const BASE = '/planung/maschinenzeiten';

export async function listMaschinenzeiten(filter: MaschinenzeitFilter = {}): Promise<Maschinenzeit[]> {
  const { data } = await apiClient.get<Maschinenzeit[]>(`${BASE}${buildQuery(filter)}`);
  return data;
}

export async function createMaschinenzeit(data: MaschinenzeitIn): Promise<Maschinenzeit> {
  const { data: antwort } = await apiClient.post<Maschinenzeit>(BASE, data);
  return antwort;
}

export async function storniereMaschinenzeit(id: string, grund: string): Promise<Maschinenzeit> {
  const { data: antwort } = await apiClient.post<Maschinenzeit>(`${BASE}/${id}/storno`, { grund });
  return antwort;
}

/** Kosten je Auftrag; Posten ohne gültigen Satz werden gezählt, nicht bewertet. */
export async function getNachkalkulation(auftragId: string): Promise<Nachkalkulation> {
  const { data } = await apiClient.get<Nachkalkulation>(`${BASE}/auftrag/${auftragId}`);
  return data;
}
