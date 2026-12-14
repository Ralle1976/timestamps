/**
 * Visual-Proof Wave 6 (ArbzgDriftSettingsCard + QuotaRecoveryBanner).
 *
 * Laeuft headless mit --mute-audio gegen das gebaute Vite-Bundle
 * (npm run build && npm run preview) und beantwortet alle API-Aufrufe
 * mit festen Beispieldaten (verifizierte Response-Shapes). Ein unbehandelter
 * Seitenfehler laesst das Skript fehlschlagen, damit kein Crash unbemerkt
 * bleibt. Screenshots landen direkt im Fleet-Artefaktordner des Jobs.
 *
 * Aufruf: node scripts/visual-proof-wave6.mjs [baseUrl]
 */
import { chromium } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { resolve } from 'node:path';

const ziel = resolve(homedir(), '.fleet/artifacts/job-mxn2fx59-77018c');
mkdirSync(ziel, { recursive: true });
const base = process.argv[2] ?? 'http://127.0.0.1:5211';

const admin = {
  id: '12345678-1234-1234-1234-123456789013',
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: '87654321-4321-4321-4321-210987654321',
  erfassungsmodus: 'kommen_gehen',
  kolonnen: [],
};

// Stempel-Konto fuer den Dashboard-/Zeiterfassungsbereich (darfStempeln:
// erfasst_eigene_zeit === true und keine Verwaltungsrolle).
const stempel = {
  ...admin,
  id: '12345678-1234-1234-1234-123456789014',
  email: 'stempel@demo.local',
  vorname: 'Stefan',
  nachname: 'Stempel',
  rolle: 'mitarbeiter',
  erfasst_eigene_zeit: true,
};

const modulFlags = {
  kolonnen: true,
  maschinen: true,
  gaeb: true,
  schichtplan: true,
  stempeluhr: true,
  stundenzettel: true,
  kiosk: true,
  zertifikate: true,
  auftragsbuchung: true,
};

const branding = {
  theme_preset: 'bau_orange',
  brand_accent_hex: null,
  brand_name_override: null,
  updated_at: null,
};

const daten = {
  // Wave 6: ArbZG-Auswertungszeitzone + Clock-Drift-Policy
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/London' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },

  // Einstellungen-Seite (Cards laden ihre Daten selbst)
  '/settings/mail': {
    quelle: 'mandant',
    smtp_host: 'mail.demo.test',
    smtp_port: 587,
    smtp_user: 'noreply@demo.test',
    smtp_from: 'noreply@demo.test',
    smtp_security: 'starttls',
    passwort_gesetzt: true,
    updated_at: '2026-12-01T09:00:00Z',
    unverschluesselt_erlaubt: false,
  },
  '/settings/mindestlohn': { mindestlohn_eur: '13.90', wirksam_eur: '12.82', quelle: 'mandant' },
  '/settings/mfa-policy': {
    mfa_pflicht_aktiv: false,
    mfa_pflicht_alle_rollen: false,
    mfa_pflicht_rollen: [],
  },
  '/auth/mfa/status': {
    pflicht: false,
    enabled: false,
    pflicht_rollen: [],
    has_passkey: false,
    passkey_anzahl: 0,
  },
  '/auth/passkeys': [],
  '/settings/aussendienst': { aussendienst_pro_aktiv: false, presets: [] },
  '/settings/gps': {
    gps_addon_aktiv: false,
    gps_modus: 'aus',
    gps_default_radius_green_m: 50,
    gps_default_radius_yellow_m: 150,
    gps_max_accuracy_m: 100,
    gps_retention_days: 30,
    gps_sichtbar_admin: true,
    gps_sichtbar_zentral_hr: true,
    gps_sichtbar_abteilungsleiter: false,
    gps_sichtbar_mitarbeiter_eigene: true,
    updated_at: null,
  },
  '/audit-history': { total: 0, items: [] },

  // MainLayout / globale Daten beim Seitenaufruf
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  '/auth/demo-status': {
    demo_mode: false,
    reset_interval: '60 Min. (private Sandbox)',
    sandbox_active: false,
    sandbox_slug: null,
    sandbox_expires_at: null,
    sandbox_ttl_sec: null,
  },
  '/branding': branding,
  '/settings/branding': branding,
  '/branchen/einstellungen': {
    preset: 'bau',
    preset_name: 'Bau',
    flags: modulFlags,
    ueberschrieben: {},
    auswahl_offen: true,
    preset_gewaehlt_am: null,
    pflichtregeln: [],
  },
  '/planung/einstellungen': { horizont_tage: 28, kolonne_id: null },
  '/gps/policy': {
    gps_addon_aktiv: false,
    gps_modus: 'aus',
    effective_enabled: false,
    default_radius_green_m: 50,
    default_radius_yellow_m: 150,
    max_accuracy_m: 100,
    can_view_own_map: true,
    can_view_team_map: false,
  },
};

async function apiMocken(context, user) {
  await context.route('**/api/v1/**', async (route) => {
    const pfad = new URL(route.request().url()).pathname.replace('/api/v1', '');
    // /auth/me antwortet mit dem Kontext-User: checkAuth() ersetzt den
    // localStorage-Stand und wuerde sonst canStampTime rueckgaengig machen.
    const antwort = daten[pfad] ?? (pfad === '/auth/me' ? user : []);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(antwort),
    });
  });
}

const browser = await chromium.launch({ headless: true, args: ['--mute-audio'] });

async function neuerKontext(viewport, user) {
  const context = await browser.newContext({ viewport, baseURL: base, serviceWorkers: 'block' });
  await apiMocken(context, user);
  await context.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
    );
  }, user);
  const page = await context.newPage();
  const seitenfehler = [];
  page.on('pageerror', (err) => seitenfehler.push(String(err)));
  return { context, page, seitenfehler };
}

async function aufnehmen(viewport, suffix) {
  // 1) Einstellungen (Admin-Bereich) mit der neuen Wave-6-Card
  const einst = await neuerKontext(viewport, admin);
  await einst.page.goto('/einstellungen');
  await einst.page.getByText('Arbeitszeit-Auswertung').first().waitFor();
  await einst.page.waitForTimeout(500);
  await einst.page.screenshot({
    path: `${ziel}/wave6_einstellungen_${suffix}.png`,
    fullPage: true,
  });
  await einst.context.close();

  // 2) QuotaRecoveryBanner auf dem Stempel-Dashboard (Event triggern, nachdem
  //    das Dashboard gemountet ist und der Banner lauscht)
  const dash = await neuerKontext(viewport, stempel);
  await dash.page.goto('/dashboard');
  await dash.page.getByTestId('dashboard-sync-status').waitFor();
  await dash.page.evaluate(() => {
    window.dispatchEvent(new CustomEvent('timestamps:outbox-quota', { detail: { behoben: false } }));
  });
  await dash.page.getByText('Gerätespeicher voll').first().waitFor();
  await dash.page.screenshot({ path: `${ziel}/wave6_quota_banner_${suffix}.png` });
  await dash.context.close();

  const fehler = [...einst.seitenfehler, ...dash.seitenfehler];
  if (fehler.length > 0) {
    throw new Error(`Seitenfehler auf ${suffix}: ${fehler.join(' | ')}`);
  }
}

await aufnehmen({ width: 1440, height: 900 }, 'desktop');
await aufnehmen({ width: 390, height: 844 }, 'mobile');
await browser.close();
console.log('Screenshots:', ziel);
