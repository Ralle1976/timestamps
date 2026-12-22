/**
 * Layout gate of the Urlaubskonto admin section on a full page (#224): the
 * form opened from the last row. Shares the mock with ms12.visual.spec.ts and
 * the gate with its #123 test.
 */
import { expect, test } from '@playwright/test';
import { mitMockApi } from './ms12.mock';
import {
  URLAUBSKONTEN_BEREICH,
  pruefeUrlaubskontenLayout,
} from './fixtures/urlaubskontenLayoutGate';
import { ZEILEN_PRO_SEITE, mitVollerKontenSeite } from './fixtures/urlaubskontenVolleSeite';

test('Urlaubskonto #224: volle Kontenseite, Formular aus der letzten Zeile, Layout-Check', async ({ page }, testInfo) => {
  await mitMockApi(page);
  const letzte = await mitVollerKontenSeite(page);
  await page.goto('/urlaubskonto');
  await expect(page.locator('[data-testid="urlaubskonten-admin-scroll"] tbody tr')).toHaveCount(
    ZEILEN_PRO_SEITE
  );

  // Like someone who scrolled down to the table: the button sits in the upper
  // third and the form opens below it, reaching under the mobile navigation.
  const button = page.getByRole('button', { name: `Urlaubskonto von ${letzte} bearbeiten` });
  await button.evaluate((el) => {
    el.scrollIntoView({ block: 'center', inline: 'nearest' });
    const r = el.getBoundingClientRect();
    window.scrollBy(0, r.top + r.height / 2 - window.innerHeight / 3);
  });
  await button.click();
  const editForm = page.getByTestId('urlaubskonto-edit-form');
  await expect(editForm).toBeVisible();

  const suffix = testInfo.project.name;
  await page.screenshot({ path: `test-results/visual/ms12-urlaubskonto-224-nach-click-${suffix}.png` });

  // #220: "Bearbeiten" brings the form into view; on the phone it ends above
  // the navigation, and the focus is inside the form.
  const lage = await editForm.evaluate((el) => {
    const r = el.getBoundingClientRect();
    const nav = document.querySelector('[data-testid="mobile-bottom-nav"]');
    const sichtbar = nav && getComputedStyle(nav).display !== 'none';
    return {
      oben: r.top,
      unten: r.bottom,
      navOben: sichtbar ? nav.getBoundingClientRect().top : null,
      fokus: el.contains(document.activeElement),
    };
  });
  expect(lage.oben, 'das Formular beginnt im sichtbaren Bereich').toBeGreaterThanOrEqual(0);
  expect(lage.fokus, 'der Fokus liegt im Formular').toBe(true);
  if (lage.navOben !== null) {
    expect(lage.unten, 'das Formular endet oberhalb der Navigation').toBeLessThanOrEqual(lage.navOben);
  }

  const geprueft = await pruefeUrlaubskontenLayout(page);
  const gerendert = await page
    .locator(`${URLAUBSKONTEN_BEREICH} :is(input, select, button):visible`)
    .count();
  expect(geprueft, 'jedes gerenderte Steuerelement wurde gemessen').toBe(gerendert);
  await page.screenshot({
    path: `test-results/visual/ms12-urlaubskonto-224-langeliste-${suffix}.png`,
    fullPage: true,
  });

  // The cancel button at the end of the form stood under the navigation before.
  await editForm.getByRole('button', { name: 'Abbrechen' }).last().click();
  await expect(editForm).toBeHidden();
});

test('Urlaubskonto #224: der Layout-Check meldet verdeckte, abgeschnittene und kollabierte Steuerelemente', async ({ page }) => {
  await mitMockApi(page);
  await page.goto('/urlaubskonto');
  await expect(page.getByTestId('urlaubskonto-create-form')).toBeVisible();

  const mutieren = (html: string): Promise<void> =>
    page.evaluate(
      ({ bereich, html }) => document.querySelector(bereich)!.insertAdjacentHTML('beforeend', html),
      { bereich: URLAUBSKONTEN_BEREICH, html }
    );
  const entfernen = (testid: string): Promise<void> =>
    page.getByTestId(testid).evaluate((el) => el.remove());

  // An invisible layer across the middle of the screen covers every centred control.
  await mutieren(
    '<div data-testid="qa224-deckung" style="position:fixed;left:0;right:0;top:40vh;height:20vh;z-index:9999"></div>'
  );
  await expect(pruefeUrlaubskontenLayout(page)).rejects.toThrow(/verdeckt[\s\S]*qa224-deckung/);
  await entfernen('qa224-deckung');

  // A button fixed half beyond the right edge cannot be scrolled into view.
  await mutieren(
    '<button data-testid="qa224-halb" style="position:fixed;top:50vh;right:-40px;width:160px;height:44px">halb</button>'
  );
  await expect(pruefeUrlaubskontenLayout(page)).rejects.toThrow(/abgeschnitten[\s\S]*BUTTON:qa224-halb/);
  await entfernen('qa224-halb');

  // A button below the edge of a box with overflow hidden: scrolling by script
  // brings it into view, no user ever can.
  await mutieren(
    '<div data-testid="qa224-schere" style="position:fixed;left:24px;top:50vh;width:200px;height:44px;overflow:hidden;background:white">' +
      '<button data-testid="qa224-schere-knopf" style="position:absolute;top:56px;left:0;width:160px;height:44px">versteckt</button>' +
      '</div>'
  );
  await expect(pruefeUrlaubskontenLayout(page)).rejects.toThrow(
    /abgeschnitten[\s\S]*BUTTON:qa224-schere-knopf/
  );
  await entfernen('qa224-schere');

  // Rendered, but without a box: a layout defect that used to be skipped silently.
  await mutieren(
    '<button data-testid="qa224-null" style="position:fixed;top:50vh;left:24px;width:0;height:0"></button>'
  );
  await expect(pruefeUrlaubskontenLayout(page)).rejects.toThrow(/kleiner als 40 px hoch[\s\S]*BUTTON:qa224-null/);
});
