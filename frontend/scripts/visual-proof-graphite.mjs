/**
 * Visual proof for the opt-in UI variant "brushed_graphite" (5th optical variant).
 *
 * Runs headless against the built Vite bundle (npm run build && npm run preview),
 * answers every API call with fixed sample data (verified shapes, same approach as
 * visual-proof-wave6.mjs) and fails on an untreated page error, when the variant is
 * not applied to the document or when a mobile page overflows horizontally.
 * Screenshots are written to visual-proof/ (tracked) and optionally copied
 * to VISUAL_PROOF_OUT_DIR when set.
 *
 * Usage: node scripts/visual-proof-graphite.mjs [baseUrl]
 */
import { chromium } from '@playwright/test';
import { copyFileSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const ziel = resolve(import.meta.dirname, '../visual-proof');
const artefakte = process.env.VISUAL_PROOF_OUT_DIR
  ? resolve(process.env.VISUAL_PROOF_OUT_DIR)
  : null;
if (artefakte) mkdirSync(artefakte, { recursive: true });
const base = process.argv[2] ?? 'http://127.0.0.1:5213';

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

// Stamp account for the dashboard (mayStampTime: erfassungsmodus + no admin role).
const stempel = {
  ...admin,
  id: '12345678-1234-1234-1234-123456789014',
  email: 'stempel@demo.local',
  vorname: 'Stefan',
  nachname: 'Stempel',
  rolle: 'mitarbeiter',
  erfasst_eigene_zeit: true,
};

const brandingNeutral = (ui_variant) => ({
  theme_preset: 'bau_orange',
  brand_accent_hex: null,
  brand_name_override: null,
  ui_variant,
  updated_at: null,
});

// Running shift: the store derives the status from the entry list, not from
// /zeiterfassung/meine/status. Shows the stop button (terracotta) and the pause chip.
const kommenHeute = [
  {
    id: '12345678-1234-1234-1234-123456789099',
    typ: 'kommen',
    timestamp: '2026-12-15T06:30:00Z',
    herkunft: 'stempel',
  },
];

const daten = {
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/Berlin' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },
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
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  // Object, not a list: the cockpit formats the "stand" timestamp and blanks the app without it.
  '/cockpit/kpi': {
    stand: '2026-12-15T09:30:00Z',
    mitarbeiter: { gesamt: 42, aktiv: 31, heute_im_dienst: 31, heute_offen: 4 },
    heute: { gekommen: 31, gegangen: 2, offene_schichten: 29 },
    antraege: { offen: 5, krank: 1 },
    korrekturen: { offen: 2, rueckfrage: 1 },
    monatsabschluss: { stufe: 'Pruefung', stufe_nummer: 2, abgeschlossen: 12, gesamt: 42 },
    audit: { integritaet_prozent: 100, eintraege: 1840 },
    ueberstunden_stunden: 37.5,
    urlaub: { offene_antraege_tage: 6, resturlaub_tage: 118 },
    export: { gesperrt: false, letzter_lauf: '2026-12-01T06:00:00Z' },
    hinweise: { offen: 3 },
    fehler: [],
  },
  '/branchen/einstellungen': {
    preset: 'bau',
    preset_name: 'Bau',
    flags: {
      kolonnen: true,
      maschinen: true,
      gaeb: true,
      schichtplan: true,
      stempeluhr: true,
      stundenzettel: true,
      kiosk: true,
      zertifikate: true,
      auftragsbuchung: true,
    },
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

const browser = await chromium.launch({ headless: true, args: ['--mute-audio'] });
const seitenfehler = [];

async function neuerKontext({ viewport, user, uiVariant, colorMode, scale = 1, laeuft = false, demo = false }) {
  const context = await browser.newContext({
    viewport,
    baseURL: base,
    serviceWorkers: 'block',
    deviceScaleFactor: scale,
  });
  await context.route('**/api/v1/**', async (route) => {
    const pfad = new URL(route.request().url()).pathname.replace('/api/v1', '');
    let antwort = daten[pfad] ?? [];
    if (pfad === '/auth/me') antwort = user;
    if (pfad === '/branding' || pfad === '/settings/branding') antwort = brandingNeutral(uiVariant);
    if (pfad === '/auth/demo-status') {
      antwort = {
        demo_mode: demo,
        reset_interval: '60 Min. (private Sandbox)',
        sandbox_active: false,
        sandbox_slug: null,
        sandbox_expires_at: null,
        sandbox_ttl_sec: null,
      };
    }
    if (pfad === '/zeiterfassung/history' && laeuft) antwort = kommenHeute;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(antwort),
    });
  });
  await context.addInitScript(
    ({ u, mode, loggedIn }) => {
      if (!loggedIn) return;
      localStorage.setItem('timestamps_access_token', 'visual-proof-token');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
      );
      localStorage.setItem('timestamps_color_mode', mode);
    },
    { u: user, mode: colorMode, loggedIn: Boolean(user) }
  );
  const page = await context.newPage();
  page.on('pageerror', (err) => seitenfehler.push(String(err)));
  return { context, page };
}

async function pruefeVariant(page, uiVariant, theme) {
  const ist = await page.evaluate(() => ({
    variant: document.documentElement.getAttribute('data-ui-variant'),
    theme: document.documentElement.getAttribute('data-theme'),
    canvas: getComputedStyle(document.body).backgroundColor,
  }));
  if (ist.variant !== uiVariant || ist.theme !== theme) {
    throw new Error(`Variant not applied: ${JSON.stringify(ist)}`);
  }
  return ist.canvas;
}

async function pruefeKeinOverflow(page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth
  );
  if (overflow > 1) throw new Error(`Horizontal overflow: ${overflow}px`);
}

// `element` captures a node that is taller than the viewport; otherwise page.screenshot with options.
async function aufnehmen(page, name, { element, ...options } = {}) {
  const datei = `${ziel}/${name}.png`;
  if (element) {
    await element.screenshot({ path: datei });
  } else {
    await page.screenshot({ path: datei, ...options });
  }
  if (artefakte) copyFileSync(datei, `${artefakte}/${name}.png`);
}

const desktop = { width: 1440, height: 900 };
const mobil = { width: 390, height: 844 };
const graphite = 'brushed_graphite';

// 1) Settings: page top with the header band, then the design card with five tiles (Satin depth)
{
  const { context, page } = await neuerKontext({
    viewport: desktop,
    user: admin,
    uiVariant: graphite,
    colorMode: 'light',
  });
  await page.goto('/einstellungen');
  await page.getByTestId('ui-variant-brushed_graphite').waitFor();
  await page.waitForTimeout(600);
  await pruefeVariant(page, graphite, 'dark');
  await aufnehmen(page, 'graphite-desktop-einstellungen');
  await aufnehmen(page, 'graphite-desktop-design-card', {
    element: page.getByTestId('design-branding-card'),
  });
  await context.close();
}

// 2) Stamp dashboard, deep graphite: running shift (stop/pause) and Satin depth for comparison
for (const [colorMode, suffix] of [
  ['dark', 'tief'],
  ['light', 'satin'],
]) {
  const { context, page } = await neuerKontext({
    viewport: desktop,
    user: stempel,
    uiVariant: graphite,
    colorMode,
    laeuft: true,
  });
  await page.goto('/dashboard');
  await page.getByTestId('dashboard-sync-status').waitFor();
  await page.waitForTimeout(600);
  const canvas = await pruefeVariant(page, graphite, 'dark');
  console.log(`dashboard ${suffix}: canvas ${canvas}`);
  await aufnehmen(page, `graphite-desktop-dashboard-${suffix}`);
  await context.close();
}

// 3) Admin cockpit, deep graphite, desktop + mobile
for (const [viewport, suffix, scale] of [
  [desktop, 'desktop', 1],
  [mobil, 'mobil', 2],
]) {
  const { context, page } = await neuerKontext({
    viewport,
    user: admin,
    uiVariant: graphite,
    colorMode: 'dark',
    scale,
  });
  await page.goto('/cockpit');
  await page.locator('main').first().waitFor();
  await page.waitForTimeout(1200);
  await pruefeVariant(page, graphite, 'dark');
  await aufnehmen(page, `graphite-${suffix}-cockpit`);
  if (suffix === 'mobil') await pruefeKeinOverflow(page);
  await context.close();
}

// 4) Mobile dashboard (running shift) and the design card on a phone
{
  const { context, page } = await neuerKontext({
    viewport: mobil,
    user: stempel,
    uiVariant: graphite,
    colorMode: 'dark',
    scale: 2,
    laeuft: true,
  });
  await page.goto('/dashboard');
  await page.getByTestId('dashboard-sync-status').waitFor();
  await page.waitForTimeout(600);
  await aufnehmen(page, 'graphite-mobil-dashboard');
  await pruefeKeinOverflow(page);
  await context.close();

  const einst = await neuerKontext({
    viewport: mobil,
    user: admin,
    uiVariant: graphite,
    colorMode: 'dark',
    scale: 2,
  });
  await einst.page.goto('/einstellungen');
  await einst.page.getByTestId('ui-variant-brushed_graphite').waitFor();
  await einst.page.waitForTimeout(600);
  await einst.page.getByTestId('ui-variant-selector').scrollIntoViewIfNeeded();
  await aufnehmen(einst.page, 'graphite-mobil-design-card');
  await pruefeKeinOverflow(einst.page);
  await einst.context.close();
}

// 5) Material detail at 3x: brush grain, chrome hairline, recessed input
{
  const { context, page } = await neuerKontext({
    viewport: desktop,
    user: admin,
    uiVariant: graphite,
    colorMode: 'dark',
    scale: 3,
  });
  await page.goto('/einstellungen');
  await page.getByTestId('theme-accent-hex-input').waitFor();
  await page.waitForTimeout(600);
  const eingabe = page.getByTestId('theme-accent-hex-input');
  await eingabe.scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  const feld = await eingabe.boundingBox();
  // page.screenshot clips against the viewport: keep the window inside it.
  await aufnehmen(page, 'graphite-detail-3x-input-und-karte', {
    clip: {
      x: Math.min(Math.max(0, feld.x - 40), desktop.width - 460),
      y: Math.min(Math.max(0, feld.y - 150), desktop.height - 300),
      width: 460,
      height: 300,
    },
  });
  await context.close();
}

// 6) Landing showcase (demo mode): five variant tiles in the unchanged default design
{
  const { context, page } = await neuerKontext({
    viewport: desktop,
    user: null,
    uiVariant: 'werkbank_klar',
    colorMode: 'light',
    demo: true,
  });
  // Public route: at "/" the root races the auth check against the demo-status fetch.
  await page.goto('/landing');
  await page.getByTestId('landing-design-showcase').waitFor();
  await page.waitForTimeout(800);
  await pruefeVariant(page, 'werkbank_klar', 'light');
  await aufnehmen(page, 'landing-5-varianten-desktop', {
    element: page.getByTestId('landing-design-showcase'),
  });
  await context.close();
}

// 7) Comparison: the default design stays as it was
{
  const { context, page } = await neuerKontext({
    viewport: desktop,
    user: stempel,
    uiVariant: 'werkbank_klar',
    colorMode: 'light',
    laeuft: true,
  });
  await page.goto('/dashboard');
  await page.getByTestId('dashboard-sync-status').waitFor();
  await page.waitForTimeout(600);
  await pruefeVariant(page, 'werkbank_klar', 'light');
  await aufnehmen(page, 'vergleich-default-dashboard-desktop');
  await context.close();
}

await browser.close();

if (seitenfehler.length > 0) {
  throw new Error(`Page errors: ${seitenfehler.join(' | ')}`);
}
console.log(artefakte ? `Screenshots: ${ziel} + ${artefakte}` : `Screenshots: ${ziel}`);
