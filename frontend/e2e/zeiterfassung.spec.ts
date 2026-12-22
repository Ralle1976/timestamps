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
    const kommenBtn = page.getByTestId('stamp-btn-kommen');
    const gehenBtn = page.getByTestId('stamp-btn-gehen');
    const pauseStartBtn = page.getByTestId('stamp-btn-pause-start');
    const pauseEndeBtn = page.getByTestId('stamp-btn-pause-ende');

    // The dashboard asks GET /zeiterfassung/meine/status twice (store and
    // rest-period hook), and the card keeps its default "Kommen" until the
    // store's answer is in. Wait for the button that belongs to the server's
    // status, not for a response: a second run inside the same open shift would
    // otherwise stamp on that default.
    const statusAntwort = page.waitForResponse(
      (response) =>
        response.request().method() === 'GET' &&
        response.url().includes('/zeiterfassung/meine/status'),
      // covers the form login, including its 62 s wait on a rate-limited client
      { timeout: 90_000 }
    );
    const [, antwort] = await Promise.all([loginAsAdmin(page), statusAntwort]);
    expect(antwort.ok()).toBe(true);
    const { status } = (await antwort.json()) as { status: string };
    const hauptknopf =
      status === 'laeuft' ? pauseStartBtn : status === 'pause' ? pauseEndeBtn : kommenBtn;
    await expect(hauptknopf).toBeVisible({ timeout: 10_000 });

    const dismissGpsIfOpen = async () => {
      const skipGps = page.getByRole('button', { name: /Ohne Standort stempeln/i });
      if (await skipGps.isVisible({ timeout: 1_200 }).catch(() => false)) {
        await skipGps.click();
      }
    };

    if (await pauseEndeBtn.isVisible().catch(() => false)) {
      await pauseEndeBtn.click();
      await dismissGpsIfOpen();
      await expect(gehenBtn).toBeVisible();
    }
    if (await kommenBtn.isVisible().catch(() => false)) {
      await kommenBtn.click();
      await dismissGpsIfOpen();
      const restAlert = page.getByText(/11-Stunden-Ruhezeit/i);
      if (await restAlert.isVisible({ timeout: 1_500 }).catch(() => false)) {
        // Prior run left an uncancelled 'gehen' within 11h: GoBD-cancel it on /time-tracking first
        await page.getByRole('link', { name: 'Stempeln' }).click();
        await expect(page).toHaveURL(/\/time-tracking$/);
        const stornoBtn = page.getByRole('button', { name: 'Eintrag stornieren' }).first();
        await expect(stornoBtn).toBeVisible();
        await stornoBtn.click();
        const dlg = page.getByRole('dialog');
        await dlg.getByLabel(/Storno-Grund/).fill('E2E ArbZG Ruhezeit Reset');
        await dlg.getByRole('button', { name: 'Stornieren' }).click();
        await expect(dlg).not.toBeVisible();
        await page.getByRole('link', { name: 'Meine Zeit' }).click();
        await expect(page).toHaveURL(/\/dashboard$/);
        if (await kommenBtn.isVisible().catch(() => false)) {
          await kommenBtn.click();
          await dismissGpsIfOpen();
        }
      }
    }
    await expect(gehenBtn).toBeVisible({ timeout: 10_000 });

    // pause_start -> on_break
    await pauseStartBtn.click();
    await dismissGpsIfOpen();
    await expect(pauseEndeBtn).toBeVisible();

    // pause_ende -> checked_in
    await pauseEndeBtn.click();
    await dismissGpsIfOpen();
    await expect(gehenBtn).toBeVisible();

    // gehen -> checked_out
    await gehenBtn.click();
    await dismissGpsIfOpen();
    await expect(kommenBtn).toBeVisible();

    // History shows the fresh entries
    await page.getByRole('link', { name: 'Stempeln' }).click();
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
