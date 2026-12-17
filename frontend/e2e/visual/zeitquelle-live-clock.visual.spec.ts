/**
 * Visual-Proof + Regression #39: Nach dem Speichern der Zeitquelle in den
 * Einstellungen zeigt die ServerLiveClock im Header den NTP-Abgleich sofort
 * statt erst beim naechsten 300-s-Poll. Kein Backend noetig: Auth kommt aus dem
 * localStorage, alle API-Antworten werden per page.route gemockt.
 */
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';

const AUSGABE = path.join(process.cwd(), 'test-results', 'visual');

/** Desktop und Mobil schreiben getrennte Dateien (Muster ms3-visual). */
function bildPfad(testInfo: TestInfo): string {
  const praefix = testInfo.project.name === 'desktop' ? '' : 'mobil-';
  return path.join(AUSGABE, `${praefix}zeitquelle-live-clock.png`);
}

const ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
};

const API = '/api/v1';
const HOSTS = 'ptbtime1.ptb.de, ptbtime2.ptb.de, de.pool.ntp.org';
const HOSTS_LISTE = HOSTS.split(',').map((host) => host.trim());

async function mitMockApi(page: Page): Promise<{ abfragen: string[] }> {
  let zeitquelle: 'system_ntp' | 'ntp_abgleich' = 'system_ntp';
  const abfragen: string[] = [];

  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  await page.route('**/api/v1/auth/me', (route) => route.fulfill({ json: ADMIN }));

  await page.route(`**${API}/zeiterfassung/server-zeit`, (route) => {
    abfragen.push(zeitquelle);
    const jetzt = new Date();
    const berlinWandzeit = jetzt
      .toLocaleString('sv-SE', { timeZone: 'Europe/Berlin' })
      .replace(' ', 'T');
    const offsetMin = Math.round(
      (Date.parse(`${berlinWandzeit}Z`) - jetzt.getTime()) / 60_000
    );
    const sommerzeit = offsetMin === 120;
    const kuerzel = sommerzeit ? 'MESZ' : 'MEZ';
    const ntp = zeitquelle === 'ntp_abgleich';
    return route.fulfill({
      json: {
        server_utc: jetzt.toISOString(),
        zeitzone: 'Europe/Berlin',
        lokale_zeit: berlinWandzeit,
        wochentag: jetzt.toLocaleDateString('de-DE', {
          timeZone: 'Europe/Berlin',
          weekday: 'long',
        }),
        sommerzeit,
        zeitzonen_kuerzel: kuerzel,
        jahreszeit_label: `${sommerzeit ? 'Sommerzeit' : 'Winterzeit'} (${kuerzel}, UTC+${offsetMin / 60})`,
        utc_offset_minuten: offsetMin,
        zeitquelle_modus: zeitquelle,
        zeitserver: HOSTS,
        abgleich_ok: ntp ? true : null,
        abgleich_quelle: ntp ? 'ptbtime1.ptb.de' : null,
        abgleich_drift_ms: ntp ? 2 : null,
        abgleich_fehler: null,
      },
    });
  });

  await page.route(`**${API}/settings/mail`, (route) =>
    route.fulfill({
      json: {
        quelle: 'server',
        smtp_host: null,
        smtp_port: 587,
        smtp_user: null,
        smtp_from: null,
        smtp_security: 'starttls',
        passwort_gesetzt: false,
        updated_at: null,
        unverschluesselt_erlaubt: false,
      },
    })
  );
  await page.route(`**${API}/settings/mindestlohn`, (route) =>
    route.fulfill({
      json: { mindestlohn_eur: null, wirksam_eur: '13.90', quelle: 'server' },
    })
  );
  await page.route(`**${API}/settings/arbzg`, (route) =>
    route.fulfill({ json: { arbzg_zeitzone: 'Europe/Berlin' } })
  );
  await page.route(`**${API}/settings/clock-drift`, (route) =>
    route.fulfill({ json: { clock_drift_warn_sec: null, clock_drift_block_sec: null } })
  );
  await page.route(`**${API}/settings/zeitquelle`, (route) => {
    if (route.request().method() === 'PUT') {
      zeitquelle = route.request().postDataJSON().zeitquelle_modus;
    }
    return route.fulfill({
      json: { zeitquelle_modus: zeitquelle, zeitserver_hosts: HOSTS, hosts_liste: HOSTS_LISTE },
    });
  });

  return { abfragen };
}

test('Zeitquelle gespeichert: ServerLiveClock zeigt den NTP-Abgleich sofort', async ({
  page,
}, testInfo) => {
  const { abfragen } = await mitMockApi(page);
  await page.goto('/einstellungen');

  const uhr = page.getByTestId('server-live-clock-trigger');
  const popover = page.getByTestId('server-live-clock-popover');
  const formular = page.locator('form', {
    has: page.getByLabel('Zeitquelle', { exact: true }),
  });

  await expect(uhr).toBeVisible();
  await expect(formular.getByRole('button', { name: 'Speichern' })).toBeVisible();

  // Ausgangszustand Systemuhr - zeigt zugleich, dass der erste Abruf angekommen ist
  await uhr.click();
  await expect(popover).toContainText('Server-Systemuhr (OS / NTP)');
  await page.keyboard.press('Escape');

  const abfragenVorher = abfragen.length;
  await formular.getByLabel('Zeitquelle', { exact: true }).selectOption('ntp_abgleich');
  await formular.getByRole('button', { name: 'Speichern' }).click();
  await expect(
    page.getByText('ArbZG-Zeitzone, Clock-Drift-Policy und Zeitquelle gespeichert')
  ).toBeVisible();

  // Der naechste Poll kaeme erst nach 300 s - die Uhr muss selbst neu laden
  await uhr.click();
  await expect(popover).toContainText('NTP (ptbtime1.ptb.de, 2 ms)', { timeout: 5_000 });
  expect(abfragen.slice(abfragenVorher)).toEqual(['ntp_abgleich']);

  await page.screenshot({ path: bildPfad(testInfo) });
});
