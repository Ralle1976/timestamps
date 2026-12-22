/**
 * #117 – the employment window of the Urlaubskonten follows the employee
 * master: exit with a date, re-entry, exit again, the admin's own correction,
 * and the default from the master when an account is created.
 *
 * Guided route, as a user takes it: /urlaubskonto → drawer on /mitarbeiter
 * (Ausscheiden) → /urlaubskonto → /mitarbeiter („Inaktive zeigen“,
 * Wiedereintritt) → /urlaubskonto → drawer on /mitarbeiter again (Ausscheiden)
 * → /urlaubskonto (Bearbeiten, Konto anlegen).
 *
 * The app runs as Vite dev server. The answers come from
 * urlaubskonto-fenster-issue117-fixtures.ts, a transcript of the real
 * backend – or, with TIMESTAMPS_E2E_TOKEN, from the real backend itself.
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {
  ANTEILIG_BIS_HEUTE,
  AUSWAERTS_TAG,
  HEUTE,
  NINA_ID,
  TOM_ID,
} from './urlaubskonto-fenster-issue117-daten';
import { appOeffnen, deDatum, kontenzeile } from './urlaubskonto-fenster-issue117-fixtures';
import { textMessen, seitenUeberlauf, type Textmass } from './textmessung';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-117-urlaubskonto-fenster');
const ABSCHNITT = 'section[aria-labelledby="konten-heading"]';
const ANLAGE = 'urlaubskonto-create-form';

async function foto(ziel: Locator, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  await ziel.scrollIntoViewIfNeeded();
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

/** Mobile as tested in the evening: dark colour scheme. */
async function farbschema(page: Page, projekt: string): Promise<void> {
  await page.emulateMedia({ colorScheme: projekt === 'mobil' ? 'dark' : 'light' });
}

/**
 * Cells of an account row: name line (trailing space included by the markup),
 * Anspruch, Anteilig, Übertrag, Korrekturen, Verbraucht, Verbleibend, Verfall, Aktion.
 */
function zeilenText(name: RegExp | string, anteilig: number): (string | RegExp)[] {
  const tage = `${anteilig.toFixed(1).replace('.', ',')} Tage`;
  return [name, '30,0 Tage', tage, '0,0 Tage', '0,0 Tage', '0,0 Tage', tage, '31.03.2027', 'Bearbeiten'];
}

const NINA_OFFEN = /^Nina Neu ?$/;

/** The card of an employee on /mitarbeiter (the button opens the drawer). */
function karte(page: Page): Locator {
  return page
    .getByText('Nina Neu', { exact: true })
    .locator('xpath=ancestor::*[.//button[contains(., "Details / Konten / Rechte")]][1]');
}

test.describe('#117 Beschäftigungsfenster der Urlaubskonten folgt dem Stammsatz', () => {
  test('Konto folgt Ausscheiden, Wiedereintritt und eigener Korrektur', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const abschnitt = page.locator(ABSCHNITT);
    const nina = kontenzeile(page, 'Nina Neu');
    const stamm = () =>
      server.anfragen
        .filter((a) => a.methode === 'PATCH' && a.pfad === `/mitarbeiter/${NINA_ID}`)
        .map((a) => a.body);
    const kontoPatch = () =>
      server.anfragen.find((a) => a.methode === 'PATCH' && a.pfad.startsWith('/urlaubskonten/'))?.body;

    // 1. The account is open all year.
    await expect(nina.locator('td')).toHaveText(zeilenText(NINA_OFFEN, 30));
    await foto(abschnitt, projekt, '1-konto-offen');

    // 2. Exit with a date, in the drawer of the employee master.
    await page.goto('/mitarbeiter');
    await karte(page).getByRole('button', { name: 'Details / Konten / Rechte' }).click();
    const drawer = page.getByRole('dialog');
    await drawer.getByLabel('Austrittsdatum').fill(AUSWAERTS_TAG);
    await drawer.getByRole('button', { name: 'Ausscheiden speichern & Konto sperren' }).click();
    await expect(drawer.getByText('Mitarbeiter deaktiviert; offene Zeitmodelle')).toBeVisible();
    await expect(drawer.getByText('Ausgeschieden', { exact: true })).toBeVisible();
    await expect(drawer.getByRole('heading', { name: 'Wiedereintritt aktivieren' })).toBeVisible();
    expect(stamm()).toEqual([{ is_active: false, austrittsdatum: AUSWAERTS_TAG }]);
    await server.bereit();
    await drawer.getByText('Mitarbeiter deaktiviert; offene Zeitmodelle').scrollIntoViewIfNeeded();
    await foto(drawer, projekt, '2-drawer-austritt');
    await drawer.getByRole('heading', { name: 'Wiedereintritt aktivieren' }).scrollIntoViewIfNeeded();
    await foto(drawer, projekt, '2b-drawer-wiedereintritt-angebot');

    // 3. The account ends on that date; January to October count.
    await page.goto('/urlaubskonto');
    const austritt = deDatum(AUSWAERTS_TAG);
    await expect(nina.locator('td')).toHaveText(
      zeilenText(`Nina Neu AusgeschiedenAustritt: ${austritt}`, 25)
    );
    await foto(abschnitt, projekt, '3-konto-austritt');

    // 4. Re-entry. The inactive employee is only listed with „Inaktive zeigen“.
    //    Toggled twice in a row: the slow answer of the load in between must
    //    not undo the second toggle.
    await page.goto('/mitarbeiter');
    await expect(page.getByText('Tom Teilzeit', { exact: true })).toBeVisible();
    await expect(page.getByText('Nina Neu', { exact: true })).toHaveCount(0);
    const inaktiveZeigen = page.getByRole('checkbox', { name: 'Inaktive zeigen' });
    await inaktiveZeigen.check();
    await inaktiveZeigen.uncheck();
    await inaktiveZeigen.check();
    await expect(karte(page)).toBeVisible();
    await server.bereit();
    await expect(karte(page)).toBeVisible();
    await karte(page).getByRole('button', { name: 'Details / Konten / Rechte' }).click();
    await drawer.getByRole('button', { name: 'Wiedereintritt durchführen (Konto reaktivieren)' }).click();
    await expect(drawer.getByText('Wiedereintritt aktiviert.')).toBeVisible();
    await expect(drawer.getByText('Aktiv', { exact: true })).toBeVisible();
    // The form of the new employment offers today, not the exit before.
    await expect(drawer.getByLabel('Austrittsdatum')).toHaveValue(HEUTE);
    await drawer.getByText('Wiedereintritt aktiviert.').scrollIntoViewIfNeeded();
    await foto(drawer, projekt, '4-drawer-wiedereintritt');
    await drawer.getByLabel('Austrittsdatum').scrollIntoViewIfNeeded();
    await foto(drawer, projekt, '4b-drawer-austrittsdatum-heute');

    // 5. The account is open again for the whole year.
    await page.goto('/urlaubskonto');
    await expect(nina.locator('td')).toHaveText(zeilenText(NINA_OFFEN, 30));

    // 5b. Exit again, without typing a date: the drawer offers today.
    await page.goto('/mitarbeiter');
    await karte(page).getByRole('button', { name: 'Details / Konten / Rechte' }).click();
    await expect(drawer.getByLabel('Austrittsdatum')).toHaveValue(HEUTE);
    await drawer.getByRole('button', { name: 'Ausscheiden speichern & Konto sperren' }).click();
    await expect(drawer.getByText('Ausgeschieden', { exact: true })).toBeVisible();
    await server.bereit();
    expect(stamm()).toEqual([
      { is_active: false, austrittsdatum: AUSWAERTS_TAG },
      { is_active: true },
      { is_active: false, austrittsdatum: HEUTE },
    ]);

    // 5c. The account ends today, not on the exit before the return.
    await page.goto('/urlaubskonto');
    await expect(nina.locator('td')).toHaveText(
      zeilenText(`Nina Neu AusgeschiedenAustritt: ${deDatum(HEUTE)}`, ANTEILIG_BIS_HEUTE)
    );
    await foto(abschnitt, projekt, '5c-konto-zweiter-austritt');

    // 6. The admin corrects the window on the account itself (#123).
    await nina.getByRole('button', { name: 'Urlaubskonto von Nina Neu bearbeiten' }).click();
    const edit = page.getByTestId('urlaubskonto-edit-form');
    await edit.getByLabel('Austrittsdatum').fill('2026-09-30');
    await edit.getByRole('button', { name: 'Änderungen speichern' }).click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(
      'Urlaubskonto für Nina Neu (2026) gespeichert.'
    );
    await expect(nina.locator('td')).toHaveText(
      zeilenText('Nina Neu AusgeschiedenAustritt: 30.09.2026', 22.5)
    );
    expect(kontoPatch()).toMatchObject({ austrittsdatum: '2026-09-30' });
    await foto(abschnitt, projekt, '6-konto-korrigiert');

    // 7. A new account without dates takes the window of the master.
    const anlage = page.getByTestId(ANLAGE);
    await anlage.locator('select').first().selectOption({ label: 'Tom Teilzeit' });
    await anlage.getByRole('button', { name: 'Konto anlegen' }).click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(
      'Urlaubskonto für Tom Teilzeit (2026)'
    );
    await expect(kontenzeile(page, 'Tom Teilzeit').locator('td')).toHaveText(
      zeilenText('Tom Teilzeit Eintritt: 01.07.2026', 15)
    );
    expect(server.anfragen.find((a) => a.methode === 'POST' && a.pfad === '/urlaubskonten')?.body)
      .toMatchObject({ user_id: TOM_ID, eintrittsdatum: null, austrittsdatum: null });
    await foto(abschnitt, projekt, '7-konto-angelegt');

    bericht(projekt, 'workflow', {
      live: server.live,
      schreibzugriffe: server.anfragen.filter((a) => a.methode !== 'GET'),
    });
    if (server.live) {
      fs.writeFileSync(
        path.join(AUSGABE, `live-mitschnitt-${projekt}.json`),
        JSON.stringify(server.antworten, null, 2)
      );
    }
  });

  test('Hinweis zum Beschäftigungsfenster im Anlageformular: verknüpft und lesbar', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    await appOeffnen(page);
    const anlage = page.getByTestId(ANLAGE);
    const hinweis = anlage.locator('#urlaubskonto-fenster-hinweis');

    await expect(hinweis).toContainText('gilt das Datum aus dem Mitarbeiterstamm');
    await expect(hinweis).toContainText('auch durch Austritt oder Wiedereintritt');
    await expect(hinweis).toContainText('Konten früherer Jahre behalten ihr Fenster');
    for (const feld of ['Eintrittsdatum (optional)', 'Austrittsdatum (optional)']) {
      await expect(anlage.getByLabel(feld)).toHaveAttribute(
        'aria-describedby',
        'urlaubskonto-fenster-hinweis'
      );
    }

    // Desktop: three-column form and the narrowest three-column width.
    // Mobile: Pixel 7 and a 390 px phone.
    const breiten =
      projekt === 'mobil'
        ? [[412, 915], [390, 844]]
        : [[1440, 900], [1024, 768]];
    const masse: Record<string, Textmass> = {};
    for (const [breite, hoehe] of breiten) {
      await page.setViewportSize({ width: breite, height: hoehe });
      const messwert = await textMessen(hinweis);
      masse[`${breite}px`] = messwert;
      expect(messwert.kontrast, `${breite}px: Kontrast des Hinweises`).toBeGreaterThanOrEqual(4.5);
      expect(messwert.verdeckt, `${breite}px: Hinweis verdeckt`).toBeNull();
      expect(await seitenUeberlauf(page), `${breite}px: Seite breiter als der Bildschirm`).toBeLessThanOrEqual(0);
      await foto(anlage, projekt, `8-hinweis-${breite}`);
    }
    bericht(projekt, 'hinweis', masse);
  });
});
