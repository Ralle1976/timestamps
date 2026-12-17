/**
 * Planer 2.0 — die Pflicht-Klicks der Disposition: Wochenplan → Monatsplan →
 * Auftrag auf Mitarbeiter, Fahrzeug und Maschine; Konflikt-Vorschau vor dem
 * Speichern; Drag & Drop. Dazu die Showcase-Screenshots (1440×900 und
 * 390×844, hell und dunkel) und der Kontrast-Check im echten Render.
 *
 * Die API kommt aus dem zustandsbehafteten Mock (ms14-api-fixtures.ts):
 * Was bestätigt wurde, steht danach in der Tafel.
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import { kontrastVerstoesse } from './kontrast-audit';
import { dunkel, leiste, oeffnen, schuss, zeigeMobileTafel } from './planer2-helfer';
import { mockApi, setupAuth } from './ms14-api-fixtures';
import {
  ANNA, AUFTRAG_HALLE, AUFTRAG_NORD, AUFTRAG_SUED, DANA, FAHRZEUG_KIPPER, FAHRZEUG_SPRINTER,
  FRIDA, MASCHINE_BAGGER,
} from './ms10-fixtures';

const FREITAG = '2026-12-11';

const zelle = (page: Page, spur: string, datum: string) => page.getByTestId(`planer-zelle-${spur}-${datum}`);
const spurZellen = (page: Page, spur: string) => page.locator(`[data-testid^="planer-zelle-${spur}-"]`);
const zuweisungWarten = (page: Page) =>
  page.waitForRequest((r) => r.method() === 'POST' && r.url().includes('/planungstafel/zuweisung'));

/** Baustelle Süd am Freitag auf Frida Wolf, Kipper 7t und Bagger 1 — Haken im Spur-Kopf, Tag in der Leiste. */
async function auswaehlen(page: Page) {
  await page.getByTestId(`planer-auftrag-zuweisen-${AUFTRAG_SUED}`).click();
  await expect(page.getByTestId('planer-auftrag-waehlen')).toHaveValue(AUFTRAG_SUED);
  for (const spur of [FRIDA, FAHRZEUG_KIPPER, MASCHINE_BAGGER]) await page.getByTestId(`planer-spur-${spur}`).check();
  await page.getByTestId('planer-von').fill(FREITAG);
  await page.getByTestId('planer-bis').fill(FREITAG);
  await expect(leiste(page).getByText(/Bereit zum Bestätigen/)).toBeVisible();
}

/**
 * scrollIntoViewIfNeeded legt ein Element an den Rand der Tafel — und damit
 * unter den klebenden Kopf. Erst wenn der Kopf frei gerückt ist, liegt der
 * Mittelpunkt frei.
 */
async function freilegen(el: Locator) {
  await el.scrollIntoViewIfNeeded();
  await el.evaluate((node) => {
    const tafel = node.closest<HTMLElement>('[data-testid="planer-tafel"]');
    if (!tafel) return;
    const box = node.getBoundingClientRect();
    const rahmen = tafel.getBoundingClientRect();
    // Klebend sind die th-Zellen — das thead selbst scrollt mit fort.
    const kopf = [...tafel.querySelectorAll('thead th')].reduce(
      (unten, th) => Math.max(unten, th.getBoundingClientRect().bottom), rahmen.top,
    );
    const luft = 4;
    if (box.top < kopf + luft) tafel.scrollTop -= kopf + luft - box.top;
    else if (box.bottom > rahmen.bottom - luft) tafel.scrollTop += box.bottom - rahmen.bottom + luft;
  });
}

/**
 * Nativer Drag wie von Hand: erst ein kleiner Zug (startet den Drag), dann
 * langsam zum Ziel. Quelle und Ziel werden vorher freigelegt — sonst startet
 * der Zug im Nichts oder endet ueber der Scrollflaeche statt ueber der Zelle.
 */
async function ziehen(page: Page, quell: Locator, ziel: Locator) {
  await freilegen(quell);
  await freilegen(ziel);
  const teile = [['Quelle', quell], ['Ziel', ziel]] as const;
  for (const [name, el] of teile) {
    const fund = await el.evaluate((node) => {
      const r = node.getBoundingClientRect();
      const x = r.x + r.width / 2;
      const y = r.y + r.height / 2;
      const oben = document.elementFromPoint(x, y);
      return {
        frei: !!oben && node.contains(oben),
        ort: `${Math.round(x)},${Math.round(y)} bei ${Math.round(r.y)}–${Math.round(r.bottom)}`,
        liegt: oben ? `${oben.tagName.toLowerCase()}.${String(oben.className).slice(0, 80)}` : 'nichts',
      };
    });
    if (!fund.frei) throw new Error(`Drag: ${name} ist verdeckt (${fund.ort}): ${fund.liegt}`);
  }
  const a = await quell.boundingBox();
  const b = await ziel.boundingBox();
  if (!a || !b) throw new Error('Drag: Quelle oder Ziel hat keine Fläche');
  const mitte = (r: { x: number; y: number; width: number; height: number }) => ({ x: r.x + r.width / 2, y: r.y + r.height / 2 });
  const von = mitte(a);
  const nach = mitte(b);
  await page.mouse.move(von.x, von.y);
  await page.mouse.down();
  await page.mouse.move(von.x + 12, von.y + 12, { steps: 6 });
  await page.mouse.move(nach.x, nach.y, { steps: 12 });
  await page.mouse.up();
}

test.describe('Planer 2.0 Workbench', () => {
  test('Wochenplan: Auftrags-Dock, einheitliche Lanes, Auslastung — hell und dunkel', async ({ page }, testInfo) => {
    const project = testInfo.project.name;
    if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });
    await oeffnen(page);

    const dock = page.getByTestId('planer-dock');
    // Unter 1024 px ist das Dock eingeklappt; „Zeigen“ legt die Karten über die Tafel.
    if (project === 'mobil') await dock.getByRole('button', { name: 'Zeigen' }).click();
    await expect(dock.getByRole('heading', { name: 'Baustelle Nord' })).toBeVisible();
    await expect(dock.getByText('Hamburg')).toBeVisible();
    if (project === 'mobil') {
      await schuss(page, 'woche-dock', 'mobil-hell');
      await dock.getByRole('button', { name: 'Ausblenden' }).click();
    }
    await expect(leiste(page).getByText('So wird geplant')).toBeVisible();
    await expect(leiste(page).getByRole('status')).toContainText('Konflikte im Zeitraum');

    for (const name of ['Anna Schmitt', 'Sprinter Kastenwagen', 'Bagger 1']) {
      await expect(page.getByRole('img', { name: new RegExp(`^${name} · Zeitraum: `) })).toBeAttached();
    }
    expect(await page.getByRole('img', { name: /— überbucht$/ }).count(), 'überbuchte Balken').toBeGreaterThan(0);
    expect(await page.getByRole('img', { name: /— unterbucht$/ }).count(), 'unterbuchte Balken').toBeGreaterThan(0);
    await expect(zelle(page, ANNA, '2026-12-09').getByTitle('Krankheit')).toBeAttached();
    await expect(page.locator('[aria-label^="Konflikt:"]').first()).toBeAttached();

    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Woche hell').toEqual([]);
    await schuss(page, 'woche', `${project}-hell`);
    await dunkel(page);
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Woche dunkel').toEqual([]);
    await schuss(page, 'woche', `${project}-dunkel`);
  });

  test('Zeithorizont: zwei Wochen und Monat mit Kalenderwochen, Wochenenden und Feiertagen', async ({ page }, testInfo) => {
    const project = testInfo.project.name;
    if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });
    await oeffnen(page);

    await page.getByTestId('planer-horizont-zweiwochen').click();
    await expect(page.getByTestId('planer-horizont-zweiwochen')).toHaveAttribute('aria-checked', 'true');
    await expect(spurZellen(page, ANNA)).toHaveCount(14);
    // "KW 50" steckt auch im Auslastungskopf "Team · KW 50: …" — der Titel nennt die Kalenderspalte eindeutig.
    await expect(page.getByTitle('Kalenderwoche 50')).toBeAttached();
    await expect(page.getByTitle('Kalenderwoche 51')).toBeAttached();
    await expect(page.getByRole('img', { name: /^Team · KW 51: / })).toBeAttached();

    await page.getByTestId('planer-horizont-monat').click();
    await expect(spurZellen(page, ANNA)).toHaveCount(31);
    for (const kw of [49, 50, 51, 52, 53]) {
      await expect(page.getByTitle(`Kalenderwoche ${kw}`)).toBeAttached();
    }
    await expect(page.getByRole('columnheader', { name: /Weihnacht/ }).first()).toBeAttached();
    await expect(page.getByRole('img', { name: /^Anna Schmitt · KW 50: / })).toBeAttached();
    // Die Einsätze der Fixture-Woche stehen im Monat an ihrem Tag.
    await expect(zelle(page, ANNA, '2026-12-08').getByTestId(/^planer-einsatz-/)).toBeAttached();

    if (project === 'mobil') {
      const seitenScroll = await page.evaluate(() => {
        window.scrollTo(9999, 0);
        return window.scrollX;
      });
      expect(seitenScroll, 'kein seitlicher Seiten-Scroll im Monatsplan').toBe(0);
    }
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Monat').toEqual([]);
    if (project === 'mobil') await page.getByTestId('planer-tafel').scrollIntoViewIfNeeded();
    await schuss(page, 'monat', `${project}-hell`);
    if (project === 'desktop') {
      await dunkel(page);
      expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Monat dunkel').toEqual([]);
      await schuss(page, 'monat', 'desktop-dunkel');
    }
  });

  test('Wochenplan → Monatsplan → Auftrag auf Mitarbeiter, Fahrzeug und Maschine', async ({ page }, testInfo) => {
    const project = testInfo.project.name;
    if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });
    const stand = await oeffnen(page);
    await expect(page.getByTestId('planer-horizont-woche')).toHaveAttribute('aria-checked', 'true');
    const dock = page.getByTestId('planer-dock');

    // Nahtlos in den Monat — dieselbe Tafel, dieselbe Auswahl bleibt möglich.
    await page.getByTestId('planer-horizont-monat').click();
    await expect(spurZellen(page, FRIDA)).toHaveCount(31);

    // Mobil ist das Dock eingeklappt; nach „Zuweisen“ klappt es wieder zu und gibt die Tafel frei.
    if (project === 'mobil') await dock.getByRole('button', { name: 'Zeigen' }).click();
    await page.getByTestId(`planer-auftrag-zuweisen-${AUFTRAG_SUED}`).click();
    await expect(page.getByTestId('planer-auftrag-waehlen')).toHaveValue(AUFTRAG_SUED);
    if (project === 'mobil') await expect(dock.getByRole('button', { name: 'Zeigen' })).toBeVisible();
    await expect(leiste(page).getByText('Noch keine Zellen gewählt')).toBeVisible();
    await expect(page.getByTestId('planer-bestaetigen')).toBeDisabled();

    // Haken im Spur-Kopf: Mo–Fr im ganzen Monat. Kipper (08.12.) und Bagger (10.12.) sind dort schon belegt.
    for (const spur of [FRIDA, FAHRZEUG_KIPPER, MASCHINE_BAGGER]) await page.getByTestId(`planer-spur-${spur}`).check();
    await expect(leiste(page).getByText('Nicht möglich — 2 harte Konflikte')).toBeVisible();
    await expect(page.getByTestId('planer-bestaetigen')).toBeDisabled();

    await page.getByTestId('planer-von').fill(FREITAG);
    await page.getByTestId('planer-bis').fill(FREITAG);
    await expect(leiste(page).getByText(/Bereit zum Bestätigen/)).toBeVisible();
    await expect(leiste(page).getByText(/3 Einsätze · 24 h/)).toBeVisible();
    for (const spur of [FRIDA, FAHRZEUG_KIPPER, MASCHINE_BAGGER]) {
      await expect(page.getByTestId(`planer-geist-${spur}-${FREITAG}`)).toBeAttached();
    }

    if (project === 'mobil') await page.getByTestId('planer-tafel').scrollIntoViewIfNeeded();
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Auswahl').toEqual([]);
    await schuss(page, 'zuweisen', `${project}-hell`);
    if (project === 'desktop') {
      await dunkel(page);
      await auswaehlen(page);
      expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Auswahl dunkel').toEqual([]);
      await schuss(page, 'zuweisen', 'desktop-dunkel');
    }

    // Erst jetzt wird gespeichert — eine Anfrage, drei Ziele.
    const gesendet = zuweisungWarten(page);
    await page.getByTestId('planer-bestaetigen').click();
    expect((await gesendet).postDataJSON()).toEqual({
      von: FREITAG, bis: FREITAG, slot: 'tag', auftrag_id: AUFTRAG_SUED, maschine_id: null, wochentage: [4],
      ziele: [{ mitarbeiter_id: FRIDA }, { ressource_id: FAHRZEUG_KIPPER }, { ressource_id: MASCHINE_BAGGER }],
    });
    expect(stand.zuweisungen).toHaveLength(1);
    await expect(leiste(page).getByText('So wird geplant')).toBeVisible();

    // Zurück in der Woche stehen die drei Einsätze am Freitag.
    await page.getByTestId('planer-horizont-woche').click();
    for (const spur of [FRIDA, FAHRZEUG_KIPPER, MASCHINE_BAGGER]) {
      await expect(zelle(page, spur, FREITAG).getByText('Baustelle Süd')).toBeVisible();
    }
  });

  test('Drag & Drop: Auftrag aus dem Dock auf eine Zelle, Einsatz auf eine andere Ressource', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Maus-Geste');
    await oeffnen(page);

    const erste = zuweisungWarten(page);
    await ziehen(page, page.getByTestId(`planer-auftrag-${AUFTRAG_HALLE}`), zelle(page, FRIDA, '2026-12-09'));
    await expect(page.getByTestId(`planer-geist-${FRIDA}-2026-12-09`)).toBeAttached();
    await expect(leiste(page).getByText(/1 Einsatz · 8 h/)).toBeVisible();
    await page.getByTestId('planer-bestaetigen').click();
    expect((await erste).postDataJSON()).toMatchObject({
      auftrag_id: AUFTRAG_HALLE, von: '2026-12-09', bis: '2026-12-09', wochentage: [2], ziele: [{ mitarbeiter_id: FRIDA }],
    });
    await expect(zelle(page, FRIDA, '2026-12-09').getByText('Werkhalle 2')).toBeVisible();

    const verschieben = page.waitForRequest((r) => r.method() === 'PUT' && /\/planungstafel\/einsaetze\/[^/]+$/.test(r.url()));
    await ziehen(
      page,
      zelle(page, DANA, FREITAG).locator('[data-testid^="planer-einsatz-"]').first(),
      zelle(page, FRIDA, FREITAG),
    );
    await expect(leiste(page).getByText(/→ Frida Wolf/)).toBeVisible();
    await page.getByTestId('planer-bestaetigen').click();
    expect((await verschieben).postDataJSON()).toMatchObject({
      mitarbeiter_id: FRIDA, ressource_id: null, datum: FREITAG, slot: 'tag', auftrag_id: AUFTRAG_HALLE,
    });
    await expect(zelle(page, FRIDA, FREITAG).getByText('Werkhalle 2')).toBeVisible();
    await expect(zelle(page, DANA, FREITAG).locator('[data-testid^="planer-einsatz-"]')).toHaveCount(0);
  });

  test('Vorschau vor dem Speichern: Krankheit hat nichts zu planen, Doppelbelegung sperrt', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Maus-Geste');
    const stand = await oeffnen(page);
    const auftrag = page.getByTestId(`planer-auftrag-${AUFTRAG_NORD}`);
    const schicht = leiste(page).getByLabel('Schicht');

    // Anna ist am 09.12. krank — die Zelle lässt sich wählen, es entsteht aber kein Einsatz.
    await ziehen(page, auftrag, zelle(page, ANNA, '2026-12-09'));
    await expect(leiste(page).getByText('Nichts zu planen')).toBeVisible();
    await expect(leiste(page).getByText('1 Tag wegen Abwesenheit übersprungen')).toBeVisible();
    await expect(page.getByTestId('planer-bestaetigen')).toBeDisabled();
    // Abbrechen ist Abbrechen: die nächste Karte startet mit leerer Auswahl.
    await page.getByRole('button', { name: 'Abbrechen' }).click();
    await expect(leiste(page).getByText('So wird geplant')).toBeVisible();

    // Der Sprinter fährt am 08.12. mittags: auf den Tag gelegt, kommt die nächste freie Schicht.
    const sprinter = zelle(page, FAHRZEUG_SPRINTER, '2026-12-08');
    await ziehen(page, auftrag, sprinter);
    await expect(schicht).toHaveValue('frueh');
    await expect(leiste(page).getByText(/Bereit zum Bestätigen/)).toBeVisible();
    await expect(leiste(page).getByText(/1 Einsatz · 8 h/)).toBeVisible();

    // Direkt auf den bestehenden Einsatz: dieselbe Schicht — Doppelbelegung, mit Icon in der Zelle.
    await ziehen(page, auftrag, sprinter.locator('[data-chip]').first());
    await expect(schicht).toHaveValue('tag');
    await expect(leiste(page).getByText('Nicht möglich — 1 harter Konflikt')).toBeVisible();
    await expect(sprinter.getByLabel('Konflikt: Doppelbelegung — 8.12 (tag)')).toBeAttached();
    await expect(page.getByTestId('planer-bestaetigen')).toBeDisabled();

    await page.getByRole('button', { name: 'Abbrechen' }).click();
    await expect(leiste(page).getByText('So wird geplant')).toBeVisible();
    expect(stand.zuweisungen, 'ohne Bestätigen wird nichts gesendet').toHaveLength(0);
  });

  test('Regression Wave 5B: Dialog-Fokus/Escape, Fehlerbanner-Reset, Auftragsplaner-Kontrast, Woche-kopieren-Guard, Datum-Breite', async ({ page }, testInfo) => {
    const project = testInfo.project.name;
    if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });

    // #76: Board 500 -> Erneut laden mit 200 loescht das Fehlerbanner wieder.
    await setupAuth(page, 'zu');
    await mockApi(page);
    let boardSollScheitern = true;
    await page.route('**/api/v1/planungstafel/board**', (route) => {
      if (boardSollScheitern && route.request().method() === 'GET') {
        return route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Board kaputt (Audit)' }),
        });
      }
      return route.fallback();
    });
    await page.goto('/planer');
    const bannerAlert = page.getByRole('alert').filter({ hasText: 'Board kaputt (Audit)' });
    await expect(bannerAlert).toBeVisible();
    boardSollScheitern = false;
    await bannerAlert.getByRole('button', { name: 'Erneut laden' }).click();
    await zeigeMobileTafel(page);
    await expect(page.getByTestId('planer-tafel').getByText('Anna Schmitt')).toBeVisible();
    await expect(bannerAlert).toHaveCount(0);

    // #87: Datumsfeld mobil nicht auf 136px abgeschnitten.
    const datumBox = await page.getByTestId('planer-datum').boundingBox();
    expect(datumBox?.width ?? 0, 'planer-datum Breite >= 150px').toBeGreaterThanOrEqual(150);

    // #75: Einsatz-Dialog Fokus-Einzug, Scroll-Lock, Tab-Trap, Escape & Fokus-Rueckgabe.
    const chip = zelle(page, ANNA, '2026-12-08').locator('[data-testid^="planer-einsatz-"]').first();
    await freilegen(chip);
    await chip.click();
    const einsatzDlg = page.getByTestId('einsatz-dialog');
    await expect(einsatzDlg).toBeVisible();
    expect(await einsatzDlg.evaluate((el) => el.contains(document.activeElement)), 'Fokus im Einsatz-Dialog').toBe(true);
    expect(await page.evaluate(() => document.body.style.overflow)).toBe('hidden');
    for (let i = 0; i < 6; i += 1) {
      await page.keyboard.press(i === 5 ? 'Shift+Tab' : 'Tab');
      expect(await einsatzDlg.evaluate((el) => el.contains(document.activeElement))).toBe(true);
    }
    await page.keyboard.press('Escape');
    await expect(einsatzDlg).toHaveCount(0);
    await expect(chip).toBeFocused();
    expect(await page.evaluate(() => document.body.style.overflow)).toBe('');

    // #78: Serien- und Phasen-Dialog Fokus-Einzug & sofortiges Escape.
    for (const btnId of ['planer-serie-oeffnen', 'planer-phase-oeffnen'] as const) {
      const opener = page.getByTestId(btnId);
      await opener.click();
      const dlg = page.getByTestId('serien-dialog');
      await expect(dlg).toBeVisible();
      expect(await dlg.evaluate((el) => el.contains(document.activeElement)), `Fokus in ${btnId}`).toBe(true);
      await page.keyboard.press('Escape');
      await expect(dlg).toHaveCount(0);
      await expect(opener).toBeFocused();
    }

    // #79: Woche kopieren mit formwidriger 200-{}-Antwort crasht die Seite nicht, sondern zeigt Inline-Fehler.
    await page.route('**/api/v1/planungstafel/woche-kopieren', (route) => {
      if (route.request().method() === 'OPTIONS') return route.fallback();
      return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
    });
    await page.getByTestId('planer-woche-kopieren-oeffnen').click();
    await page.getByTestId('planer-woche-kopieren-vorschau').click();
    await expect(page.getByTestId('planer-woche-kopieren-fehler')).toBeVisible();
    await expect(page.locator('main')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('planer-woche-kopieren-dialog')).toHaveCount(0);

    // #77: Auftragsplaner Kontrast hell & dunkel.
    await page.getByTestId('planer-mode-auftraege').click();
    await expect(page.getByTestId('auftragsplaner-grid')).toBeVisible();
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Auftragsplaner hell').toEqual([]);
    await schuss(page, 'auftragsplaner', `${project}-hell`);
    await page.getByTestId('planer-mode-board').click();
    await dunkel(page);
    await page.getByTestId('planer-mode-auftraege').click();
    await expect(page.getByTestId('auftragsplaner-grid')).toBeVisible();
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Auftragsplaner dunkel').toEqual([]);
    await schuss(page, 'auftragsplaner', `${project}-dunkel`);
  });
});
