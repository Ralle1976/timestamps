/**
 * Visual Proof & E2E für #95 (qa-key:auftragsbuchung:notiz-editor-oeffnet-auf-intern):
 * „Notiz“ im Aktiv-Banner öffnet den Editor auf der Ebene, auf der die Buchung
 * eine Notiz hat, und legt diesen Text vor. Vorher öffnete er immer auf
 * „Intern (Standard)“ mit leerem Feld — eine Korrektur an der Kundennotiz
 * landete als interne Notiz daneben und erreichte das Kunden-PDF nie.
 *
 * Profile: Desktop 1440x900 und Pixel 7. Screenshots nach
 * visual-proof/fix-95-notiz-editor/.
 */
import path from 'node:path';
import { devices, expect, test, type Page } from '@playwright/test';
import {
  KUNDENNOTIZ,
  PANEL,
  einloggen,
  installApi,
  laufendeBuchung,
  neuerZustand,
  type Zustand,
} from './fixtures/notizEditorKundenrelevant';

const SHOT_DIR = path.join(process.cwd(), 'visual-proof', 'fix-95-notiz-editor');
const KUNDEN = 'Kundenrelevant';
const INTERN = 'Intern (Standard)';
const KORRIGIERT = `${KUNDENNOTIZ} – fertig`;

const umschalter = (page: Page, label: string) =>
  page.getByRole('button', { name: label, exact: true });
const feld = (page: Page) =>
  page.getByPlaceholder(/Kundenrelevante Leistungsbeschreibung|Interne Notiz \(nicht im Kunden-PDF\)/);
const speichern = (page: Page) =>
  page.getByRole('button', { name: 'Speichern', exact: true });

async function dashboardOeffnen(page: Page, z: Zustand, modus: 'light' | 'dark' = 'light') {
  await installApi(page, z);
  await einloggen(page, z, modus);
  await page.goto('/dashboard');
  // Mit laufender Buchung zeigt das Panel den Banner statt des Startformulars.
  await expect(page.locator(PANEL)).toBeVisible();
}

/** Start einer Auftragsbuchung über das Formular, `sichtbarkeit` = gewählte Ebene der Notiz. */
async function buchungStarten(
  page: Page,
  auftrag: RegExp,
  sichtbarkeit: typeof KUNDEN | typeof INTERN,
  notiz: string,
) {
  await page.getByTestId('m1-notiz-sichtbarkeit').getByRole('button', { name: sichtbarkeit }).click();
  await page.locator('#buchung-notiz').fill(notiz);
  await page.getByRole('button', { name: auftrag }).click();
  await expect(page.locator(PANEL)).toContainText('Offen seit');
}

/** Der Editor darf das Layout nicht brechen: alle Bedienelemente im Viewport, keine Überlappung. */
async function pruefeEditorGeometrie(page: Page) {
  const viewport = page.viewportSize();
  if (!viewport) throw new Error('Viewport unbekannt');
  await feld(page).scrollIntoViewIfNeeded();
  const ziele = [umschalter(page, INTERN), umschalter(page, KUNDEN), feld(page), speichern(page)];
  const boxen: Array<{ x: number; y: number; width: number; height: number } | null> = [];
  for (const ziel of ziele) boxen.push(await ziel.boundingBox());
  const leiste = await page.getByTestId('mobile-bottom-nav').boundingBox();
  if (leiste) boxen.push(leiste);

  boxen.forEach((box, i) => {
    if (!box) throw new Error(`Element ${i} hat keine BoundingBox`);
    if (i < ziele.length) {
      expect(box.x, `Bedienelement ${i} links im Viewport`).toBeGreaterThanOrEqual(0);
      expect(box.y, `Bedienelement ${i} oben im Viewport`).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width, `Bedienelement ${i} rechts im Viewport`).toBeLessThanOrEqual(
        viewport.width + 1,
      );
      expect(box.y + box.height, `Bedienelement ${i} unten im Viewport`).toBeLessThanOrEqual(
        viewport.height + 1,
      );
    }
  });
  for (let i = 0; i < boxen.length; i++) {
    for (let j = i + 1; j < boxen.length; j++) {
      const a = boxen[i];
      const b = boxen[j];
      if (!a || !b) continue;
      const ix = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x);
      const iy = Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y);
      expect(
        ix > 1 && iy > 1,
        `Bedienelemente ${i} und ${j} überlappen sich (${ix.toFixed(0)}x${iy.toFixed(0)}px)`,
      ).toBe(false);
    }
  }
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, 'Horizontaler Überlauf').toBeLessThanOrEqual(2);
}

test.describe('Notiz-Korrektur an der laufenden Buchung (#95)', () => {
  test('Kundennotiz: Editor öffnet auf „Kundenrelevant“ mit dem Kundentext, die Korrektur erreicht nur das Kundenfeld', async ({
    page,
  }, testInfo) => {
    const z = neuerZustand();
    await dashboardOeffnen(page, z);

    await buchungStarten(page, /Baustelle Nord/, KUNDEN, KUNDENNOTIZ);
    await expect(page.locator(PANEL)).toContainText(`Kunde: ${KUNDENNOTIZ}`);
    expect(z.startPayloads).toHaveLength(1);
    expect(z.startPayloads[0]).toMatchObject({
      sichtbarkeit: 'kundenrelevant',
      kunden_leistungsbeschreibung: KUNDENNOTIZ,
    });
    expect(z.startPayloads[0]).not.toHaveProperty('intern_notiz');

    // Der Repro-Schritt aus dem Issue: „Notiz“ tippen.
    await page.getByRole('button', { name: 'Notiz', exact: true }).click();
    await expect(feld(page)).toBeVisible();
    await expect(umschalter(page, KUNDEN)).toHaveAttribute('aria-pressed', 'true');
    await expect(umschalter(page, INTERN)).toHaveAttribute('aria-pressed', 'false');
    await expect(feld(page)).toHaveValue(KUNDENNOTIZ);
    await expect(feld(page)).toHaveAttribute('placeholder', /Kundenrelevante/);
    await expect(speichern(page)).toBeEnabled();

    await pruefeEditorGeometrie(page);
    await page.screenshot({
      path: path.join(SHOT_DIR, `notiz-editor-offen-${testInfo.project.name}-light.png`),
      scale: 'css',
    });

    // Ohne Umschalten korrigieren: das Kundenfeld wird ersetzt, kein intern_notiz daneben.
    await feld(page).fill(KORRIGIERT);
    await speichern(page).click();
    await expect(feld(page)).toBeHidden();
    expect(z.patchPayloads).toEqual([{ kunden_leistungsbeschreibung: KORRIGIERT }]);
    await expect(page.locator(PANEL)).toContainText(`Kunde: ${KORRIGIERT}`);
    await expect(page.locator(PANEL)).not.toContainText('Intern:');

    // Erneut öffnen: weiterhin Kundenrelevant, jetzt mit dem korrigierten Text.
    await page.getByRole('button', { name: 'Notiz', exact: true }).click();
    await expect(umschalter(page, KUNDEN)).toHaveAttribute('aria-pressed', 'true');
    await expect(feld(page)).toHaveValue(KORRIGIERT);
    expect(z.patchPayloads).toHaveLength(1);

    expect(z.seitenfehler, 'Nicht abgefangene Seitenfehler').toEqual([]);
  });

  test('Nach einem Buchungswechsel gehört der Editor zur neuen Buchung, nicht zum letzten Stand', async ({
    page,
  }) => {
    const z = neuerZustand();
    await dashboardOeffnen(page, z);

    await buchungStarten(page, /Baustelle Nord/, KUNDEN, KUNDENNOTIZ);
    await page.getByRole('button', { name: 'Notiz', exact: true }).click();
    await expect(umschalter(page, KUNDEN)).toHaveAttribute('aria-pressed', 'true');
    await expect(feld(page)).toHaveValue(KUNDENNOTIZ);
    // An beiden Ebenen umgeschaltet — der Editor darf sich diesen Stand für spätere Buchungen nicht merken.
    await umschalter(page, INTERN).click();
    await umschalter(page, KUNDEN).click();
    await expect(feld(page)).toHaveValue(KUNDENNOTIZ);

    // Wechsel bei offenem Editor: die neue Buchung startet ohne Notiz.
    await page.getByRole('button', { name: /Wartung Klinikum/ }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Wechseln' }).click();
    await expect(page.locator(PANEL)).toContainText('Wartung Klinikum');
    await expect(page.locator(PANEL)).not.toContainText('Kunde:');
    expect(z.wechselPayloads).toHaveLength(1);

    await expect(feld(page)).toBeVisible();
    await expect(umschalter(page, INTERN)).toHaveAttribute('aria-pressed', 'true');
    await expect(umschalter(page, KUNDEN)).toHaveAttribute('aria-pressed', 'false');
    await expect(feld(page)).toHaveValue('');
    await expect(speichern(page)).toBeDisabled();

    // Eine interne Notiz der neuen Buchung geht an das interne Feld, nie ins Kunden-PDF.
    await feld(page).fill('Vor Ort mit Polier abgestimmt');
    await speichern(page).click();
    await expect(feld(page)).toBeHidden();
    expect(z.patchPayloads).toEqual([{ intern_notiz: 'Vor Ort mit Polier abgestimmt' }]);
    await expect(page.locator(PANEL)).toContainText('Intern: Vor Ort mit Polier abgestimmt');
    await expect(page.locator(PANEL)).not.toContainText('Kunde:');

    expect(z.seitenfehler, 'Nicht abgefangene Seitenfehler').toEqual([]);
  });

  test('Gescheitertes Speichern zeigt die Servermeldung und hält den Entwurf offen', async ({ page }) => {
    const z = neuerZustand();
    await dashboardOeffnen(page, z);

    await buchungStarten(page, /Baustelle Nord/, KUNDEN, KUNDENNOTIZ);
    await page.getByRole('button', { name: 'Notiz', exact: true }).click();
    await expect(feld(page)).toHaveValue(KUNDENNOTIZ);
    await feld(page).fill(KORRIGIERT);

    // GoBD-Sperre: der Server lehnt die Korrektur mit Begründung ab.
    z.patchStatus = 409;
    z.patchDetail = 'Notiz gesperrt: Der Zeitraum ist bereits festgehalten.';
    await speichern(page).click();
    await expect(
      page.getByRole('status').filter({ hasText: 'Notiz gesperrt: Der Zeitraum ist bereits festgehalten.' }),
    ).toBeVisible();
    await expect(feld(page)).toHaveValue(KORRIGIERT);
    await expect(umschalter(page, KUNDEN)).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator(PANEL)).toContainText(`Kunde: ${KUNDENNOTIZ}`);
    expect(z.patchPayloads).toHaveLength(1);

    // Der wiederholte Versuch schließt den Editor wie gewohnt.
    z.patchStatus = 200;
    z.patchDetail = null;
    await speichern(page).click();
    await expect(feld(page)).toBeHidden();
    expect(z.patchPayloads).toHaveLength(2);
    await expect(page.locator(PANEL)).toContainText(`Kunde: ${KORRIGIERT}`);

    expect(z.seitenfehler, 'Nicht abgefangene Seitenfehler').toEqual([]);
  });

  test('Screenshots: offener Notiz-Editor auf Desktop & Smartphone, Hell & Dunkel', async ({
    browser,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Steuert eigene Viewports');
    const profile = [
      { name: 'desktop', context: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 } },
      { name: 'mobil', context: { ...devices['Pixel 7'] } },
    ] as const;
    const modi = ['light', 'dark'] as const;

    for (const profil of profile) {
      for (const modus of modi) {
        const context = await browser.newContext({
          ...profil.context,
          serviceWorkers: 'block',
          colorScheme: modus,
        });
        const page = await context.newPage();
        const z = neuerZustand();
        z.aktiv = [laufendeBuchung('Baustelle Nord', { kunden_leistungsbeschreibung: KUNDENNOTIZ })];
        await dashboardOeffnen(page, z, modus);

        await page.getByRole('button', { name: 'Notiz', exact: true }).click();
        await expect(feld(page)).toHaveValue(KUNDENNOTIZ);
        await expect(umschalter(page, KUNDEN)).toHaveAttribute('aria-pressed', 'true');
        await pruefeEditorGeometrie(page);
        await page.screenshot({
          path: path.join(SHOT_DIR, `notiz-editor-offen-${profil.name}-${modus}.png`),
          scale: 'css',
        });
        expect(z.seitenfehler).toEqual([]);
        await context.close();
      }
    }
  });
});
