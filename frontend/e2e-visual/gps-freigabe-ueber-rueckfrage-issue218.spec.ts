/**
 * Guard for a sibling of GitHub issue #218: the confirm dialog hangs under <body> since
 * #218. „Buchung wechseln“ (AuftragBuchungPanel) stays open and busy while the GPS consent
 * is asked - the prompt has to be above it, reachable by pointer and keyboard, and the
 * switch has to go through after the answer.
 *
 * Mock API: e2e/visual/fixtures/notizEditorKundenrelevant.ts (default design saas_modern,
 * only there a surface with backdrop-filter is the frame of fixed descendants), the GPS
 * policy switched on for this run.
 */
import { test, expect } from '@playwright/test';
import {
  einloggen,
  installApi,
  laufendeBuchung,
  neuerZustand,
  PANEL,
} from '../e2e/visual/fixtures/notizEditorKundenrelevant';
import { foto } from './antraege-genehmigen-dialog-issue218-geometrie';

test.describe('Issue #218 – Geschwister: GPS-Freigabe über der wartenden Rückfrage', () => {
  test('„Buchung wechseln“: Die Freigabe liegt über der Rückfrage und der Wechsel geht durch', async ({
    page,
  }, testInfo) => {
    test.setTimeout(120_000);
    const projekt = testInfo.project.name === 'mobil' ? 'mobil' : 'desktop';
    const z = neuerZustand();
    z.aktiv = [laufendeBuchung('Baustelle Nord')];
    await installApi(page, z);
    // GPS on and no answer stored: the switch asks for consent while „Buchung wechseln?“ stays
    // open and busy. Both hang under <body> since #218 - the prompt as the later one is on top.
    await page.route('**/api/v1/gps/policy', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          gps_addon_aktiv: true,
          gps_modus: 'optional',
          effective_enabled: true,
          default_radius_green_m: 150,
          default_radius_yellow_m: 300,
          max_accuracy_m: 100,
          can_view_own_map: false,
          can_view_team_map: false,
        }),
      }),
    );
    await einloggen(page, z);
    await page.goto('/dashboard', { waitUntil: 'domcontentloaded' });
    const panel = page.locator(PANEL);
    await expect(panel).toContainText('Offen seit', { timeout: 25_000 });

    await page.getByRole('button', { name: /Wartung Klinikum/ }).click();
    const rueckfrage = page.getByRole('dialog', { name: 'Buchung wechseln?' });
    await rueckfrage.getByRole('button', { name: 'Wechseln' }).click();

    const freigabe = page.locator('[role="dialog"][aria-labelledby="gps-consent-title"]');
    const ueberspringen = page.getByTestId('gps-consent-skip');
    await expect(freigabe).toBeVisible();
    // The confirmation waits for the answer: busy, and not allowed to close.
    await expect(rueckfrage.getByRole('button', { name: 'Wechseln' })).toBeDisabled();
    await expect(rueckfrage.getByRole('button', { name: 'Abbrechen' })).toBeDisabled();

    // Measured, not assumed: both overlays hang directly under <body>, the prompt after the
    // confirmation, and the skip button is what the pointer would hit.
    const lage = await page.evaluate(() => {
      const rueck = document.querySelector('[role="dialog"][aria-labelledby="confirm-dialog-title"]');
      const skip = document.querySelector('[data-testid="gps-consent-skip"]');
      if (!rueck || !(skip instanceof HTMLElement)) return null;
      const r = skip.getBoundingClientRect();
      const treff = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return {
        unterBody:
          rueck.parentElement === document.body && skip.closest('[role="dialog"]')?.parentElement === document.body,
        freigabeDanach: Boolean(rueck.compareDocumentPosition(skip) & Node.DOCUMENT_POSITION_FOLLOWING),
        knopfFrei: Boolean(treff && skip.contains(treff)),
      };
    });
    expect(lage).toEqual({ unterBody: true, freigabeDanach: true, knopfFrei: true });
    await foto(page, projekt, 'geschwister-gps-ueber-rueckfrage');

    // The confirmation below leaves the keys to the prompt: Tab gets there.
    for (let i = 0; i < 4 && !(await freigabe.evaluate((el) => el.contains(document.activeElement))); i++) {
      await page.keyboard.press('Tab');
    }
    expect(
      await freigabe.evaluate((el) => el.contains(document.activeElement)),
      'Tab erreicht die GPS-Freigabe',
    ).toBe(true);

    await ueberspringen.click();
    await expect(freigabe).toHaveCount(0);
    await expect(rueckfrage).toHaveCount(0);
    await expect(panel).toContainText('Wartung Klinikum');
    expect(z.wechselPayloads).toHaveLength(1);
    expect(z.seitenfehler, 'Nicht abgefangene Seitenfehler').toEqual([]);
  });
});
