/**
 * E2E- & Visual-Proof-Test für GitHub Issue #217:
 * „Antrag für bereits genehmigte Tage wird ohne Hinweis angenommen und genehmigt
 * (Doppelbuchung im Urlaubskonto)“
 *
 * Mock-API: antraege-ueberlappung-issue217-fixtures.ts
 */
import { test, expect } from '@playwright/test';
import path from 'node:path';
import {
  ANTRAG_DOPPEL_ID,
  ANTRAG_FREI_ID,
  ANTRAG_NEU_ID,
  setupAntraegeMocks,
} from './antraege-ueberlappung-issue217-fixtures';

const OUT_DIR = path.join(process.cwd(), 'visual-proof');

test('Issue #217 E2E + Visual Proof: doppelte Tage werden bei Anlage und Genehmigung abgelehnt', async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  const { approveCalls, createCalls, gehalten, halteKontext, gibKontextFrei } =
    await setupAntraegeMocks(page);
  halteKontext();
  await page.goto('/antraege', { waitUntil: 'domcontentloaded' });

  await expect(page.getByRole('heading', { name: /Anträge & Nachbearbeitung/, level: 1 })).toBeVisible({
    timeout: 25_000,
  });

  const isMobile = testInfo.project.name === 'mobil';
  const suffix = isMobile ? 'mobil' : 'desktop';
  const genehmigen = page.getByTestId('approval-open-confirm-btn');

  // 0. Solange der Prüf-Kontext lädt, kennt das Panel das Urteil des Servers noch nicht:
  //    Genehmigen bleibt lahm, statt den Stand des vorigen Antrags zu zeigen.
  await gehalten;
  await expect(genehmigen).toBeDisabled();
  gibKontextFrei();

  // Toasts der bisherigen Schritte überlagern auf dem Handy die halbe Karte: der Proof
  // zeigt den bleibenden Zustand, nachdem sie abgeklungen sind.
  const toastsWeg = async () => {
    for (const text of [
      'Antrag wurde eingereicht',
      'Anlegen fehlgeschlagen',
      'Genehmigen fehlgeschlagen',
      'Antrag (Urlaub (U)) abgelehnt',
    ]) {
      await expect(page.getByText(text)).toHaveCount(0, { timeout: 20_000 });
    }
  };

  // 1. Antragsteller: Anlage auf die bereits gebuchte Woche -> 409, der Grund steht im Formular.
  const einreichen = page.getByRole('button', { name: 'Antrag einreichen', exact: true });
  await page.fill('#antrag-von', '2026-07-06');
  await page.fill('#antrag-bis', '2026-07-10');
  await einreichen.click();

  const anlageHinweis = page.getByRole('alert').filter({ hasText: 'Ein Tag kann nicht doppelt abwesend sein' });
  await expect(anlageHinweis).toBeVisible();
  await expect(anlageHinweis).toContainText('Zeitraum überschneidet sich mit bereits genehmigter Abwesenheit');
  await expect(anlageHinweis).toContainText('06.07.2026 – 10.07.2026');
  await expect(anlageHinweis).not.toContainText('2026-07-06');
  expect(
    await anlageHinweis.evaluate((el) => el.scrollWidth - el.clientWidth),
  ).toBeLessThanOrEqual(1);
  expect(createCalls).toEqual([{ von_datum: '2026-07-06', bis_datum: '2026-07-10', status: 409 }]);

  await toastsWeg();
  await anlageHinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue217-anlage-409-${suffix}.png`),
    fullPage: false,
  });

  // Andere Tage -> dieselbe Anlage geht durch; der Hinweis verschwindet.
  await page.fill('#antrag-von', '2026-07-13');
  await page.fill('#antrag-bis', '2026-07-17');
  await einreichen.click();
  await expect(page.getByTestId(`antrag-card-${ANTRAG_NEU_ID}`)).toBeVisible();
  await expect(anlageHinweis).toBeHidden();
  expect(createCalls[1]).toEqual({ von_datum: '2026-07-13', bis_datum: '2026-07-17', status: 201 });

  // 2. Genehmiger: der Altdaten-Doppelantrag steht vorn und ist gesperrt.
  const hinweis = page.getByTestId('approval-gesperrt-hinweis');
  await expect(hinweis).toBeVisible();
  await expect(hinweis).toHaveAttribute('role', 'alert');
  // Die Beschreibung des Knopfs muss auflösen: Der Alarm selbst trägt die id.
  await expect(hinweis).toHaveAttribute('id', 'approval-gesperrt-hinweis');
  await expect(page.locator('#approval-gesperrt-hinweis')).toHaveCount(1);
  await expect(hinweis).toContainText('Genehmigung nicht möglich');
  await expect(hinweis).toContainText('06.07.2026 – 10.07.2026');
  const warnungen = page.getByTestId('approval-context-warnings');
  await expect(warnungen).toHaveAttribute('role', 'alert');
  await expect(warnungen).toContainText('Warnhinweise (1)');
  await expect(warnungen).toContainText('Eine Genehmigung ist nicht möglich.');

  await expect(genehmigen).toBeDisabled();
  await expect(genehmigen).toHaveAttribute('aria-describedby', 'approval-gesperrt-hinweis');

  await hinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));

  // DOM-Boxen, Overlap und Treffer an der Mitte: nichts verdeckt Hinweis oder Buttons.
  const geomIssues = await page.evaluate(() => {
    const issues: string[] = [];
    const hinweis = document.querySelector('[data-testid="approval-gesperrt-hinweis"]');
    const buttons = Array.from(
      document.querySelectorAll<HTMLButtonElement>('[data-testid="approval-open-confirm-btn"]'),
    );
    if (!hinweis || buttons.length !== 1) return ['missing hint or approve button'];
    const [button] = buttons;
    const hRect = hinweis.getBoundingClientRect();
    const bRect = button.getBoundingClientRect();
    if (hRect.width <= 0 || hRect.height <= 0) issues.push('hint has zero dimensions');
    if (hinweis.scrollWidth > hinweis.clientWidth + 1) issues.push('hint overflows horizontally');
    if (bRect.height < 44) issues.push(`button height ${bRect.height} < 44`);
    const ueberlappt = !(hRect.bottom <= bRect.top + 1 || bRect.bottom <= hRect.top + 1);
    if (ueberlappt) issues.push('hint and button row overlap');
    if (bRect.top < hRect.top) issues.push('button row sits above its explanation');

    const trifft = (x: number, y: number, ziel: Element) => ziel.contains(document.elementFromPoint(x, y));
    if (!trifft(hRect.left + hRect.width / 2, hRect.top + hRect.height / 2, hinweis)) {
      issues.push('hint centre is covered');
    }
    if (!trifft(bRect.left + bRect.width / 2, bRect.top + bRect.height / 2, button)) {
      issues.push('approve button centre is covered');
    }
    return issues;
  });
  expect(geomIssues).toEqual([]);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
  ).toBeLessThanOrEqual(1);

  // Kein Warnsatz endet auf einer Zeile mit nur einem Wort.
  const einzelwoerter = await hinweis.evaluate((element) => {
    const range = document.createRange();
    const woerter: Array<{ top: number }> = [];
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      for (const m of (node.textContent ?? '').matchAll(/\S+/g)) {
        range.setStart(node, m.index);
        range.setEnd(node, m.index + m[0].length);
        const rect = range.getClientRects()[0];
        if (rect) woerter.push({ top: Math.round(rect.top) });
      }
    }
    const letzteZeile = woerter.at(-1)?.top;
    return woerter.filter((w) => w.top === letzteZeile).length === 1;
  });
  expect(einzelwoerter).toBe(false);

  await toastsWeg();
  await hinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue217-gesperrt-${suffix}.png`),
    fullPage: false,
  });

  // Ein echter Klick auf den deaktivierten Button tut nichts: kein Dialog, kein API-Aufruf.
  const klick = await genehmigen.boundingBox();
  expect(klick).not.toBeNull();
  await page.mouse.click(klick!.x + klick!.width / 2, klick!.y + klick!.height / 2);
  await page.waitForTimeout(400);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Trotzdem genehmigen' })).toHaveCount(0);
  expect(approveCalls).toEqual([]);

  // Der Schnellweg aus der Liste "Meine Anträge" bleibt klickbar: der Server lehnt dort ab,
  // der Grund steht im Alarm der Liste und der Antrag bleibt offen.
  const doppelkarte = page.getByTestId(`antrag-card-${ANTRAG_DOPPEL_ID}`);
  await doppelkarte.getByRole('button', { name: 'Genehmigen', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Ja, genehmigen' }).click();
  const listenHinweis = page
    .getByRole('alert')
    .filter({ hasText: 'Eine Genehmigung ist nicht möglich.' })
    .and(page.locator(':not([data-testid="approval-context-warnings"])'));
  await expect(listenHinweis).toBeVisible();
  await expect(listenHinweis).toContainText('Antrag überschneidet sich mit bereits genehmigter Abwesenheit');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(doppelkarte).toContainText('Offen');
  expect(approveCalls).toEqual([{ id: ANTRAG_DOPPEL_ID, status: 'genehmigt', refused: true }]);

  // 3. Ablehnen ist der Ausweg; danach ist der nächste Antrag frei genehmigbar.
  const buttonReihe = page.locator('div:has(> [data-testid="approval-open-confirm-btn"])');
  await page.fill('#approval-grund', 'Doppelt zu bereits genehmigtem Urlaub');
  await buttonReihe.getByRole('button', { name: 'Ablehnen', exact: true }).click();
  await expect(hinweis).toHaveCount(0);
  await expect(page.getByTestId('approval-context-card')).toContainText('Lukas Aktiv');
  await expect(warnungen).toHaveCount(0);
  expect(approveCalls).toEqual([
    { id: ANTRAG_DOPPEL_ID, status: 'genehmigt', refused: true },
    { id: ANTRAG_DOPPEL_ID, status: 'abgelehnt' },
  ]);

  await expect(genehmigen).toBeEnabled();
  await toastsWeg();
  await genehmigen.scrollIntoViewIfNeeded();
  await page.screenshot({
    path: path.join(OUT_DIR, `issue217-frei-${suffix}.png`),
    fullPage: false,
  });

  await genehmigen.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText('Antrag endgültig genehmigen?');
  await dialog.getByRole('button', { name: 'Ja, genehmigen' }).click();
  await expect.poll(() => approveCalls.length).toBe(3);
  expect(approveCalls[2]).toEqual({ id: ANTRAG_FREI_ID, status: 'genehmigt' });
});
