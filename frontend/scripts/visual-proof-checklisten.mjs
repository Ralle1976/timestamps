/**
 * Visual-Proof für AufträgePage -> Tab "Prüfprotokolle" (TRBS 2121 mit Sperrvermerk & Druckvorschau):
 * - Desktop Light (1440x900)
 * - Desktop Dark (1440x900)
 * - Mobile Light (390x844)
 *
 * Läuft headless gegen `vite preview`, stubbt alle `/api/v1/**`-Aufrufe deterministisch,
 * prüft Light/Dark `data-theme`, Konsolen-/Seitenfehlerfreiheit und mobilen Overflow.
 */
import { chromium } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const ziel = resolve(import.meta.dirname, '../visual-proof');
mkdirSync(ziel, { recursive: true });
const base = process.argv[2] ?? 'http://127.0.0.1:5219';

const ADMIN_USER = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'bauleitung@demo.timestamps.local',
  vorname: 'Sabine',
  nachname: 'Mustermann',
  name: 'Sabine Mustermann',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
  erfasst_eigene_zeit: false,
  preferred_locale: 'de',
};

const AUFTRAG_DEMO = {
  id: 'aaaa1111-1111-1111-1111-111111111111',
  tenant_id: ADMIN_USER.tenant_id,
  name: 'Sanierung Rathaus West — Gerüst & Dach',
  nummer: 'A-2026-042',
  kunde: 'Stadtbau Musterstadt',
  adresse: 'Rathausplatz 1, 10115 Berlin',
  status: 'aktiv',
  typ: 'baustelle',
  start_datum: '2026-12-01',
  ende_datum: '2027-03-31',
  budget_stunden: 480,
};

const STATIC_API = {
  '/auth/me': ADMIN_USER,
  '/branding': {
    theme_preset: 'bau_orange',
    brand_accent_hex: null,
    brand_name_override: null,
    ui_variant: 'werkbank_klar',
    updated_at: null,
  },
  '/settings/branding': {
    theme_preset: 'bau_orange',
    brand_accent_hex: null,
    brand_name_override: null,
    ui_variant: 'werkbank_klar',
    updated_at: null,
  },
  '/auth/demo-status': {
    demo_mode: false,
    reset_interval: '60 Min.',
    sandbox_active: false,
    sandbox_slug: null,
    sandbox_expires_at: null,
    sandbox_ttl_sec: null,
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
    auswahl_offen: false,
    preset_gewaehlt_am: '2026-11-02T09:00:00+01:00',
    pflichtregeln: [],
  },
  '/auftraege': [AUFTRAG_DEMO],
  '/auftraege/aaaa1111-1111-1111-1111-111111111111/leistungen': [],
  '/auftraege/aaaa1111-1111-1111-1111-111111111111/standorte': [],
  '/merkmale/definitionen': [],
  '/merkmale/werte': [],
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  '/korrekturen/inbox/zaehler': { offen: 0 },
  '/antraege/inbox/zaehler': { offen: 0 },
  '/zeiterfassung/history': [],
  '/kolonnen': [],
};

const browser = await chromium.launch({ headless: true, args: ['--mute-audio'] });
const errors = [];

async function runScenario({ name, viewport, colorMode, isMobile }) {
  const context = await browser.newContext({
    viewport,
    baseURL: base,
    serviceWorkers: 'block',
  });

  await context.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.replace('/api/v1', '');

    if (path === '/pruefprotokolle/vorlagen') {
      // Leere Antwort lässt PruefprotokollAssistent auf seinen vollständigen Standard-Katalog fallen,
      // alternativ direkt HTTP 200 ohne Fallback-Fehler: hier beantworten wir sauber über ein Mini-Payload
      // nur falls nötig — oder wir lassen STANDARD_PRUEFPROTOKOLL_VORLAGEN über [] aktiv bleiben.
      await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
      return;
    }

    if (path === '/pruefprotokolle/pruefen' && req.method() === 'POST') {
      const payload = JSON.parse(req.postData() || '{}');
      const result = {
        protokoll_id: 'prot-2026-trbs-01',
        vorlage_schluessel: payload.vorlage_schluessel || 'geruest_trbs_2121',
        vorlage_titel: 'Gerüstbau-Prüfung & Freigabe (TRBS 2121 Teil 1)',
        gueltig: true,
        freigabe_status: 'gesperrt',
        sperrvermerk_aktiv: true,
        sperrvermerk_text:
          'GERÜST GESPERRT — Betreten verboten! Verbotsschild am Zugang anbringen und erst nach Mängelbeseitigung durch befähigte Person freigeben.',
        sperrvermerk_gruende: [
          '#6 Dreiteiliger Seitenschutz (Geländer, Zwischenholm, Bordbrett) (ASR A2.1 / TRBS 2121-1)',
        ],
        fehler: [],
        warnungen: [],
        fehlende_pflichtfelder: [],
        fehlende_pruefpunkte: [],
        offene_maengel: [
          {
            punkt_id: 'trbs_06_seitenschutz',
            nummer: 6,
            titel: 'Dreiteiliger Seitenschutz (Geländer, Zwischenholm, Bordbrett)',
            norm_referenz: 'ASR A2.1 / TRBS 2121-1',
            kritisch_sperrvermerk: true,
            notiz: 'Zwischenholm in Ebene 3 auf Nordseite fehlt (4 m Abschnitt).',
          },
        ],
        erfuellte_punkte: 12,
        gesamt_punkte: 12,
        pruefsumme_sha256: '9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
        erstellt_am_utc: '2026-12-17T01:45:00+00:00',
        exporte: {
          json_daten: { protokoll_id: 'prot-2026-trbs-01', freigabe_status: 'gesperrt', sperrvermerk_aktiv: true },
          markdown: '# Gerüstbau-Prüfung & Freigabe (TRBS 2121 Teil 1)\n> **SPERRVERMERK AKTIV:** GERÜST GESPERRT',
          pdf_struktur: {
            dokument_titel: 'Gerüstbau-Prüfung & Freigabe (TRBS 2121 Teil 1)',
            untertitel: 'Ersteller-Freigabe & tägliche Sichtprüfung',
            rechtsgrundlage: 'BetrSichV § 14, TRBS 2121 Teil 1',
            mandant: 'TimeStamps Handwerk',
            auftrag_bezeichnung: AUFTRAG_DEMO.name,
            freigabe_status: 'gesperrt',
            sperrvermerk_aktiv: true,
            sperrvermerk_banner: 'GERÜST GESPERRT — Betreten verboten!',
            erstellt_am_utc: '2026-12-17T01:45:00+00:00',
            pruefsumme_sha256: '9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
            abschnitte: [],
            pruefpunkt_tabelle: [],
            maengel_tabelle: [],
            signaturen: [],
          },
        },
      };
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(result),
      });
      return;
    }

    const body =
      STATIC_API[path] ??
      (path.startsWith('/auftraege') || path.startsWith('/merkmale') ? [] : {});
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(body),
    });
  });

  const page = await context.newPage();
  await page.addInitScript(
    ({ user, mode }) => {
      localStorage.setItem('timestamps_access_token', 'visual-proof-token');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
      );
      localStorage.setItem('timestamps_color_mode', mode);
    },
    { user: ADMIN_USER, mode: colorMode }
  );

  page.on('pageerror', (err) => errors.push(`[${name}] pageerror: ${err.message}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      errors.push(`[${name}] console.error: ${msg.text()}`);
    }
  });

  await page.goto('/auftraege', { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.getByTestId('auftraege-tab-pruefprotokolle').waitFor({ state: 'visible', timeout: 30000 });
  const themeAttr = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
  if (themeAttr !== colorMode) {
    throw new Error(`[${name}] Expected data-theme="${colorMode}", got "${themeAttr}"`);
  }

  await page.getByTestId('auftraege-tab-pruefprotokolle').click();
  await page.getByTestId('pruefprotokoll-assistent').waitFor({ state: 'visible' });

  // Pflichtfelder ausfüllen & alle Punkte auf OK setzen, dann Punkt #6 auf Mangel -> Sperrvermerk
  await page.locator('#feld-geruest_trbs_2121-pruefer_name').fill('Meister Karl Bau');
  await page.locator('#feld-geruest_trbs_2121-befaehigte_person_nachweis').fill('TRBS-BP-2026-14');
  await page.locator('#feld-geruest_trbs_2121-geruest_ersteller_firma').fill('Gerüstbau Nord GmbH');
  await page.getByRole('button', { name: 'Alle Punkte auf OK setzen' }).click();

  const punkt6 = page.getByTestId('pruefpunkt-trbs_06_seitenschutz');
  await punkt6.getByRole('button', { name: 'Mangel' }).click();
  await page.locator('#notiz-trbs_06_seitenschutz').fill('Zwischenholm in Ebene 3 auf Nordseite fehlt (4 m Abschnitt).');

  await page.locator('#sig-pruefer').fill('Meister Karl Bau');
  await page.getByRole('button', { name: 'Protokoll prüfen & Export erzeugen' }).click();
  await page.getByTestId('sperrvermerk-banner').waitFor({ state: 'visible' });
  await page.getByTestId('pruefprotokoll-vorschau').waitFor({ state: 'visible' });
  // Warten bis kurzzeitiger Toast ausgeblendet ist, damit Checklisten-Punkte frei sichtbar sind
  await page.waitForTimeout(4300);

  if (isMobile) {
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth
    );
    if (overflow > 2) {
      throw new Error(`[${name}] Horizontal mobile overflow: ${overflow}px`);
    }
  }

  const outPath = resolve(ziel, `checklisten-${name}.png`);
  await page.screenshot({ path: outPath, fullPage: true });
  console.log(`Saved screenshot: ${outPath}`);
  await context.close();
}

try {
  await runScenario({
    name: 'desktop-light',
    viewport: { width: 1440, height: 900 },
    colorMode: 'light',
    isMobile: false,
  });
  await runScenario({
    name: 'desktop-dark',
    viewport: { width: 1440, height: 900 },
    colorMode: 'dark',
    isMobile: false,
  });
  await runScenario({
    name: 'mobile-light',
    viewport: { width: 390, height: 844 },
    colorMode: 'light',
    isMobile: true,
  });
} finally {
  await browser.close();
}

if (errors.length > 0) {
  console.error('Console/Page errors detected:', errors);
  process.exit(1);
}
console.log('Visual proof passed cleanly with 0 console/page errors.');
