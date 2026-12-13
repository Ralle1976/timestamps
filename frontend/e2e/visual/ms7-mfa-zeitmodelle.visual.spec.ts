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
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN) })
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
  await page.getByRole('button', { name: 'Anmelden' }).click();

    await expect(page.getByText('Zwei-Faktor-Prüfung')).toBeVisible();
  await expect(page.getByPlaceholder('123456')).toBeVisible();
  await page.screenshot({ path: 'test-results/visual/ms7-login-totp.png', fullPage: true });

  await page.getByPlaceholder('123456').fill('123456');
  await page.getByRole('button', { name: 'Prüfen und anmelden' }).click();
  await page.waitForURL('**/cockpit');
});

test('Login mit setup_required erzwingt 2FA-Setup (MfaSetupFlow)', async ({ page }) => {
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
  await page.getByRole('button', { name: 'Anmelden' }).click();

  // <code> statt getByText: der otpauth-URI enthaelt den Secret ebenfalls
  // (Strict-Mode wuerde 2 Treffer melden).
  await expect(
    page.locator('code').filter({ hasText: 'JBSWY3DPEHPK3PXP' })
  ).toBeVisible();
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

  await page.goto('/einstellungen');
  await expect(page.getByRole('heading', { name: 'Einstellungen' })).toBeVisible();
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

  await page.goto('/zeitmodelle');
  await expect(page.getByRole('heading', { name: 'Zeitmodelle' })).toBeVisible();
  await expect(page.getByText('Vollzeit 40h')).toBeVisible();
  await expect(page.getByText('Gleitzeit Bauhof')).toBeVisible();

  await page.getByRole('button', { name: 'Zuweisungen' }).first().click();
  await expect(page.getByText('Erstzuweisung Vollzeit')).toBeVisible();
  await page.screenshot({ path: 'test-results/visual/ms7-zeitmodelle.png', fullPage: true });
});
