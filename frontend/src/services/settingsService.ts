/**
 * Settings Service
 * Mandanten-Einstellungen (nur Admin): SMTP-Mailversand und Mindestlohn.
 * PUT /settings/mail und POST /settings/mail/test teilen sich denselben Body
 * (Test prüft exakt die Formularwerte, ohne sie zu speichern).
 */

import { apiClient } from './api';
import type {
  MailSettings,
  MailSettingsRequest,
  MailTestResponse,
  MindestlohnSettings,
  MindestlohnRequest,
  BrandingSettings,
  BrandingSettingsRequest,
  ArbzgZeitzoneSettings,
  ClockDriftSettings,
  ZeitquelleSettings,
  ZeitquelleTestResponse,
} from '../types';

export function fetchMailSettings(): Promise<MailSettings> {
  return apiClient.get<MailSettings>('/settings/mail').then((res) => res.data);
}

export function saveMailSettings(settings: MailSettingsRequest): Promise<MailSettings> {
  return apiClient.put<MailSettings>('/settings/mail', settings).then((res) => res.data);
}

/** Zurück auf Server-Voreinstellungen (204, kein Body). */
export function deleteMailSettings(): Promise<void> {
  return apiClient.delete('/settings/mail').then(() => undefined);
}

/** Ohne Werte prüft der Server den gerade aktiven Mailserver. */
export function testMailSettings(settings?: MailSettingsRequest): Promise<MailTestResponse> {
  return apiClient.post<MailTestResponse>('/settings/mail/test', settings).then((res) => res.data);
}

export function fetchMindestlohn(): Promise<MindestlohnSettings> {
  return apiClient.get<MindestlohnSettings>('/settings/mindestlohn').then((res) => res.data);
}

export function saveMindestlohn(settings: MindestlohnRequest): Promise<MindestlohnSettings> {
  return apiClient.put<MindestlohnSettings>('/settings/mindestlohn', settings).then((res) => res.data);
}

export function fetchTenantBranding(): Promise<BrandingSettings> {
  return apiClient.get<BrandingSettings>('/branding').then((res) => res.data);
}

export function fetchAdminBranding(): Promise<BrandingSettings> {
  return apiClient.get<BrandingSettings>('/settings/branding').then((res) => res.data);
}

export function saveAdminBranding(settings: BrandingSettingsRequest): Promise<BrandingSettings> {
  return apiClient.put<BrandingSettings>('/settings/branding', settings).then((res) => res.data);
}

// ===== Wave 6: ArbZG-Zeitzone + Clock-Drift-Policy (nur Admin) =====

export function fetchArbzgZeitzone(): Promise<ArbzgZeitzoneSettings> {
  return apiClient.get<ArbzgZeitzoneSettings>('/settings/arbzg').then((res) => res.data);
}

export function saveArbzgZeitzone(settings: ArbzgZeitzoneSettings): Promise<ArbzgZeitzoneSettings> {
  return apiClient.put<ArbzgZeitzoneSettings>('/settings/arbzg', settings).then((res) => res.data);
}

export function fetchClockDrift(): Promise<ClockDriftSettings> {
  return apiClient.get<ClockDriftSettings>('/settings/clock-drift').then((res) => res.data);
}

export function saveClockDrift(settings: ClockDriftSettings): Promise<ClockDriftSettings> {
  return apiClient.put<ClockDriftSettings>('/settings/clock-drift', settings).then((res) => res.data);
}

export function fetchZeitquelle(): Promise<ZeitquelleSettings> {
  return apiClient.get<ZeitquelleSettings>('/settings/zeitquelle').then((res) => res.data);
}

export function saveZeitquelle(settings: ZeitquelleSettings): Promise<ZeitquelleSettings> {
  return apiClient.put<ZeitquelleSettings>('/settings/zeitquelle', settings).then((res) => res.data);
}

export function testZeitquelle(zeitserverHosts?: string): Promise<ZeitquelleTestResponse> {
  return apiClient
    .post<ZeitquelleTestResponse>('/settings/zeitquelle/test', {
      zeitserver_hosts: zeitserverHosts || undefined,
    })
    .then((res) => res.data);
}
