/**
 * #220 – messages and the edit form appear where the admin is looking. On
 * /urlaubskonto the success message stood once above the table while both
 * forms stand below it; "Bearbeiten" opened the form without scrolling or
 * focusing, and after a submit nothing was focused. On the phone the form
 * reached under the fixed navigation, and the error of the create form stood
 * above the visible area.
 *
 * Guided route, as an admin takes it over a list of 13 accounts: Bearbeiten →
 * Abbrechen → Bearbeiten → Änderungen speichern → Konto anlegen → invalid
 * entry → the same invalid entry again → a second account for the same
 * person, and after a successful create: the year switch. Every step measures
 * where the element stands relative to the viewport and the navigation, and
 * who owns the focus. The create flows run on the desktop in a 1440 × 400
 * window: in the 900 px window the page ends below the create form, so its
 * head cannot leave the view there.
 *
 * OmniParser is not available on this runner: the photos go to
 * visual-proof/qa-220-urlaubskonto-rueckmeldung and are read there, the
 * measurements go into the report.
 */
import { test, expect } from '@playwright/test';
import { LAUFEND, VERFALL_AKTUELL, VORJAHR } from './urlaubskonto-vorjahr-issue225-daten';
import { kontenzeile } from './urlaubskonto-vorjahr-issue225-fixtures';
import { zeilenText } from './urlaubskonto-speichern-issue223-daten';
import { anfrageSchluessel } from './urlaubskonto-speichern-issue223-router';
import {
  kontenUeberschrift,
  jahrWechseln,
  ruhig,
  schreibzugriffe,
} from './urlaubskonto-speichern-issue223-fixtures';
import { jahresFeld } from './fix-122-fixtures';
import {
  KONTEN_GESAMT,
  KONTO_K12,
} from './urlaubskonto-rueckmeldung-issue220-daten';
import {
  type Lage,
  amFormularVorbeiScrollen,
  kopfAusDemBild,
  kurzesFenster,
  pruefeImBild,
  seiteMitLangerListe,
} from './urlaubskonto-rueckmeldung-issue220-fixtures';
import { bericht, farbschema, fotoAusschnitt } from './urlaubskonto-rueckmeldung-issue220-nachweis';

const KONTEN = 'section[aria-labelledby="konten-heading"]';
const VALIDIERUNG_ANLAGE = 'Austrittsdatum darf nicht vor dem Eintrittsdatum liegen.';
const FEHLER_KONTO = 'Konto konnte nicht gespeichert werden';

test.describe('#220 Urlaubskonto: Meldungen und Formular erscheinen im sichtbaren Bereich', () => {
  test('Bearbeiten: das Formular kommt ins Bild, der Fokus hinein; Abbrechen führt zurück', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteMitLangerListe(page);
    const tisch = page.getByTestId('urlaubskonten-admin-scroll');
    const form = page.getByTestId('urlaubskonto-edit-form');
    const masse: Record<string, Lage> = {};
    const knopf = (name: string) =>
      kontenzeile(page, name).getByRole('button', { name: `Urlaubskonto von ${name} bearbeiten` });
    const oeffnen = async (name: string): Promise<void> => {
      await knopf(name).evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'nearest' }));
      await knopf(name).click();
      await expect(form.getByRole('heading')).toHaveText(`Konto bearbeiten: ${name} (${LAUFEND})`);
    };

    // 1. Row 2: below the table the form would open outside the visible area.
    await knopf('Kolonne 02').evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'nearest' }));
    const tischVorher = await tisch.evaluate((el) => [el.scrollTop, el.scrollLeft]);
    await knopf('Kolonne 02').click();
    await expect(form.getByRole('heading')).toHaveText(`Konto bearbeiten: Kolonne 02 (${LAUFEND})`);
    // The page moved to the form; the table inside its own scroll box did not.
    expect(await tisch.evaluate((el) => [el.scrollTop, el.scrollLeft])).toEqual(tischVorher);
    masse.zeile2 = await pruefeImBild(form, 'Formular aus Zeile 2');
    expect(masse.zeile2.fokus, 'der Fokus liegt im Formular').toBe(true);
    expect(masse.zeile2.fokusName).toBe('urlaubskonto-edit-form');
    // Keyboard: the next Tab reaches the first control of the form.
    await page.keyboard.press('Tab');
    await expect(form.getByRole('button', { name: 'Abbrechen' }).first()).toBeFocused();
    await fotoAusschnitt(page, projekt, '1-bearbeiten-zeile-2');

    // 2. Cancel: the focus returns to the row the form was opened from.
    await form.getByRole('button', { name: 'Abbrechen' }).first().click();
    await expect(form).toHaveCount(0);
    await expect(knopf('Kolonne 02')).toBeFocused();
    await pruefeImBild(knopf('Kolonne 02'), 'Zeile 2 nach Abbrechen');

    // 3. The last row: on the phone the form used to reach under the navigation.
    await oeffnen('Kolonne 12');
    masse.letzteZeile = await pruefeImBild(form, 'Formular aus der letzten Zeile');
    expect(masse.letzteZeile.fokus, 'der Fokus liegt im Formular').toBe(true);
    await fotoAusschnitt(page, projekt, '1-bearbeiten-letzte-zeile');

    // 4. The cancel button at the end of the form leads back as well.
    await form.getByRole('button', { name: 'Abbrechen' }).last().click();
    await expect(form).toHaveCount(0);
    await expect(knopf('Kolonne 12')).toBeFocused();
    await pruefeImBild(knopf('Kolonne 12'), 'Zeile 12 nach Abbrechen');

    expect(schreibzugriffe(server)).toEqual([]);
    bericht(projekt, 'bearbeiten', masse);
  });

  test('Speichern: die Meldung steht an der Stelle des Formulars und hat den Fokus', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteMitLangerListe(page);
    const form = page.getByTestId('urlaubskonto-edit-form');
    const kolonne = kontenzeile(page, 'Kolonne 02');

    await kolonne.getByRole('button', { name: 'Urlaubskonto von Kolonne 02 bearbeiten' }).click();
    await form.getByLabel('Jahresanspruch (Tage)').fill('28');
    await form.getByRole('button', { name: 'Änderungen speichern' }).click();
    await expect(form).toHaveCount(0);

    const meldung = page.getByTestId('urlaubskonto-erfolg');
    await expect(meldung).toHaveCount(1);
    await expect(meldung).toContainText(`Urlaubskonto für Kolonne 02 (${LAUFEND}) gespeichert.`);
    const lage = await pruefeImBild(meldung, 'Meldung nach dem Speichern');
    expect(lage.fokus, 'der Fokus liegt auf der Meldung').toBe(true);
    expect(lage.fokusName).toContain('Gespeichert');
    await expect(kolonne.locator('td')).toHaveText(zeilenText('Kolonne 02', 28, 0, 0, VERFALL_AKTUELL));
    await fotoAusschnitt(page, projekt, '2-speichern');

    bericht(projekt, 'speichern', { lage, schreibzugriffe: schreibzugriffe(server) });
  });

  test('Anlage: die Meldung steht im Anlageformular und kommt ins Bild', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await kurzesFenster(page, projekt);
    await farbschema(page, projekt);
    const server = await seiteMitLangerListe(page);
    const anlage = page.getByTestId('urlaubskonto-create-form');

    await anlage.getByLabel('Mitarbeiter *').selectOption({ label: 'Tom Teilzeit' });
    await anlage.getByLabel('Jahresanspruch (Tage)').fill('25');
    await amFormularVorbeiScrollen(anlage);
    await kopfAusDemBild(anlage);
    await anlage.getByRole('button', { name: 'Konto anlegen' }).click();

    const meldung = page.getByTestId('urlaubskonto-erfolg');
    await expect(meldung).toContainText(
      `Urlaubskonto für Tom Teilzeit (${LAUFEND}) mit 25,0 Tage Jahresanspruch angelegt.`
    );
    // Inside the create form, and nowhere else.
    await expect(anlage.getByTestId('urlaubskonto-erfolg')).toHaveCount(1);
    await expect(meldung).toHaveCount(1);
    const lage = await pruefeImBild(meldung, 'Meldung der Anlage');
    expect(lage.fokus, 'der Fokus liegt auf der Meldung').toBe(true);
    await expect(anlage.getByLabel('Mitarbeiter *')).toHaveValue('');
    await expect(page.locator(`${KONTEN} tbody tr`)).toHaveCount(KONTEN_GESAMT + 1);
    await expect(kontenzeile(page, 'Tom Teilzeit').locator('td')).toHaveText(
      zeilenText('Tom Teilzeit', 25, 0, 0, VERFALL_AKTUELL)
    );
    await fotoAusschnitt(page, projekt, '3-anlage');

    bericht(projekt, 'anlage', { lage, schreibzugriffe: schreibzugriffe(server) });
  });

  test('Anlage: Validierungsfehler, derselbe Fehler erneut und die Ablehnung des Servers stehen im Bild', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await kurzesFenster(page, projekt);
    await farbschema(page, projekt);
    const server = await seiteMitLangerListe(page);
    const anlage = page.getByTestId('urlaubskonto-create-form');
    const fehler = page.getByTestId('urlaubskonto-fehler');
    const masse: Record<string, Lage> = {};
    const absenden = async (): Promise<void> => {
      await amFormularVorbeiScrollen(anlage);
      await kopfAusDemBild(anlage);
      await anlage.getByRole('button', { name: 'Konto anlegen' }).click();
    };

    // 1. Exit before entry: the message stands at the head of the form, nothing is sent.
    await anlage.getByLabel('Mitarbeiter *').selectOption({ label: 'Nina Neu' });
    await anlage.getByLabel('Eintrittsdatum (optional)').fill(`${LAUFEND}-07-01`);
    await anlage.getByLabel('Austrittsdatum (optional)').fill(`${LAUFEND}-06-30`);
    await absenden();
    await expect(fehler).toContainText(VALIDIERUNG_ANLAGE);
    masse.validierung = await pruefeImBild(fehler, 'Validierungsmeldung');
    expect(masse.validierung.fokus, 'der Fokus liegt auf der Meldung').toBe(true);
    expect(schreibzugriffe(server)).toEqual([]);
    await fotoAusschnitt(page, projekt, '4-anlage-validierung');

    // 2. The same entry again, from a page that was scrolled away: the same
    //    message is a new one and comes back into view.
    await page.evaluate(() => window.scrollTo(0, 0));
    await absenden();
    await expect(fehler).toContainText(VALIDIERUNG_ANLAGE);
    masse.erneut = await pruefeImBild(fehler, 'Validierungsmeldung beim zweiten Absenden');
    expect(masse.erneut.fokus, 'der Fokus liegt auf der Meldung').toBe(true);
    expect(schreibzugriffe(server)).toEqual([]);

    // 3. A second account for the same person: the answer of the server arrives later.
    await anlage.getByLabel('Mitarbeiter *').selectOption({ label: 'Kolonne 01' });
    await anlage.getByLabel('Austrittsdatum (optional)').fill('');
    await absenden();
    await expect(fehler).toContainText(`Es existiert bereits ein Urlaubskonto für ${LAUFEND}`);
    masse.duplikat = await pruefeImBild(fehler, 'Ablehnung des Servers');
    expect(masse.duplikat.fokus, 'der Fokus liegt auf der Meldung').toBe(true);
    expect(schreibzugriffe(server)).toHaveLength(1);
    await expect(page.locator(`${KONTEN} tbody tr`)).toHaveCount(KONTEN_GESAMT);
    await fotoAusschnitt(page, projekt, '4-anlage-duplikat');

    bericht(projekt, 'anlage_fehler', { masse, schreibzugriffe: schreibzugriffe(server) });
  });

  test('Bearbeiten: ein Fehler im Formular steht im Bild – bei der Eingabe und vom Server', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteMitLangerListe(page);
    const form = page.getByTestId('urlaubskonto-edit-form');
    const fehler = form.getByTestId('urlaubskonto-edit-fehler');
    const kolonne = kontenzeile(page, 'Kolonne 12');
    const masse: Record<string, Lage> = {};

    await kolonne.getByRole('button', { name: 'Urlaubskonto von Kolonne 12 bearbeiten' }).click();

    // 1. Empty entitlement, submitted from the end of the form.
    await form.getByLabel('Jahresanspruch (Tage)').fill('');
    await amFormularVorbeiScrollen(form);
    await kopfAusDemBild(form);
    await form.getByRole('button', { name: 'Änderungen speichern' }).click();
    await expect(fehler).toContainText('Bitte Jahresanspruch angeben');
    masse.validierung = await pruefeImBild(fehler, 'Validierungsmeldung');
    expect(masse.validierung.fokus, 'der Fokus liegt auf der Meldung').toBe(true);
    expect(schreibzugriffe(server)).toEqual([]);
    await fotoAusschnitt(page, projekt, '5-bearbeiten-validierung');

    // 2. A valid entry that the server rejects: the answer arrives later, into view too.
    server.ablehnen(anfrageSchluessel('PATCH', `/urlaubskonten/${KONTO_K12}`), 500, FEHLER_KONTO);
    await form.getByLabel('Jahresanspruch (Tage)').fill('31');
    await amFormularVorbeiScrollen(form);
    await kopfAusDemBild(form);
    await form.getByRole('button', { name: 'Änderungen speichern' }).click();
    await expect(fehler).toContainText(FEHLER_KONTO);
    masse.server = await pruefeImBild(fehler, 'Ablehnung des Servers im Bearbeitungsformular');
    expect(masse.server.fokus, 'der Fokus liegt auf der Meldung').toBe(true);
    await expect(kolonne.locator('td')).toHaveText(zeilenText('Kolonne 12', 30, 0, 0, VERFALL_AKTUELL));
    await expect(form.getByRole('button', { name: 'Änderungen speichern' })).toBeEnabled();
    await fotoAusschnitt(page, projekt, '5-bearbeiten-serverfehler');

    bericht(projekt, 'bearbeiten_fehler', { masse, schreibzugriffe: schreibzugriffe(server) });
  });

  test('Jahreswechsel nach der Anlage: die Meldung des alten Jahres kommt nicht ins Bild', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteMitLangerListe(page);
    const anlage = page.getByTestId('urlaubskonto-create-form');
    const meldung = page.getByTestId('urlaubskonto-erfolg');

    await anlage.getByLabel('Mitarbeiter *').selectOption({ label: 'Tom Teilzeit' });
    await anlage.getByRole('button', { name: 'Konto anlegen' }).click();
    await expect(meldung).toContainText(`Urlaubskonto für Tom Teilzeit (${LAUFEND})`);

    // The year field stands at the head of the page; the create form rebuilds for the new year.
    await page.evaluate(() => window.scrollTo(0, 0));
    await jahrWechseln(page, VORJAHR);
    await expect(kontenUeberschrift(page, VORJAHR)).toBeVisible();
    await expect(meldung).toHaveCount(0);
    await ruhig(page, server);
    // The old message must not pull the page down and take the focus out of the year field.
    expect(await page.evaluate(() => window.scrollY), 'die Seite steht noch am Jahresfeld').toBe(0);
    await expect(jahresFeld(page)).toBeFocused();

    // Back in the year of the create: the account is there, the message does not return.
    await jahrWechseln(page, LAUFEND);
    await expect(page.locator(`${KONTEN} tbody tr`)).toHaveCount(KONTEN_GESAMT + 1);
    await expect(meldung).toHaveCount(0);

    bericht(projekt, 'jahreswechsel', { schreibzugriffe: schreibzugriffe(server) });
  });
});
