/**
 * E2E- & Visual-Proof-Test für GitHub Issue #127:
 * „Anträge: Genehmigen ohne Rückfrage, keine Angaben zu Resturlaub/Austritt, ISO-Daten“
 *
 * Mock-API: antraege-approval-issue127-fixtures.ts
 */
import { test, expect } from '@playwright/test';
import path from 'node:path';
import { ANTRAG_EXITED_ID, setupAntraegeMocks } from './antraege-approval-issue127-fixtures';

const OUT_DIR = path.join(process.cwd(), 'visual-proof');

test('Issue #127 E2E + Visual Proof: Prüf-Kontext, DE-Datum, Rückfrage-Dialog auf Desktop & Mobil', async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  const { approveCalls } = await setupAntraegeMocks(page);
  await page.goto('/antraege', { waitUntil: 'domcontentloaded' });

  await expect(page.getByRole('heading', { name: /Anträge & Nachbearbeitung/, level: 1 })).toBeVisible({
    timeout: 25_000,
  });

  const isMobile = testInfo.project.name === 'mobil';
  const suffix = isMobile ? 'mobil' : 'desktop';

  // Ein natives Select schneidet lange Einträge auf dem Handy hart ab: dort wählt eine Liste.
  if (isMobile) {
    const list = page.getByTestId('approval-auswahl-liste');
    await expect(list).toBeVisible();
    await expect(list).toContainText('06.07.2026 – 10.07.2026');
    await expect(list).not.toContainText('2026-07-06');
    const clippedRows = await list.evaluate((ul) =>
      Array.from(ul.querySelectorAll('button'))
        .filter((row) => row.scrollWidth > row.clientWidth + 1)
        .map((row) => row.textContent),
    );
    expect(clippedRows).toEqual([]);
  } else {
    const select = page.locator('#approval-select');
    await expect(select).toBeVisible();
    const optionText = await select.locator('option').first().textContent();
    expect(optionText).toContain('06.07.2026 – 10.07.2026');
    expect(optionText).not.toContain('2026-07-06');
  }

  const contextCard = page.getByTestId('approval-context-card');
  await expect(contextCard).toBeVisible();
  await expect(page.getByTestId('approval-employee-status-badge')).toContainText(
    'Ausgeschieden zum 30.06.2026',
  );
  await expect(page.getByTestId('approval-resturlaub-box')).toContainText('3,0 Tage');
  await expect(page.getByTestId('approval-resturlaub-box')).toContainText('-2,0 Tage');
  await expect(page.getByTestId('approval-kollisionen-box')).toContainText('Erika Vertretung');
  await expect(page.getByTestId('approval-kollisionen-box')).toContainText('08.07.2026 – 12.07.2026');
  const warnings = page.getByTestId('approval-context-warnings');
  await expect(warnings).toContainText('Warnhinweise (4)');
  await expect(warnings).toContainText('Antragszeitraum (06.07.2026 – 10.07.2026)');

  // Umfang und Zeitraum beginnen an derselben Kante - kein hängender Einzug unter einem Icon.
  const zeitraumKante = (await page.getByTestId('approval-zeitraum').boundingBox())?.x;
  const umfangKante = (await page.getByTestId('approval-umfang').boundingBox())?.x;
  expect(zeitraumKante).toBeDefined();
  expect(umfangKante).toBeDefined();
  expect(Math.abs(umfangKante! - zeitraumKante!)).toBeLessThanOrEqual(1);

  const overflowX = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflowX).toBeLessThanOrEqual(1);

  // DOM Bounding-Box & Overlap-Check auf der Prüf-Kontext-Karte und den Action-Buttons
  const geomIssues = await page.evaluate(() => {
    const issues: string[] = [];
    const card = document.querySelector('[data-testid="approval-context-card"]');
    if (!card) return ['missing approval-context-card'];
    const cRect = card.getBoundingClientRect();
    if (cRect.width <= 0 || cRect.height <= 0) issues.push('card has zero dimensions');
    const boxes = ['approval-resturlaub-box', 'approval-kollisionen-box']
      .map((id) => document.querySelector(`[data-testid="${id}"]`)?.getBoundingClientRect())
      .filter((r): r is DOMRect => Boolean(r));
    if (boxes.length === 2) {
      const [a, b] = boxes;
      const overlap = !(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top + 1 || b.bottom <= a.top + 1);
      if (overlap) issues.push('resturlaub and kollisionen boxes overlap');
    }
    for (const btn of Array.from(document.querySelectorAll('[data-testid="approval-open-confirm-btn"]'))) {
      const br = btn.getBoundingClientRect();
      if (br.height < 44) issues.push(`button height ${br.height} < 44`);
    }
    return issues;
  });
  expect(geomIssues).toEqual([]);

  if (isMobile) {
    // Liste und Kartenanfang in einem Bild: am Auswahl-Block ausrichten statt an der Karte.
    await page.evaluate(() => {
      document.querySelector('label[for="approval-select"]')?.scrollIntoView({ block: 'start' });
    });
  } else {
    await contextCard.scrollIntoViewIfNeeded();
  }
  await page.screenshot({
    path: path.join(OUT_DIR, `issue127-kontext-${suffix}.png`),
    fullPage: false,
  });

  await page.getByTestId('approval-open-confirm-btn').click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText('Antrag trotz Warnhinweis genehmigen?');
  // Karte und Dialog sprechen dieselben Begriffe und nennen dieselbe Anzahl.
  await expect(dialog).toContainText('Warnhinweise (4)');
  await expect(dialog).toContainText('Team-Kollisionen');
  await expect(dialog).toContainText('Ausgeschieden zum 30.06.2026');
  await expect(dialog).toContainText('06.07.2026 – 10.07.2026');

  // Kein Textlauf im Untertitel bricht um: ohne Schutz stünde das zweite Datum
  // allein hinter dem Gedankenstrich. Ein Lauf kann mehrere Rechtecke je Zeile
  // haben (Schriftwechsel) - gezählt werden verschiedene Oberkanten.
  const umbruchImUntertitel = await dialog.evaluate((element) => {
    const absatz = element.querySelector('p');
    if (!absatz) return true;
    const range = document.createRange();
    return Array.from(absatz.childNodes).some((node) => {
      range.selectNodeContents(node);
      const oberkanten = new Set(
        Array.from(range.getClientRects()).map((rect) => Math.round(rect.top)),
      );
      return oberkanten.size > 1;
    });
  });
  expect(umbruchImUntertitel).toBe(false);

  // Kein Warnsatz endet auf einer Zeile mit nur einem Wort.
  const einzelwoerter = await dialog.evaluate((element) => {
    const range = document.createRange();
    return Array.from(element.querySelectorAll('li')).flatMap((li) => {
      const woerter: Array<{ wort: string; top: number }> = [];
      const walker = document.createTreeWalker(li, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        for (const m of (node.textContent ?? '').matchAll(/\S+/g)) {
          range.setStart(node, m.index);
          range.setEnd(node, m.index + m[0].length);
          const rect = range.getClientRects()[0];
          if (rect) woerter.push({ wort: m[0], top: Math.round(rect.top) });
        }
      }
      const letzteZeile = woerter.at(-1)?.top;
      const darauf = woerter.filter((w) => w.top === letzteZeile).length;
      return darauf === 1 ? [li.textContent ?? ''] : [];
    });
  });
  expect(einzelwoerter).toEqual([]);
  expect(approveCalls).toHaveLength(0);

  await page.screenshot({
    path: path.join(OUT_DIR, `issue127-dialog-${suffix}.png`),
    fullPage: false,
  });

  await dialog.getByRole('button', { name: 'Abbrechen' }).click();
  await expect(dialog).toBeHidden();
  expect(approveCalls).toHaveLength(0);

  await page.getByTestId('approval-open-confirm-btn').click();
  await page.getByRole('dialog').getByRole('button', { name: 'Trotzdem genehmigen' }).click();
  await expect.poll(() => approveCalls.length).toBe(1);
  expect(approveCalls[0]).toBe(ANTRAG_EXITED_ID);

  await expect(page.getByTestId('approval-employee-status-badge')).toContainText('Aktiv');
});
