/**
 * Visual-Proof fuer das MS-12-Paket: Abwesenheiten, Urlaubskonto,
 * Monatsabschluss. Muster wie e2e/visual/integrationen.visual.spec.ts:
 * Auth aus localStorage, alle API-Antworten per page.route gemockt.
 */
import { expect, test } from '@playwright/test';

import { API, KONTO, MA_USER, MA_USER_2, STAND, mitMockApi } from './ms12.mock';
import { pruefeUrlaubskontenLayout } from './fixtures/urlaubskontenLayoutGate';

test('Abwesenheiten: Katalog-Karten und Betriebsferien', async ({ page }) => {
  await mitMockApi(page);
  await page.goto('/abwesenheiten');

  await expect(page.getByRole('heading', { name: 'Abwesenheiten' })).toBeVisible();
  await expect(page.getByText('Erholungsurlaub').first()).toBeVisible();
  await expect(page.getByText('Betriebsferien Weihnachten')).toBeVisible();

  await page.screenshot({
    path: 'test-results/visual/ms12-abwesenheiten.png',
    fullPage: true,
  });
});

test('Urlaubskonto: Stand-Karten und Kollisionspruefung', async ({ page }) => {
  await mitMockApi(page);
  await page.goto('/urlaubskonto');

  await expect(page.getByRole('heading', { name: 'Urlaubskonto & Abwesenheitsplaner' })).toBeVisible();
  await expect(page.getByText('Verbleibend').first()).toBeVisible();
  await expect(page.locator('body')).not.toContainText('NaN');
  const kollision = page.locator('section[aria-labelledby="kollision-heading"]');
  await kollision.getByLabel('Von').fill('2027-01-04');
  await kollision.getByLabel('Bis').fill('2027-01-08');
  await kollision.getByRole('button', { name: /Zeitraum prüfen/ }).click();
  await expect(kollision.getByText('Erika Beispiel')).toBeVisible();
  await expect(kollision.getByText('Ihr Vertreter', { exact: true })).toBeVisible();

  await page.screenshot({
    path: 'test-results/visual/ms12-urlaubskonto.png',
    fullPage: true,
  });
});

test('Urlaubskonto #123: Pflichtfeld, Anlage mit Erfolgsmeldung, Bearbeitung und Layout-Check', async ({ page }, testInfo) => {
  await mitMockApi(page);

  const postPayloads: Record<string, unknown>[] = [];
  const patchPayloads: Record<string, unknown>[] = [];

  await page.route(`**${API}/urlaubskonten`, async (route) => {
    if (route.request().method() !== 'POST') {
      await route.fallback();
      return;
    }
    const body = route.request().postDataJSON() as Record<string, unknown>;
    postPayloads.push(body);
    await route.fulfill({
      status: 201,
      contentType: 'application/json',
      body: JSON.stringify({
        konto: {
          id: 'k2',
          tenant_id: 't',
          user_id: body.user_id,
          mitarbeiter_name: 'Erika Beispiel',
          personalnummer: '102',
          vertreter_id: body.vertreter_id ?? null,
          jahr: body.jahr,
          jahresanspruch_tage: body.jahresanspruch_tage,
          uebertrag_tage: body.uebertrag_tage ?? 0,
          eintrittsdatum: body.eintrittsdatum ?? null,
          austrittsdatum: body.austrittsdatum ?? null,
          verfallen_am: '2027-03-31',
          verreichte_tage_snapshot: null,
          notiz: body.notiz ?? null,
        },
        stand: {
          jahr: 2026,
          jahresanspruch_tage: body.jahresanspruch_tage,
          anspruch_anteilig_tage: 25.7,
          uebertrag_tage: body.uebertrag_tage ?? 0,
          uebertrag_verfallen: false,
          verfallen_am: '2027-03-31',
          verbraucht_tage: 0,
          bewegungen_tage: 0,
          verbleibend_tage: 28.7,
          gesamtkontingent_tage: 28.7,
        },
      }),
    });
  });

  await page.route(`**${API}/urlaubskonten/*`, async (route) => {
    if (route.request().method() !== 'PATCH') {
      await route.fallback();
      return;
    }
    const body = route.request().postDataJSON() as Record<string, unknown>;
    patchPayloads.push(body);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        konto: {
          ...KONTO,
          mitarbeiter_name: 'Max Mustermann',
          personalnummer: '101',
          jahresanspruch_tage: body.jahresanspruch_tage ?? KONTO.jahresanspruch_tage,
          uebertrag_tage: body.uebertrag_tage ?? KONTO.uebertrag_tage,
          vertreter_id: body.vertreter_id ?? null,
          eintrittsdatum: body.eintrittsdatum ?? null,
          austrittsdatum: body.austrittsdatum ?? null,
          notiz: body.notiz ?? null,
        },
        stand: {
          ...STAND,
          jahresanspruch_tage: body.jahresanspruch_tage ?? STAND.jahresanspruch_tage,
          anspruch_anteilig_tage: 26.7,
          uebertrag_tage: body.uebertrag_tage ?? STAND.uebertrag_tage,
          verbleibend_tage: 20.7,
          gesamtkontingent_tage: 32.7,
        },
      }),
    });
  });

  await page.goto('/urlaubskonto');
  const createForm = page.getByTestId('urlaubskonto-create-form');
  await expect(createForm).toBeVisible();

  // 1. Leeres Pflichtfeld Jahresanspruch darf keinen POST ausloesen
  await createForm.getByLabel('Mitarbeiter *').selectOption(MA_USER_2);
  await createForm.getByLabel('Jahresanspruch (Tage) *').fill('');
  await createForm.getByRole('button', { name: /Konto anlegen/ }).click();
  await expect(page.getByTestId('urlaubskonto-fehler')).toContainText('Pflichtfeld');
  expect(postPayloads).toHaveLength(0);

  // 2. Unplausibler Wert > 365 darf keinen POST ausloesen
  await createForm.getByLabel('Jahresanspruch (Tage) *').fill('400');
  await createForm.getByRole('button', { name: /Konto anlegen/ }).click();
  await expect(page.getByTestId('urlaubskonto-fehler')).toContainText('0 und 365');
  expect(postPayloads).toHaveLength(0);

  // 3. Gueltige Anlage mit Uebertrag, Eintritt und Vertreter + Erfolgsmeldung
  await createForm.getByLabel('Jahresanspruch (Tage) *').fill('28');
  await createForm.getByLabel('Übertrag (Tage)').fill('3');
  await createForm.getByLabel('Vertreter (optional)').selectOption(MA_USER);
  await createForm.getByLabel('Eintrittsdatum (optional)').fill('2026-02-01');
  await createForm.getByRole('button', { name: /Konto anlegen/ }).click();

  await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText('Erika Beispiel');
  expect(postPayloads).toHaveLength(1);
  expect(postPayloads[0]).toMatchObject({
    user_id: MA_USER_2,
    jahr: 2026,
    jahresanspruch_tage: 28,
    uebertrag_tage: 3,
    vertreter_id: MA_USER,
    eintrittsdatum: '2026-02-01',
  });

  // 4. Bestehendes Konto bearbeiten (Ein-/Austritt, Vertreter, Uebertrag)
  await page.getByRole('button', { name: 'Urlaubskonto von Max Mustermann bearbeiten' }).click();
  const editForm = page.getByTestId('urlaubskonto-edit-form');
  await expect(editForm).toBeVisible();
  await editForm.getByLabel('Jahresanspruch (Tage) *').fill('32');
  await editForm.getByLabel('Übertrag (Tage) *').fill('6');
  await editForm.getByLabel('Vertreter').selectOption(MA_USER_2);
  await editForm.getByLabel('Eintrittsdatum').fill('2026-01-01');
  await editForm.getByLabel('Austrittsdatum').fill('2026-10-31');
  await editForm.getByLabel('Notiz').fill('Saisonvertrag');
  await editForm.getByRole('button', { name: /Änderungen speichern/ }).click();

  await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText('Max Mustermann');
  await expect(editForm).toBeHidden();
  expect(patchPayloads).toHaveLength(1);
  expect(patchPayloads[0]).toMatchObject({
    jahresanspruch_tage: 32,
    uebertrag_tage: 6,
    vertreter_id: MA_USER_2,
    eintrittsdatum: '2026-01-01',
    austrittsdatum: '2026-10-31',
    notiz: 'Saisonvertrag',
  });

  // 5. DOM-Bounding-Box-, Ueberlauf- & Klickziel-Check (Desktop & Mobil)
  await page.getByRole('button', { name: 'Urlaubskonto von Max Mustermann bearbeiten' }).click();
  await expect(editForm).toBeVisible();
  await pruefeUrlaubskontenLayout(page);

  const suffix = testInfo.project.name;
  await page.screenshot({
    path: `test-results/visual/ms12-urlaubskonto-123-${suffix}.png`,
    fullPage: true,
  });
});

test('Monatsabschluss: Checkliste mit Blockern', async ({ page }, testInfo) => {
  await mitMockApi(page);
  await page.goto('/monatsabschluss');

  await expect(page.getByRole('heading', { name: /Monatsabschluss/ })).toBeVisible();
  const scope =
    testInfo.project.name === 'desktop'
      ? page.getByTestId('canvas-monatsabschluss-cockpit').locator('table')
      : page.getByTestId('d6-cockpit-mobil');
  await expect(scope.getByText('Max Mustermann')).toBeVisible();

  await scope.getByRole('button', { name: 'Checkliste' }).first().click();
  await expect(scope.getByText('Offene Schichten ohne Stempel')).toBeVisible();
  await expect(scope.getByText('ArbZG-Warnungen: 1')).toBeVisible();
  await expect(scope.getByRole('button', { name: 'Prüfen' }).first()).toBeDisabled();
  await scope.getByLabel('ArbZG-Hinweise geprüft').first().check();
  await expect(scope.getByRole('button', { name: 'Prüfen' }).first()).toBeEnabled();

  await page.screenshot({
    path: 'test-results/visual/ms12-monatsabschluss.png',
    fullPage: true,
  });
});
