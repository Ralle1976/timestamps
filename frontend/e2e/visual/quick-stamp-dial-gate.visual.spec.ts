/**
 * Visual-Proof & Regression für #94 — der Schnellwahl-Kreis folgt dem Stempel-Gate.
 *
 * Geführter Ablauf gegen die Mock-API aus fixtures/quickStampDial.ts (beide
 * Server-Gates): Kommen → Pause → Pause Ende → Dienstgang → Feierabend. In jedem
 * Zustand bietet der Kreis nur Stempel, die das Gate annimmt.
 */
import { expect, test } from '@playwright/test';
import {
  DESKTOP,
  LAEUFT,
  LANDSCAPE,
  PAUSE,
  RUHEZEIT,
  RUHT,
  SHOT_DIR,
  expectKreis,
  oeffneKreis,
  setupQuickStampDialApi,
  stempelPerKreis,
} from './fixtures/quickStampDial';
import { assertDialGeometry, beweisbild } from './fixtures/quickStampDialGeometry';

const HINWEIS = /^Ruhezeit bis \d{2}:\d{2} — Stempeln gesperrt$/;

test('Schnellwahl-Kreis stempelt den ganzen Tag ohne 422 — Kommen, Pause, Dienstgang, Feierabend (#94)', async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert Viewports explizit');
  await page.setViewportSize(DESKTOP);
  const { server } = await setupQuickStampDialApi(page);
  await page.goto('/dashboard');
  await expect(page.getByTestId('stamp-status-badge')).toHaveText(RUHT);

  // Nicht eingestempelt: das Gate lässt nur kommen/dienstgang zu — kein Feierabend, keine Pause.
  await oeffneKreis(page);
  await expectKreis(page, ['kommen', 'dienstgang', 'vortag']);
  await expect(page.getByTestId('dial-ruhezeit-hinweis')).toHaveCount(0);
  await beweisbild(page, 'ruht');

  await stempelPerKreis(page, 'kommen', LAEUFT);
  await oeffneKreis(page);
  await expectKreis(page, ['pause', 'dienstgang', 'gehen', 'vortag']);
  await beweisbild(page, 'laeuft');

  await stempelPerKreis(page, 'pause', PAUSE);
  await oeffneKreis(page);
  await expect(page.getByTestId('dial-action-pause')).toHaveText('Pause Ende');
  await expectKreis(page, ['pause', 'gehen', 'vortag']);
  await beweisbild(page, 'pause');

  await stempelPerKreis(page, 'pause', LAEUFT);
  await stempelPerKreis(page, 'dienstgang', LAEUFT);
  await stempelPerKreis(page, 'gehen', RUHEZEIT);

  // Feierabend startet die Ruhezeit: der Kreis bietet keine Arbeitsaufnahme mehr, nur den
  // Vortag - und sagt neben der Stern-Taste, warum.
  await oeffneKreis(page);
  await expectKreis(page, ['vortag']);
  await expect(page.getByTestId('dial-ruhezeit-hinweis')).toHaveText(HINWEIS);

  expect(server.gesendet).toEqual(['kommen', 'pause_start', 'pause_ende', 'dienstgang', 'gehen']);
  expect(server.abgelehnt).toEqual([]);
});

test('Schnellwahl-Kreis in der ArbZG-§5-Ruhezeit: keine Arbeitsaufnahme, Feierabend bleibt (#94)', async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert Viewports explizit');
  await page.setViewportSize(DESKTOP);
  const api = await setupQuickStampDialApi(page);

  // Gehen vor 2 h: die Karte sperrt „Arbeit starten“, der Kreis bietet kein Kommen/Dienstgang.
  api.stempel('gehen', 2 * 60 * 60 * 1000, 'g1');
  await page.goto('/dashboard');
  await expect(page.getByTestId('stamp-status-badge')).toHaveText(RUHEZEIT);
  await expect(page.getByTestId('stamp-btn-kommen')).toBeDisabled();
  await oeffneKreis(page);
  await expectKreis(page, ['vortag']);
  await expect(page.getByTestId('dial-ruhezeit-hinweis')).toHaveText(HINWEIS);
  await beweisbild(page, 'ruhezeit-ruht');

  // Gehen, danach Pause starten (#38): Pause Ende wäre Arbeitsaufnahme — nur Feierabend bleibt.
  api.schichtendeMitPause();
  await page.reload();
  await expect(page.getByTestId('stamp-status-badge')).toHaveText(RUHEZEIT);
  await expect(page.getByTestId('stamp-btn-pause-ende')).toBeDisabled();
  await oeffneKreis(page);
  await expectKreis(page, ['gehen', 'vortag']);
  await expect(page.getByTestId('dial-ruhezeit-hinweis')).toHaveText(HINWEIS);
  await beweisbild(page, 'ruhezeit-pause');

  await stempelPerKreis(page, 'gehen', RUHEZEIT);
  expect(api.server.gesendet).toEqual(['gehen']);
  expect(api.server.abgelehnt).toEqual([]);
});

test('Schnellwahl-Kreis im Landscape-Dock folgt dem Gate (#94)', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert Viewports explizit');
  await page.setViewportSize(LANDSCAPE);
  const { server } = await setupQuickStampDialApi(page);
  await page.goto('/dashboard');
  await expect(page.getByTestId('stamp-status-badge')).toHaveText(RUHT);

  await oeffneKreis(page);
  await expect(page.getByTestId('quick-stamp-landscape-dock')).toBeVisible();
  await expectKreis(page, ['kommen', 'dienstgang', 'vortag']);
  await assertDialGeometry(page, 'ruht-landscape');
  await page.screenshot({ path: `${SHOT_DIR}/qa94-kreis-ruht-landscape.png` });

  await stempelPerKreis(page, 'kommen', LAEUFT);
  await oeffneKreis(page);
  await expectKreis(page, ['pause', 'dienstgang', 'gehen', 'vortag']);
  await assertDialGeometry(page, 'laeuft-landscape');
  await page.screenshot({ path: `${SHOT_DIR}/qa94-kreis-laeuft-landscape.png` });

  await stempelPerKreis(page, 'gehen', RUHEZEIT);
  await oeffneKreis(page);
  await expectKreis(page, ['vortag']);
  await expect(page.getByTestId('dial-ruhezeit-hinweis')).toHaveText(HINWEIS);
  await assertDialGeometry(page, 'ruhezeit-landscape');
  await page.screenshot({ path: `${SHOT_DIR}/qa94-kreis-ruhezeit-ruht-landscape.png` });

  expect(server.abgelehnt).toEqual([]);
});
