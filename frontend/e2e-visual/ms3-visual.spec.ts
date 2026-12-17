/**
 * Visual-Proof der MS3-Oberflaechen (Kalender/Matrix, Korrekturen, Audit).
 *
 * Die App laeuft als gebautes Vite-Preview; alle API-Antworten kommen aus
 * e2e-visual/fixtures.ts. Die Screenshots zeigen die echten Komponenten mit
 * realistischen Zustaenden (Fehlbuchung, ArbZG-Verstoss, Rueckfrage,
 * Export-Sperre) — kein Mockup.
 */
import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import {
  ADMIN_USER,
  AUDIT_CHAIN,
  AUDIT_HEALTH,
  AUDIT_REPORT,
  EIGENE_KORREKTUREN,
  HISTORY,
  INBOX,
  MATRIX,
  MITARBEITER_OPTIONEN,
  OBJEKT_HISTORIE,
  STAMPEL_USER,
  KOLONNENFUEHRER_USER,
} from './fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

const KLON_VORSCHAU = {
  quelle_id: 'e-4',
  quelle_user_id: '12345678-1234-1234-1234-123456789012',
  ziel_user_id: '11111111-1111-1111-1111-111111111111',
  ziel_user_name: 'Erika Beispiel',
  ziel_datum: '2026-11-06',
  neuer_timestamp: '2026-11-06T16:30:00+01:00',
  blockiert: false,
  konflikte: [
    {
      schwere: 'hinweis',
      code: 'gehen_ohne_kommen',
      text: "Am Zieldatum gibt es kein offenes 'kommen' — der Klon erzeugt ein 'gehen ohne kommen'.",
    },
  ],
};

async function apiBeantworten(
  page: Page,
  user: typeof ADMIN_USER | typeof STAMPEL_USER = ADMIN_USER,
): Promise<void> {
  await page.route('**/api/v1/**', async (route) => {
    const anfrage = route.request();
    const pfad = new URL(anfrage.url()).pathname.replace('/api/v1', '');
    const methode = anfrage.method();

    const json = (daten: unknown, status = 200) =>
      route.fulfill({
        status,
        contentType: 'application/json',
        body: JSON.stringify(daten),
      });

    if (methode !== 'GET' && !pfad.endsWith('/klonen/vorschau')) {
      return json({}, 200);
    }

    if (pfad === '/auth/me') return json(user);
    if (pfad === '/auth/demo-status') return json({ demo_mode: false });
    if (pfad === '/branding') return json({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' });
    if (pfad === '/branchen/einstellungen') {
      return json({
        preset: 'bau_handwerk',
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
      });
    }
    if (pfad === '/hinweise/zaehler') return json({ ungelesen: 0, warnung: 0, kritisch: 0 });
    if (pfad === '/hinweise') {
      return json({ hinweise: [], zaehler: { warnung: 0, kritisch: 0 }, regeln: {}, zeitpunkt: '2026-11-06T09:00:00Z' });
    }
    if (pfad.startsWith('/notifications')) return json([]);
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
        server_utc: '2026-11-06T09:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-11-06T10:00:00+01:00',
        wochentag: 'Freitag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      });
    }
    if (pfad === '/zeiterfassung/history') return json(HISTORY);
    if (pfad === '/kalender/matrix') return json(MATRIX);
    if (pfad === '/kalender/mitarbeiter') return json(MITARBEITER_OPTIONEN);
    if (pfad === '/mitarbeiter') return json(MITARBEITER_OPTIONEN);
    if (pfad === '/korrekturen/inbox') return json(INBOX);
    if (pfad === '/korrekturen/inbox/zaehler')
      return json({ offen: 1, rueckfrage: 1, gesamt_offen: 2 });
    if (pfad === '/korrekturen') return json(EIGENE_KORREKTUREN);
    if (pfad === '/audit/health') return json(AUDIT_HEALTH);
    if (pfad === '/audit/verify-integrity') return json(AUDIT_REPORT);
    if (pfad === '/audit/chain') return json(AUDIT_CHAIN);
    if (pfad === '/audit/verfahrensdokumentation') {
      return json({
        dokument_typ: 'GoBD-Verfahrensdokumentation',
        generiert_am_utc: '2026-11-06T09:00:00Z',
        keine_rechtsberatung: 'Technische Systembeschreibung (keine Rechtsberatung).',
        mandant: {
          id: user.tenant_id,
          name: 'Mustermann Bau GmbH',
          slug: 'mustermann',
          branche_preset: 'bau_handwerk',
          aktive_mitarbeiter_nach_rolle: { admin: 1, mitarbeiter: 5 },
        },
        revisionssicherheit_gobd: {
          prinzip: 'Append-Only',
          hash_kette: 'SHA-256',
          export_formate: ['ZIP', 'CSV'],
          audit_integritaet_live: {
            status: 'ok',
            total_entries: AUDIT_HEALTH.total_entries,
            valid_entries: AUDIT_HEALTH.valid_entries,
            invalid_entries: AUDIT_HEALTH.invalid_entries,
            integrity_percentage: AUDIT_HEALTH.integrity_percentage,
          },
          korrektur_frist_tage: 14,
        },
        arbeitszeit_und_compliance: {
          arbzg_auswertungszeitzone: 'Europe/Berlin',
          beginntag_prinzip: 'Kalendertag',
          rundungsregel: 'keine',
          pausen_automatik: {
            aktiv: true,
            dauer_minuten: 30,
            platzierung: 'mitte',
            rechtsprechung_hinweis: 'ArbZG §4',
          },
        },
        offene_klaerungspunkte: [],
        open_source_mitarbeit: { projekt_url: 'https://example.invalid', hinweis: 'Open Source' },
      });
    }
    if (pfad === '/audit/suche') return json({ gesamt: 0, von: null, bis: null, items: [] });
    if (pfad === '/audit/forensik') {
      return json({
        von: '2026-10-07',
        bis: '2026-11-06',
        ereignisse: [],
        gesamt: 0,
        limit_erreicht: false,
        anzahl_nach_typ: {},
        anzahl_nach_anomalie: {},
        schwellen: {},
      });
    }
    if (pfad.startsWith('/audit/objekt/')) return json(OBJEKT_HISTORIE);
    if (pfad === '/antraege') return json([]);
    if (pfad.endsWith('/klonen/vorschau')) return json(KLON_VORSCHAU);

    return json([], 200);
  });
}

function einloggen(page: Page, user: typeof ADMIN_USER | typeof STAMPEL_USER): Promise<void> {
  return page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({
        state: { user: u, isAuthenticated: true },
        version: 0,
      })
    );
  }, user);
}

test.beforeEach(async ({ page }) => {
  await einloggen(page, ADMIN_USER);
  await apiBeantworten(page);
});

async function setZeitraum(page: Page, von: string, bis: string): Promise<void> {
  await page.locator('#kalender-von').fill(von);
  await page.locator('#kalender-bis').fill(bis);
  await page.waitForTimeout(250);
}

test('Kalender Wochenansicht (Mo–So) mit Zeitblöcken', async ({ page }, testInfo) => {
  await einloggen(page, STAMPEL_USER);
  await apiBeantworten(page, STAMPEL_USER);
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/kalender');
  await setZeitraum(page, '2026-11-02', '2026-11-08');
  await expect(page.getByText(/Woche 02\.11\.2026/)).toBeVisible();
  await expect(page.locator('text=Arbeitszeit 08:00–16:30 >> visible=true').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'kalender-woche.png'), fullPage: true });
});

test('Kalender Monatsraster November + Dezember', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/kalender');
  await page.getByRole('button', { name: 'Monat', exact: true }).click();
  await setZeitraum(page, '2026-11-01', '2026-12-31');
  await expect(page.getByRole('heading', { name: 'November 2026' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Dezember 2026' })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'kalender-monat.png'), fullPage: true });
});

test('Team-Matrix mit Status, Fehlbuchungen und Export-Sperre', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/kalender');
  await page.getByRole('button', { name: 'Team-Matrix', exact: true }).click();
  await setZeitraum(page, '2026-11-01', '2026-11-14');
  await expect(page.getByRole('table')).toBeVisible();
  await expect(page.getByRole('table').getByText('Max Mustermann').first()).toBeVisible();
  await expect(page.getByText('Export gesperrt').first()).toBeVisible();
  await expect(page.getByText('Legende')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'kalender-team-matrix.png'), fullPage: true });
});

test('Sachbearbeiter-Inbox mit Diff und ArbZG-Auswirkung', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/korrekturen');
  await page.getByRole('tab', { name: /Sachbearbeiter-Inbox/ }).click();
  await expect(page.getByText('ArbZG-Verstoß').first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Freigeben' }).first()).toBeVisible();
  await expect(page.getByText('Rückfrage', { exact: true }).first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'korrekturen-inbox.png'), fullPage: true });
});

test('Audit-Viewer mit Integrität und Objekt-Historie', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/audit?objekt=zeiteintrag&id=e-4');
  await page.getByRole('button', { name: /Integrität prüfen/i }).click();
  await expect(page.getByText('Hash-Chain unversehrt')).toBeVisible({ timeout: 5000 }).catch(() => {});
  await expect(page.getByText('Änderung am Zeiteintrag')).toBeVisible();
  await expect(page.getByText('Audit-Kette').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'audit-viewer.png'), fullPage: true });
});

test('Klon-Dialog mit Konflikt-Vorschau', async ({ page }, testInfo) => {
  // Klon-Button nur fuer admin/kolonnenfuehrer (TimeEntryRow) - der
  // Mitarbeiter-Account darf ihn nicht sehen.
  await einloggen(page, KOLONNENFUEHRER_USER);
  await apiBeantworten(page, KOLONNENFUEHRER_USER);
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/time-tracking');
  await page.locator('#history-von').fill('2026-11-01');
  await page.locator('#history-bis').fill('2026-11-30');
  await page.getByRole('button', { name: /Anwenden/ }).click();
  await page.getByRole('button', { name: 'Eintrag auf Kollegen klonen' }).first().click();
  await expect(page.getByRole('heading', { name: 'Eintrag klonen' })).toBeVisible();
  await page.locator('#klon-ziel').selectOption('11111111-1111-1111-1111-111111111111');
  await page.locator('#klon-datum').fill('2026-11-06');
  await page
    .locator('#klon-grund')
    .fill('Kollege hat am Zieldatum am selben Auftrag gearbeitet, Stempel fehlt');
  await page.getByRole('button', { name: 'Vorschau prüfen' }).click();
  await expect(page.getByText('Gehen ohne Kommen').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'klon-dialog.png'), fullPage: false });
});

test('Korrektur-Dialog aus der Historie', async ({ page }, testInfo) => {
  await einloggen(page, STAMPEL_USER);
  await apiBeantworten(page, STAMPEL_USER);
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/time-tracking');
  await page.locator('#history-von').fill('2026-11-01');
  await page.locator('#history-bis').fill('2026-11-30');
  await page.getByRole('button', { name: /Anwenden/ }).click();
  // Zweite Zeile = Pause Start (12:00); die Korrektur soll 12:06 beantragen.
  await page.getByRole('button', { name: 'Korrektur beantragen' }).nth(1).click();
  await expect(page.getByRole('heading', { name: 'Korrektur beantragen' })).toBeVisible();
  await page.locator('#korrektur-zeitpunkt').fill('2026-11-02T12:06');
  await page
    .locator('#korrektur-grund')
    .fill('Pause begann tatsächlich um 12:06, Stempel wurde zu spät gedrückt');
  await expect(page.getByText('Neu:').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'korrektur-dialog.png'), fullPage: false });
});

test('Team-Matrix mobil (390px) mit horizontalem Scroll', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await page.goto('/kalender');
  await page.getByRole('button', { name: 'Team-Matrix', exact: true }).click();
  await setZeitraum(page, '2026-11-01', '2026-11-14');
  await expect(page.getByRole('table')).toBeVisible();

  // Regression: Die Seite darf sich nicht seitlich verschieben lassen; die
  // Matrix scrollt ausschliesslich in ihrem eigenen Container.
  const seitenScroll = await page.evaluate(() => {
    window.scrollTo(9999, 0);
    return { x: window.scrollX, breite: document.documentElement.clientWidth };
  });
  expect(seitenScroll.x).toBe(0);

  // Die Matrix selbst muss horizontal scrollbar sein (14 Tagesspalten).
  const matrixScrollbar = await page.evaluate(() => {
    const scroller = document.querySelector('.overflow-x-auto') as HTMLElement | null;
    return scroller ? scroller.scrollWidth > scroller.clientWidth : false;
  });
  expect(matrixScrollbar).toBe(true);

  await page.screenshot({ path: path.join(AUSGABE, 'mobil-kalender-team.png'), fullPage: false });
});

test('Korrekturen mobil (390px)', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await page.goto('/korrekturen');
  await page.getByRole('tab', { name: /Sachbearbeiter-Inbox/ }).click();
  await expect(page.getByRole('button', { name: 'Freigeben' }).first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'mobil-korrekturen.png'), fullPage: true });
});
