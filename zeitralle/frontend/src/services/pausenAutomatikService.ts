/**
 * Pausenautomatik Service (MS 13)
 * Einstellungen, Vorschau (schreibt nichts) und Ausfuehren. Die Automatik
 * dokumentiert die Soll-Pause; sie ersetzt nicht, dass der Arbeitgeber sie
 * tatsaechlich gewaehrt.
 */

import { apiClient } from './api';
import type {
  PausenAutomatikEinstellungen,
  PausenAutomatikErgebnis,
  PausenAutomatikPruefenRequest,
} from '../types';

const BASIS = '/pausen-automatik';

export function fetchPausenAutomatik(): Promise<PausenAutomatikEinstellungen> {
  return apiClient.get<PausenAutomatikEinstellungen>(`${BASIS}/einstellungen`).then((res) => res.data);
}

export function savePausenAutomatik(
  request: PausenAutomatikEinstellungen
): Promise<PausenAutomatikEinstellungen> {
  return apiClient
    .put<PausenAutomatikEinstellungen>(`${BASIS}/einstellungen`, request)
    .then((res) => res.data);
}

export function previewPausenAutomatik(
  request: PausenAutomatikPruefenRequest
): Promise<PausenAutomatikErgebnis> {
  return apiClient.post<PausenAutomatikErgebnis>(`${BASIS}/vorschau`, request).then((res) => res.data);
}

export function runPausenAutomatik(
  request: PausenAutomatikPruefenRequest
): Promise<PausenAutomatikErgebnis> {
  return apiClient.post<PausenAutomatikErgebnis>(`${BASIS}/ausfuehren`, request).then((res) => res.data);
}
