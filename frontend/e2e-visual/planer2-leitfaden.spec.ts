/**
 * Planer 2.0 — Arbeitsführung: Schnellaktions-Leiste und Leitfaden oben auf
 * der Seite, dazu die Klicks, die ohne Erklärung niemand findet —
 * Serientermin, Projektphase mit Meilenstein, Entwürfe gesammelt bestätigen.
 * Screenshots wie immer 1440×900 und 390×844, hell und dunkel.
 */
import { test, expect, type Page } from '@playwright/test';
import { FUNKTIONEN, LEITFADEN_TITEL, SCHRITTE } from '../src/components/planungstafel/workbench/leitfaden';
import { kontrastVerstoesse } from './kontrast-audit';
import { AUFTRAG_NORD, BOARD } from './ms10-fixtures';
import { dunkel, leiste, oeffnen, schuss, zeigeMobileTafel } from './planer2-helfer';

const knopf = (page: Page, id: string) => page.getByTestId(id);

/**
 * Erfundene Mitarbeiter ohne Einsatz und ohne Abwesenheit — nur in diesem Spec.
 * Im Board-Fixture ist allein Frida frei. Die Serie belegt ihre zwei Zeilen,
 * die Phase braucht deshalb ein eigenes Paar — sonst meldet die Live-Prüfung Konflikte.
 */
const ZEILE = (n: number, name: string) => ({ zeile_id: `eeeeeeee-0000-4000-8000-${String(n).padStart(12, '0')}`, name });
const SERIE = [ZEILE(7, 'Greta Lorenz'), ZEILE(8, 'Hans Bauer')];
const PHASE = [ZEILE(9, 'Iris Vogel'), ZEILE(10, 'Jens Krüger')];
const ZUSATZ_ZEILEN = [...SERIE, ...PHASE].map(({ zeile_id, name }) => ({
  zeile_id, ressource_typ: 'mitarbeiter', mitarbeiter_id: zeile_id, kennzeichen: null, kategorie: null, name,
  abteilung: 'Montage', kolonne_id: null, kolonne_name: null, qualifikation_id: null, qualifikation_name: null,
  abwesenheiten: [], einsaetze: [], konflikte: [],
}));
const ziele = (zeilen: { zeile_id: string }[]) => zeilen.map(({ zeile_id }) => ({ mitarbeiter_id: zeile_id }));
/** Das Board-Fixture bringt schon Entwürfe mit — der Zähler der Leiste meint sie alle. */
const ENTWUERFE_START = [...BOARD.zeilen, ...BOARD.ressourcen_zeilen]
  .flatMap((z) => z.einsaetze).filter((e) => e.status === 'geplant').length;

async function serieFuellen(page: Page) {
  await knopf(page, 'serie-auftrag').selectOption(AUFTRAG_NORD);
  for (const { zeile_id } of SERIE) await knopf(page, `serie-ressource-${zeile_id}`).check();
  await expect(knopf(page, 'serie-zusammenfassung')).toContainText('5 Tage × 2 Ressourcen = 10 Einsätze · 80 h');
}

test.describe('Planer 2.0 Arbeitsführung', () => {
  test('Schnellaktionen und Leitfaden: sichtbar, Sprünge führen dorthin, Zuklappen wird gemerkt', async ({ page }, testInfo) => {
    const project = testInfo.project.name;
    if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });
    await oeffnen(page, 'offen');

    // Erstbesuch: der Leitfaden ist offen — die Seite erklärt sich selbst.
    const schalter = page.getByRole('button', { name: LEITFADEN_TITEL });
    await expect(schalter).toHaveAttribute('aria-expanded', 'true');
    const leitfaden = schalter.locator('..');
    await expect(leitfaden.locator('ol > li')).toHaveCount(SCHRITTE.length);
    await expect(leitfaden.locator('dl > div')).toHaveCount(FUNKTIONEN.length);
    for (const { name, sprung } of FUNKTIONEN) {
      await expect(leitfaden.getByText(name, { exact: true })).toBeVisible();
      if (sprung) await expect(leitfaden.getByRole('button', { name: sprung.label })).toBeVisible();
    }
    await expect(knopf(page, 'planer-serie-oeffnen')).toBeVisible();
    await expect(knopf(page, 'planer-phase-oeffnen')).toBeVisible();
    await expect(knopf(page, 'planer-entwuerfe-bestaetigen')).toHaveText(/Entwürfe bestätigen \(\d+\)/);

    if (project === 'mobil') await leitfaden.scrollIntoViewIfNeeded();
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Leitfaden hell').toEqual([]);
    await schuss(page, 'leitfaden', `${project}-hell`);

    // Zuklappen wird gemerkt — auch nach dem Neuladen bleibt die Tafel frei.
    await schalter.click();
    await expect(schalter).toHaveAttribute('aria-expanded', 'false');
    await expect(leitfaden.locator('dl > div')).toHaveCount(0);
    await page.reload();
    await zeigeMobileTafel(page);
    await expect(page.getByTestId('planer-tafel').getByText('Anna Schmitt')).toBeVisible();
    const wieder = page.getByRole('button', { name: LEITFADEN_TITEL });
    await expect(wieder).toHaveAttribute('aria-expanded', 'false');

    // Die Sprünge führen dorthin, was der Text verspricht.
    await wieder.click();
    await page.getByRole('button', { name: 'Monat anzeigen' }).click();
    await expect(knopf(page, 'planer-horizont-monat')).toHaveAttribute('aria-checked', 'true');
    await page.getByRole('button', { name: 'Tab Auftragsplaner öffnen' }).click();
    await expect(knopf(page, 'planer-mode-auftraege')).toHaveAttribute('aria-selected', 'true');
    // Zurück zur Tafel — der Dunkelmodus-Helfer misst ihre Farbe.
    await knopf(page, 'planer-mode-board').click();
    await page.getByRole('button', { name: 'Serientermin anlegen' }).click();
    await expect(page.getByRole('dialog', { name: 'Einsatz / Serientermin' })).toBeVisible();
    await page.getByRole('button', { name: 'Schließen' }).click();
    await expect(page.getByTestId('serien-dialog')).toHaveCount(0);
    await page.getByRole('button', { name: 'Woche anzeigen' }).click();
    await expect(knopf(page, 'planer-horizont-woche')).toHaveAttribute('aria-checked', 'true');

    await dunkel(page);
    await expect(page.getByRole('button', { name: LEITFADEN_TITEL })).toHaveAttribute('aria-expanded', 'true');
    if (project === 'mobil') await page.getByRole('button', { name: LEITFADEN_TITEL }).scrollIntoViewIfNeeded();
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Leitfaden dunkel').toEqual([]);
    await schuss(page, 'leitfaden', `${project}-dunkel`);
  });

  test('Serientermin, Projektphase mit Meilenstein, Entwürfe gesammelt bestätigen', async ({ page }, testInfo) => {
    const project = testInfo.project.name;
    if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });
    const stand = await oeffnen(page, 'zu', { zusatzZeilen: ZUSATZ_ZEILEN });
    const dialog = page.getByTestId('serien-dialog');
    const strip = page.getByTestId('planer-schnellaktionen');
    const entwuerfe = knopf(page, 'planer-entwuerfe-bestaetigen');

    // Der Zähler meint jeden Entwurf der geladenen Tafel — die aus dem Board-Fixture gleich mit.
    await expect(entwuerfe).toHaveText(`Entwürfe bestätigen (${ENTWUERFE_START})`);
    await expect(entwuerfe).toBeEnabled();

    // Serie: Auftrag, zwei Zeilen, Mo–Fr der Woche — ohne eine Zelle zu malen.
    await knopf(page, 'planer-serie-oeffnen').click();
    await expect(dialog).toBeVisible();
    await expect(knopf(page, 'serie-uebernehmen')).toBeDisabled();
    await serieFuellen(page);
    await expect(knopf(page, 'serie-uebernehmen')).toHaveText('Serie in die Tafel übernehmen (10)');
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Serien-Dialog hell').toEqual([]);
    await schuss(page, 'dialog-serie', `${project}-hell`);
    await knopf(page, 'serie-uebernehmen').click();
    await expect(dialog).toHaveCount(0);
    await expect(leiste(page).getByText(/10 Einsätze · 80 h/)).toBeVisible();
    const serie = page.waitForRequest((r) => r.method() === 'POST' && r.url().includes('/planungstafel/zuweisung'));
    await page.getByTestId('planer-bestaetigen').click();
    // Eine Anfrage für beide Zeilen — und keine Notiz, weil keine gewählt war.
    expect((await serie).postDataJSON()).toEqual({
      von: '2026-12-07', bis: '2026-12-11', slot: 'tag', auftrag_id: AUFTRAG_NORD, maschine_id: null,
      wochentage: [0, 1, 2, 3, 4], ziele: ziele(SERIE),
    });
    await expect(leiste(page).getByText('So wird geplant')).toBeVisible();
    await expect(entwuerfe).toHaveText(`Entwürfe bestätigen (${ENTWUERFE_START + 10})`);

    // Phase: der Name an jedem Einsatz, der Meilensteintag mit eigener Notiz.
    await knopf(page, 'planer-phase-oeffnen').click();
    await expect(dialog.getByRole('heading', { name: 'Projektphase planen' })).toBeVisible();
    await knopf(page, 'serie-auftrag').selectOption(AUFTRAG_NORD);
    // Vorgegeben sind die Kolonnen — hier tragen zwei Personen die Phase.
    const vorbelegt = dialog.locator('[data-testid^="serie-ressource-"]:checked');
    while (await vorbelegt.count()) await vorbelegt.first().uncheck();
    for (const { zeile_id } of PHASE) await knopf(page, `serie-ressource-${zeile_id}`).check();
    await knopf(page, 'serie-phase').fill('Rohbau');
    await knopf(page, 'serie-meilenstein-datum').fill('2026-12-09');
    await knopf(page, 'serie-meilenstein-text').fill('Dach dicht');
    expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Phasen-Dialog hell').toEqual([]);
    await schuss(page, 'dialog-phase', `${project}-hell`);
    await knopf(page, 'serie-uebernehmen').click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByTestId('planer-notiz')).toContainText('Notiz an allen Einsätzen: Rohbau');
    await expect(page.getByTestId('planer-notiz')).toContainText('2 Einsätze mit eigener Notiz (Meilenstein)');
    await page.getByTestId('planer-bestaetigen').click();
    await expect(leiste(page).getByText('So wird geplant')).toBeVisible();
    // Der Meilensteintag geht als eigene Anfrage mit eigener Notiz — die Phase bleibt ein Muster mit Lücke.
    expect(stand.zuweisungen.slice(1).map((r) => [r.von, r.bis, r.notiz, r.wochentage, r.ziele])).toEqual([
      ['2026-12-07', '2026-12-11', 'Rohbau', [0, 1, 3, 4], ziele(PHASE)],
      ['2026-12-09', '2026-12-09', 'Meilenstein: Dach dicht', [2], ziele(PHASE)],
    ]);
    const fahnen = page.locator('[data-testid^="planer-einsatz-"][title*="Meilenstein: Dach dicht"]');
    await expect(fahnen).toHaveCount(2);
    await expect(fahnen.first().locator('svg')).toHaveCount(1);

    // 20 aus dem Board, 10 Serie, 10 Phase: ein Klick für alle Entwürfe der Tafel.
    const alles = ENTWUERFE_START + 20;
    await expect(entwuerfe).toHaveText(`Entwürfe bestätigen (${alles})`);
    const bestaetigt = page.waitForRequest((r) => r.method() === 'POST' && r.url().includes('/planungstafel/einsaetze/bestaetigen'));
    await entwuerfe.click();
    expect((await bestaetigt).postDataJSON().ids).toHaveLength(alles);
    await expect(strip.getByText(`${alles} Entwürfe bestätigt. Für Tafel-Einsätze gilt kein Freigabe-Horizont`)).toBeVisible();
    await expect(entwuerfe).toHaveText('Entwürfe bestätigen (0)');
    await expect(entwuerfe).toBeDisabled();
    expect(stand.bestaetigt).toHaveLength(1);
    await schuss(page, 'bestaetigt', `${project}-hell`);

    if (project === 'desktop') {
      await dunkel(page);
      await knopf(page, 'planer-serie-oeffnen').click();
      await serieFuellen(page);
      expect(await kontrastVerstoesse(page, 'main'), 'Kontrast Serien-Dialog dunkel').toEqual([]);
      await schuss(page, 'dialog-serie', 'desktop-dunkel');
    }
  });
});
