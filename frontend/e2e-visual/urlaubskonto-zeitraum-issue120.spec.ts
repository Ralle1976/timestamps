/**
 * E2E- & Visual-Proof-Test für GitHub Issue #120:
 * „Umgekehrter Zeitraum (bis vor von) in der Kollisionsprüfung ergibt grünes
 * ‚Keine Kollisionen‘“
 *
 * Mock-API: urlaubskonto-zeitraum-issue120-fixtures.ts
 */
import { test, expect, type Locator } from '@playwright/test';
import path from 'node:path';
import { setupUrlaubskontoMocks } from './urlaubskonto-zeitraum-issue120-fixtures';

const OUT_DIR = path.join(process.cwd(), 'visual-proof');
const ENTWARNUNG = 'Keine Kollisionen im gewählten Zeitraum.';
const UMGEKEHRT = 'Das Von-Datum liegt nach dem Bis-Datum.';

/** Meldung und Eingaben der Kollisionsprüfung: alles im Kasten, nichts abgeschnitten. */
function messungen(sektion: Locator) {
  return sektion.evaluate((bereich) => {
    const maengel: string[] = [];
    const rahmen = bereich.getBoundingClientRect();
    const eingaben = Array.from(bereich.querySelectorAll('input[type="date"]'));
    const eingabenUnten = Math.max(...eingaben.map((el) => el.getBoundingClientRect().bottom));
    if (bereich.scrollWidth > bereich.clientWidth + 1) maengel.push('Kasten läuft seitlich über');

    const meldung = bereich.querySelector('[role="alert"]');
    if (!meldung) return { maengel: [...maengel, 'keine Meldung im Kasten'] };
    const rect = meldung.getBoundingClientRect();
    if (rect.left < rahmen.left - 1 || rect.right > rahmen.right + 1) {
      maengel.push('Meldung ragt aus dem Kasten');
    }
    if (rect.top < eingabenUnten - 1) maengel.push('Meldung überdeckt die Eingaben');
    if (rect.left < 0 || rect.right > window.innerWidth) {
      maengel.push('Meldung außerhalb des sichtbaren Bereichs');
    }
    if (meldung.scrollWidth > meldung.clientWidth + 1) maengel.push('Meldung ist abgeschnitten');

    // Letzte Zeile der Meldung mit nur einem Wort: hängender Einzelwoerter.
    const text = Array.from(meldung.querySelectorAll('div')).find(
      (el) => el.children.length === 0 && (el.textContent ?? '').trim() !== '',
    );
    const worte: Array<{ wort: string; top: number }> = [];
    if (text) {
      const range = document.createRange();
      const walker = document.createTreeWalker(text, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        for (const m of (node.textContent ?? '').matchAll(/\S+/g)) {
          range.setStart(node, m.index);
          range.setEnd(node, m.index + m[0].length);
          const wortRect = range.getClientRects()[0];
          if (wortRect) worte.push({ wort: m[0], top: Math.round(wortRect.top) });
        }
      }
    }
    const letzteZeile = worte.at(-1)?.top;
    if (worte.filter((w) => w.top === letzteZeile).length === 1) {
      maengel.push(`letzte Zeile nur ein Wort: ${worte.at(-1)?.wort}`);
    }
    return { maengel };
  });
}

test('Issue #120 E2E + Visual Proof: umgekehrter Zeitraum ohne Entwarnung, auf Desktop & Mobil', async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  const { kollisionCalls, server } = await setupUrlaubskontoMocks(page);
  await page.goto('/urlaubskonto', { waitUntil: 'domcontentloaded' });

  const suffix = testInfo.project.name === 'mobil' ? 'mobil' : 'desktop';
  const sektion = page.getByRole('region', {
    name: 'Wunschzeitraum gegen eigene Kolonne & Vertreter prüfen',
  });
  const von = sektion.getByLabel('Von');
  const bis = sektion.getByLabel('Bis');
  const pruefen = sektion.getByRole('button', { name: /Zeitraum prüfen/ });
  const meldung = sektion.getByRole('alert');
  const entwarnung = sektion.getByText(ENTWARNUNG);
  await expect(pruefen).toBeVisible({ timeout: 25_000 });
  await expect(meldung).toHaveCount(0);

  // Nachstellen des Fehlers aus dem Ticket: Bis liegt vor Von.
  await von.fill('2026-12-22');
  await bis.fill('2026-12-14');
  await expect(meldung).toHaveText(UMGEKEHRT);
  await expect(entwarnung).toHaveCount(0);
  await expect(von).toHaveAttribute('aria-invalid', 'true');
  await expect(bis).toHaveAttribute('aria-invalid', 'true');

  const { maengel } = await messungen(sektion);
  expect(maengel).toEqual([]);
  const seitenUeberlauf = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(seitenUeberlauf).toBeLessThanOrEqual(1);

  // Die Fokusmarca des zuletzt ausgefüllten Feldes gehört nicht ins Beweisbild.
  await bis.blur();
  await sektion.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue120-umgekehrt-zeitraum-${suffix}.png`),
    fullPage: false,
  });

  // Prüfen schickt den ungültigen Zeitraum nicht los; der Hinweis bleibt.
  await pruefen.click();
  await expect(meldung).toHaveText(UMGEKEHRT);
  await expect(entwarnung).toHaveCount(0);

  // Leere Eingaben: derselbe Kasten, weiterhin kein Request.
  await von.fill('');
  await bis.fill('');
  await pruefen.click();
  await expect(meldung).toHaveText('Von- und Bis-Datum angeben.');
  expect(kollisionCalls).toEqual([]);

  // Gültiger Zeitraum: der Hinweis weicht, die Kollisionen kommen.
  const liste = sektion.getByRole('list');
  await von.fill('2026-12-14');
  await bis.fill('2026-12-18');
  await expect(meldung).toHaveCount(0);
  await pruefen.click();
  await expect(liste).toContainText('Erika Beispiel');
  await expect(liste).toContainText('Ihr Vertreter');
  await expect(liste).toContainText('Lukas Kolonne');
  await expect(entwarnung).toHaveCount(0);
  await expect(von).toHaveAttribute('aria-invalid', 'false');

  await sektion.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({ path: path.join(OUT_DIR, `issue120-kollisionen-${suffix}.png`), fullPage: false });

  // Das Ergebnis gehört zum geprüften Zeitraum: andere Eingabe, kein altes Ergebnis.
  await bis.fill('2026-12-20');
  await expect(liste).toHaveCount(0);
  await bis.fill('2026-12-18');
  await expect(liste).toContainText('Erika Beispiel');

  // Ein einzelner Tag ist ein gültiger Zeitraum.
  await von.fill('2026-12-17');
  await bis.fill('2026-12-17');
  await pruefen.click();
  await expect(liste).toContainText('Erika Beispiel');
  await expect(liste).not.toContainText('Lukas Kolonne');

  // Zeitraum ohne Kollision: erst jetzt steht die Entwarnung.
  await von.fill('2026-12-01');
  await bis.fill('2026-12-10');
  await pruefen.click();
  await expect(entwarnung).toBeVisible();
  await expect(liste).toHaveCount(0);

  // Lehnt der Server ab, steht der Grund im Kasten und die Entwarnung ist weg.
  server.abweisung = { status: 400, detail: 'Kollisionsprüfung derzeit nicht möglich' };
  await pruefen.click();
  await expect(meldung).toHaveText('Kollisionsprüfung derzeit nicht möglich');
  await expect(entwarnung).toHaveCount(0);
  await pruefen.click();
  await expect(meldung).toHaveCount(0);
  await expect(entwarnung).toBeVisible();

  // Überholte Antwort: die erste Prüfung bleibt unterwegs und scheitert später, die zweite
  // auf denselben Zeitraum hat schon Entwarnung gebracht. Der späte Fehler darf sie nicht kippen.
  server.abweisung = { status: 400, detail: 'Kollisionsprüfung derzeit nicht möglich' };
  server.halten = true;
  const angekommen = kollisionCalls.length;
  await pruefen.click();
  await expect.poll(() => kollisionCalls.length).toBe(angekommen + 1);
  await pruefen.click();
  await expect(entwarnung).toBeVisible();
  const spaet = page.waitForResponse(
    (r) => r.url().includes('/urlaubskonten/kollisionen') && r.status() === 400,
  );
  server.freigeben();
  // Erst wenn die überholte Antwort vollständig da ist und neu gezeichnet wurde, steht der
  // Fehler im Kasten – ohne Folgen-Zähler.
  await (await spaet).finished();
  await page.evaluate(
    () =>
      new Promise<void>((weiter) =>
        requestAnimationFrame(() => requestAnimationFrame(() => weiter())),
      ),
  );
  await expect(meldung).toHaveCount(0);
  await expect(entwarnung).toBeVisible();

  // Der umgekehrte und der leere Zeitraum ging nie los; alles andere in dieser Reihenfolge.
  expect(kollisionCalls).toEqual([
    { von: '2026-12-14', bis: '2026-12-18' },
    { von: '2026-12-17', bis: '2026-12-17' },
    // ohne Kollision, vom Server abgelehnt, wiederholt
    { von: '2026-12-01', bis: '2026-12-10' },
    { von: '2026-12-01', bis: '2026-12-10' },
    { von: '2026-12-01', bis: '2026-12-10' },
    // angehalten und spät abgelehnt, davor schon bestätigt
    { von: '2026-12-01', bis: '2026-12-10' },
    { von: '2026-12-01', bis: '2026-12-10' },
  ]);
});
