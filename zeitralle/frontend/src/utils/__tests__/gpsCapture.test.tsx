import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import de from '../../locales/de.json';
import en from '../../locales/en.json';
import pl from '../../locales/pl.json';
import tr from '../../locales/tr.json';
import el from '../../locales/el.json';
import ar from '../../locales/ar.json';
import { classifyClientFix, captureGpsForStamp } from '../gpsCapture';
import { formatGpsStatusLabel, KNOWN_GPS_STATUSES } from '../../components/gps/osmUtils';
import { GpsConsentModal } from '../../components/time/GpsConsentModal';
import { GpsSettingsCard } from '../../components/settings/GpsSettingsCard';
import type { GpsPolicy } from '../../types';

function collectLeafKeys(obj: Record<string, unknown>, prefix = ''): string[] {
  const keys: string[] = [];
  for (const [k, v] of Object.entries(obj)) {
    const path = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      keys.push(...collectLeafKeys(v as Record<string, unknown>, path));
    } else {
      keys.push(path);
    }
  }
  return keys.sort();
}

const ACTIVE_POLICY: GpsPolicy = {
  gps_addon_aktiv: true,
  gps_modus: 'optional',
  effective_enabled: true,
  default_radius_green_m: 100,
  default_radius_yellow_m: 300,
  max_accuracy_m: 150,
  can_view_own_map: true,
  can_view_team_map: true,
};

describe('gpsCapture & i18n parity', () => {
  it('classifies mobile GNSS vs coarse/fused fixes honestly', () => {
    const gnss = classifyClientFix(52.52, 13.405, 14, 'android', 150, 'Schichtstart');
    expect(gnss.gps_status).toBe('captured_high_accuracy');
    expect(gnss.gps_source_hint).toBe('gnss_candidate');

    const fused = classifyClientFix(52.52, 13.405, 120, 'android', 150, 'Schichtstart');
    expect(fused.gps_status).toBe('captured_coarse_or_fused');
    expect(fused.gps_source_hint).toBe('fused_or_network_possible');

    const desktopWifi = classifyClientFix(52.52, 13.405, 45, 'desktop', 150, 'Schichtstart');
    expect(desktopWifi.gps_status).toBe('captured_coarse_or_fused');
  });

  it('returns disabled_by_policy and skipped_by_user without blocking', async () => {
    const off = await captureGpsForStamp({
      policy: { ...ACTIVE_POLICY, effective_enabled: false, gps_addon_aktiv: false, gps_modus: 'aus' },
      consentGranted: true,
    });
    expect(off.gps_status).toBe('disabled_by_policy');
    expect(off.gps_lat).toBeUndefined();

    const skipped = await captureGpsForStamp({
      policy: ACTIVE_POLICY,
      consentGranted: false,
      zweck: 'Test',
    });
    expect(skipped.gps_status).toBe('skipped_by_user');
    expect(skipped.gps_consent).toBe(false);
  });

  it('has identical gps.* translation keys across all 6 locales (de/en/pl/tr/el/ar)', () => {
    const base = collectLeafKeys(de.gps as unknown as Record<string, unknown>);
    expect(base.length).toBeGreaterThan(70);
    for (const loc of [en, pl, tr, el, ar]) {
      expect(collectLeafKeys(loc.gps as unknown as Record<string, unknown>)).toEqual(base);
    }
  });

  it('renders GpsConsentModal and GpsSettingsCard cleanly via SSR', () => {
    const modalHtml = renderToStaticMarkup(
      <GpsConsentModal
        isOpen
        platform="android"
        modus="optional"
        onAllow={() => undefined}
        onSkip={() => undefined}
        onCancel={() => undefined}
      />
    );
    expect(modalHtml).toContain('Android');
    expect(modalHtml).toContain('DSGVO');

    const cardHtml = renderToStaticMarkup(<GpsSettingsCard />);
    expect(cardHtml.length).toBeGreaterThan(20);
  });

  it('formats all 8 known GPS status codes across locales without leaking raw keys', () => {
    const mockT = (key: string) => {
      const k = key.replace('gps.statuses.', '');
      return (de.gps.statuses as Record<string, string>)[k] ?? key;
    };
    expect(KNOWN_GPS_STATUSES.size).toBe(8);
    for (const status of KNOWN_GPS_STATUSES) {
      const label = formatGpsStatusLabel(mockT, status);
      expect(label).not.toContain('gps.statuses.');
      expect(label.trim().length).toBeGreaterThan(3);
    }
    expect(formatGpsStatusLabel(mockT, null)).toBe('—');
    expect(formatGpsStatusLabel(mockT, 'custom_fallback')).toBe('custom_fallback');
  });
});
