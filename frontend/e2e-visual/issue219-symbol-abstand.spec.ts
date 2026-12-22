/**
 * E2E- & Visual-Proof-Test für GitHub Issue #219:
 * „Symbole in Schaltflächen kleben ohne Abstand an der Beschriftung“
 *
 * Misst in den betroffenen Knöpfen die Luft zwischen Symbol und Beschriftung
 * (Desktop und Mobil) und geht den jeweiligen Ablauf dabei bis zum Ende:
 * Zeitraum prüfen, Betriebsferien anlegen und löschen, Katalog-Art umschalten,
 * Periode im Monatsabschluss wechseln, Wunschbericht bis zum Ergebnis,
 * Forensik-Zeitachse. Messhelfer: issue219-helfer.ts.
 *
 * Mock-API: urlaubskonto-zeitraum-issue120-fixtures.ts, issue219-fixtures.ts
 * und wave11-fixtures.ts
 */
import { test, expect } from '@playwright/test';
import path from 'node:path';
import { writeFileSync } from 'node:fs';
import { setupIssue219AdminMocks } from './issue219-fixtures';
import { setupUrlaubskontoMocks } from './urlaubskonto-zeitraum-issue120-fixtures';
import { FORENSIK } from './wave11-forensik-fixture';
import {
  forensikSeite,
  seiteVorbereiten,
  wunschberichtRechnen,
  wunschberichtVorbereiten,
} from './wave11-schritte';
import { OUT_DIR, geraet, pruefe, zoomAufnahme } from './issue219-helfer';

test.describe('Issue #219', () => {
  test('„Zeitraum prüfen“ auf /urlaubskonto: Lupe und Beschriftung haben Luft', async ({
    page,
  }, testInfo) => {
    test.setTimeout(120_000);
    const suffix = geraet(testInfo.project.name);
    const fehler: string[] = [];
    page.on('pageerror', (e) => fehler.push(e.message));
    await setupUrlaubskontoMocks(page);
    await page.goto('/urlaubskonto', { waitUntil: 'domcontentloaded' });

    const sektion = page.getByRole('region', {
      name: 'Wunschzeitraum gegen eigene Kolonne & Vertreter prüfen',
    });
    const pruefen = sektion.getByRole('button', { name: /Zeitraum prüfen/ });
    await expect(pruefen).toBeVisible({ timeout: 25_000 });

    const messung: Record<string, number> = {};
    await pruefe(pruefen, 'Zeitraum prüfen', messung);
    await zoomAufnahme(page, pruefen, path.join(OUT_DIR, `${suffix}-zeitraum-pruefen.png`));
    await sektion.evaluate((el) => el.scrollIntoView({ block: 'center' }));
    await page.screenshot({ path: path.join(OUT_DIR, `${suffix}-urlaubskonto.png`) });

    // Der Knopf führt weiter zum Ergebnis: Zeitraum eingeben, prüfen, Kollisionen lesen.
    await sektion.getByLabel('Von').fill('2026-12-14');
    await sektion.getByLabel('Bis').fill('2026-12-18');
    await pruefen.click();
    await expect(sektion.getByRole('list')).toContainText('Erika Beispiel');
    expect(fehler).toEqual([]);

    writeFileSync(
      path.join(OUT_DIR, `${suffix}-urlaubskonto.json`),
      JSON.stringify(messung, null, 1),
    );
  });

  test('/abwesenheiten und /monatsabschluss: Symbole haben Luft, Abläufe bleiben intakt', async ({
    page,
  }, testInfo) => {
    test.setTimeout(150_000);
    const suffix = geraet(testInfo.project.name);
    const fehler: string[] = [];
    page.on('pageerror', (e) => fehler.push(e.message));
    const { sperrMonat } = await setupIssue219AdminMocks(page);
    const messung: Record<string, number> = {};

    await page.goto('/abwesenheiten', { waitUntil: 'domcontentloaded' });
    const ferien = page.getByRole('region', { name: /^Betriebsferien/ });
    const katalog = page.getByRole('region', { name: 'Abwesenheitskatalog & Lohn-Wertung' });
    const loeschen = ferien.getByRole('button', { name: 'Betriebsruhe Winter löschen' });
    const anlegen = ferien.getByRole('button', { name: /Betriebsferien anlegen/ });
    await expect(loeschen).toBeVisible({ timeout: 25_000 });
    await expect(katalog.getByRole('button', { name: 'Urlaub deaktivieren' })).toBeVisible();

    await pruefe(loeschen, 'Löschen', messung);
    await pruefe(anlegen, 'Betriebsferien anlegen', messung);
    await zoomAufnahme(page, loeschen, path.join(OUT_DIR, `${suffix}-loeschen.png`));
    await zoomAufnahme(page, anlegen, path.join(OUT_DIR, `${suffix}-betriebsferien-anlegen.png`));
    await ferien.evaluate((el) => el.scrollIntoView({ block: 'center' }));
    await page.screenshot({ path: path.join(OUT_DIR, `${suffix}-abwesenheiten-ferien.png`) });

    // Anlegen: der neue Eintrag steht in der Liste und lässt sich löschen.
    await ferien.getByLabel('Von').fill('2027-03-01');
    await ferien.getByLabel('Bis').fill('2027-03-02');
    await ferien.getByLabel('Bezeichnung').fill('Winterpause Ost');
    await anlegen.click();
    const winterpause = ferien.getByText('Winterpause Ost');
    await expect(winterpause).toBeVisible();
    await ferien.getByRole('button', { name: 'Winterpause Ost löschen' }).click();
    await expect(winterpause).toHaveCount(0);
    await expect(loeschen).toBeVisible();

    // Katalog: beide Symbole (Ban für aktiv, Pfeil für inaktiv), auch nach dem Umschalten.
    const deaktivieren = katalog.getByRole('button', { name: 'Urlaub deaktivieren' });
    const aktivieren = katalog.getByRole('button', { name: 'Urlaub aktivieren' });
    await pruefe(deaktivieren, 'Deaktivieren', messung);
    await pruefe(katalog.getByRole('button', { name: 'Fortbildung aktivieren' }), 'Aktivieren', messung);
    await zoomAufnahme(page, deaktivieren, path.join(OUT_DIR, `${suffix}-deaktivieren.png`));
    await deaktivieren.click();
    await expect(aktivieren).toBeEnabled();
    await pruefe(aktivieren, 'Aktivieren nach Umschalten', messung);
    await zoomAufnahme(page, aktivieren, path.join(OUT_DIR, `${suffix}-aktivieren.png`));
    await aktivieren.click();
    await expect(deaktivieren).toBeVisible();
    expect(fehler).toEqual([]);

    // Monatsabschluss: die Zeile mit Symbol ist kein Knopf, aber im Issue mit gemeldet.
    await page.goto('/monatsabschluss', { waitUntil: 'domcontentloaded' });
    const tor = page.getByTestId('d6-export-gate');
    const gateZeile = tor.locator('p').nth(1);
    await expect(tor.getByText(/Blocker offen/)).toBeVisible({ timeout: 25_000 });
    await pruefe(gateZeile, 'Monatsabschluss: Blocker offen', messung);
    await zoomAufnahme(page, gateZeile, path.join(OUT_DIR, `${suffix}-gate-blocker.png`));
    await tor.evaluate((el) => el.scrollIntoView({ block: 'center' }));
    await page.screenshot({ path: path.join(OUT_DIR, `${suffix}-monatsabschluss.png`) });

    // Andere Periode gewählt: dasselbe Tor zeigt den grünen Zustand.
    const andererMonat = (sperrMonat % 12) + 1;
    await page.getByLabel('Periode:').selectOption(String(andererMonat));
    await expect(tor.getByText('Bereit für Export')).toBeVisible();
    await pruefe(gateZeile, 'Monatsabschluss: Bereit für Export', messung);
    await zoomAufnahme(page, gateZeile, path.join(OUT_DIR, `${suffix}-gate-bereit.png`));
    expect(fehler).toEqual([]);

    writeFileSync(
      path.join(OUT_DIR, `${suffix}-abwesenheiten-monatsabschluss.json`),
      JSON.stringify(messung, null, 1),
    );
  });

  test('/auswertung: Der Wunschbericht hat von der Spaltenwahl bis zum Export Luft', async ({
    page,
  }, testInfo) => {
    test.setTimeout(120_000);
    const suffix = geraet(testInfo.project.name);
    const sitzung = await seiteVorbereiten(page, 'light');
    const messung: Record<string, number> = {};

    const karte = await wunschberichtVorbereiten(page);
    const spalten = karte.getByRole('group', { name: /^Spalten \(\d+\/\d+\)$/ });
    const summe = spalten.getByRole('button', { name: 'Summe Stunden', exact: true });
    const zurueck = karte.getByRole('button', { name: '30 Tage zurück' });
    const vor = karte.getByRole('button', { name: '30 Tage vor' });
    const hinzufuegen = karte.getByRole('button', { name: 'Filter hinzufügen' });
    await pruefe(summe, 'Wunschbericht: Σ vor der Spalte', messung);
    await pruefe(zurueck, 'Wunschbericht: 30 Tage zurück', messung);
    await pruefe(vor, 'Wunschbericht: 30 Tage vor', messung);
    await pruefe(hinzufuegen, 'Wunschbericht: Filter hinzufügen', messung);
    await zoomAufnahme(page, summe, path.join(OUT_DIR, `${suffix}-wb-summe-spalte.png`));
    await zoomAufnahme(page, vor, path.join(OUT_DIR, `${suffix}-wb-30-tage-vor.png`));
    await zoomAufnahme(page, hinzufuegen, path.join(OUT_DIR, `${suffix}-wb-filter-hinzufuegen.png`));
    await karte.evaluate((el) => el.scrollIntoView({ block: 'start' }));
    await page.screenshot({ path: path.join(OUT_DIR, `${suffix}-auswertung-wunschbericht.png`) });

    // Der Zeitraum-Knopf schiebt Von und Bis um 30 Tage, der Gegenknopf holt sie zurück.
    const von = karte.getByLabel('Von', { exact: true });
    const bis = karte.getByLabel('Bis', { exact: true });
    const [vonErst, bisErst] = [await von.inputValue(), await bis.inputValue()];
    await zurueck.click();
    await expect(von).not.toHaveValue(vonErst);
    await expect(bis).not.toHaveValue(bisErst);
    await vor.click();
    await expect(von).toHaveValue(vonErst);
    await expect(bis).toHaveValue(bisErst);

    // Gruppieren, Filter, Berechnen: jetzt stehen „Filter entfernen“ und die Export-Knöpfe.
    await wunschberichtRechnen(page);
    const exportKnopf = karte
      .getByRole('group', { name: 'Ergebnis exportieren' })
      .getByRole('button');
    const entfernen = karte.getByRole('button', { name: 'Filter 1 entfernen' });
    await expect(exportKnopf).toHaveCount(3);
    await pruefe(entfernen, 'Wunschbericht: Filter entfernen', messung);
    await pruefe(exportKnopf.nth(0), 'Wunschbericht: Export CSV', messung);
    await pruefe(exportKnopf.nth(2), 'Wunschbericht: Export PDF', messung);
    await zoomAufnahme(page, entfernen, path.join(OUT_DIR, `${suffix}-wb-filter-entfernen.png`));
    await zoomAufnahme(page, exportKnopf.nth(1), path.join(OUT_DIR, `${suffix}-wb-export-excel.png`));
    expect(sitzung.fehler).toEqual([]);

    writeFileSync(
      path.join(OUT_DIR, `${suffix}-auswertung-wunschbericht.json`),
      JSON.stringify(messung, null, 1),
    );
  });

  test('/audit: Die Symbole der Forensik-Zeitachse haben Luft', async ({ page }, testInfo) => {
    test.setTimeout(120_000);
    const suffix = geraet(testInfo.project.name);
    const sitzung = await seiteVorbereiten(page, 'light');
    const messung: Record<string, number> = {};

    await forensikSeite(page);
    const zeitachse = page.getByTestId('forensik-timeline');
    const zurueck = zeitachse.getByRole('button', { name: '30 Tage zurück' });
    const vor = zeitachse.getByRole('button', { name: '30 Tage vor' });
    await pruefe(zurueck, 'Forensik: 30 Tage zurück', messung);
    await pruefe(vor, 'Forensik: 30 Tage vor', messung);
    await zoomAufnahme(page, zurueck, path.join(OUT_DIR, `${suffix}-forensik-30-tage-zurueck.png`));
    await zeitachse.evaluate((el) => el.scrollIntoView({ block: 'start' }));
    await page.screenshot({ path: path.join(OUT_DIR, `${suffix}-audit-forensik.png`) });

    // Der Zeitraum-Knopf schiebt Von und Bis um 30 Tage und lädt die Zeitachse neu.
    const von = page.locator('#forensik-von');
    const bis = page.locator('#forensik-bis');
    const [vonErst, bisErst] = [await von.inputValue(), await bis.inputValue()];
    const liste = zeitachse.getByText(`Diese Liste enthält ${FORENSIK.gesamt} Ereignisse`);
    await zurueck.click();
    await expect(von).not.toHaveValue(vonErst);
    await expect(bis).not.toHaveValue(bisErst);
    await expect(liste).toBeVisible();
    await vor.click();
    await expect(von).toHaveValue(vonErst);
    await expect(bis).toHaveValue(bisErst);
    await expect(liste).toBeVisible();
    expect(sitzung.fehler).toEqual([]);

    writeFileSync(
      path.join(OUT_DIR, `${suffix}-audit-forensik.json`),
      JSON.stringify(messung, null, 1),
    );
  });
});
