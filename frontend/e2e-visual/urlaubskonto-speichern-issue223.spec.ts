/**
 * #223 – a response belongs to the year of its request. When an admin saved
 * an account and switched the year of the page while the answer was on its
 * way, the answer of the old year landed on the page anyway: its list under
 * the heading of the new year, its success message and – for the own account –
 * the own card. The same held for the search: the answer loaded the list
 * without the search term. Now the page takes a response only while the year
 * it belongs to is still the one chosen, and loads again with the values set
 * now.
 *
 * Guided route, as an admin takes it: /urlaubskonto (current year) →
 * Bearbeiten → Änderungen speichern → year of the page set to last year while
 * the answer is on its way → the answer arrives. The answers come from
 * urlaubskonto-speichern-issue223-fixtures.ts: a mock over modelled data that
 * holds back single answers.
 *
 * OmniParser is not available on this runner: the photos go to
 * visual-proof/qa-223-urlaubskonto-speichern and are read there, the
 * measurements (contrast, overlap, overflow of the page) go into the report.
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import { keinFehler } from './fix-122-fixtures';
import { seitenUeberlauf, textMessen, type Textmass } from './textmessung';
import { LAUFEND, VORJAHR, VERFALL_AKTUELL } from './urlaubskonto-vorjahr-issue225-daten';
import { kontenzeile } from './urlaubskonto-vorjahr-issue225-fixtures';
import {
  ALEX_LAUFEND,
  NINA_LAUFEND,
  NINA_VORJAHR,
  zeilenText,
} from './urlaubskonto-speichern-issue223-daten';
import {
  ALEX_PATCH,
  ANLAGE,
  LISTE,
  antwortFreigeben,
  appOeffnen,
  eigeneLeer,
  jahresWechsel,
  jahrWechseln,
  kontenUeberschrift,
  schreibzugriffe,
  seiteOeffnen,
  serverEinrichten,
  wartetAuf,
} from './urlaubskonto-speichern-issue223-fixtures';
import { bericht, farbschema, foto, fotoSeite } from './urlaubskonto-speichern-issue223-nachweis';

const KONTEN = 'section[aria-labelledby="konten-heading"]';
const STAND = 'section[aria-labelledby="stand-heading"]';
const ALEX_35 = zeilenText('Alex Admin', 35, 0, 0, VERFALL_AKTUELL);
const FEHLER_KONTO = 'Konto konnte nicht gespeichert werden';

const zeilen = (page: Page) => page.locator(`${KONTEN} tbody tr`);
const erfolg = (page: Page) => page.getByTestId('urlaubskonto-erfolg');

/** Opens the account of a row, sets the entitlement and saves. */
async function anspruchSpeichern(page: Page, zeile: Locator, name: string, anspruch: string) {
  await zeile.getByRole('button', { name: `Urlaubskonto von ${name} bearbeiten` }).click();
  const edit = page.getByTestId('urlaubskonto-edit-form');
  await edit.getByLabel('Jahresanspruch (Tage)').fill(anspruch);
  await edit.getByRole('button', { name: 'Änderungen speichern' }).click();
}

test.describe('#223 Urlaubskonto: Eine Antwort zählt nur für das Jahr, das noch gewählt ist', () => {
  test('Bearbeiten: wechselt das Jahr, während gespeichert wird, bleibt das neue Jahr stehen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const alex = kontenzeile(page, 'Alex Admin');
    const nina = kontenzeile(page, 'Nina Neu');

    // 1. Current year: Alex 30 days, Nina 20; the admin's own card shows 30.
    await expect(alex.locator('td')).toHaveText(ALEX_LAUFEND);
    await expect(nina.locator('td')).toHaveText(NINA_LAUFEND);
    await expect(page.getByRole('heading', { name: `Mein Urlaubsstand ${LAUFEND}` })).toBeVisible();

    // 2. The admin raises Alex' entitlement to 35 and saves; the answer stays out.
    server.anhalten(ALEX_PATCH);
    await anspruchSpeichern(page, alex, 'Alex Admin', '35');
    await wartetAuf(ALEX_PATCH, server);

    // 3. Meanwhile the admin switches to last year: its list arrives, the form closes.
    await jahrWechseln(page, VORJAHR);
    await expect(kontenUeberschrift(page, VORJAHR)).toBeVisible();
    await expect(nina.locator('td')).toHaveText(NINA_VORJAHR);
    await expect(page.getByTestId('urlaubskonto-edit-form')).toHaveCount(0);

    // 4. The answer arrives: last year stays – list, own note, no message of the current year.
    await antwortFreigeben(page, server, ALEX_PATCH);
    await expect(kontenUeberschrift(page, VORJAHR)).toBeVisible();
    await expect(zeilen(page)).toHaveCount(1);
    await expect(nina.locator('td')).toHaveText(NINA_VORJAHR);
    await expect(erfolg(page)).toHaveCount(0);
    await expect(eigeneLeer(page, VORJAHR)).toBeVisible();
    await keinFehler(page, 'nach der Antwort des alten Jahres');
    // Nothing of the current year was requested after the switch.
    expect(jahresWechsel(server, '/urlaubskonten')).toEqual([LAUFEND, VORJAHR]);
    expect(jahresWechsel(server, '/urlaubskonten/me')).toEqual([LAUFEND, VORJAHR]);

    // 5. Readable: contrast, nothing over it, no sideways scrolling of the page.
    const masse: Record<string, Textmass> = {};
    for (const [name, ziel] of [
      ['ueberschrift', kontenUeberschrift(page, VORJAHR)],
      ['eigene_notiz', eigeneLeer(page, VORJAHR)],
    ] as const) {
      const messwert = await textMessen(ziel);
      masse[name] = messwert;
      expect(messwert.kontrast, `Kontrast ${name}`).toBeGreaterThanOrEqual(4.5);
      expect(messwert.verdeckt, `${name} verdeckt`).toBeNull();
    }
    expect(await seitenUeberlauf(page), 'Seite breiter als der Bildschirm').toBeLessThanOrEqual(0);
    await fotoSeite(page, projekt, '1-bearbeiten-seitenkopf-vorjahr');
    await foto(page.locator(KONTEN), projekt, '1-bearbeiten-vorjahr-nach-antwort');

    // 6. Back to the current year: the save had arrived there – 35 days, in the row and on the own card.
    await jahrWechseln(page, LAUFEND);
    await expect(alex.locator('td')).toHaveText(ALEX_35);
    await expect(page.locator(`${STAND} div.grid > div`).first()).toHaveText(/^Jahresanspruch\s*35,0\s*Tage$/);

    bericht(projekt, 'bearbeiten', {
      schreibzugriffe: schreibzugriffe(server),
      'jahre liste': jahresWechsel(server, '/urlaubskonten'),
      'jahre me': jahresWechsel(server, '/urlaubskonten/me'),
      masse,
    });
  });

  test('Bearbeiten: ein später Fehler steht nicht im Formular des anderen Jahres', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const alex = kontenzeile(page, 'Alex Admin');
    const nina = kontenzeile(page, 'Nina Neu');
    const edit = page.getByTestId('urlaubskonto-edit-form');

    // 1. The save of Alex' account fails; the failure reaches the page only after the admin left the year.
    server.anhalten(ALEX_PATCH);
    server.ablehnen(ALEX_PATCH, 500, FEHLER_KONTO);
    await anspruchSpeichern(page, alex, 'Alex Admin', '35');
    await wartetAuf(ALEX_PATCH, server);

    // 2. Last year; there the admin opens Nina's account.
    await jahrWechseln(page, VORJAHR);
    await expect(nina.locator('td')).toHaveText(NINA_VORJAHR);
    await nina.getByRole('button', { name: 'Urlaubskonto von Nina Neu bearbeiten' }).click();
    await expect(edit.getByRole('heading')).toHaveText(`Konto bearbeiten: Nina Neu (${VORJAHR})`);

    // 3. The failure of the old year arrives: Nina's form stays clean and is ready to save.
    await antwortFreigeben(page, server, ALEX_PATCH);
    await expect(edit.getByTestId('urlaubskonto-edit-fehler')).toHaveCount(0);
    await expect(page.getByText(FEHLER_KONTO)).toHaveCount(0);
    await keinFehler(page, 'nach dem Fehler des alten Jahres');
    await expect(edit.getByRole('button', { name: 'Änderungen speichern' })).toBeEnabled();
    await expect(nina.locator('td')).toHaveText(NINA_VORJAHR);
    await foto(edit, projekt, '2-bearbeiten-fehler-altes-jahr');

    bericht(projekt, 'bearbeiten_fehler', { schreibzugriffe: schreibzugriffe(server) });
  });

  test('Anlage: wechselt das Jahr, während angelegt wird, bleibt das neue Jahr stehen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const nina = kontenzeile(page, 'Nina Neu');
    const tom = kontenzeile(page, 'Tom Teilzeit');
    const anlage = page.getByTestId('urlaubskonto-create-form');

    // 1. Tom has no account yet.
    await expect(nina.locator('td')).toHaveText(NINA_LAUFEND);
    await expect(tom).toHaveCount(0);

    // 2. The admin creates one with 15 days; the answer stays out.
    server.anhalten(ANLAGE);
    await anlage.getByLabel('Mitarbeiter *').selectOption({ label: 'Tom Teilzeit' });
    await anlage.getByLabel('Jahresanspruch (Tage)').fill('15');
    await anlage.getByRole('button', { name: 'Konto anlegen' }).click();
    await wartetAuf(ANLAGE, server);

    // 3. Meanwhile the admin switches to last year.
    await jahrWechseln(page, VORJAHR);
    await expect(kontenUeberschrift(page, VORJAHR)).toBeVisible();
    await expect(nina.locator('td')).toHaveText(NINA_VORJAHR);

    // 4. The answer arrives: last year stays – list without Tom, no message of the current year.
    await antwortFreigeben(page, server, ANLAGE);
    await expect(kontenUeberschrift(page, VORJAHR)).toBeVisible();
    await expect(zeilen(page)).toHaveCount(1);
    await expect(nina.locator('td')).toHaveText(NINA_VORJAHR);
    await expect(erfolg(page)).toHaveCount(0);
    await keinFehler(page, 'nach der Antwort des alten Jahres');
    expect(jahresWechsel(server, '/urlaubskonten')).toEqual([LAUFEND, VORJAHR]);

    // 5. Back to the current year: Tom's account is there, with 15 days.
    await jahrWechseln(page, LAUFEND);
    await expect(tom.locator('td')).toHaveText(zeilenText('Tom Teilzeit', 15, 0, 0, VERFALL_AKTUELL));
    await expect(page.getByTestId('konten-total-badge')).toHaveText('3 Konten');

    bericht(projekt, 'anlage', {
      schreibzugriffe: schreibzugriffe(server),
      'jahre liste': jahresWechsel(server, '/urlaubskonten'),
    });
  });

  test('Suche: nach dem Speichern bleibt die Liste beim Suchbegriff', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const alex = kontenzeile(page, 'Alex Admin');
    const nina = kontenzeile(page, 'Nina Neu');
    const suche = page.getByTestId('konten-suche');

    // 1. The save of Alex' account stays out.
    server.anhalten(ALEX_PATCH);
    await anspruchSpeichern(page, alex, 'Alex Admin', '35');
    await wartetAuf(ALEX_PATCH, server);

    // 2. Meanwhile the admin looks for Nina: only her row is listed.
    await suche.fill('Nina');
    await expect(zeilen(page)).toHaveCount(1);
    await expect(nina.locator('td')).toHaveText(NINA_LAUFEND);
    await expect(page.getByTestId('konten-total-badge')).toHaveText('1 Konten');

    // 3. The answer arrives: the list is loaded again – with the search term.
    await antwortFreigeben(page, server, ALEX_PATCH);
    await expect(erfolg(page)).toContainText(`Urlaubskonto für Alex Admin (${LAUFEND}) gespeichert.`);
    await expect(zeilen(page)).toHaveCount(1);
    await expect(nina.locator('td')).toHaveText(NINA_LAUFEND);
    await expect(page.getByTestId('konten-total-badge')).toHaveText('1 Konten');
    const letzte = server.anfragen.filter((a) => a.methode === 'GET' && a.pfad === '/urlaubskonten').at(-1);
    expect(letzte?.suche, 'Suchbegriff der letzten Anfrage').toBe('Nina');
    await foto(page.locator(KONTEN), projekt, '4-suche-nach-antwort');

    // 4. Without the search term Alex' row is back – with 35 days.
    await suche.fill('');
    await expect(zeilen(page)).toHaveCount(2);
    await expect(alex.locator('td')).toHaveText(ALEX_35);

    bericht(projekt, 'suche', { schreibzugriffe: schreibzugriffe(server) });
  });

  test('Lesen: die verspätete Liste des alten Jahres ersetzt die Liste des neuen Jahres nicht', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    // The first list of the current year stays out while the page opens.
    const server = await serverEinrichten(page);
    server.anhalten(LISTE(LAUFEND));
    await seiteOeffnen(page);
    await wartetAuf(LISTE(LAUFEND), server);

    // 1. Last year arrives while the old list is still out.
    await jahrWechseln(page, VORJAHR);
    await expect(kontenUeberschrift(page, VORJAHR)).toBeVisible();
    await expect(kontenzeile(page, 'Nina Neu').locator('td')).toHaveText(NINA_VORJAHR);

    // 2. The late list arrives: the list of last year stays.
    await antwortFreigeben(page, server, LISTE(LAUFEND));
    await expect(kontenUeberschrift(page, VORJAHR)).toBeVisible();
    await expect(zeilen(page)).toHaveCount(1);
    await expect(kontenzeile(page, 'Nina Neu').locator('td')).toHaveText(NINA_VORJAHR);

    bericht(projekt, 'lesen', { 'jahre liste': jahresWechsel(server, '/urlaubskonten') });
  });

  test('Ohne Jahreswechsel: Speichern und Anlage melden, ein Fehler steht im Formular', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const alex = kontenzeile(page, 'Alex Admin');
    const tom = kontenzeile(page, 'Tom Teilzeit');
    const edit = page.getByTestId('urlaubskonto-edit-form');

    // 1. Saving: message, the row, the own card – with 35 days.
    await anspruchSpeichern(page, alex, 'Alex Admin', '35');
    await expect(erfolg(page)).toContainText(`Urlaubskonto für Alex Admin (${LAUFEND}) gespeichert.`);
    await expect(alex.locator('td')).toHaveText(ALEX_35);
    await expect(page.locator(`${STAND} div.grid > div`).first()).toHaveText(/^Jahresanspruch\s*35,0\s*Tage$/);

    // 2. A failing save: the error stands in the form of the same year; the row keeps 35.
    server.ablehnen(ALEX_PATCH, 500, FEHLER_KONTO);
    await anspruchSpeichern(page, alex, 'Alex Admin', '40');
    await expect(edit.getByTestId('urlaubskonto-edit-fehler')).toContainText(FEHLER_KONTO);
    await expect(alex.locator('td')).toHaveText(ALEX_35);
    await edit.getByRole('button', { name: 'Abbrechen' }).first().click();

    // 3. Creating: message and the new row of Tom.
    const anlage = page.getByTestId('urlaubskonto-create-form');
    await anlage.getByLabel('Mitarbeiter *').selectOption({ label: 'Tom Teilzeit' });
    await anlage.getByLabel('Jahresanspruch (Tage)').fill('15');
    await anlage.getByRole('button', { name: 'Konto anlegen' }).click();
    await expect(erfolg(page)).toContainText(
      `Urlaubskonto für Tom Teilzeit (${LAUFEND}) mit 15,0 Tage Jahresanspruch angelegt.`
    );
    await expect(tom.locator('td')).toHaveText(zeilenText('Tom Teilzeit', 15, 0, 0, VERFALL_AKTUELL));
    await expect(page.getByTestId('konten-total-badge')).toHaveText('3 Konten');
    await expect(erfolg(page)).toBeVisible();
    await foto(page.locator(KONTEN), projekt, '6-anlage-gleiches-jahr');

    bericht(projekt, 'ohne_wechsel', { schreibzugriffe: schreibzugriffe(server) });
  });
});
