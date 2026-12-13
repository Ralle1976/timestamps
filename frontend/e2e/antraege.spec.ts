/**
 * Antraege journey: sick note (Krankmeldung = Anzeige per §5 EFZG, badge
 * 'Angezeigt') and vacation request (Urlaubsantrag, badge 'Offen').
 * Selectors verified against src/components/antrag/AntragCreateForm.tsx
 * (#antrag-typ, #antrag-von, #antrag-bis, #antrag-grund, submit button
 * "Krankmeldung anzeigen"/"Antrag einreichen"), AntragList.tsx and
 * AntragStatusBadge.tsx (badges are <span> with labels Offen/Angezeigt/...).
 *
 * NOTE: the sick note stays in the tenant (contract: krank cannot be
 * withdrawn — approve/withdraw answer 409). The vacation request is
 * withdrawn at the end of the test as cleanup.
 */
import { test, expect } from '@playwright/test';
import { haveAdminPassword, loginAsAdmin } from './testSetup';

test.skip(!haveAdminPassword(), 'E2E_ADMIN_PASSWORD is not set');

/** yyyy-MM-dd in LOCAL time (date inputs expect this format). */
function toDateInput(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}

/** Next Monday (never today) — keeps vacation dates clear of the sick note. */
function nextMonday(): string {
  const d = new Date();
  const diff = ((8 - d.getDay()) % 7) || 7;
  d.setDate(d.getDate() + diff);
  return toDateInput(d);
}

/** Parse yyyy-MM-dd in LOCAL time (avoids UTC-midnight timezone drift). */
function fromDateInput(s: string): Date {
  const [y, m, d] = s.split('-').map(Number);
  return new Date(y, m - 1, d);
}

/** Status badges are spans — a span-scoped locator avoids matching the
 *  <option> elements of the status filter (same labels). */
function statusBadge(page: import('@playwright/test').Page, label: string) {
  return page.locator('span').filter({ hasText: new RegExp(`^${label}$`) });
}

test.describe('Antraege', () => {
  test.beforeEach(async ({ page }) => {
    await loginAsAdmin(page);
    await page.goto('/antraege');
    // level 1: the page has a second heading with the same name (card title)
    await expect(page.getByRole('heading', { name: 'Anträge', level: 1 })).toBeVisible();
  });

  test('Krankmeldung wird als angezeigt angelegt (§5 EFZG)', async ({ page }) => {
    await page.getByLabel('Art').selectOption('krank');

    const today = toDateInput(new Date());
    await page.getByLabel('Von', { exact: true }).fill(today);
    await page.getByLabel('Bis', { exact: true }).fill(today);

    await page.getByRole('button', { name: 'Krankmeldung anzeigen' }).click();
    await expect(statusBadge(page, 'Angezeigt').first()).toBeVisible();
  });

  test('Urlaubsantrag stellen und zurueckziehen (Cleanup)', async ({ page }) => {
    const runId = Date.now();
    const von = nextMonday();
    const bisDate = fromDateInput(von);
    bisDate.setDate(bisDate.getDate() + 4); // Mo–Fr

    await page.getByLabel('Von', { exact: true }).fill(von);
    await page.getByLabel('Bis', { exact: true }).fill(toDateInput(bisDate));
    await page
      .getByLabel(/Grund/)
      .fill(`Playwright E2E ${runId} — Urlaubsantrag-Journey`);
    await page.getByRole('button', { name: 'Antrag einreichen' }).click();

    // Badge 'Offen' (span) proves the request was created and awaits approval
    await expect(statusBadge(page, 'Offen').first()).toBeVisible();

    // Cleanup: withdraw exactly OUR request (identified by the unique reason),
    // so no open request is left for a real approver.
    const reasonText = page.getByText(`Playwright E2E ${runId}`, { exact: false });
    await expect(reasonText).toBeVisible();
    const ourRow = reasonText.locator('../..');
    await ourRow.getByRole('button', { name: 'Zurückziehen' }).click();
    await page.getByRole('button', { name: 'Ja, zurückziehen' }).click();
    await expect(statusBadge(page, 'Zurückgezogen').first()).toBeVisible();
  });
});
