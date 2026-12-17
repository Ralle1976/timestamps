/**
 * Visual proof for Wave 10B (BMF travel allowances): status banner and country table
 * in the Leistungsnachweis, the warning before an export, and the settings card with
 * the year traffic light, confirmation and the effective table versions.
 *
 * Runs headless against the built Vite bundle (npm run build && npm run preview),
 * answers every API call with fixed sample data (wordings and rows taken from the
 * backend registry, see visual-proof-bmf-fixtures.mjs; same approach as
 * visual-proof-graphite.mjs) and fails on an untreated page error, a console.error
 * of the bundle, an API answer >= 400 or an unpatched endpoint outside the
 * allowlists below, or when a mobile page overflows horizontally.
 * Screenshots are written to visual-proof/ (tracked) and optionally copied
 * to VISUAL_PROOF_OUT_DIR when set.
 *
 * Usage: node scripts/visual-proof-bmf.mjs [baseUrl]
 */
import { chromium } from '@playwright/test';
import { copyFileSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { admin, datenFuer, tabellenStand, zeitraum } from './visual-proof-bmf-fixtures.mjs';

const ziel = resolve(import.meta.dirname, '../visual-proof');
const artefakte = process.env.VISUAL_PROOF_OUT_DIR
  ? resolve(process.env.VISUAL_PROOF_OUT_DIR)
  : null;
if (artefakte) mkdirSync(artefakte, { recursive: true });
const base = process.argv[2] ?? 'http://127.0.0.1:5213';

// Endpoints the app calls although this proof ships no fixture for them: they
// are answered with [] on purpose and must be listed here, so that a NEW
// unpatched endpoint fails the run instead of silently receiving [].
const UNBELEGT_ERLAUBT = new Set([
  '/settings/mail', // EinstellungenPage loads it before the cards; [] is enough here
  '/zeiterfassung/history', // the layout's time entry store: an empty list is a valid answer
  '/kolonnen', // the layout's team store: same
]);

// API paths allowed to answer >= 400 in this proof: the Zeitkarte is the default
// tab of the Auswertung, not part of this proof - its panel shows its own error
// banner, and the app's axios interceptor logs the 500 to console.error.
const ERLAUBTE_FEHLER = new Set(['/analytics/zeitkarte']);

// Expected console.error lines (see ERLAUBTE_FEHLER); every other line fails the run.
const ERLAUBTE_KONSOLFEHLER = [/^Server error: Im Visual Proof nicht belegt\.$/];

// Chromium's own line for a failed request names no URL: the resource is in the location
const FEHLERHAFTE_RESSOURCE = /^Failed to load resource: the server responded with a status of 5\d\d/;

function istErlaubteRessource(url) {
  try {
    return ERLAUBTE_FEHLER.has(new URL(url).pathname.replace('/api/v1', ''));
  } catch {
    return false;
  }
}

const auftrag = (nummer, name, kunde, ist, produktiv, vma, ueber) => ({
  auftrag_id: `a-${nummer}`,
  nummer,
  name,
  kunde,
  status: 'aktiv',
  typ: 'baustelle',
  kolonne_name: null,
  budget_stunden: ist * 1.2,
  ist_stunden: ist,
  produktiv_stunden: produktiv,
  unproduktiv_stunden: ist - produktiv,
  produktivitaet_prozent: Math.round((produktiv / ist) * 1000) / 10,
  rest_stunden: Math.round((ist * 1.2 - ist) * 10) / 10,
  auslastung_prozent: Math.round((ist / (ist * 1.2)) * 1000) / 10,
  soll_ist_status: 'im_plan',
  buchungen_anzahl: 24,
  regieberichte_gesamt: 6,
  regieberichte_signiert: 6,
  vma_eur: vma,
  uebernachtungen: ueber,
  uebernachtung_eur: Math.round(ueber * 117 * 100) / 100,
  kilometer: 812.5,
});

const auftraege = [
  auftrag('B-2418', 'Neubau Mehrfamilienhaus, Lindenstraße 12', 'Wohnbau Example GmbH', 312.5, 286, 420, 0),
  auftrag('B-2430', 'Sanierung Tiefgarage, Hafenkai', 'Hafenbau Example AG', 198, 171.5, 3110, 14),
  auftrag('B-2433', 'Montage Maschinenhalle, Bern', 'Industriebau Example AG', 164, 159, 2860, 12),
];

function leistungsnachweis(query, szenario) {
  const { versionen, bestaetigungen } = datenFuer(szenario);
  const von = query.get('von_datum') ?? '2026-12-01';
  const bis = query.get('bis_datum') ?? '2026-12-15';
  const summe = (feld) => auftraege.reduce((wert, a) => wert + a[feld], 0);
  return {
    zeitraum: { von, bis },
    bereich: query.get('bereich') ?? 'laufend',
    modus: query.get('modus') ?? 'detail',
    finanzen_sichtbar: true,
    bmf_aktualitaet: zeitraum(von, bis, versionen, bestaetigungen),
    auswaehlbare_mitarbeiter: [
      { user_id: 'u-1', name: 'Stefan Stempel', personalnummer: '1044' },
      { user_id: 'u-2', name: 'Monika Meier', personalnummer: '1087' },
    ],
    auftraege,
    summe: {
      auftraege: auftraege.length,
      budget_stunden: summe('budget_stunden'),
      ist_stunden: summe('ist_stunden'),
      produktiv_stunden: summe('produktiv_stunden'),
      unproduktiv_stunden: summe('unproduktiv_stunden'),
      produktivitaet_prozent: 86.5,
      vma_eur: summe('vma_eur'),
      uebernachtung_eur: summe('uebernachtung_eur'),
      lohnkosten_eur: null,
    },
  };
}

const seitenDaten = {
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/Berlin' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },
  '/settings/zeitquelle': { zeitquelle_modus: 'system_ntp', zeitserver_hosts: '' },
  '/zeiterfassung/server-zeit': {
    server_zeit: '2026-12-17T02:00:00+01:00',
    zeitzone: 'Europe/Berlin',
    zeitquelle_modus: 'system_ntp',
  },
  '/settings/mindestlohn': { mindestlohn_eur: '13.90', wirksam_eur: '12.82', quelle: 'mandant' },
  '/settings/mfa-policy': { mfa_pflicht_aktiv: false, mfa_pflicht_alle_rollen: false, mfa_pflicht_rollen: [] },
  '/auth/mfa/status': { pflicht: false, enabled: false, pflicht_rollen: [], has_passkey: false, passkey_anzahl: 0 },
  '/auth/passkeys': [],
  '/settings/aussendienst': { aussendienst_pro_aktiv: false, presets: [] },
  // not part of this proof, but the card draws its preview from these fields:
  // the [] fallback below would render both circles with r="NaN"
  '/settings/gps': {
    gps_addon_aktiv: false,
    gps_modus: 'optional',
    gps_default_radius_green_m: 100,
    gps_default_radius_yellow_m: 300,
    gps_max_accuracy_m: 150,
    gps_retention_days: 90,
    gps_sichtbar_admin: true,
    gps_sichtbar_zentral_hr: true,
    gps_sichtbar_abteilungsleiter: true,
    gps_sichtbar_mitarbeiter_eigene: true,
    updated_at: null,
  },
  '/audit-history': { total: 0, items: [] },
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  // Objects, not lists: the layout reads their fields while mounting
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
    // a tenant that has chosen its preset: with auswahl_offen the admin would get
    // the onboarding dialog over the page, which this proof does not cover
    auswahl_offen: false,
    preset_gewaehlt_am: '2026-11-02T09:00:00+01:00',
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
  // the page reads kennzahlen.length while mounting, before any tab is chosen
  '/analytics/uebersicht': {
    kennzahlen: [],
    gesamt_mitarbeiter: 0,
    zeitraum: { label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31', typ: 'monat' },
    serie: [],
    hinweise: [],
  },
};

const browser = await chromium.launch({ headless: true, args: ['--mute-audio'] });
const seitenfehler = [];
const konsolenfehler = [];
const fehlerhafteAufrufe = [];
const unbelegtePfade = new Set();
// the page of the scenario that failed, for the diagnosis at the end
let offeneSeite = null;

// Every answer goes through here: a status >= 400 outside ERLAUBTE_FEHLER
// fails the run at the end, so an accidental error answer cannot slip through.
async function erwidern(route, pfad, options) {
  if ((options.status ?? 200) >= 400 && !ERLAUBTE_FEHLER.has(pfad)) {
    fehlerhafteAufrufe.push(`${route.request().method()} ${pfad} -> ${options.status}`);
  }
  await route.fulfill(options);
}

async function neuerKontext({ viewport, colorMode, szenario = 'offen', scale = 1 }) {
  const context = await browser.newContext({
    viewport,
    baseURL: base,
    serviceWorkers: 'block',
    deviceScaleFactor: scale,
  });
  await context.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const pfad = url.pathname.replace('/api/v1', '');
    const { versionen, bestaetigungen } = datenFuer(szenario);
    let antwort = seitenDaten[pfad];
    if (pfad === '/auth/me') antwort = admin;
    if (pfad === '/branding' || pfad === '/settings/branding') {
      antwort = {
        theme_preset: 'bau_orange',
        brand_accent_hex: null,
        brand_name_override: null,
        ui_variant: 'werkbank_klar',
        updated_at: null,
      };
    }
    if (pfad === '/auth/demo-status') {
      antwort = {
        demo_mode: false,
        reset_interval: '60 Min. (private Sandbox)',
        sandbox_active: false,
        sandbox_slug: null,
        sandbox_expires_at: null,
        sandbox_ttl_sec: null,
      };
    }
    if (pfad === '/vma/aktualitaet') {
      const von = url.searchParams.get('von_datum') ?? '2026-12-15';
      const bis = url.searchParams.get('bis_datum') ?? von;
      antwort = zeitraum(von, bis, versionen, bestaetigungen);
    }
    if (pfad === '/aussendienst/vma-pauschalen') {
      antwort = tabellenStand(
        url.searchParams.get('bezugsdatum') ?? '2026-12-15',
        versionen,
        bestaetigungen,
        false
      );
    }
    if (pfad === '/analytics/zeitkarte') {
      // default tab of the page, not part of this proof: its panel shows its own error banner
      await erwidern(route, pfad, {
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Im Visual Proof nicht belegt.' }),
      });
      return;
    }
    if (pfad === '/analytics/leistungsnachweis') {
      // the panel fetches the same route with format=json; only the other formats are downloads
      const format = url.searchParams.get('format');
      if (format && format !== 'json') {
        // no Access-Control-Expose-Headers, as on the real server: cross-origin the browser keeps
        // the filename to itself, so the panel reports its fallback name (pre-existing, app-wide)
        await erwidern(route, pfad, {
          status: 200,
          contentType: 'text/csv; charset=utf-8',
          headers: { 'content-disposition': 'attachment; filename="TimeStamps_Leistungsnachweis.csv"' },
          body: 'Auftrag;Ist-Stunden;VMA\n',
        });
        return;
      }
      antwort = leistungsnachweis(url.searchParams, szenario);
    }
    if (antwort === undefined) {
      // previously every unknown path silently got []: only the documented
      // allowlist may stay unanswered, anything else fails the run
      if (!UNBELEGT_ERLAUBT.has(pfad)) unbelegtePfade.add(pfad);
      antwort = [];
    }
    await erwidern(route, pfad, {
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(antwort),
    });
  });
  await context.addInitScript(
    ({ u, mode }) => {
      localStorage.setItem('timestamps_access_token', 'visual-proof-token');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
      );
      localStorage.setItem('timestamps_color_mode', mode);
    },
    { u: admin, mode: colorMode }
  );
  const page = await context.newPage();
  page.on('pageerror', (err) => seitenfehler.push(String(err)));
  page.on('console', (msg) => {
    if (msg.type() !== 'error') return;
    const text = msg.text();
    if (ERLAUBTE_KONSOLFEHLER.some((muster) => muster.test(text))) return;
    if (FEHLERHAFTE_RESSOURCE.test(text) && istErlaubteRessource(msg.location().url)) return;
    konsolenfehler.push(`${page.url()} :: ${text}`);
  });
  offeneSeite = page;
  return { context, page };
}

async function pruefeModus(page, theme) {
  const ist = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
  if (ist !== theme) throw new Error(`Color mode not applied: ${ist} instead of ${theme}`);
}

async function pruefeKeinOverflow(page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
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

// 1) Auswertung: banner (warning), country table filtered to Switzerland, warning before the export
async function auswertung(colorMode, theme, suffix, mitExport) {
  const { context, page } = await neuerKontext({ viewport: desktop, colorMode });
  await page.goto('/auswertung');
  await page.getByTestId('analytics-tab-leistungsnachweis').click();
  await page.getByTestId('bmf-status-banner').waitFor();
  await page.getByTestId('bmf-quelle-link').waitFor();
  await page.getByTestId('leistungsnachweis-panel').getByText('Ländersätze anzeigen').click();
  const tabelle = page.getByTestId('bmf-pauschalen-tabelle');
  await tabelle.waitFor();
  await tabelle.getByTestId('bmf-schnellvergleich').waitFor();
  await tabelle.getByTestId('bmf-sachbearbeiter-hinweis').waitFor();
  await tabelle.getByPlaceholder('Land oder Stadt suchen').fill('schweiz');
  await tabelle.getByText('3 von 20 Einträgen').waitFor();
  await page.waitForTimeout(600);
  await pruefeModus(page, theme);
  await aufnehmen(page, `bmf-auswertung-${suffix}`);
  if (mitExport) {
    await page.getByTestId('leistungsnachweis-panel').getByRole('button', { name: 'CSV', exact: true }).click();
    // toasts carry aria-live, the banner above does not; its text is the same warning
    const toasts = page.locator('[role="status"][aria-live="polite"]');
    await toasts.filter({ hasText: 'Hinweis: Aktualität der BMF-Auslandspauschalen prüfen' }).waitFor();
    // the hint never blocks: the saved export follows right behind it
    await toasts.filter({ hasText: 'Export gespeichert' }).waitFor();
    await page.waitForTimeout(300);
    await aufnehmen(page, 'bmf-auswertung-light-export-toast');
  }
  await context.close();
}

// 2) Settings card: traffic light, banner, confirmation button, table, load block, versions
async function einstellungen(colorMode, theme, suffix, { jahr, szenario = 'offen', viewport = desktop, scale = 1, mobilPruefen = false } = {}) {
  const { context, page } = await neuerKontext({ viewport, colorMode, szenario, scale });
  await page.goto('/einstellungen#bmf-pauschalen');
  const karte = page.getByTestId('bmf-pauschalen-card');
  await karte.waitFor();
  await karte.getByTestId('bmf-quell-verifikation').waitFor();
  await karte.getByTestId('bmf-card-quelle-link').waitFor();
  if (szenario === 'bestaetigt') {
    // green light, success banner, no confirmation button
    await karte.getByText('BMF-Pauschalen 2026: bestätigt').waitFor();
    await karte.getByTestId('bmf-quelle-bestaetigt-badge').waitFor();
    const bestaetigen = await karte.getByRole('button', { name: 'Bestätigen' }).count();
    if (bestaetigen !== 0) {
      throw new Error(`Bestätigen buttons: expected 0, found ${bestaetigen}`);
    }
  } else if (szenario === 'offen') {
    await karte.getByTestId('bmf-quelle-bestaetigen').waitFor();
  }
  if (jahr) {
    // the banner title carries the year: it changes once the answers for the new year are in
    await karte.locator('#bmf-jahr').selectOption(String(jahr));
    await karte.getByText(`BMF-Pauschalen ${jahr}`).first().waitFor();
  }
  await page.waitForTimeout(600);
  await pruefeModus(page, theme);
  if (mobilPruefen) {
    // the phone shows a viewport: capturing the whole card would put the fixed navigation bar inside it
    await karte.scrollIntoViewIfNeeded();
    await aufnehmen(page, `bmf-einstellungen-${suffix}`);
    await pruefeKeinOverflow(page);
    await karte.getByTestId('bmf-pauschalen-tabelle').scrollIntoViewIfNeeded();
    await page.waitForTimeout(300);
    await aufnehmen(page, `bmf-einstellungen-${suffix}-tabelle`);
  } else {
    await aufnehmen(page, `bmf-einstellungen-${suffix}`, { element: karte });
  }
  await context.close();
}

try {
  await auswertung('light', 'light', 'light-desktop', true);
  await auswertung('dark', 'dark', 'dark-desktop', false);
  await einstellungen('light', 'light', 'light-desktop');
  await einstellungen('dark', 'dark', 'dark-desktop');

  // 3) A year with two effective stands and a confirmation that a new import has voided
  await einstellungen('light', 'light', 'light-2027-zwei-staende', {
    jahr: 2027,
    szenario: 'teilweise',
  });

  // 4) Confirmed year: green light, success banner, no confirmation button
  await einstellungen('light', 'light', 'light-bestaetigt', { szenario: 'bestaetigt' });

  // 5) Phone: card without horizontal overflow
  await einstellungen('light', 'light', 'mobil', { viewport: mobil, scale: 2, mobilPruefen: true });
} catch (err) {
  // the page of the failed scenario is still open: show what it rendered instead
  if (offeneSeite && !offeneSeite.isClosed()) {
    const text = await offeneSeite
      .evaluate(() => document.body.innerText)
      .catch(() => '(not readable)');
    console.error(`Page text: ${text.replace(/\s+/g, ' ').slice(0, 1500)}`);
  }
  if (konsolenfehler.length > 0) console.error(`Console errors: ${konsolenfehler.join(' | ')}`);
  if (seitenfehler.length > 0) console.error(`Page errors: ${seitenfehler.join(' | ')}`);
  throw err;
} finally {
  await browser.close();
}

if (seitenfehler.length > 0) {
  throw new Error(`Page errors: ${seitenfehler.join(' | ')}`);
}
if (konsolenfehler.length > 0) {
  throw new Error(`Console errors (not allowlisted): ${konsolenfehler.join(' | ')}`);
}
if (fehlerhafteAufrufe.length > 0) {
  throw new Error(`API answers >= 400 outside the allowlist: ${fehlerhafteAufrufe.join(' | ')}`);
}
if (unbelegtePfade.size > 0) {
  throw new Error(
    `Unpatched API paths (no fixture, not in UNBELEGT_ERLAUBT): ${[...unbelegtePfade].join(', ')}`
  );
}
console.log(artefakte ? `Screenshots: ${ziel} + ${artefakte}` : `Screenshots: ${ziel}`);
