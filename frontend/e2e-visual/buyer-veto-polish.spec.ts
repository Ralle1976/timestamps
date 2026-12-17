/**
 * Visual-Proof Käufer-Veto Polish:
 * LandingPage, DashboardPage, MonatsabschlussPage (20-Zeilen-Vorschau-Hinweis +
 * Inline-Checkliste + kein Meine-Monate für Admin) und StundenzettelMatrix Mobil.
 * Geprüft auf Desktop (1440x900) und iPhone 13 (390x844).
 */
import { test, expect, devices, type Page } from '@playwright/test';
import path from 'node:path';

const AUSGABE = path.join(process.cwd(), 'visual-proof');
const TENANT = '11111111-1111-1111-1111-111111111111';
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const MA_ID = '22345678-1234-1234-1234-123456789014';

const ADMIN_USER = {
  id: ADMIN_ID,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

const MA_USER = {
  id: MA_ID,
  email: 'lukas@demo.local',
  vorname: 'Lukas',
  nachname: 'Becker',
  rolle: 'mitarbeiter',
  erfassungsmodus: 'kommen_gehen',
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

async function stubCommonApi(
  page: Page,
  opts: { demoMode?: boolean; user?: typeof ADMIN_USER | typeof MA_USER } = {}
): Promise<void> {
  const user = opts.user ?? ADMIN_USER;
  const demoMode = opts.demoMode ?? false;
  const vorschauPositionen = Array.from({ length: 24 }, (_, idx) => ({
    personalnummer: String(1001 + idx),
    name: idx === 0 ? 'Lukas Becker' : `Monteur ${idx + 1}`,
    lohnart: idx % 2 === 0 ? '1000' : '1200',
    bezeichnung: idx % 2 === 0 ? 'Regelarbeitszeit' : 'Nachtzuschlag 25%',
    wert: '8.00',
  }));

  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const pfad = new URL(req.url()).pathname.replace('/api/v1', '');
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (pfad === '/auth/demo-status') {
      return json({
        demo_mode: demoMode,
        reset_interval: '60 Min.',
        sandbox_active: false,
        sandbox_slug: null,
        sandbox_expires_at: null,
        sandbox_ttl_sec: null,
      });
    }
    if (pfad === '/auth/me') return json(user);
    if (pfad === '/branding') {
      return json({
        theme_preset: 'bau_orange',
        brand_accent_hex: null,
        brand_name_override: null,
        ui_variant: 'werkbank_klar',
        updated_at: null,
      });
    }
    if (pfad === '/branchen/einstellungen') {
      return json({
        preset: 'bau_handwerk',
        preset_name: 'Bau & Handwerk',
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
        preset_gewaehlt_am: '2026-12-01T09:00:00+01:00',
      });
    }
    if (pfad === '/hinweise/zaehler') return json({ warnung: 0, kritisch: 0 });
    if (pfad === '/notifications/live-alerts') return json({ worked_today_min: 0, alerts: [] });
    if (pfad === '/audit-history') return json({ total: 0, items: [] });
    if (pfad === '/settings/arbzg') return json({ arbzg_zeitzone: 'Europe/Berlin' });
    if (pfad === '/settings/clock-drift') return json({ clock_drift_warn_sec: 120, clock_drift_block_sec: 600 });
    if (pfad === '/time-entries/status' || pfad === '/zeiterfassung/meine/status') {
      return json({ is_clocked_in: false, current_entry: null, status: 'nicht_gestempelt' });
    }
    if (pfad === '/time-entries' || pfad === '/time-entries/today' || pfad === '/zeiterfassung/history') {
      return json([]);
    }
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
        server_utc: new Date().toISOString(),
        timezone: 'Europe/Berlin',
        offset_minutes: 60,
        dst_active: false,
      });
    }
    if (pfad === '/teams') return json([{ id: 'kol-1', name: 'Kolonne Nord', is_active: true }]);
    if (pfad === '/monatsabschluesse/status') {
      return json({ jahr: 2026, monate: [] });
    }
    if (pfad === '/monatsabschluesse/uebersicht') {
      return json([
        {
          user_id: MA_ID,
          name: 'Lukas Becker',
          stufe: 'mitarbeiter',
          festgeschrieben: false,
          arbzg_bestaetigt: false,
        },
        {
          user_id: '32345678-1234-1234-1234-123456789015',
          name: 'Anna Monteurin',
          stufe: 'vorgesetzt',
          festgeschrieben: false,
          arbzg_bestaetigt: true,
        },
      ]);
    }
    if (pfad === '/monatsabschluesse/periode-cockpit') {
      return json({
        jahr: 2026,
        monat: 12,
        festgehalt_schutz_anzahl: 1,
        zeilen: [
          {
            user_id: MA_ID,
            name: 'Lukas Becker',
            ist_festgehalt: false,
            employment_type: 'vollzeit',
            arbzg_bestaetigt: false,
            stufe: 'mitarbeiter',
            periode_status: 'OPEN',
            r8_blocker_count: 0,
            r8_blocker_codes: [],
          },
          {
            user_id: '32345678-1234-1234-1234-123456789015',
            name: 'Anna Monteurin',
            ist_festgehalt: true,
            employment_type: 'vollzeit',
            arbzg_bestaetigt: true,
            stufe: 'vorgesetzt',
            periode_status: 'REVIEW_LOCKED',
            r8_blocker_count: 0,
            r8_blocker_codes: [],
          },
        ],
        retro_deltas: [],
      });
    }
    if (pfad.startsWith('/monatsabschluesse/') && pfad.endsWith('/checkliste')) {
      return json({
        ok: true,
        arbzg_anzahl: 1,
        blocker: [],
      });
    }
    if (pfad === '/lohn-export/profile') {
      return json({ profile: [{ id: 'DATEV_LODAS', name: 'DATEV LODAS' }] });
    }
    if (pfad === '/lohn-export/laeufe') {
      return json([]);
    }
    if (pfad === '/lohn-export/vorschau') {
      return json({
        profil: 'DATEV_LODAS',
        zeitraum: { von: '2026-12-01', bis: '2026-12-31', label: 'Dezember 2026' },
        summe_wert: '192.00',
        hinweise: ['Festgehalt-Schutz aktiv für 1 Mitarbeiter.'],
        positionen: vorschauPositionen,
      });
    }
    return json({});
  });
}

async function einloggen(page: Page, user: typeof ADMIN_USER | typeof MA_USER): Promise<void> {
  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
    );
  }, user);
}

test('LandingPage Desktop (1440x900)', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop');
  await stubCommonApi(page, { demoMode: true });
  await page.goto('/landing');
  await expect(page.getByTestId('landing-hero-heading')).toBeVisible();
  await expect(page.getByText('Zeiterfassung fürs Handwerk')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'buyer-veto-landing-desktop.png'), fullPage: false });
});

test('LandingPage iPhone 13 (390x844)', async ({ browser }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobil');
  const context = await browser.newContext({ ...devices['iPhone 13'] });
  const page = await context.newPage();
  await stubCommonApi(page, { demoMode: true });
  await page.goto('/landing');
  await expect(page.getByTestId('landing-hero-heading')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'buyer-veto-landing-iphone13.png'), fullPage: false });
  await context.close();
});

test('DashboardPage Desktop & iPhone 13', async ({ browser, page }, testInfo) => {
  if (testInfo.project.name === 'desktop') {
    await einloggen(page, MA_USER);
    await stubCommonApi(page, { user: MA_USER });
    await page.goto('/dashboard');
    await expect(page.getByTestId('assigned-erfassungsmodus-banner')).toBeVisible();
    await page.getByRole('button', { name: 'Wie funktioniert dieser Bereich?' }).click();
    await expect(
      page.getByText('Verfolgen Sie hier Ihre tägliche Arbeitszeit, Ihre Summen für heute, Woche und Monat sowie Ihre heutigen Buchungen.')
    ).toBeVisible();
    await page.screenshot({ path: path.join(AUSGABE, 'buyer-veto-dashboard-desktop.png'), fullPage: true });
  } else {
    const context = await browser.newContext({ ...devices['iPhone 13'] });
    const mPage = await context.newPage();
    await einloggen(mPage, MA_USER);
    await stubCommonApi(mPage, { user: MA_USER });
    await mPage.goto('/dashboard');
    await expect(mPage.getByTestId('assigned-erfassungsmodus-banner')).toBeVisible();
    await mPage.screenshot({ path: path.join(AUSGABE, 'buyer-veto-dashboard-iphone13.png'), fullPage: true });
    await context.close();
  }
});

test('MonatsabschlussPage Desktop & iPhone 13 (Vorschau-Hinweis + Inline-Checkliste)', async ({ browser, page }, testInfo) => {
  if (testInfo.project.name === 'desktop') {
    await einloggen(page, ADMIN_USER);
    await stubCommonApi(page, { user: ADMIN_USER });
    await page.goto('/monatsabschluss');
    await expect(page.locator('table').getByText('Lukas Becker')).toBeVisible();
    await expect(page.getByTestId('d6-meine-monate')).toHaveCount(0);
    await page.getByRole('button', { name: 'DATEV LODAS Vorschau' }).click();
    await expect(page.getByTestId('d6-vorschau-limit-hinweis')).toBeVisible();
    await page.locator('table').getByRole('button', { name: 'Checkliste' }).first().click();
    await expect(page.getByTestId('d6-inline-checkliste')).toBeVisible();
    await page.screenshot({ path: path.join(AUSGABE, 'buyer-veto-monatsabschluss-desktop.png'), fullPage: true });
  } else {
    const context = await browser.newContext({ ...devices['iPhone 13'] });
    const mPage = await context.newPage();
    await einloggen(mPage, ADMIN_USER);
    await stubCommonApi(mPage, { user: ADMIN_USER });
    await mPage.goto('/monatsabschluss');
    const mobilCockpit = mPage.getByTestId('d6-cockpit-mobil');
    await expect(mobilCockpit.getByText('Lukas Becker')).toBeVisible();
    await mobilCockpit.getByRole('button', { name: 'Checkliste' }).first().click();
    await expect(mPage.getByTestId('d6-inline-checkliste-mobil')).toBeVisible();
    const overflow = await mPage.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth
    );
    expect(overflow).toBeLessThanOrEqual(2);
    await mPage.screenshot({ path: path.join(AUSGABE, 'buyer-veto-monatsabschluss-iphone13.png'), fullPage: true });
    await context.close();
  }
});

test('StundenzettelMatrix iPhone 13 (Mobile Karten + Ungespeichert-Badge)', async ({ browser }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobil');
  const context = await browser.newContext({ ...devices['iPhone 13'] });
  const mPage = await context.newPage();
  const szUser = { ...MA_USER, erfasst_eigene_zeit: true };
  await einloggen(mPage, szUser);

  const BOGEN_ID = '33333333-3333-3333-3333-333333333333';
  const AUFTRAG_ID = '22222222-2222-2222-2222-222222222222';
  await mPage.route('**/api/v1/**', async (route) => {
    const pfad = new URL(route.request().url()).pathname.replace('/api/v1', '');
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });
    if (pfad === '/auth/me') return json(szUser);
    if (pfad === '/auth/demo-status') return json({ demo_mode: false });
    if (pfad === '/branding') return json({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' });
    if (pfad === '/branchen/einstellungen') {
      return json({
        preset: 'buero_agentur',
        preset_name: 'Büro & Agentur',
        flags: { stundenzettel: true, auftragsbuchung: true, stempeluhr: true },
        ueberschrieben: {},
        auswahl_offen: false,
      });
    }
    if (pfad === '/auftraege') {
      return json([
        { id: AUFTRAG_ID, tenant_id: TENANT, name: 'Neubau Musterweg', nummer: 'A-1042', status: 'aktiv', is_active: true, created_at: '', updated_at: '' },
      ]);
    }
    if (pfad === '/stundenzettel/' || pfad === '/stundenzettel') {
      return json([
        { id: BOGEN_ID, user_id: MA_ID, user_name: 'Lukas Becker', kw_start: '2026-12-07', status: 'entwurf', gesamt_stunden: '16.00' },
      ]);
    }
    if (pfad === `/stundenzettel/${BOGEN_ID}`) {
      return json({
        id: BOGEN_ID,
        user_id: MA_ID,
        user_name: 'Lukas Becker',
        kw_start: '2026-12-07',
        status: 'entwurf',
        gesamt_stunden: '16.00',
        positionen: [
          { id: 'p1', auftrag_id: AUFTRAG_ID, auftrag_nummer: 'A-1042', auftrag_name: 'Neubau Musterweg', wochentag: 0, stunden: '8.00', notiz: null },
          { id: 'p2', auftrag_id: AUFTRAG_ID, auftrag_nummer: 'A-1042', auftrag_name: 'Neubau Musterweg', wochentag: 1, stunden: '8.00', notiz: null },
        ],
        tages_summen: ['8.00', '8.00', '0.00', '0.00', '0.00', '0.00', '0.00'],
        auftrag_summen: [{ auftrag_id: AUFTRAG_ID, stunden: '16.00' }],
      });
    }
    if (pfad === '/hinweise/zaehler') return json({ warnung: 0, kritisch: 0 });
    if (pfad === '/notifications/live-alerts') return json({ worked_today_min: 0, alerts: [] });
    if (pfad === '/audit-history') return json({ total: 0, items: [] });
    return json({});
  });

  await mPage.goto('/stundenzettel');
  await mPage.getByRole('button', { name: /Woche ab 07\.12\.2026/ }).click();
  await expect(mPage.getByTestId('stundenzettel-matrix-mobil')).toBeVisible();
  await mPage.getByLabel('Neubau Musterweg Mi (Mobil)').fill('4,5');
  await expect(mPage.getByTestId('stundenzettel-dirty-badge')).toBeVisible();
  await mPage.screenshot({ path: path.join(AUSGABE, 'buyer-veto-stundenzettel-iphone13.png'), fullPage: true });
  await context.close();
});

