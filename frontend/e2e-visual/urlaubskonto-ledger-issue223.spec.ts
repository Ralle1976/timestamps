/**
 * #223 in the ledger – a response belongs to the selection of its request.
 * When a booking or a reversal was saved and the admin switched the year of
 * the page or the employee of the ledger while the answer was on its way, the
 * answer landed on the page anyway: the rows of the old selection in the
 * ledger, its message, and over the page the list and the own card of the old
 * year. A failure of the old selection appeared as a red banner under the new
 * one. Now the section takes a response only while its selection is still the
 * one chosen.
 *
 * Guided route, as an admin takes it: /urlaubskonto (current year) → ledger
 * of Nina → Buchen / Stornieren → year of the page set to last year, or the
 * employee of the ledger set to Alex, while the answer is on its way → the
 * answer arrives. The answers come from
 * urlaubskonto-speichern-issue223-fixtures.ts.
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import { keinFehler } from './fix-122-fixtures';
import { LAUFEND, VORJAHR } from './urlaubskonto-vorjahr-issue225-daten';
import { deDatum, kontenzeile } from './urlaubskonto-vorjahr-issue225-fixtures';
import { NINA_VORJAHR } from './urlaubskonto-speichern-issue223-daten';
import {
  BUCHUNG,
  STORNO,
  antwortFreigeben,
  appOeffnen,
  eigeneLeer,
  jahresWechsel,
  jahrWechseln,
  schreibzugriffe,
  wartetAuf,
} from './urlaubskonto-speichern-issue223-fixtures';
import { bericht, farbschema, foto } from './urlaubskonto-speichern-issue223-nachweis';

const LEDGER = 'section[aria-labelledby="urlaub-ledger-heading"]';
const KONTEN = 'section[aria-labelledby="konten-heading"]';
/** Today, as the booking form offers it by default. */
const HEUTE = new Date().toISOString().slice(0, 10);
const FEHLER_BUCHUNG = 'Bewegung konnte nicht gebucht werden';

/** Cells of a ledger row: date, type, days, reason, reversal. */
function bewegungsZeile(datum: string, vorgang: string, tage: number, grund: string, storno: string): string[] {
  const betrag = `${Math.abs(tage).toFixed(2).replace('.', ',')} Tage`;
  return [deDatum(datum), vorgang, tage >= 0 ? `+${betrag}` : `-${betrag}`, grund, storno];
}
const ZEILE_LAUFEND = bewegungsZeile(`${LAUFEND}-06-30`, 'Korrektur', 1, 'Korrektur im laufenden Jahr', 'Stornieren');
const ZEILE_VORJAHR = bewegungsZeile(`${VORJAHR}-01-02`, 'Übertrag', 5, 'Übertrag aus dem Vorjahr', 'Stornieren');

const zeilen = (page: Page) => page.locator(`${LEDGER} tbody tr`);

/** Books a correction of 2 days with `grund`, as the form offers it by default. */
async function buchen(ledger: Locator, grund: string): Promise<void> {
  await ledger.getByLabel('Begründung *').fill(grund);
  await ledger.getByRole('button', { name: 'Buchen' }).click();
}

/** Opens the reversal of a row, enters the reason and confirms. */
async function stornieren(zeile: Locator, grund: string): Promise<void> {
  await zeile.getByRole('button', { name: 'Stornieren' }).click();
  await zeile.getByPlaceholder('Grund...').fill(grund);
  await zeile.getByRole('button', { name: 'OK' }).click();
}

test.describe('#223 Urlaubskonto-Ledger: Eine Antwort zählt nur für das Jahr, das noch gewählt ist', () => {
  test('Buchen: wechselt das Jahr, während gebucht wird, bleibt das neue Jahr stehen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const ledger = page.locator(LEDGER);

    // 1. Nina's ledger in the current year: one booking; the admin's own card shows the current year.
    await expect(zeilen(page)).toHaveCount(1);
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_LAUFEND);
    await expect(page.getByRole('heading', { name: `Mein Urlaubsstand ${LAUFEND}` })).toBeVisible();

    // 2. The admin books a correction; the answer stays out.
    server.anhalten(BUCHUNG);
    await buchen(ledger, 'Korrektur aus dem Test');
    await wartetAuf(BUCHUNG, server);

    // 3. Meanwhile the admin switches to last year: its booking is listed, the own card gives way to the note.
    await jahrWechseln(page, VORJAHR);
    await expect(zeilen(page)).toHaveCount(1);
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_VORJAHR);
    await expect(eigeneLeer(page, VORJAHR)).toBeVisible();

    // 4. The answer arrives: last year stays – ledger, list, own note; no message.
    await antwortFreigeben(page, server, BUCHUNG);
    await expect(zeilen(page)).toHaveCount(1);
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_VORJAHR);
    await expect(ledger.getByText(/Urlaubskonto-Bewegung verbucht|Gegenbuchung/)).toHaveCount(0);
    await expect(eigeneLeer(page, VORJAHR)).toBeVisible();
    await expect(kontenzeile(page, 'Nina Neu').locator('td')).toHaveText(NINA_VORJAHR);
    await expect(page.locator(`${KONTEN} tbody tr`)).toHaveCount(1);
    await keinFehler(page, 'nach der Antwort des alten Jahres');
    // Nothing of the current year was requested after the switch.
    expect(jahresWechsel(server, '/urlaubskonten/bewegungen')).toEqual([LAUFEND, VORJAHR]);
    expect(jahresWechsel(server, '/urlaubskonten')).toEqual([LAUFEND, VORJAHR]);
    expect(jahresWechsel(server, '/urlaubskonten/me')).toEqual([LAUFEND, VORJAHR]);
    await foto(ledger, projekt, '1-buchen-vorjahr-nach-antwort');

    // 5. Back to the current year: the booking is there.
    await jahrWechseln(page, LAUFEND);
    await expect(zeilen(page)).toHaveCount(2);
    await expect(zeilen(page).nth(1).locator('td')).toHaveText(
      bewegungsZeile(HEUTE, 'Korrektur', 2, 'Korrektur aus dem Test', 'Stornieren')
    );

    bericht(projekt, 'buchen', {
      schreibzugriffe: schreibzugriffe(server),
      'jahre bewegungen': jahresWechsel(server, '/urlaubskonten/bewegungen'),
      'jahre liste': jahresWechsel(server, '/urlaubskonten'),
      'jahre me': jahresWechsel(server, '/urlaubskonten/me'),
    });
  });

  test('Storno: wechselt das Jahr, während storniert wird, bleibt das neue Jahr stehen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const ledger = page.locator(LEDGER);
    await expect(zeilen(page)).toHaveCount(1);

    // 1. The admin reverses the booking of the current year; the answer stays out.
    server.anhalten(STORNO);
    await stornieren(zeilen(page).first(), 'Im Test storniert');
    await wartetAuf(STORNO, server);

    // 2. Meanwhile the admin switches to last year.
    await jahrWechseln(page, VORJAHR);
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_VORJAHR);

    // 3. The answer arrives: last year stays – ledger, list, own note; no message.
    await antwortFreigeben(page, server, STORNO);
    await expect(zeilen(page)).toHaveCount(1);
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_VORJAHR);
    await expect(ledger.getByText(/Urlaubskonto-Bewegung verbucht|Gegenbuchung/)).toHaveCount(0);
    await expect(eigeneLeer(page, VORJAHR)).toBeVisible();
    await expect(kontenzeile(page, 'Nina Neu').locator('td')).toHaveText(NINA_VORJAHR);
    await keinFehler(page, 'nach der Antwort des alten Jahres');
    expect(jahresWechsel(server, '/urlaubskonten/bewegungen')).toEqual([LAUFEND, VORJAHR]);
    expect(jahresWechsel(server, '/urlaubskonten/me')).toEqual([LAUFEND, VORJAHR]);
    await foto(ledger, projekt, '2-storno-vorjahr-nach-antwort');

    // 4. Back to the current year: the reversal is listed, the booking counts as reversed.
    await jahrWechseln(page, LAUFEND);
    await expect(zeilen(page)).toHaveCount(2);
    await expect(zeilen(page).nth(0).locator('td')).toHaveText(
      bewegungsZeile(`${LAUFEND}-06-30`, 'Korrektur', 1, 'Korrektur im laufenden Jahr', 'Storniert')
    );
    await expect(zeilen(page).nth(1).locator('td')).toHaveText(
      bewegungsZeile(HEUTE, 'Storno', -1, 'Im Test storniert', 'Storno')
    );

    bericht(projekt, 'storno', {
      schreibzugriffe: schreibzugriffe(server),
      'jahre bewegungen': jahresWechsel(server, '/urlaubskonten/bewegungen'),
    });
  });

  test('Buchen: ein später Fehler erscheint nicht im anderen Jahr', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const ledger = page.locator(LEDGER);
    await expect(zeilen(page)).toHaveCount(1);

    // 1. The booking fails; the failure reaches the page only after the admin left the year.
    server.anhalten(BUCHUNG);
    server.ablehnen(BUCHUNG, 500, FEHLER_BUCHUNG);
    await buchen(ledger, 'Korrektur aus dem Test');
    await wartetAuf(BUCHUNG, server);

    // 2. Last year.
    await jahrWechseln(page, VORJAHR);
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_VORJAHR);

    // 3. The failure of the old year arrives: no banner under last year.
    await antwortFreigeben(page, server, BUCHUNG);
    await expect(ledger.getByRole('alert')).toHaveCount(0);
    await expect(page.getByText(FEHLER_BUCHUNG)).toHaveCount(0);
    await keinFehler(page, 'nach dem Fehler des alten Jahres');
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_VORJAHR);
    await foto(ledger, projekt, '3-buchen-fehler-altes-jahr');

    // 4. Back to the current year: nothing was booked.
    await jahrWechseln(page, LAUFEND);
    await expect(zeilen(page)).toHaveCount(1);
    await expect(zeilen(page).first().locator('td')).toHaveText(ZEILE_LAUFEND);

    bericht(projekt, 'buchen_fehler', { schreibzugriffe: schreibzugriffe(server) });
  });

  test('Mitarbeiterwechsel: wechselt der Mitarbeiter, während gebucht wird, bleibt dessen Ledger stehen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const ledger = page.locator(LEDGER);
    const mitarbeiter = ledger.getByLabel('Mitarbeiter');
    const leer = ledger.getByText(`Keine Kontobewegungen im Jahr ${LAUFEND}.`);
    await expect(zeilen(page)).toHaveCount(1);

    // 1. Booking for Nina; the answer stays out.
    server.anhalten(BUCHUNG);
    await buchen(ledger, 'Korrektur aus dem Test');
    await wartetAuf(BUCHUNG, server);

    // 2. Meanwhile the admin picks Alex, who has no booking this year.
    await mitarbeiter.selectOption({ label: 'Alex Admin' });
    await expect(leer).toBeVisible();

    // 3. The answer arrives: Alex's ledger stays empty, no message, the reason stays in the form.
    await antwortFreigeben(page, server, BUCHUNG);
    await expect(leer).toBeVisible();
    await expect(ledger.getByText(/Urlaubskonto-Bewegung verbucht|Gegenbuchung/)).toHaveCount(0);
    await expect(ledger.getByLabel('Begründung *')).toHaveValue('Korrektur aus dem Test');
    await keinFehler(page, 'nach der Antwort der anderen Auswahl');
    await foto(ledger, projekt, '5-buchen-anderer-mitarbeiter-nach-antwort');

    // 4. Back to Nina: the booking is there.
    await mitarbeiter.selectOption({ label: 'Nina Neu' });
    await expect(zeilen(page)).toHaveCount(2);
    await expect(zeilen(page).nth(1).locator('td')).toHaveText(
      bewegungsZeile(HEUTE, 'Korrektur', 2, 'Korrektur aus dem Test', 'Stornieren')
    );

    bericht(projekt, 'mitarbeiterwechsel', { schreibzugriffe: schreibzugriffe(server) });
  });

  test('Ohne Jahreswechsel: Buchen und Stornieren melden und laden, ein Fehler steht im Ledger', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const ledger = page.locator(LEDGER);

    // 1. Booking: message and the new row.
    await expect(zeilen(page)).toHaveCount(1);
    await buchen(ledger, 'Korrektur aus dem Test');
    await expect(ledger.getByText('Urlaubskonto-Bewegung verbucht.')).toBeVisible();
    await expect(zeilen(page)).toHaveCount(2);
    await expect(zeilen(page).nth(1).locator('td')).toHaveText(
      bewegungsZeile(HEUTE, 'Korrektur', 2, 'Korrektur aus dem Test', 'Stornieren')
    );

    // 2. A failing booking: the error stands in the ledger of the same year.
    server.ablehnen(BUCHUNG, 500, FEHLER_BUCHUNG);
    await buchen(ledger, 'Noch eine Korrektur');
    await expect(ledger.getByRole('alert')).toContainText(FEHLER_BUCHUNG);
    await expect(zeilen(page)).toHaveCount(2);

    // 3. Reversal: message, the row of the reversal, the booking marked as reversed.
    await stornieren(zeilen(page).first(), 'Im Test storniert');
    await expect(ledger.getByText('Gegenbuchung (Storno) angelegt.')).toBeVisible();
    await expect(zeilen(page)).toHaveCount(3);
    await expect(zeilen(page).nth(0).locator('td')).toHaveText(
      bewegungsZeile(`${LAUFEND}-06-30`, 'Korrektur', 1, 'Korrektur im laufenden Jahr', 'Storniert')
    );
    await expect(zeilen(page).nth(2).locator('td')).toHaveText(
      bewegungsZeile(HEUTE, 'Storno', -1, 'Im Test storniert', 'Storno')
    );
    await foto(ledger, projekt, '4-storno-gleiches-jahr');

    bericht(projekt, 'ohne_wechsel', { schreibzugriffe: schreibzugriffe(server) });
  });
});
