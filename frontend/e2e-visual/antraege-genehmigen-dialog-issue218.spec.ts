/**
 * Guided workflow and visual proof for GitHub issue #218: „Bestätigungsdialog
 * ‚Genehmigen‘ klebt an der Karte statt am Fenster: Titel auf dem Smartphone
 * außerhalb des Bilds“.
 *
 * The approver's whole way on /antraege, on desktop and on the phone: choose the
 * open request, wait for the check context, Genehmigen → dialog → Tab stays inside,
 * the page behind stays put, Escape, Abbrechen, Genehmigen with the answer held
 * back, the answer arrives → next request. Every time the dialog opens it is
 * measured where it stands: overlay = window, box and title inside the visible
 * area, nothing covered, focus inside.
 *
 * Mock API: antraege-genehmigen-dialog-issue218-fixtures.ts (default design
 * saas_modern — only there the card is the frame of fixed descendants).
 */
import { test, expect, type Page } from '@playwright/test';
import { ANTRAG_EXITED_ID } from './antraege-approval-issue127-fixtures';
import { setupAntraegeDialogMocks } from './antraege-genehmigen-dialog-issue218-fixtures';
import { bericht, dialogMessen, foto, fokusLabel } from './antraege-genehmigen-dialog-issue218-geometrie';

const TRIGGER = '[data-testid="approval-open-confirm-btn"]';

function fokusAufTrigger(page: Page): Promise<boolean> {
  return page.evaluate((sel) => document.activeElement === document.querySelector(sel), TRIGGER);
}

function scrollY(page: Page): Promise<number> {
  return page.evaluate(() => Math.round(window.scrollY));
}

/** Mouse wheel over the left edge (the scrim, not the dialog box); returns the change of the page position. */
async function rad(page: Page, dy: number): Promise<number> {
  const vorher = await scrollY(page);
  await page.mouse.move(6, (page.viewportSize()?.height ?? 800) / 2);
  await page.mouse.wheel(0, dy);
  await page.waitForTimeout(400);
  return (await scrollY(page)) - vorher;
}

function bodyOverflow(page: Page): Promise<string> {
  return page.evaluate(() => document.body.style.overflow);
}

test.describe('Issue #218', () => {
  test('Rückfrage-Dialog „Genehmigen“ deckt das Fenster und führt den Fokus', async ({ page }, testInfo) => {
    test.setTimeout(120_000);
    const projekt = testInfo.project.name === 'mobil' ? 'mobil' : 'desktop';
    const { approveCalls, gehalten, halteAntwort, gibAntwortFrei } = await setupAntraegeDialogMocks(page);
    await page.goto('/antraege', { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('heading', { name: /Anträge & Nachbearbeitung/, level: 1 })).toBeVisible({
      timeout: 25_000,
    });

    // Dependency 1 — the default design. Only its glass rule makes a bg-surface area
    // the frame of fixed descendants; in „Werkbank Klar“ the dialog never hung on the card.
    await expect
      .poll(() => page.evaluate(() => document.documentElement.dataset.uiVariant))
      .toBe('saas_modern');

    // Dependency 2 — the check context decides. Until it arrives Genehmigen stays lame (#217).
    const genehmigen = page.getByTestId('approval-open-confirm-btn');
    await expect(genehmigen).toBeEnabled({ timeout: 15_000 });
    await expect(page.getByTestId('approval-employee-status-badge')).toContainText('Ausgeschieden');

    // Repro of the ticket: the approver stands down at the check card. The page is put there for
    // sure - only there a dialog hanging on the card is pushed out of the picture; the click
    // alone scrolls only where the button is below the fold.
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    expect(await scrollY(page), 'Voraussetzung: Seite steht unten beim Knopf, nicht oben').toBeGreaterThan(0);
    await genehmigen.click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toContainText('Antrag trotz Warnhinweis genehmigen?');

    const offen = await dialogMessen(page);
    bericht(projekt, '1-offen-mit-warnhinweisen', { ...offen.messwerte, befunde: offen.befunde });
    await foto(page, projekt, 'dialog-warnhinweise');
    expect(offen.befunde, 'Dialog deckt das Fenster und hat den Fokus').toEqual([]);
    expect(offen.messwerte.karteBackdropFilter, 'Ursache vorhanden: Karte trägt backdrop-filter').not.toBe('none');
    expect(offen.messwerte.bodyOverflow, 'Seite hinter dem Dialog ist eingerastet').toBe('hidden');
    // The page behind stays put in both directions (the dialog box itself may scroll).
    expect(offen.messwerte.fenster.scrollY, 'Voraussetzung: Seite steht beim Knopf, nicht oben').toBeGreaterThan(0);
    expect(await rad(page, 600), 'Seite scrollt nicht nach unten').toBe(0);
    expect(await rad(page, -600), 'Seite scrollt nicht nach oben').toBe(0);

    // Tab and Shift+Tab stay inside: overlay → Abbrechen → Trotzdem genehmigen → back.
    const folge: string[] = [];
    for (let i = 0; i < 3; i++) {
      await page.keyboard.press('Tab');
      folge.push(await fokusLabel(page));
    }
    for (let i = 0; i < 3; i++) {
      await page.keyboard.press('Shift+Tab');
      folge.push(await fokusLabel(page));
    }
    bericht(projekt, '2-tab-folge', folge);
    const text = (label: string) => label.slice(label.indexOf('„'));
    expect(folge.map(text)).toEqual([
      '„Abbrechen“',
      '„Trotzdem genehmigen“',
      '„Abbrechen“',
      '„Trotzdem genehmigen“',
      '„Abbrechen“',
      '„Trotzdem genehmigen“',
    ]);

    // Escape closes without a request; the focus returns to the button that opened the dialog.
    await page.keyboard.press('Escape');
    await expect(dialog).toHaveCount(0);
    expect(approveCalls).toEqual([]);
    expect(await fokusAufTrigger(page), 'Fokus zurück auf „Genehmigen“').toBe(true);
    expect(await bodyOverflow(page)).toBe('');
    expect(await rad(page, -600), 'Seite scrollt wieder').toBeLessThan(0);

    // Abbrechen closes the same way, without a request.
    await genehmigen.click();
    await expect(dialog).toContainText('Antrag trotz Warnhinweis genehmigen?');
    await dialog.getByRole('button', { name: 'Abbrechen' }).click();
    await expect(dialog).toHaveCount(0);
    expect(approveCalls).toEqual([]);
    expect(await fokusAufTrigger(page)).toBe(true);

    // Genehmigen with the answer held back: the dialog stays, both buttons are lame, the
    // focus stays inside and Escape does nothing while the request is on its way.
    halteAntwort();
    await genehmigen.click();
    await expect(dialog).toContainText('Antrag trotz Warnhinweis genehmigen?');
    await dialog.getByRole('button', { name: 'Trotzdem genehmigen' }).click();
    await gehalten;
    const ladend = await dialogMessen(page);
    bericht(projekt, '3-ladezustand', { ...ladend.messwerte, befunde: ladend.befunde });
    expect(ladend.befunde, 'Ladezustand: Dialog deckt weiter das Fenster und hat den Fokus').toEqual([]);
    expect(ladend.messwerte.knoepfe.map((k) => k.lahm)).toEqual([true, true]);
    await page.keyboard.press('Escape');
    await expect(dialog).toBeVisible();
    await foto(page, projekt, 'dialog-laedt');

    // The answer arrives: exactly one PATCH, the dialog closes and the next request is selected.
    // The panel keeps Genehmigen lame until the context of that request is there (a lame button
    // gives up the focus) and brings the focus back as soon as the button works again.
    gibAntwortFrei();
    await expect(dialog).toHaveCount(0);
    expect(approveCalls).toEqual([ANTRAG_EXITED_ID]);
    await expect(page.getByTestId('approval-employee-status-badge')).toContainText('Aktiv', { timeout: 15_000 });
    await expect(genehmigen).toBeEnabled({ timeout: 15_000 });
    await expect
      .poll(() => fokusAufTrigger(page), { message: 'Fokus zurück auf „Genehmigen“, sobald der nächste Antrag bereit ist' })
      .toBe(true);

    // Second request without warnings: the short dialog with the title named in the ticket.
    await genehmigen.click();
    await expect(dialog).toContainText('Antrag endgültig genehmigen?');
    const ohne = await dialogMessen(page);
    bericht(projekt, '4-ohne-warnhinweise', { ...ohne.messwerte, befunde: ohne.befunde });
    expect(ohne.befunde, 'Dialog ohne Warnhinweise deckt das Fenster und hat den Fokus').toEqual([]);
    await foto(page, projekt, 'dialog-ohne-warnhinweise');
    await dialog.getByRole('button', { name: 'Abbrechen' }).click();
    await expect(dialog).toHaveCount(0);
    expect(approveCalls).toEqual([ANTRAG_EXITED_ID]);
    expect(await bodyOverflow(page)).toBe('');
  });
});
