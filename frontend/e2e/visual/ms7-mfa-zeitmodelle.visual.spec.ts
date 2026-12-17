/**
 * Visual-Proof fuer MS 7 (2FA + Zeitmodelle).
 *
 * Kein Backend noetig: Auth kommt aus dem localStorage, alle API-Antworten
 * werden per page.route gemockt (Muster wie integrationen.visual.spec.ts).
 */
import { expect, test, type Page } from '@playwright/test';

const ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
};

const TOKEN_PAIR = {
  access_token: 'visual-access',
  refresh_token: 'visual-refresh',
  token_type: 'bearer',
  user: ADMIN,
};

async function mitAdminSession(page: Page): Promise<void> {
  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ demo_mode: false }) })
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' }) })
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preset: 'bau_handwerk',
        flags: { kolonnen: true, maschinen: true, gaeb: true, schichtplan: true, stempeluhr: true, stundenzettel: true, kiosk: true, zertifikate: true, auftragsbuchung: true },
        ueberschrieben: {},
        auswahl_offen: false,
      }),
    })
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ungelesen: 0 }) })
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        server_utc: '2026-12-17T09:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-17T10:00:00+01:00',
        wochentag: 'Donnerstag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      }),
    })
  );
}

test('Login erzwingt TOTP-Eingabe bei 2FA-Pflicht (MfaGate)', async ({ page }) => {
  // Catch-all zuerst (Playwright matcht in umgekehrter Reihenfolge, der
  // zuletzt registrierte gewinnt): Cockpit-Aufrufe nach dem Login neutral.
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
  );

  await page.route('**/api/v1/auth/login', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ mfa_required: 'totp', mfa_token: 'visual-mfa-token' }),
    })
  );
  await page.route('**/api/v1/auth/mfa/verify-login', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(TOKEN_PAIR),
    })
  );
  await page.goto('/login');
  await page.getByLabel('E-Mail').fill('admin@demo.local');
  await page.getByLabel('Passwort').fill('geheim');
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();

    await expect(page.getByText('Zwei-Faktor-Prüfung')).toBeVisible();
  await expect(page.getByPlaceholder('123456')).toBeVisible();
  await page.screenshot({ path: 'test-results/visual/ms7-login-totp.png', fullPage: true });

  await page.getByPlaceholder('123456').fill('123456');
  await page.getByRole('button', { name: 'Prüfen und anmelden' }).click();
  await page.waitForURL('**/cockpit');
});

test('Login mit setup_required erzwingt 2FA-Setup (MfaSetupFlow)', async ({ page }) => {
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ demo_mode: false }) })
  );
  await page.route('**/api/v1/auth/login', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ mfa_required: 'setup_required', mfa_token: 'visual-mfa-token' }),
    })
  );
  await page.route('**/api/v1/auth/mfa/setup', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        secret: 'JBSWY3DPEHPK3PXP',
        otpauth_uri: 'otpauth://totp/TimeStamps:admin@demo.local?secret=JBSWY3DPEHPK3PXP&issuer=TimeStamps',
      }),
    })
  );

  await page.goto('/login');
  await page.getByLabel('E-Mail').fill('admin@demo.local');
  await page.getByLabel('Passwort').fill('geheim');
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();

  const totpChooser = page.getByRole('button', { name: /Stattdessen Authenticator-App/ });
  const totpSecret = page.locator('code').filter({ hasText: 'JBSWY3DPEHPK3PXP' });
  await expect(totpChooser.or(totpSecret)).toBeVisible();
  if (await totpChooser.isVisible()) {
    await totpChooser.click();
  }

  // <code> statt getByText: der otpauth-URI enthaelt den Secret ebenfalls
  // (Strict-Mode wuerde 2 Treffer melden).
  await expect(totpSecret).toBeVisible();
  await page.screenshot({ path: 'test-results/visual/ms7-login-setup.png', fullPage: true });
});

test('Einstellungen zeigen 2FA-Status und Policy-Konfiguration', async ({ page }) => {
  await mitAdminSession(page);
  await page.route('**/api/v1/settings/mail', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        quelle: 'server',
        smtp_host: null,
        smtp_port: null,
        smtp_user: null,
        smtp_from: null,
        smtp_security: null,
        passwort_gesetzt: false,
        updated_at: null,
        unverschluesselt_erlaubt: false,
      }),
    })
  );
  await page.route('**/api/v1/settings/mindestlohn', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ mindestlohn_eur: null, wirksam_eur: '13.90', quelle: 'server' }),
    })
  );
  await page.route('**/api/v1/auth/mfa/status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        pflicht: true,
        enabled: false,
        pflicht_rollen: ['admin', 'sachbearbeiter_lohn', 'projektleiter'],
      }),
    })
  );
  await page.route('**/api/v1/settings/mfa-policy', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        mfa_pflicht_aktiv: true,
        mfa_pflicht_alle_rollen: false,
        mfa_pflicht_rollen: ['admin', 'sachbearbeiter_lohn', 'projektleiter'],
      }),
    })
  );

  await page.route('**/api/v1/settings/aussendienst', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ aussendienst_pro_aktiv: false, presets: [] }),
    })
  );
  await page.route('**/api/v1/settings/arbzg', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ arbzg_zeitzone: 'Europe/Berlin' }) })
  );
  await page.route('**/api/v1/settings/clock-drift', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ clock_drift_warn_sec: 30, clock_drift_block_sec: 120 }) })
  );
  await page.route('**/api/v1/settings/zeitquelle', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ zeitquelle_modus: 'system_ntp', zeitserver_hosts: 'ptbtime1.ptb.de', hosts_liste: ['ptbtime1.ptb.de'] }),
    })
  );
  await page.route('**/api/v1/settings/gps', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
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
      }),
    })
  );
  await page.route('**/api/v1/planung/einstellungen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ horizont_tage: 28, kolonne_id: null, geerbt: false }),
    })
  );
  await page.route('**/api/v1/audit-history*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ total: 0, items: [] }) })
  );
  await page.route('**/api/v1/vma/aktualitaet*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        status: 'bestaetigt',
        bezugsdatum: '2026-12-31',
        bezugsjahr: 2026,
        bestaetigt: true,
        geladen: true,
        veraltet: false,
        warnung: '',
        hinweis: 'BMF-Pauschalen 2026 bestätigt.',
        stand_jahr: 2026,
        bmf_schreiben_datum: '2026-01-01',
        stand_datum: '2026-01-01',
        gueltig_ab: '2026-01-01',
        quelle_url: null,
        quelle_hinweis: 'Standard',
        quelle_typ: 'fixture',
        kennung: 'BMF-2026',
        pruefsumme: 'demo',
        bestaetigt_am: '2026-01-15T10:00:00Z',
        bestaetigt_von: 'Admin Demo',
        jahre: [],
        abschnitte: [],
        fallback: false,
      }),
    })
  );
  await page.route('**/api/v1/aussendienst/vma-pauschalen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        bmf_aktualitaet: {
          status: 'bestaetigt',
          bezugsdatum: '2026-12-31',
          bezugsjahr: 2026,
          bestaetigt: true,
          geladen: true,
          veraltet: false,
          warnung: '',
          hinweis: 'BMF-Pauschalen 2026 bestätigt.',
          stand_jahr: 2026,
          bmf_schreiben_datum: '2026-01-01',
          stand_datum: '2026-01-01',
          gueltig_ab: '2026-01-01',
          quelle_url: null,
          quelle_hinweis: 'Standard',
          quelle_typ: 'fixture',
          kennung: 'BMF-2026',
          pruefsumme: 'demo',
          bestaetigt_am: '2026-01-15T10:00:00Z',
          bestaetigt_von: 'Admin Demo',
          jahre: [],
          abschnitte: [],
          fallback: false,
        },
        version: {
          kennung: 'BMF-2026',
          gueltig_ab: '2026-01-01',
          stand_datum: '2026-01-01',
          quelle_hinweis: 'Standard',
          quelle_url: null,
          quelle_typ: 'fixture',
          pruefsumme: 'demo',
          importiert_am: null,
          ist_standard: true,
        },
        pauschalen: [],
        versionen: [],
        bestaetigungen: [],
        quelle_konfiguriert: false,
      }),
    })
  );

  await page.goto('/einstellungen');
  await expect(page.getByRole('heading', { name: 'Einstellungen', exact: true })).toBeVisible();
  await expect(page.getByText('Zwei-Faktor-Authentifizierung (2FA)')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Jetzt einrichten' })).toBeVisible();
  await expect(page.getByText('2FA-Pflicht (mandantenweit)')).toBeVisible();
  await page.screenshot({ path: 'test-results/visual/ms7-einstellungen-2fa.png', fullPage: true });
});

const MODELLE = [
  {
    id: 'aaaa1111-0000-0000-0000-000000000001',
    tenant_id: '22222222-2222-2222-2222-222222222222',
    name: 'Vollzeit 40h',
    typ: 'woche',
    konfiguration: { soll_wochenstunden: 40, arbeitstage: ['mo', 'di', 'mi', 'do', 'fr'] },
    is_active: true,
  },
  {
    id: 'aaaa1111-0000-0000-0000-000000000002',
    tenant_id: '22222222-2222-2222-2222-222222222222',
    name: 'Gleitzeit Bauhof',
    typ: 'gleitzeit',
    konfiguration: {
      rahmenzeit_von: '06:00',
      rahmenzeit_bis: '20:00',
      kernzeit_von: '09:00',
      kernzeit_bis: '15:00',
      soll_wochenstunden: 38.5,
      arbeitstage: ['mo', 'di', 'mi', 'do', 'fr'],
    },
    is_active: true,
  },
];

const ZUWEISUNGEN = [
  {
    id: 'bbbb2222-0000-0000-0000-000000000001',
    mitarbeiter_id: '11111111-1111-1111-1111-111111111111',
    zeitmodell_id: 'aaaa1111-0000-0000-0000-000000000001',
    gueltig_von: '2026-01-01',
    gueltig_bis: null,
    grund: 'Erstzuweisung Vollzeit',
  },
];

test('Zeitmodelle-Seite zeigt Modelle, Zuweisungen und Prognose', async ({ page }) => {
  await mitAdminSession(page);
  await page.route('**/api/v1/zeitmodelle', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MODELLE) })
  );
  await page.route('**/api/v1/zeitmodelle/*/zuweisungen', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ZUWEISUNGEN) })
  );
  await page.route('**/api/v1/regeln/templates', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ templates: [], matrix_pairs_count: 45 }),
    })
  );
  await page.route('**/api/v1/regeln/simulate', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        compliance_status: 'GREEN',
        blocking_items: [],
        warnings: [],
        timeline: {
          soll: { start: '07:10', end: '15:45', minutes: 485 },
          ist_roh: { start: '06:55', end: '15:45', minutes: 530 },
          bewertet: { start: '07:10', end: '15:45', minutes: 485, karenz_pinned: true, karenz_clipped_min: 15 },
        },
        day_summary: {
          work_date: '2026-03-16',
          target_min: 485,
          raw_gross_min: 530,
          paid_net_min: 485,
          qualifying_break_min: 30,
          unpaid_short_break_min: 0,
          auto_break_min: 0,
          auto_break_state: 'OK',
          raw_order_min: 0,
          info_codes: [],
        },
        steps: [],
      }),
    })
  );

  await page.goto('/zeitmodelle');
  await expect(page.getByRole('heading', { name: /Arbeitszeitregeln/ })).toBeVisible();
  await page.getByRole('tab', { name: /Zeitmodelle/ }).click();
  await expect(page.getByText('Vollzeit 40h')).toBeVisible();
  await expect(page.getByText('Gleitzeit Bauhof')).toBeVisible();

  await page.getByRole('button', { name: 'Zuweisungen' }).first().click();
  await expect(page.getByText('Erstzuweisung Vollzeit')).toBeVisible();
  await page.screenshot({ path: 'test-results/visual/ms7-zeitmodelle.png', fullPage: true });
});
