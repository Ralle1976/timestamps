/**
 * Verhaltenstests Wave 11 im echten Browser (Desktop-Projekt): Die Forensik
 * sucht erst auf "Suchen", zeigt Fehler statt endlosem Laden und blockt
 * ungueltige Zeiträume; der Wunschbericht schickt genau die gewaehlte Anfrage,
 * raeumt beim Quellenwechsel auf und exportiert das gezeigte Ergebnis.
 */
import { test, expect, type TestInfo } from '@playwright/test';
import { MIT_ARBEITER_IDS, FORENSIK } from './wave11-forensik-fixture';
import {
  ereignisKarten,
  lokalerTag,
  seiteVorbereiten,
  wunschberichtKarte,
  wunschberichtRechnen,
  wunschberichtVorbereiten,
} from './wave11-schritte';

const nurDesktop = (testInfo: TestInfo) =>
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');

test.describe('Forensik-Zeitachse', () => {
  test('sucht erst auf Knopfdruck und schickt Typen, Mitarbeiter und Nur-Auffaelligkeiten mit', async ({ page }, testInfo) => {
    nurDesktop(testInfo);
    const { anfragen } = await seiteVorbereiten(page, 'light');
    await page.goto('/audit');
    const zeitachse = page.getByTestId('forensik-timeline');
    const forensik = () => anfragen.filter((anfrage) => anfrage.pfad === '/audit/forensik');

    await expect(zeitachse.getByText(`Diese Liste enthält ${FORENSIK.gesamt} Ereignisse`)).toBeVisible();
    expect(forensik()).toHaveLength(1);

    await zeitachse.getByRole('button', { name: 'Storno', exact: true }).click();
    await zeitachse.getByRole('button', { name: 'Korrekturantrag', exact: true }).click();
    await zeitachse.getByLabel('Nur Auffälligkeiten').check();
    await page.locator('#forensik-mitarbeiter').selectOption({ label: 'Marta Roth' });
    await expect(zeitachse.getByRole('status').filter({ hasText: 'Filter geändert' })).toBeVisible();
    expect(forensik()).toHaveLength(1);

    await zeitachse.getByRole('button', { name: 'Suchen', exact: true }).click();
    await expect(zeitachse.getByRole('status').filter({ hasText: 'Filter geändert' })).toHaveCount(0);
    expect(forensik()).toHaveLength(2);
    expect(forensik()[1].query).toMatchObject({
      typen: 'storno,korrektur',
      nur_anomalien: 'true',
      mitarbeiter_id: MIT_ARBEITER_IDS.marta,
      limit: '200',
    });

    // Verschieben sucht sofort im verschobenen Fenster
    await zeitachse.getByRole('button', { name: '30 Tage zurück' }).click();
    await expect.poll(() => forensik().length).toBe(3);
    expect(forensik()[2].query).toMatchObject({ von: lokalerTag(-60), bis: lokalerTag(-30) });
  });

  test('zeigt einen Fehler statt endlosem Laden und laedt auf Wunsch neu', async ({ page }, testInfo) => {
    nurDesktop(testInfo);
    const { anfragen } = await seiteVorbereiten(page, 'light', { forensikAusfaelle: 1 });
    await page.goto('/audit');
    const zeitachse = page.getByTestId('forensik-timeline');

    await expect(zeitachse.getByRole('alert')).toContainText('Datenbank nicht erreichbar');
    await expect(zeitachse.getByText('Forensik wird geladen')).toHaveCount(0);
    await expect(ereignisKarten(page)).toHaveCount(0);

    await zeitachse.getByRole('button', { name: 'Erneut versuchen' }).click();
    await expect(ereignisKarten(page)).toHaveCount(FORENSIK.gesamt);
    await expect(zeitachse.getByRole('alert')).toHaveCount(0);
    expect(anfragen.filter((anfrage) => anfrage.pfad === '/audit/forensik')).toHaveLength(2);
  });

  test('blockt die Suche bei ungueltigem Zeitraum und nennt den Grund', async ({ page }, testInfo) => {
    nurDesktop(testInfo);
    const { anfragen } = await seiteVorbereiten(page, 'light');
    await page.goto('/audit');
    const zeitachse = page.getByTestId('forensik-timeline');
    const forensik = () => anfragen.filter((anfrage) => anfrage.pfad === '/audit/forensik').length;
    await expect(zeitachse.getByText('Diese Liste enthält')).toBeVisible();
    const vorab = forensik();

    await page.locator('#forensik-von').fill(lokalerTag(1));
    await expect(zeitachse.getByRole('alert')).toContainText('Das Von-Datum liegt nach dem Bis-Datum.');
    await expect(zeitachse.getByRole('button', { name: 'Suchen', exact: true })).toBeDisabled();

    await page.locator('#forensik-von').fill(lokalerTag(-400));
    await expect(zeitachse.getByRole('alert')).toContainText(
      'Der Zeitraum umfasst 401 Tage, höchstens sind 366 Tage möglich.'
    );
    expect(forensik()).toBe(vorab);

    await page.locator('#forensik-von').fill(lokalerTag(-30));
    await expect(zeitachse.getByRole('alert')).toHaveCount(0);
    await zeitachse.getByRole('button', { name: 'Suchen', exact: true }).click();
    await expect.poll(forensik).toBe(vorab + 1);
  });
});

test.describe('Wunschbericht', () => {
  test('schickt genau Gruppierung, Zusammenfassungen und Filter und exportiert das gezeigte Ergebnis', async ({ page }, testInfo) => {
    nurDesktop(testInfo);
    const { anfragen } = await seiteVorbereiten(page, 'light');
    await wunschberichtVorbereiten(page);
    await wunschberichtRechnen(page);
    const karte = wunschberichtKarte(page);
    const gestellte = () => anfragen.filter((anfrage) => anfrage.pfad === '/analytics/wunschbericht');
    const exports = () => anfragen.filter((anfrage) => anfrage.pfad === '/analytics/wunschbericht/export');

    expect(gestellte()).toHaveLength(1);
    const erwarteteAnfrage = {
      quelle: 'buchungen',
      spalten: ['mitarbeiter', 'anzahl', 'summe_stunden'],
      filter: [{ spalte: 'kunde', operator: 'contains', wert: 'Bau' }],
      gruppiere_nach: ['mitarbeiter'],
      von: lokalerTag(-30),
      bis: lokalerTag(0),
    };
    expect(gestellte()[0].daten).toEqual(erwarteteAnfrage);

    const download = page.waitForEvent('download');
    await karte.getByRole('button', { name: 'CSV exportieren' }).click();
    expect((await download).suggestedFilename()).toBe('TimeStamps_Wunschbericht.csv');
    expect(exports()).toHaveLength(1);
    expect(exports()[0].daten).toEqual({ ...erwarteteAnfrage, format: 'csv' });

    // Nachtraegliche Auswahländerung: Hinweis, aber der Export bleibt beim gezeigten Ergebnis
    const spalten = karte.getByRole('group', { name: /^Spalten \(\d+\/\d+\)$/ });
    await spalten.getByRole('button', { name: 'Ø Stunden', exact: true }).click();
    await expect(karte.getByRole('status').filter({ hasText: 'seit der letzten Berechnung geändert' })).toBeVisible();
    const zweiter = page.waitForEvent('download');
    await karte.getByRole('button', { name: 'Excel exportieren' }).click();
    await zweiter;
    expect(exports()).toHaveLength(2);
    expect(exports()[1].daten).toEqual({ ...erwarteteAnfrage, format: 'xlsx' });
  });

  test('behaelt beim Quellenwechsel, was die neue Quelle kennt, und raeumt den Rest weg', async ({ page }, testInfo) => {
    nurDesktop(testInfo);
    const { anfragen } = await seiteVorbereiten(page, 'light');
    const karte = await wunschberichtVorbereiten(page);
    const spalten = karte.getByRole('group', { name: /^Spalten \(\d+\/\d+\)$/ });
    const gruppen = karte.getByRole('group', { name: 'Gruppieren nach' });
    await gruppen.getByRole('button', { name: 'Leistung', exact: true }).click();
    await karte.getByRole('button', { name: 'Filter hinzufügen' }).click();
    await karte.getByLabel('Filter 1: Spalte').selectOption({ label: 'Leistung' });

    await page.locator('#wb-quelle').selectOption('stempelungen');

    await expect(karte.getByRole('group', { name: 'Spalten (4/20)' })).toBeVisible();
    await expect(spalten.getByRole('button', { name: 'Leistung', exact: true })).toHaveCount(0);
    await expect(gruppen.getByRole('button', { name: 'Leistung', exact: true })).toHaveCount(0);
    await expect(spalten.getByRole('button', { name: 'Stunden', exact: true })).toHaveCount(0);
    await expect(spalten.getByRole('button', { name: 'Kunde', exact: true })).toHaveAttribute('aria-pressed', 'true');
    await expect(gruppen.getByRole('button', { name: 'Kunde', exact: true })).toHaveCount(1);
    await expect(karte.getByText('Filter (0)')).toBeVisible();
    for (const name of ['Mitarbeiter', 'Tag', 'Auftrag', 'Kunde']) {
      await expect(spalten.getByRole('button', { name, exact: true })).toHaveAttribute('aria-pressed', 'true');
    }

    await karte.getByRole('button', { name: 'Berechnen' }).click();
    await expect(karte.getByRole('heading', { name: /Ergebnis: 3 Zeilen/ })).toBeVisible();
    const gestellte = anfragen.filter((anfrage) => anfrage.pfad === '/analytics/wunschbericht');
    expect(gestellte[0].daten).toMatchObject({
      quelle: 'stempelungen',
      spalten: ['mitarbeiter', 'auftrag', 'kunde', 'tag'],
      gruppiere_nach: [],
      filter: [],
    });
  });

  test('zeigt einen Fehler der Auswertung im Formular, ohne altes Ergebnis und ohne haengenden Ladezustand', async ({ page }, testInfo) => {
    nurDesktop(testInfo);
    const { anfragen } = await seiteVorbereiten(page, 'light', {
      auswertungFehler: 'Der Bericht hätte mehr als 5000 Zeilen. Bitte Zeitraum verkürzen oder gruppieren.',
    });
    const karte = await wunschberichtVorbereiten(page);

    await karte.getByRole('button', { name: 'Berechnen' }).click();

    await expect(karte.getByRole('alert')).toContainText('Der Bericht hätte mehr als 5000 Zeilen.');
    await expect(karte.getByRole('heading', { name: /Ergebnis:/ })).toHaveCount(0);
    await expect(karte.getByRole('button', { name: 'Berechnen' })).toBeEnabled();
    expect(anfragen.filter((anfrage) => anfrage.pfad === '/analytics/wunschbericht')).toHaveLength(1);
  });

  test('laedt den Spaltenkatalog erneut, wenn er nicht kam', async ({ page }, testInfo) => {
    nurDesktop(testInfo);
    const { anfragen } = await seiteVorbereiten(page, 'light', { katalogAusfaelle: 1 });
    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-wunschbericht').click();
    const karte = wunschberichtKarte(page);

    await expect(karte.getByRole('alert')).toContainText('Spaltenkatalog nicht erreichbar');
    await expect(karte.getByRole('button', { name: 'Berechnen' })).toHaveCount(0);

    await karte.getByRole('button', { name: 'Erneut laden' }).click();
    await expect(karte.getByRole('group', { name: 'Spalten (5/27)' })).toBeVisible();
    expect(anfragen.filter((anfrage) => anfrage.pfad === '/analytics/wunschbericht/spalten')).toHaveLength(2);
  });
});
