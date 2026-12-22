/**
 * #221 – the days left in a matrix row stayed as they were after an account
 * was saved, a movement was booked or an account was created; only a new call
 * of the page showed the new value. List and badge on the same page
 * disagreed (29.5 days against 14.5 T).
 *
 * Guided route, as a user takes it: /urlaubskonto (current year) → Bearbeiten
 * on Nina, entitlement 25 → 40 → Änderungen speichern → +1.5 days in the
 * ledger → Buchen → Stornieren → Konto anlegen for Tom. After each step the
 * badge in the matrix has to agree with the list and the matrix has to have
 * read exactly once more – without losing the chosen period. A write the server
 * refuses reads nothing: the page says so and the badge stays. Then the same
 * booking as payroll, who has no list and only the badge – once with the
 * answer held back while payroll picks another employee in the ledger
 * (#223): the booking went through, so its badge follows all the same. On
 * /abwesenheiten Betriebsferien are created and deleted under the open matrix.
 *
 * The app runs as Vite dev server. The answers come from the stateful mock of
 * urlaubskonto-matrix-badge-issue221-fixtures.ts, not from the real backend.
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { keinFehler } from './fix-122-fixtures';
import { seitenUeberlauf } from './textmessung';
import { NINA_KONTO_ID } from './urlaubskonto-fenster-issue117-daten';
import { STICHTAG } from './urlaubskonto-matrix-badge-issue221-daten';
import {
  BUCHUNG,
  STORNO,
  appOeffnen,
  kontenzeile,
  matrixzeile,
  restBadge,
  type Server,
} from './urlaubskonto-matrix-badge-issue221-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-221-urlaubskonto-matrix');
const MATRIX = 'section[aria-labelledby="abwesenheits-matrix-heading"]';

async function foto(ziel: Locator, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  // Centered in the viewport: the fixed mobile navigation stays below the picture.
  await ziel.evaluate((el) => el.scrollIntoView({ block: 'center', behavior: 'instant' }));
  await ziel.screenshot({ path: path.join(AUSGABE, `${projekt}-${name}.png`) });
}

/** Measured values per step for the QA report (one JSON per project). */
function bericht(projekt: string, name: string, inhalt: unknown): void {
  fs.mkdirSync(AUSGABE, { recursive: true });
  const datei = path.join(AUSGABE, `bericht-${projekt}.json`);
  const alt: Record<string, unknown> = fs.existsSync(datei)
    ? JSON.parse(fs.readFileSync(datei, 'utf8'))
    : {};
  fs.writeFileSync(datei, JSON.stringify({ ...alt, [name]: inhalt }, null, 2));
}

/** Desktop as tested at a desk: light. Mobile as in the evening: dark. */
async function farbschema(page: Page, projekt: string): Promise<void> {
  await page.emulateMedia({ colorScheme: projekt === 'mobil' ? 'dark' : 'light' });
}

/** How often the page read the matrix so far. */
function lesestaende(server: Server): number {
  return server.anfragen.filter((a) => a.methode === 'GET' && a.pfad === '/urlaubskonten/matrix').length;
}

/** Books `tage` days for an employee in the ledger and returns the new row. */
async function buchen(ledger: Locator, name: string, tage: string, grund: string): Promise<Locator> {
  await ledger.getByLabel('Mitarbeiter:').selectOption({ label: name });
  await ledger.getByLabel('Tage (+/-)').fill(tage);
  await ledger.getByLabel('Begründung *').fill(grund);
  await ledger.getByRole('button', { name: 'Buchen' }).click();
  const zeile = ledger.locator('tbody tr').filter({ hasText: grund });
  await expect(zeile).toContainText(`+${Number(tage.replace(',', '.')).toFixed(2).replace('.', ',')} Tage`);
  return zeile;
}

test.describe('#221 Urlaubskonto: die Matrix zeigt den Resturlaub nach Speichern und Buchen', () => {
  test.beforeEach(async ({ page }) => {
    await page.clock.install({ time: new Date(`${STICHTAG}T09:00:00Z`) });
  });

  test('Admin: Speichern, Buchen, Stornieren und Anlegen ziehen das Badge der Matrix nach', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page, 'admin');
    const matrix = page.locator(MATRIX);
    const nina = matrixzeile(page, 'Nina Neu');
    const tom = matrixzeile(page, 'Tom Teilzeit');
    const liste = kontenzeile(page, 'Nina Neu');
    const zeitraum = matrix.getByRole('group', { name: 'Zeitraum wählen' });
    const label = matrix.getByText(/^Zeitraum:/);
    const scroller = page.getByTestId('abwesenheits-matrix-scroll');

    // 1. Two weeks around today: Nina 25 − 10.5 = 14.5, Tom has no account and no badge.
    await expect(restBadge(nina)).toHaveText('14,5 T');
    await expect(restBadge(tom)).toHaveCount(0);
    await expect(liste.locator('td').nth(6)).toHaveText('14,5 Tage');

    // Another period than the default one: a reload may not reset it.
    await zeitraum.getByRole('button', { name: '4 Wochen' }).click();
    await expect(zeitraum.getByRole('button', { name: '4 Wochen' })).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => lesestaende(server)).toBeGreaterThan(0);
    const labelVorher = (await label.textContent()) ?? '';
    await scroller.evaluate((el) => {
      el.scrollLeft = el.scrollWidth;
    });
    const scrollVorher = await scroller.evaluate((el) => el.scrollLeft);
    let stand = lesestaende(server);
    await foto(matrix, projekt, '1-matrix-vorher');

    /** The matrix read exactly once more since `vorher` and kept period and scroll position. */
    const nachgezogen = async (vorher: number): Promise<number> => {
      await expect(zeitraum.getByRole('button', { name: '4 Wochen' })).toHaveAttribute('aria-pressed', 'true');
      await expect(label).toHaveText(labelVorher);
      expect(await scroller.evaluate((el) => el.scrollLeft), 'Scroll-Position der Matrix').toBe(scrollVorher);
      expect(lesestaende(server), 'Lesungen der Matrix').toBe(vorher + 1);
      return lesestaende(server);
    };

    // 2. Entitlement 25 → 40: list and badge both show 29.5.
    await liste.getByRole('button', { name: 'Urlaubskonto von Nina Neu bearbeiten' }).click();
    const edit = page.getByTestId('urlaubskonto-edit-form');
    await edit.getByLabel('Jahresanspruch (Tage)').fill('40');
    // The server refuses: the page says so, list and badge stay at 14.5 and the matrix is not read.
    server.ablehnen = { methode: 'PATCH', pfad: `/urlaubskonten/${NINA_KONTO_ID}`, status: 409, text: 'Konto gesperrt' };
    await edit.getByRole('button', { name: 'Änderungen speichern' }).click();
    await expect(edit.getByRole('alert')).toContainText('Konto gesperrt');
    await expect(liste.locator('td').nth(6)).toHaveText('14,5 Tage');
    await expect(restBadge(nina)).toHaveText('14,5 T');
    expect(lesestaende(server), 'Lesungen der Matrix nach abgelehntem Speichern').toBe(stand);

    await edit.getByRole('button', { name: 'Änderungen speichern' }).click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(
      'Urlaubskonto für Nina Neu (2026) gespeichert.'
    );
    await expect(liste.locator('td').nth(6)).toHaveText('29,5 Tage');
    await expect(restBadge(nina)).toHaveText('29,5 T');
    stand = await nachgezogen(stand);
    await keinFehler(page, 'nach dem Speichern');
    await foto(matrix, projekt, '2-matrix-gespeichert');

    // 3. +1.5 days in the ledger: corrections and badge both show 31.0.
    const ledger = page.getByTestId('urlaubskonto-ledger-section');
    const buchung = await buchen(ledger, 'Nina Neu', '1,5', 'Korrektur Urlaubstage');
    await expect(liste.locator('td').nth(4)).toHaveText('+1,5 Tage');
    await expect(liste.locator('td').nth(6)).toHaveText('31,0 Tage');
    await expect(restBadge(nina)).toHaveText('31,0 T');
    stand = await nachgezogen(stand);
    await foto(matrix, projekt, '3-matrix-gebucht');
    // The whole page: list and matrix with the same number.
    await page.mouse.move(0, 0);
    await page.screenshot({ path: path.join(AUSGABE, `${projekt}-4-seite-gebucht.png`), fullPage: true });

    // 4. Storno of the booking: back to 29.5.
    await buchung.getByRole('button', { name: 'Stornieren' }).click();
    await buchung.getByPlaceholder('Grund...').fill('Falsche Buchung');
    await buchung.getByRole('button', { name: 'OK' }).click();
    await expect(ledger.locator('tbody tr').filter({ hasText: 'Falsche Buchung' })).toContainText('-1,50 Tage');
    await expect(buchung).toContainText('Storniert');
    await expect(liste.locator('td').nth(4)).toHaveText('0,0 Tage');
    await expect(liste.locator('td').nth(6)).toHaveText('29,5 Tage');
    await expect(restBadge(nina)).toHaveText('29,5 T');
    stand = await nachgezogen(stand);

    // 5. A new account for Tom: his row gets a badge at all.
    const anlage = page.getByTestId('urlaubskonto-create-form');
    await anlage.getByLabel('Mitarbeiter *').selectOption({ label: 'Tom Teilzeit' });
    await anlage.getByRole('button', { name: 'Konto anlegen' }).click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(
      'Urlaubskonto für Tom Teilzeit (2026) mit 30,0 Tage Jahresanspruch angelegt.'
    );
    await expect(kontenzeile(page, 'Tom Teilzeit').locator('td').nth(6)).toHaveText('30,0 Tage');
    await expect(restBadge(tom)).toHaveText('30,0 T');
    stand = await nachgezogen(stand);
    await keinFehler(page, 'nach dem Anlegen');
    await foto(matrix, projekt, '5-matrix-konto-angelegt');
    expect(await seitenUeberlauf(page), 'Seite breiter als der Bildschirm').toBeLessThanOrEqual(0);

    bericht(projekt, 'admin', {
      zeitraum: labelVorher,
      scroll: scrollVorher,
      lesestaende: stand,
      matrixAntworten: server.matrixAntworten,
      schreibzugriffe: server.anfragen.filter((a) => a.methode !== 'GET'),
    });
  });

  test('Lohnbuchhaltung: ohne Liste zieht ihre Buchung das Badge nach', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page, 'lohn');
    const nina = matrixzeile(page, 'Nina Neu');
    const ledger = page.getByTestId('urlaubskonto-ledger-section');

    // Payroll has neither the admin list nor a balance of her own: the badge is the only number.
    await expect(page.getByTestId('urlaubskonten-admin-section')).toHaveCount(0);
    await expect(page.getByRole('heading', { name: 'Mein Urlaubsstand 2026' })).toHaveCount(0);
    await expect(restBadge(nina)).toHaveText('14,5 T');
    const vorher = lesestaende(server);

    // The server refuses the booking: no row, the badge stays, the matrix is not read.
    server.ablehnen = { methode: 'POST', pfad: '/urlaubskonten/bewegungen', status: 409, text: 'Buchung nicht zulässig' };
    await ledger.getByLabel('Mitarbeiter:').selectOption({ label: 'Nina Neu' });
    await ledger.getByLabel('Tage (+/-)').fill('1,5');
    await ledger.getByLabel('Begründung *').fill('Abgelehnte Buchung');
    await ledger.getByRole('button', { name: 'Buchen' }).click();
    await expect(ledger.getByRole('alert')).toContainText('Buchung nicht zulässig');
    await expect(ledger.locator('tbody tr').filter({ hasText: 'Abgelehnte Buchung' })).toHaveCount(0);
    await expect(restBadge(nina)).toHaveText('14,5 T');
    expect(lesestaende(server), 'Lesungen der Matrix nach abgelehnter Buchung').toBe(vorher);

    await buchen(ledger, 'Nina Neu', '1,5', 'Korrektur Urlaubstage');
    await expect(restBadge(nina)).toHaveText('16,0 T');
    // One read for the booking that went through: a page that also reads after a refusal shows two.
    expect(lesestaende(server), 'Lesungen der Matrix').toBe(vorher + 1);
    await keinFehler(page, 'nach dem Buchen');
    expect(await seitenUeberlauf(page), 'Seite breiter als der Bildschirm').toBeLessThanOrEqual(0);
    await foto(ledger, projekt, '6-lohn-gebucht');
    await foto(matrixzeile(page, 'Nina Neu'), projekt, '7-lohn-matrixzeile');

    bericht(projekt, 'lohn', {
      lesestaende: lesestaende(server),
      matrixAntworten: server.matrixAntworten,
      schreibzugriffe: server.anfragen.filter((a) => a.methode !== 'GET'),
    });
  });

  test('Lohnbuchhaltung: die Buchung zieht das Badge auch nach, wenn inzwischen ein anderer Mitarbeiter gewählt ist', async ({
    page,
  }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page, 'lohn');
    const matrix = page.locator(MATRIX);
    const nina = matrixzeile(page, 'Nina Neu');
    const ledger = page.getByTestId('urlaubskonto-ledger-section');
    const mitarbeiter = ledger.getByLabel('Mitarbeiter:');
    const leer = ledger.getByText('Keine Kontobewegungen im Jahr 2026.');
    const meldung = ledger.getByText(/Urlaubskonto-Bewegung verbucht|Gegenbuchung/);
    const schreibzugriffe = () => server.anfragen.filter((a) => a.methode === 'POST').length;
    await expect(restBadge(nina)).toHaveText('14,5 T');
    const vorher = lesestaende(server);

    // 1. A booking for Nina, on its way: the answer stays out.
    server.halten = BUCHUNG;
    await mitarbeiter.selectOption({ label: 'Nina Neu' });
    await ledger.getByLabel('Tage (+/-)').fill('1,5');
    await ledger.getByLabel('Begründung *').fill('Korrektur Urlaubstage');
    await ledger.getByRole('button', { name: 'Buchen' }).click();
    await expect.poll(schreibzugriffe).toBe(1);

    // 2. Meanwhile payroll picks Alex. The answer arrives: his ledger stays as it is, no message –
    // but the booking went through, so Nina's badge shows it.
    await mitarbeiter.selectOption({ label: 'Alex Admin' });
    await expect(leer).toBeVisible();
    server.freigeben();
    await expect(restBadge(nina)).toHaveText('16,0 T');
    await expect(leer).toBeVisible();
    await expect(meldung).toHaveCount(0);
    expect(lesestaende(server), 'Lesungen der Matrix').toBe(vorher + 1);

    // 3. Back to Nina: the booking is listed. Its storno takes the same way.
    await mitarbeiter.selectOption({ label: 'Nina Neu' });
    const buchung = ledger.locator('tbody tr').filter({ hasText: 'Korrektur Urlaubstage' });
    server.halten = STORNO;
    await buchung.getByRole('button', { name: 'Stornieren' }).click();
    await buchung.getByPlaceholder('Grund...').fill('Falsche Buchung');
    await buchung.getByRole('button', { name: 'OK' }).click();
    await expect.poll(schreibzugriffe).toBe(2);
    await mitarbeiter.selectOption({ label: 'Alex Admin' });
    await expect(leer).toBeVisible();
    server.freigeben();
    await expect(restBadge(nina)).toHaveText('14,5 T');
    await expect(leer).toBeVisible();
    await expect(meldung).toHaveCount(0);
    expect(lesestaende(server), 'Lesungen der Matrix').toBe(vorher + 2);
    await keinFehler(page, 'nach der Buchung unter gewechselter Auswahl');
    await foto(matrix, projekt, '9-lohn-storno-gewechselt');

    bericht(projekt, 'lohn_gewechselt', {
      lesestaende: lesestaende(server),
      matrixAntworten: server.matrixAntworten,
      schreibzugriffe: server.anfragen.filter((a) => a.methode !== 'GET'),
    });
  });

  test('Abwesenheiten: angelegte und gelöschte Betriebsferien stehen sofort in der offenen Matrix', async ({
    page,
  }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page, 'admin', '/abwesenheiten');
    const matrix = page.locator(MATRIX);
    const zellen = matrix.locator('td[title="Betriebsferien: Betriebsruhe Winter"]');
    const eintrag = page.getByRole('listitem').filter({ hasText: 'Betriebsruhe Winter' });

    await expect(matrixzeile(page, 'Nina Neu')).toBeVisible();
    await expect(zellen).toHaveCount(0);
    const vorher = lesestaende(server);

    // Friday in the open two weeks, on which nobody is absent.
    await page.getByLabel('Von', { exact: true }).fill('2026-12-18');
    await page.getByLabel('Bis', { exact: true }).fill('2026-12-18');
    await page.getByLabel('Bezeichnung', { exact: true }).fill('Betriebsruhe Winter');
    await page.getByRole('button', { name: 'Betriebsferien anlegen' }).click();
    await expect(eintrag).toContainText('2026-12-18 – 2026-12-18');
    // A cell per employee and the day in the head.
    await expect(zellen).toHaveCount(3);
    await expect(matrix.locator('th').filter({ hasText: 'BF' })).toHaveCount(1);
    expect(lesestaende(server), 'Lesungen der Matrix').toBe(vorher + 1);
    await foto(matrix, projekt, '8-abwesenheiten-betriebsferien');

    await page.getByRole('button', { name: 'Betriebsruhe Winter löschen' }).click();
    await expect(eintrag).toHaveCount(0);
    await expect(zellen).toHaveCount(0);
    await expect(matrix.locator('th').filter({ hasText: 'BF' })).toHaveCount(0);
    expect(lesestaende(server), 'Lesungen der Matrix').toBe(vorher + 2);
    await keinFehler(page, 'nach dem Löschen');

    bericht(projekt, 'abwesenheiten', {
      lesestaende: lesestaende(server),
      schreibzugriffe: server.anfragen.filter((a) => a.methode !== 'GET'),
    });
  });
});
