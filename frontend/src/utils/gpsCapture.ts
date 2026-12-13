/**
 * Non-blocking W3C / iOS / Android GPS-Erfassung & DSGVO-Einwilligungshilfe.
 *
 * Klassifiziert W3C-Antworten ehrlich inkl. Android Fused-Location-/Netzwerk-Streukreis
 * und schützt den Stempelfluss davor, durch fehlende Berechtigungen, Innenraum-Timeout
 * oder Browser-Blockaden hängen zu bleiben.
 */
import type {
  GpsCaptureFields,
  GpsPlatform,
  GpsPolicy,
  GpsSourceHint,
  GpsStatus,
} from '../types';

export const GPS_CONSENT_STORAGE_KEY = 'timestamps_gps_consent_v1';

const MOBILE_GNSS_THRESHOLD_M = 65;
const DESKTOP_GNSS_THRESHOLD_M = 25;

export function detectLocationPlatform(): GpsPlatform {
  if (typeof navigator === 'undefined') return 'desktop';
  const ua = (navigator.userAgent || '').toLowerCase();
  if (/android/.test(ua)) return 'android';
  const isTouchMac =
    typeof navigator.platform === 'string' &&
    navigator.platform === 'MacIntel' &&
    (navigator.maxTouchPoints || 0) > 1;
  if (/iphone|ipad|ipod/.test(ua) || isTouchMac) return 'ios';
  return 'desktop';
}

export function readGpsConsentChoice(): boolean | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.localStorage.getItem(GPS_CONSENT_STORAGE_KEY);
    if (raw === 'granted') return true;
    if (raw === 'skipped') return false;
  } catch {
    // ignore storage restriction
  }
  return null;
}

export function saveGpsConsentChoice(granted: boolean): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(GPS_CONSENT_STORAGE_KEY, granted ? 'granted' : 'skipped');
  } catch {
    // ignore storage restriction
  }
}

export function clearGpsConsentChoice(): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(GPS_CONSENT_STORAGE_KEY);
  } catch {
    // ignore storage restriction
  }
}

export function classifyClientFix(
  lat: number,
  lng: number,
  accuracyM: number | null,
  platform: GpsPlatform,
  maxAccuracyM: number,
  zweck: string
): GpsCaptureFields {
  const threshold = platform === 'desktop' ? DESKTOP_GNSS_THRESHOLD_M : MOBILE_GNSS_THRESHOLD_M;
  const sourceHint: GpsSourceHint =
    accuracyM !== null && accuracyM <= threshold
      ? 'gnss_candidate'
      : 'fused_or_network_possible';
  const status: GpsStatus =
    sourceHint === 'gnss_candidate' && (accuracyM === null || accuracyM <= maxAccuracyM)
      ? 'captured_high_accuracy'
      : 'captured_coarse_or_fused';

  return {
    gps_lat: Number(lat.toFixed(7)),
    gps_lng: Number(lng.toFixed(7)),
    gps_accuracy_m: accuracyM !== null ? Math.round(accuracyM * 10) / 10 : null,
    gps_status: status,
    gps_source_hint: sourceHint,
    gps_platform: platform,
    gps_consent: true,
    gps_zweck: zweck,
  };
}

export async function captureGpsForStamp(options: {
  policy: GpsPolicy | null;
  consentGranted: boolean | null;
  zweck?: string;
  timeoutMs?: number;
}): Promise<GpsCaptureFields> {
  const {
    policy,
    consentGranted,
    zweck = 'Arbeitszeit- & Auftrags-Nachweis',
    timeoutMs = 7500,
  } = options;
  const platform = detectLocationPlatform();

  if (!policy || !policy.effective_enabled) {
    return {
      gps_status: 'disabled_by_policy',
      gps_source_hint: 'unavailable',
      gps_platform: platform,
      gps_consent: false,
    };
  }

  if (consentGranted !== true) {
    return {
      gps_status: 'skipped_by_user',
      gps_source_hint: 'unavailable',
      gps_platform: platform,
      gps_consent: false,
      gps_zweck: zweck,
    };
  }

  if (typeof navigator === 'undefined' || !navigator.geolocation) {
    return {
      gps_status: 'not_supported',
      gps_source_hint: 'unavailable',
      gps_platform: platform,
      gps_consent: true,
      gps_zweck: zweck,
    };
  }

  return new Promise<GpsCaptureFields>((resolve) => {
    let settled = false;
    const finish = (payload: GpsCaptureFields) => {
      if (settled) return;
      settled = true;
      resolve(payload);
    };

    const guardTimer = setTimeout(() => {
      finish({
        gps_status: 'timeout',
        gps_source_hint: 'unavailable',
        gps_platform: platform,
        gps_consent: true,
        gps_zweck: zweck,
      });
    }, timeoutMs + 500);

    try {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          clearTimeout(guardTimer);
          const lat = pos.coords.latitude;
          const lng = pos.coords.longitude;
          const acc = Number.isFinite(pos.coords.accuracy) ? pos.coords.accuracy : null;
          if (
            !Number.isFinite(lat) ||
            !Number.isFinite(lng) ||
            (lat === 0 && lng === 0 && acc === null)
          ) {
            finish({
              gps_status: 'signal_unavailable',
              gps_source_hint: 'unavailable',
              gps_platform: platform,
              gps_consent: true,
              gps_zweck: zweck,
            });
            return;
          }
          finish(
            classifyClientFix(
              lat,
              lng,
              acc,
              platform,
              policy.max_accuracy_m || 150,
              zweck
            )
          );
        },
        (err) => {
          clearTimeout(guardTimer);
          const code = err?.code;
          const mapped: GpsStatus =
            code === 1 ? 'permission_denied' : code === 3 ? 'timeout' : 'signal_unavailable';
          finish({
            gps_status: mapped,
            gps_source_hint: 'unavailable',
            gps_platform: platform,
            gps_consent: true,
            gps_zweck: zweck,
          });
        },
        {
          enableHighAccuracy: true,
          timeout: timeoutMs,
          maximumAge: 0,
        }
      );
    } catch {
      clearTimeout(guardTimer);
      finish({
        gps_status: 'not_supported',
        gps_source_hint: 'unavailable',
        gps_platform: platform,
        gps_consent: true,
        gps_zweck: zweck,
      });
    }
  });
}
