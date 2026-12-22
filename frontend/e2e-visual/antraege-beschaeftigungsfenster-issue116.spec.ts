/**
 * E2E- & Visual-Proof-Test für GitHub Issue #116:
 * „Urlaubsanträge nach Austritt bzw. für inaktive Mitarbeiter werden angenommen
 * und genehmigt“
 *
 * Mock-API: antraege-beschaeftigungsfenster-issue116-fixtures.ts
 */
import { test, expect, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';
import {
  ANTRAG_FREI_ID,
  ANTRAG_GEHT_ID,
  ANTRAG_GEGANGEN_ID,
  AUSGESCHIEDEN,
  NACH_AUSTRITT,
  VORSCHLAG_NACH_AUSTRITT,
} from './antraege-beschaeftigungsfenster-issue116-daten';
import { setupAntraegeMocks } from './antraege-beschaeftigungsfenster-issue116-fixtures';

const OUT_DIR = path.join(process.cwd(), 'visual-proof');
const GESPERRT = 'kann nicht genehmigt werden: bitte ablehnen';

function suffix(testInfo: TestInfo): string {
  return testInfo.project.name === 'mobil' ? 'mobil' : 'desktop';
}

async function seiteOeffnen(page: Page) {
  await page.goto('/antraege', { waitUntil: 'domcontentloaded' });
  await expect(page.getByRole('heading', { name: /Anträge & Nachbearbeitung/, level: 1 })).toBeVisible({
    timeout: 25_000,
  });
}

// Toasts der bisherigen Schritte überlagern auf dem Handy die halbe Karte: der Proof
// zeigt den bleibenden Zustand, nachdem sie abgeklungen sind.
async function toastsWeg(page: Page) {
  for (const text of [
    'Antrag wurde eingereicht',
    'Anlegen fehlgeschlagen',
    'Krankmeldung wurde angezeigt',
    'Genehmigen fehlgeschlagen',
    'Antrag (Urlaub (U)) abgelehnt',
    'Gegenvorschlag senden',
  ]) {
    await expect(page.getByText(text)).toHaveCount(0, { timeout: 20_000 });
  }
}

// DOM-Boxen, Overlap und Treffer an der Mitte: nichts verdeckt Hinweis oder Knöpfe.
function geometrie(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const issues: string[] = [];
    const hinweis = document.querySelector('[data-testid="approval-gesperrt-hinweis"]');
    const reihe = hinweis?.nextElementSibling;
    const knoepfe = Array.from(reihe?.querySelectorAll<HTMLButtonElement>('button') ?? []);
    if (!hinweis || !reihe || knoepfe.length !== 3) return ['missing hint or button row'];
    const hRect = hinweis.getBoundingClientRect();
    if (hinweis.scrollWidth > hinweis.clientWidth + 1) issues.push('hint overflows horizontally');
    if (reihe.getBoundingClientRect().top < hRect.bottom - 1) issues.push('button row sits above its explanation');

    const trifft = (x: number, y: number, ziel: Element) => ziel.contains(document.elementFromPoint(x, y));
    if (!trifft(hRect.left + hRect.width / 2, hRect.top + hRect.height / 2, hinweis)) {
      issues.push('hint centre is covered');
    }
    for (const knopf of knoepfe) {
      const rect = knopf.getBoundingClientRect();
      if (rect.height < 44) issues.push(`button height ${rect.height} < 44`);
      if (!trifft(rect.left + rect.width / 2, rect.top + rect.height / 2, knopf)) {
        issues.push(`${knopf.textContent?.trim()} is covered`);
      }
    }
    if (document.documentElement.scrollWidth > document.documentElement.clientWidth + 1) {
      issues.push('page overflows horizontally');
    }
    return issues;
  });
}

test('Issue #116 Repro a: nach dem Austritt wird kein Urlaub mehr angenommen, eine Krankmeldung bleibt Anzeige', async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  const { createCalls } = await setupAntraegeMocks(page, 'mitarbeiter');
  await seiteOeffnen(page);

  // 1. The exited employee files leave for after the exit: 409, the sentence of the backend
  await page.fill('#antrag-von', '2026-12-01');
  await page.fill('#antrag-bis', '2026-12-04');
  await page.getByRole('button', { name: 'Antrag einreichen', exact: true }).click();

  const hinweis = page.getByRole('alert').filter({ hasText: AUSGESCHIEDEN });
  await expect(hinweis).toBeVisible();
  await expect(hinweis).toHaveText(AUSGESCHIEDEN);
  expect(createCalls).toEqual([{ typ: 'urlaub', von_datum: '2026-12-01', bis_datum: '2026-12-04', status: 409 }]);
  expect(await hinweis.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);

  await toastsWeg(page);
  await hinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue116-anlage-409-${suffix(testInfo)}.png`),
    fullPage: false,
  });

  // 2. A sick note is a display (§ 5 EFZG) and goes through all the same
  await page.selectOption('#antrag-typ', 'krank');
  await page.fill('#antrag-von', '2026-11-10');
  await page.fill('#antrag-bis', '2026-11-11');
  await page.getByRole('button', { name: 'Krankmeldung anzeigen', exact: true }).click();

  await expect(page.getByText('Krankmeldung wurde angezeigt')).toBeVisible();
  await expect(hinweis).toHaveCount(0);
  expect(createCalls[1]).toEqual({ typ: 'krank', von_datum: '2026-11-10', bis_datum: '2026-11-11', status: 201 });
});

test('Issue #116 Repro b + c: das Prüf-Panel nennt den Austritt, sperrt Genehmigen und lässt Ablehnen', async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  const { approveCalls, counterCalls } = await setupAntraegeMocks(page);
  await seiteOeffnen(page);

  const genehmigen = page.getByTestId('approval-open-confirm-btn');
  const hinweis = page.getByTestId('approval-gesperrt-hinweis');
  const karte = page.getByTestId('approval-context-card');
  const badge = page.getByTestId('approval-employee-status-badge');
  const buttonReihe = page.locator('div:has(> [data-testid="approval-open-confirm-btn"])');
  const gegenvorschlag = buttonReihe.getByRole('button', { name: 'Gegenvorschlag', exact: true });
  const ablehnen = buttonReihe.getByRole('button', { name: 'Ablehnen', exact: true });

  // 1. Repro c: the panel names the exit before anyone clicks
  await expect(karte).toContainText('Nina Gegangen');
  await expect(badge).toHaveText('Ausgeschieden zum 30.06.2026');
  await expect(page.getByTestId('approval-context-warnings')).toHaveAttribute('role', 'alert');
  await expect(page.getByTestId('approval-context-warnings')).toContainText(AUSGESCHIEDEN);

  await expect(hinweis).toBeVisible();
  // Die Beschreibung des Knopfs muss auflösen: Der Alarm selbst trägt die id.
  await expect(hinweis).toHaveAttribute('role', 'alert');
  await expect(hinweis).toHaveAttribute('id', 'approval-gesperrt-hinweis');
  await expect(hinweis).toContainText('Genehmigung nicht möglich');
  await expect(hinweis).toContainText(
    `${AUSGESCHIEDEN} Dieser Antrag (01.12.2026 – 04.12.2026) ${GESPERRT}.`,
  );
  // Booked days are not the subject here: their sentence (#217) stays out
  await expect(hinweis).not.toContainText('überschneidet');
  await expect(hinweis).not.toContainText('Gegenvorschlag');

  await expect(genehmigen).toBeDisabled();
  await expect(genehmigen).toHaveAttribute('aria-describedby', 'approval-gesperrt-hinweis');
  // Nothing is left to propose to somebody who left
  await expect(gegenvorschlag).toBeDisabled();
  await expect(ablehnen).toBeEnabled();

  await hinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  expect(await geometrie(page)).toEqual([]);

  await toastsWeg(page);
  await hinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue116-gesperrt-${suffix(testInfo)}.png`),
    fullPage: false,
  });

  // Ein echter Klick auf den deaktivierten Knopf tut nichts: kein Dialog, kein API-Aufruf.
  const klick = await genehmigen.boundingBox();
  expect(klick).not.toBeNull();
  await page.mouse.click(klick!.x + klick!.width / 2, klick!.y + klick!.height / 2);
  await page.waitForTimeout(400);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Trotzdem genehmigen' })).toHaveCount(0);
  expect(approveCalls).toEqual([]);

  // 2. Repro b by the quick path in "Meine Anträge": the server refuses, the request stays open
  const listenKarte = page.getByTestId(`antrag-card-${ANTRAG_GEGANGEN_ID}`);
  await listenKarte.getByRole('button', { name: 'Genehmigen', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Ja, genehmigen' }).click();
  const listenHinweis = page
    .getByRole('alert')
    .filter({ hasText: AUSGESCHIEDEN })
    .and(page.locator(':not([data-testid="approval-context-warnings"]):not([data-testid="approval-gesperrt-hinweis"])'));
  await expect(listenHinweis).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(listenKarte).toContainText('Offen');
  expect(approveCalls).toEqual([{ id: ANTRAG_GEGANGEN_ID, status: 'genehmigt', refused: true }]);

  // 3. Ablehnen ist der Ausweg; der nächste Antrag liegt über einem geplanten Austritt
  await page.fill('#approval-grund', 'Beschäftigung beendet');
  await ablehnen.click();
  await expect(karte).toContainText('Lukas Geht');
  await expect(badge).toHaveText('Austritt geplant zum 23.12.2026');
  await expect(hinweis).toContainText(
    `${NACH_AUSTRITT} Dieser Antrag (21.12.2026 – 24.12.2026) ${GESPERRT} oder Tage innerhalb der Beschäftigung als Gegenvorschlag anbieten.`,
  );
  await expect(genehmigen).toBeDisabled();
  // Solange die Beschäftigung Tage hat, bleibt der Gegenvorschlag der Weg
  await expect(gegenvorschlag).toBeEnabled();
  await expect(listenHinweis).toHaveCount(0);
  expect(approveCalls).toEqual([
    { id: ANTRAG_GEGANGEN_ID, status: 'genehmigt', refused: true },
    { id: ANTRAG_GEGANGEN_ID, status: 'abgelehnt' },
  ]);

  await hinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  expect(await geometrie(page)).toEqual([]);
  await toastsWeg(page);
  await hinweis.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({
    path: path.join(OUT_DIR, `issue116-austritt-geplant-${suffix(testInfo)}.png`),
    fullPage: false,
  });

  // 4. Ein Gegenvorschlag braucht die Beschäftigung ebenso: über den Austritt hinaus verweigert
  await gegenvorschlag.click();
  await page.getByLabel('Vorgeschlagenes Von-Datum').fill('2026-12-22');
  await page.getByLabel('Vorgeschlagenes Bis-Datum').fill('2026-12-24');
  await page.getByLabel('Begründung (mind. 5 Zeichen)').fill('Noch vor Weihnachten frei');
  await page.getByRole('button', { name: 'Gegenvorschlag senden', exact: true }).click();

  // Der Grund steht im Panel vor der Knopf-Reihe (und noch einmal im Alarm der Liste)
  const panelHinweis = buttonReihe
    .locator('xpath=preceding-sibling::*[@role="alert"]')
    .filter({ hasText: VORSCHLAG_NACH_AUSTRITT });
  await expect(panelHinweis).toBeVisible();
  expect(counterCalls).toEqual([
    { id: ANTRAG_GEHT_ID, von_datum: '2026-12-22', bis_datum: '2026-12-24', status: 409 },
  ]);

  // Innerhalb der Beschäftigung geht er durch
  await page.getByLabel('Vorgeschlagenes Von-Datum').fill('2026-12-21');
  await page.getByLabel('Vorgeschlagenes Bis-Datum').fill('2026-12-23');
  await page.getByRole('button', { name: 'Gegenvorschlag senden', exact: true }).click();
  await expect(page.getByTestId(`antrag-card-${ANTRAG_GEHT_ID}`)).toContainText('Gegenvorschlag');
  await expect(panelHinweis).toHaveCount(0);
  expect(counterCalls[1]).toEqual({
    id: ANTRAG_GEHT_ID,
    von_datum: '2026-12-21',
    bis_datum: '2026-12-23',
    status: 200,
  });

  // 5. Der nächste Antrag ist frei: Genehmigen geht wieder, der Dialog ist der ohne "Trotzdem"
  await expect(karte).toContainText('Lena Aktiv');
  await expect(hinweis).toHaveCount(0);
  await expect(genehmigen).toBeEnabled();
  await expect(gegenvorschlag).toBeEnabled();

  await toastsWeg(page);
  await genehmigen.scrollIntoViewIfNeeded();
  await page.screenshot({
    path: path.join(OUT_DIR, `issue116-frei-${suffix(testInfo)}.png`),
    fullPage: false,
  });

  await genehmigen.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('Antrag endgültig genehmigen?');
  await dialog.getByRole('button', { name: 'Ja, genehmigen' }).click();
  await expect.poll(() => approveCalls.length).toBe(3);
  expect(approveCalls[2]).toEqual({ id: ANTRAG_FREI_ID, status: 'genehmigt' });
});
