/**
 * Aussendienst-Pro-Service (MS 14)
 * Felder an Auftragsbuchungen (Fahrtzeit/KM/VMA/Ausloese), Regieberichte
 * mit Signatur + PDF und die Admin-Einstellungen (Flag + Branchen-Presets).
 */

import { apiClient } from './api';
import type {
  AussendienstFelder,
  AussendienstFelderPut,
  AussendienstSettings,
  AussendienstStatus,
  Regiebericht,
  RegieberichtCreatePayload,
  RegieberichtSignaturPayload,
  RegieberichtUpdatePayload,
  Vorschlag,
} from '../types';

/** Modul aktiv? (alle Rollen — steuert UI-Gating ohne 403-Risiko) */
export function fetchAussendienstStatus(): Promise<AussendienstStatus> {
  return apiClient.get<AussendienstStatus>('/aussendienst/status').then((res) => res.data);
}

export function fetchVorschlag(zeitbuchungId: string): Promise<Vorschlag> {
  return apiClient
    .get<Vorschlag>(`/aussendienst/buchungen/${zeitbuchungId}/vorschlag`)
    .then((res) => res.data);
}

export function fetchAussendienstFelder(
  zeitbuchungId: string
): Promise<AussendienstFelder | null> {
  return apiClient
    .get<AussendienstFelder | null>(`/aussendienst/buchungen/${zeitbuchungId}`)
    .then((res) => res.data);
}

/** Upsert; ausgelassene Felder bleiben unverändert. */
export function saveAussendienstFelder(
  zeitbuchungId: string,
  felder: AussendienstFelderPut
): Promise<AussendienstFelder> {
  return apiClient
    .put<AussendienstFelder>(`/aussendienst/buchungen/${zeitbuchungId}`, felder)
    .then((res) => res.data);
}

export function fetchRegieberichte(auftragId?: string): Promise<Regiebericht[]> {
  return apiClient
    .get<Regiebericht[]>('/aussendienst/regieberichte', {
      params: auftragId ? { auftrag_id: auftragId } : undefined,
    })
    .then((res) => res.data);
}

export function fetchRegiebericht(berichtId: string): Promise<Regiebericht> {
  return apiClient
    .get<Regiebericht>(`/aussendienst/regieberichte/${berichtId}`)
    .then((res) => res.data);
}

export function createRegiebericht(
  payload: RegieberichtCreatePayload
): Promise<Regiebericht> {
  return apiClient
    .post<Regiebericht>('/aussendienst/regieberichte', payload)
    .then((res) => res.data);
}

/** Nur im Status 'offen' — danach: Storno + Neuanlage. */
export function updateRegiebericht(
  berichtId: string,
  payload: RegieberichtUpdatePayload
): Promise<Regiebericht> {
  return apiClient
    .put<Regiebericht>(`/aussendienst/regieberichte/${berichtId}`, payload)
    .then((res) => res.data);
}

export function signRegiebericht(
  berichtId: string,
  payload: RegieberichtSignaturPayload
): Promise<Regiebericht> {
  return apiClient
    .post<Regiebericht>(`/aussendienst/regieberichte/${berichtId}/signatur`, payload)
    .then((res) => res.data);
}

/** PDF-Download (Blob) — der Dateiname wird clientseitig aus der Bericht-Nummer gesetzt. */
export function fetchRegieberichtPdf(berichtId: string): Promise<Blob> {
  return apiClient
    .get<Blob>(`/aussendienst/regieberichte/${berichtId}/pdf`, {
      responseType: 'blob',
    })
    .then((res) => res.data);
}

/** Storno statt Löschung (GoBD) — Grund ist Pflicht (min. 5 Zeichen). */
export function stornoRegiebericht(berichtId: string, grund: string): Promise<void> {
  return apiClient
    .delete(`/aussendienst/regieberichte/${berichtId}`, { params: { grund } })
    .then(() => undefined);
}

// ---------- Admin-Einstellungen ----------

export function fetchAussendienstSettings(): Promise<AussendienstSettings> {
  return apiClient
    .get<AussendienstSettings>('/settings/aussendienst')
    .then((res) => res.data);
}

export function saveAussendienstSettings(aktiv: boolean): Promise<AussendienstSettings> {
  return apiClient
    .put<AussendienstSettings>('/settings/aussendienst', {
      aussendienst_pro_aktiv: aktiv,
    })
    .then((res) => res.data);
}

export function applyBranchenPreset(key: string): Promise<AussendienstSettings> {
  return apiClient
    .post<AussendienstSettings>(`/settings/aussendienst/preset/${key}`)
    .then((res) => res.data);
}
