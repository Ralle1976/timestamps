/**
 * Zeiterfassung journey: stamp kommen/pause_start/pause_ende/gehen, verify
 * history, cancel (storno) the newest entry via reason dialog (min 5 chars,
 * GoBD). Selectors verified against src/components/time/ClockInButton.tsx
 * ("Kommen"/"Gehen"/"Pause"/"Pause beenden"), HistoryEntryList.tsx (heading
 * "Historie"), TimeEntryRow.tsx (aria-label "Eintrag stornieren") and
 * common/ConfirmDialog.tsx (#confirm-reason, dialog title, disabled confirm).
 *
 * NOTE: stamps create real time entries for the test account. The storno
 * covers the newest 'gehen' entry; 'kommen'/pause entries intentionally
 * remain in the tenant (storno-instead-of-delete is the GoBD contract).
 * Because of the ArbZG §5 rest period the journey stamps 'kommen' only when
 * no shift is open (first run) - otherwise it continues the open shift.
 */
import { test, expect } from '@playwright/test';
import { haveAdminPassword, loginAsAdmin } from './testSetup';

test.skip(!haveAdminPassword(), 'E2E_ADMIN_PASSWORD is not set');

test.describe('Zeiterfassung Stempeln + Storno', () => {
  test('stempelt kommen/Pause/Pause-Ende/gehen und storniert den geht-Eintrag', async ({
    page,
  }) => {
    await loginAsAdmin(page);

    // The big round button on /dashboard; its label mirrors the clock state.
    const mainButton = page.getByRole('button', {
      name: /^(Kommen|Gehen|Pause beenden)$/,
    });

    // ArbZG §5 (11 h rest after 'gehen') is enforced in the backend, so the
    // journey cannot stamp 'gehen' and 'kommen' back to back. It starts from
    // whatever state earlier runs left: a fresh 'kommen' only when the button
    // offers it. After this test the account is checked in again (the 'gehen'
    // is storniert), so the next run starts at 'Gehen'.
    const label = async () => (await mainButton.innerText()).trim();
    if ((await label()) === 'Pause beenden') {
      await mainButton.click();
      await expect.poll(label).toBe('Gehen');
    }
    if ((await label()) === 'Kommen') {
      // kommen -> checked_in (button flips to 'Gehen', 'Pause' appears)
      await mainButton.click();
    }
    await expect.poll(label).toBe('Gehen');

    // pause_start (secondary button, only rendered while checked_in)
    await page.getByRole('button', { name: 'Pause', exact: true }).click();
    await expect.poll(label).toBe('Pause beenden');

    // pause_ende -> back to checked_in
    await mainButton.click();
    await expect.poll(label).toBe('Gehen');

    // gehen -> checked_out
    await mainButton.click();
    await expect.poll(label).toBe('Kommen');

    // History shows the fresh entries
    await page.getByRole('link', { name: 'Zeiterfassung' }).click();
    await expect(page).toHaveURL(/\/time-tracking$/);
    const history = page.getByRole('heading', { name: 'Historie' });
    await expect(history).toBeVisible();

    const stornoButtons = page.getByRole('button', { name: 'Eintrag stornieren' });
    await expect(stornoButtons.first()).toBeVisible();
    const countBefore = await stornoButtons.count();
    // this run added pause_start, pause_ende and gehen
    expect(countBefore).toBeGreaterThanOrEqual(3);

    // Newest entry (history is timestamp desc) must be our fresh 'gehen'
    const topRow = stornoButtons.first().locator('../..');
    await expect(topRow).toContainText('Gehen');

    // Storno dialog: reason is mandatory (>= 5 chars, ConfirmDialog minReasonLength)
    await stornoButtons.first().click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText('Eintrag stornieren?');

    const reason = dialog.getByLabel(/Storno-Grund/);
    await reason.fill('abc');
    await expect(dialog.getByRole('button', { name: 'Stornieren' })).toBeDisabled();

    const runReason = `E2E-Storno ${Date.now()}`;
    await reason.fill(runReason);
    await dialog.getByRole('button', { name: 'Stornieren' }).click();
    await expect(dialog).not.toBeVisible();

    // Cancelled entry disappears from history: one row less, and the next
    // fresh stamp ('Pause Ende') is now the newest row.
    await expect(stornoButtons).toHaveCount(countBefore - 1);
    const newTopRow = stornoButtons.first().locator('../..');
    await expect(newTopRow).toContainText('Pause Ende');
  });
});
