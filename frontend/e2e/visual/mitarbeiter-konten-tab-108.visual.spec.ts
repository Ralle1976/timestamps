/**
 * Employee drawer > "Konten (+/-)" > "Urlaubskonto (Tage)" (#108): the tab
 * shows the balance of the account, the ledger needs no sideways scrolling on
 * a phone and the GoBD storno stays reachable. All answers are mocked
 * (fixtures/mitarbeiterKontenTab.ts); OmniParser is not available on this node,
 * so the proof is DOM measurement plus screenshots.
 */
import { expect, test, type Page } from '@playwright/test';
import { API, MA_USER } from './ms12.mock';
import {
  KONTEN_TAB,
  LEDGER,
  START_LEDGER,
  messeSeitenlage,
  mitKontenAntworten,
  oeffneUrlaubskontoTab,
  reihe,
} from './fixtures/mitarbeiterKontenTab';
import { pruefeUrlaubskontenLayout } from './fixtures/urlaubskontenLayoutGate';

const STORNOGRUND = 'input[aria-label="Stornogrund"]:visible';
const BESTAETIGEN = 'button[aria-label="Storno bestätigen"]:visible';
const ABBRECHEN = 'button[aria-label="Storno abbrechen"]:visible';

const stand = (page: Page) => page.getByRole('region', { name: 'Stand des Urlaubskontos' });
/** Balance card `n` (0..3) with its value, e.g. "Verbleibend" and "24,0 Tage". */
const karte = (page: Page, n: number, label: string, wert: string) =>
  expect(stand(page).locator('div.grid > div').nth(n)).toHaveText(new RegExp(`${label}\\s*${wert}`));

async function bild(page: Page, name: string, suffix: string, hoch = false) {
  // The drawer is as tall as the viewport: a tall viewport shows the whole tab at once.
  if (hoch) await page.setViewportSize({ width: page.viewportSize()?.width ?? 1280, height: 1700 });
  await page.screenshot({ path: `test-results/visual/mitarbeiter-konten-tab-108-${name}-${suffix}.png` });
}

test.describe('Urlaubskonto #108: Konten-Tab im Mitarbeiter-Drawer', () => {
  test('der Tab zeigt Anspruch, Übertrag, Verbrauch, Verbleibend und die Verfallsfrist', async ({ page }, testInfo) => {
    // START_LEDGER sums up to +1 day of corrections: 23 days of the account plus 1.
    await mitKontenAntworten(page, { bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);

    await expect(stand(page)).toBeVisible();
    await expect(stand(page).locator('div.grid > div')).toHaveCount(4);
    await karte(page, 0, 'Anspruch anteilig', '30,0 Tage');
    await karte(page, 1, 'Übertrag Vorjahr', '5,0 Tage');
    await karte(page, 2, 'Verbraucht', '12,0 Tage');
    await karte(page, 3, 'Verbleibend', '24,0 Tage');
    await expect(stand(page)).toContainText('Übertrag Vorjahr gültig bis 31.03.2027 (§7 BUrlG)');

    await bild(page, 'stand', testInfo.project.name, true);
  });

  test('das Ledger scrollt nicht seitlich, die Storno-Aktion ist im Bild', async ({ page }, testInfo) => {
    await mitKontenAntworten(page, { bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);

    const lage = await messeSeitenlage(page, LEDGER);
    expect(lage.scrollend, 'eigene Querliste im Ledger').toEqual([]);
    expect(lage.ausserhalb, 'reicht über den Bildschirmrand').toEqual([]);

    const mobil = testInfo.project.name === 'mobil';
    await expect(page.getByRole('list', { name: 'Kontobewegungen' })).toBeVisible({ visible: mobil });
    await expect(page.getByRole('table', { name: 'Kontobewegungen' })).toBeVisible({ visible: !mobil });
    await expect(page.locator('[data-bewegung-id]:visible')).toHaveCount(3);

    // Scrolled to like a user would: then nothing of the key may be cut off.
    const storno = reihe(page, 'b-korr').getByRole('button', { name: 'Stornieren', exact: true });
    await storno.scrollIntoViewIfNeeded();
    await expect(storno).toBeInViewport({ ratio: 1 });
    await storno.click();

    // The reason field and both keys fit next to each other on a 412 px phone.
    const feld = page.locator(STORNOGRUND);
    await expect(feld).toBeVisible();
    await feld.scrollIntoViewIfNeeded();
    await expect(feld).toBeInViewport({ ratio: 1 });
    expect((await feld.boundingBox())?.width ?? 0, 'Breite des Begründungsfelds').toBeGreaterThanOrEqual(120);
    await expect(page.locator(BESTAETIGEN)).toBeInViewport({ ratio: 1 });
    await expect(page.locator(ABBRECHEN)).toBeInViewport({ ratio: 1 });

    await bild(page, 'storno', testInfo.project.name, true);
  });

  test('Buchen und Stornieren ändern Ledger und Stand im selben Zug', async ({ page }, testInfo) => {
    const buchungen = await mitKontenAntworten(page, { bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);
    await karte(page, 3, 'Verbleibend', '24,0 Tage');

    // Book a correction of two days.
    await page.getByLabel('Vorgangsart').selectOption('korrektur');
    await page.getByLabel(/Betrag \(Tage/).fill('2');
    await page.getByLabel('Begründung *').fill('Nachtrag laut Lohnabrechnung Dezember');
    await page.getByRole('button', { name: 'Bewegung verbuchen' }).click();
    await expect(page.getByRole('status').filter({ hasText: 'Konto-Bewegung GoBD-konform gebucht.' })).toBeVisible();
    expect(buchungen).toHaveLength(1);
    expect(buchungen[0].path).toBe(`${API}/urlaubskonten/bewegungen`);
    expect(buchungen[0].body).toMatchObject({
      user_id: MA_USER,
      vorgangsart: 'korrektur',
      betrag: 2,
      periode_jahr: 2026,
      grund: 'Nachtrag laut Lohnabrechnung Dezember',
    });
    await expect(reihe(page, 'b-4')).toContainText('+2,00 Tage');
    await karte(page, 3, 'Verbleibend', '26,0 Tage');

    // A reason of two characters is refused before anything is sent.
    await reihe(page, 'b-4').getByRole('button', { name: 'Stornieren', exact: true }).click();
    await page.locator(STORNOGRUND).fill('ab');
    await page.locator(BESTAETIGEN).click();
    await expect(
      page.getByRole('alert').filter({ hasText: 'Storno-Begründung muss mindestens 3 Zeichen haben.' })
    ).toBeVisible();
    expect(buchungen, 'kein Storno ohne Begründung').toHaveLength(1);

    // The reversal: a counter entry, the row marked, the balance back to 24.
    await page.locator(STORNOGRUND).fill('Tag doppelt gezählt');
    await page.locator(BESTAETIGEN).click();
    await expect(page.getByRole('status').filter({ hasText: 'Gegenbuchung (Storno) verbucht.' })).toBeVisible();
    expect(buchungen).toHaveLength(2);
    expect(buchungen[1].path).toBe(`${API}/urlaubskonten/bewegungen/b-4/storno`);
    expect(buchungen[1].body).toEqual({ grund: 'Tag doppelt gezählt' });
    await expect(reihe(page, 'b-4')).toContainText('Storniert');
    await expect(reihe(page, 'st-b-4')).toContainText('-2,00 Tage');
    await expect(reihe(page, 'st-b-4')).toContainText('Stornobuchung');
    await karte(page, 3, 'Verbleibend', '24,0 Tage');
    await expect(page.locator(STORNOGRUND)).toHaveCount(0);

    await bild(page, 'workflow', testInfo.project.name, true);
  });

  test('ohne Konto steht ein Hinweis statt Karten; das Ledger und die Überstunden bleiben', async ({ page }, testInfo) => {
    await mitKontenAntworten(page, { standStatus: 404, bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);

    await expect(page.getByText('Kein Urlaubskonto', { exact: true })).toBeVisible();
    await expect(page.getByText(/noch kein Urlaubskonto angelegt/)).toBeVisible();
    await expect(stand(page)).toHaveCount(0);
    await expect(page.getByRole('alert')).toHaveCount(0);
    await expect(reihe(page, 'b-korr')).toContainText('+1,00 Tage');
    await bild(page, 'ohne-konto', testInfo.project.name);

    await page.getByRole('button', { name: 'Überstundenkonto (Std)' }).click();
    await expect(page.getByText('Aktueller Saldo')).toBeVisible();
    await expect(page.getByText('1,50 Std', { exact: true })).toBeVisible();
  });

  test('ein nicht ladbarer Stand steht am Platz des Standes, die Überstunden bleiben', async ({ page }, testInfo) => {
    await mitKontenAntworten(page, { standStatus: 500, bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);

    await expect(
      page.getByRole('alert').filter({ hasText: 'Urlaubskonto konnte nicht geladen werden: Stand nicht abrufbar' })
    ).toBeVisible();
    await expect(stand(page)).toHaveCount(0);
    await expect(reihe(page, 'b-korr')).toContainText('+1,00 Tage');
    await bild(page, 'stand-fehler', testInfo.project.name);

    await page.getByRole('button', { name: 'Überstundenkonto (Std)' }).click();
    await expect(page.getByText('1,50 Std', { exact: true })).toBeVisible();
  });

  test('der Layout-Check besteht mit geöffneter Storno-Zeile', async ({ page }) => {
    await mitKontenAntworten(page, { bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);
    await reihe(page, 'b-korr').getByRole('button', { name: 'Stornieren', exact: true }).click();
    await expect(page.locator(STORNOGRUND)).toBeVisible();

    const geprueft = await pruefeUrlaubskontenLayout(page, KONTEN_TAB);
    const gerendert = await page.locator(`${KONTEN_TAB} :is(input, select, button):visible`).count();
    expect(geprueft, 'jedes gerenderte Steuerelement wurde gemessen').toBe(gerendert);
  });

  test('der Layout-Check meldet ein abgeschnittenes Steuerelement im Konten-Tab', async ({ page }) => {
    await mitKontenAntworten(page, { bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);

    // A key fixed half beyond the right edge of the screen cannot be scrolled into view.
    await page.evaluate((bereich) => {
      document.querySelector(bereich)!.insertAdjacentHTML(
        'beforeend',
        '<button data-testid="qa108-halb" style="position:fixed;top:50vh;right:-40px;width:160px;height:44px">halb</button>'
      );
    }, KONTEN_TAB);
    await expect(pruefeUrlaubskontenLayout(page, KONTEN_TAB)).rejects.toThrow(
      /abgeschnitten[\s\S]*BUTTON:qa108-halb/
    );
  });
});

test.describe('Urlaubskonto #108: 375 px (Breite aus der Meldung)', () => {
  test('Ledger ohne Querliste, Storno-Feld und beide Tasten im Bild', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'ein Lauf genügt');
    await page.setViewportSize({ width: 375, height: 812 });
    await mitKontenAntworten(page, { bewegungen: START_LEDGER });
    await oeffneUrlaubskontoTab(page);

    await expect(page.getByRole('list', { name: 'Kontobewegungen' })).toBeVisible();
    const lage = await messeSeitenlage(page, LEDGER);
    expect(lage.scrollend, 'eigene Querliste im Ledger').toEqual([]);
    expect(lage.ausserhalb, 'reicht über den Bildschirmrand').toEqual([]);
    await karte(page, 3, 'Verbleibend', '24,0 Tage');
    await bild(page, 'stand', '375px', true);

    await reihe(page, 'b-korr').getByRole('button', { name: 'Stornieren', exact: true }).click();
    const feld = page.locator(STORNOGRUND);
    await expect(feld).toBeVisible();
    await feld.scrollIntoViewIfNeeded();
    const box = await feld.boundingBox();
    expect(box, 'das Begründungsfeld hat eine Box').not.toBeNull();
    expect(box!.x, 'linker Rand im Bild').toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width, 'rechter Rand im Bild').toBeLessThanOrEqual(375);
    expect(box!.width, 'Breite des Begründungsfelds').toBeGreaterThanOrEqual(120);
    await expect(feld).toBeInViewport({ ratio: 1 });
    await expect(page.locator(BESTAETIGEN)).toBeInViewport({ ratio: 1 });
    await expect(page.locator(ABBRECHEN)).toBeInViewport({ ratio: 1 });
    await bild(page, 'storno', '375px', true);

    const geprueft = await pruefeUrlaubskontenLayout(page, KONTEN_TAB);
    expect(geprueft, 'Steuerelemente im Tab gemessen').toBeGreaterThan(0);
  });
});
