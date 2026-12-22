/**
 * E2E- & Visual-Proof-Test für GitHub Issue #215:
 * „Vertreter wird nur geprüft, wenn er Mitglied der eigenen Kolonne ist“
 *
 * Mock-API: urlaubskonto-zeitraum-issue120-fixtures.ts. Die Vertreterin dort
 * steht in keiner Kolonne (die Matrix-Antwort bleibt leer); die Regel selbst
 * prüfen die Backend-Tests (tests/integration/test_urlaubskonten_kollision.py).
 */
import { test, expect, type Locator } from '@playwright/test';
import path from 'node:path';
import { setupUrlaubskontoMocks } from './urlaubskonto-zeitraum-issue120-fixtures';

const OUT_DIR = path.join(process.cwd(), 'visual-proof');
// Beschrieb die Gegenrichtung (ich bin Vertreter) – die Prüfung leistet das nicht.
const ALTER_HILFETEXT = 'wenn Sie als Vertreter eingetragen sind';

/** Text und Kinder bleiben im Kasten und im sichtbaren Bereich, nichts ist abgeschnitten. */
function maengel(bereich: Locator) {
  return bereich.evaluate((kasten) => {
    const funde: string[] = [];
    const rahmen = kasten.getBoundingClientRect();
    const text = (el: Element) => (el.textContent ?? '').trim().slice(0, 40);
    for (const el of [kasten, ...Array.from(kasten.querySelectorAll('span, li, p, ol'))]) {
      const rect = el.getBoundingClientRect();
      if (rect.width === 0) continue;
      if (el.scrollWidth > el.clientWidth + 1) funde.push(`läuft seitlich über: ${text(el)}`);
      if (rect.left < rahmen.left - 1 || rect.right > rahmen.right + 1) {
        funde.push(`ragt aus dem Kasten: ${text(el)}`);
      }
      if (rect.left < 0 || rect.right > window.innerWidth) {
        funde.push(`außerhalb des sichtbaren Bereichs: ${text(el)}`);
      }
    }
    return funde;
  });
}

test('Issue #215 E2E + Visual Proof: Vertreter außerhalb der Kolonne in der Prüfung, auf Desktop & Mobil', async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  const { kollisionCalls } = await setupUrlaubskontoMocks(page);
  await page.goto('/urlaubskonto', { waitUntil: 'domcontentloaded' });

  const suffix = testInfo.project.name === 'mobil' ? 'mobil' : 'desktop';
  const sektion = page.getByRole('region', {
    name: 'Wunschzeitraum gegen eigene Kolonne & Vertreter prüfen',
  });
  const pruefen = sektion.getByRole('button', { name: /Zeitraum prüfen/ });
  await expect(pruefen).toBeVisible({ timeout: 25_000 });

  // Der Ablauf aus dem Ticket: Zeitraum prüfen – die Vertreterin aus dem Urlaubskonto
  // fehlte früher, weil sie in keiner Kolonne des Antragstellers steht.
  await sektion.getByLabel('Von').fill('2026-12-14');
  await sektion.getByLabel('Bis').fill('2026-12-18');
  await pruefen.click();

  const eintraege = sektion.getByRole('list').getByRole('listitem');
  await expect(eintraege).toHaveCount(2);
  // Die Vertreterin steht zuerst, obwohl ihr Urlaub später beginnt.
  await expect(eintraege.nth(0)).toContainText('Erika Beispiel');
  await expect(eintraege.nth(0)).toContainText('Ihr Vertreter');
  await expect(eintraege.nth(1)).toContainText('Lukas Kolonne');
  await expect(eintraege.nth(1)).not.toContainText('Ihr Vertreter');
  await expect(sektion).toContainText('ob Kolonnenkollegen oder Ihr Vertreter abwesend sind');
  expect(kollisionCalls).toEqual([{ von: '2026-12-14', bis: '2026-12-18' }]);

  expect(await maengel(sektion)).toEqual([]);
  const ueberlaufUrlaubskonto = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(ueberlaufUrlaubskonto).toBeLessThanOrEqual(1);
  await sektion.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue215-vertreter-pruefung-${suffix}.png`),
    fullPage: false,
  });

  // Die Hilfe beschreibt diese Richtung und nennt die Unabhängigkeit von der Kolonne.
  await page.goto('/hilfe', { waitUntil: 'domcontentloaded' });
  await page.getByRole('searchbox', { name: 'Hilfe durchsuchen' }).fill('Urlaubskonto');
  const module = page.locator('section[aria-labelledby="module-heading"]');
  const karte = module.locator(':scope > div > *').filter({ hasText: 'Vor dem Beantragen' });
  await expect(karte).toHaveCount(1);
  await expect(karte).toContainText('auch wenn sie nicht in Ihrer Kolonne steht');
  await expect(karte).toContainText('„Ihr Vertreter“ und steht zuerst');
  await expect(karte).not.toContainText(ALTER_HILFETEXT);

  expect(await maengel(karte)).toEqual([]);
  const ueberlaufHilfe = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(ueberlaufHilfe).toBeLessThanOrEqual(1);
  await karte.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue215-hilfetext-${suffix}.png`),
    fullPage: false,
  });
});
