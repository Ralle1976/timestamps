/**
 * Planer 2.0, Slice 1 — der Wegezeit-Hinweis des Servers in der Tafel, der
 * Fehlzeiten-Drawer (Zeitraum der Tafel, Fokus bleibt drin, Urlaubskonto im
 * neuen Tab) und der Statusfilter ohne „abwesend“. Screenshot je Theme und
 * Größe (1440×900, 390×844) plus Kontrast-Check im echten Render.
 *
 * Die API ist gemockt (ms14-api-fixtures.ts) — am Node gibt es keine Datenbank.
 */
import { test, expect, type Page } from '@playwright/test';
import { kontrastVerstoesse } from './kontrast-audit';
import { dunkel, schuss, zeigeMobileTafel } from './planer2-helfer';
import { mockApi, setupAuth } from './ms14-api-fixtures';
import { AUFTRAG_HALLE, AUFTRAG_NORD } from './ms10-fixtures';

const NORA = 'mit-nora-weber';
const MITTWOCH = '2026-12-09';
const MONTAG = '2026-12-07';
const WEGEZEIT_TEXT = 'Wegezeit: nur 20 min Lücke zwischen zwei Aufträgen (Fahrt ca. 673 min)';

const einsatz = (id: string, slot: 'frueh' | 'spaet', auftrag_id: string, name: string, von: string, bis: string) => ({
  id, datum: MITTWOCH, slot, start_zeit: von, end_zeit: bis, status: 'geplant', notiz: null,
  mitarbeiter_id: 'ma-nora-weber', ressource_id: null, ressource_name: null,
  auftrag_id, kolonne_id: null, maschine_id: null, auftrag_name: name, maschine_name: null,
});

/** Betriebshof → Hamburg am selben Tag: nur der Server kennt die Fahrzeit. */
const NORA_ZEILE = {
  zeile_id: NORA, ressource_typ: 'mitarbeiter', mitarbeiter_id: 'ma-nora-weber', name: 'Nora Weber',
  abteilung: null, kolonne_id: null, qualifikation_id: null, abwesenheiten: [],
  einsaetze: [
    einsatz('e-halle', 'frueh', AUFTRAG_HALLE, 'Werkhalle 2', '07:00', '15:00'),
    einsatz('e-nord', 'spaet', AUFTRAG_NORD, 'Baustelle Nord', '15:20', '23:00'),
  ],
  konflikte: [{ datum: MITTWOCH, slot: 'spaet', typ: 'wegezeit', mitarbeiter_id: null, text: WEGEZEIT_TEXT, hart: false }],
};

const eintrag = (id: string, typ: string, kuerzel: string, label: string, status: string, von: string, bis: string) => ({
  id, typ, kuerzel, gruppe: typ, label, lohn_wertung: kuerzel, bezahlt: true, status, von_datum: von, bis_datum: bis, grund: null,
});

const MATRIX = {
  von: MONTAG, bis: '2026-12-13',
  tage: [MONTAG, '2026-12-08', MITTWOCH, '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13'],
  kolonnen: [], betriebsferien: [], feiertage: [], kollisionen: [],
  zeilen: [
    {
      user_id: 'u-anna', name: 'Anna Schmitt', personalnummer: '1042', kolonne_id: null, kolonne_name: null, urlaub_rest_tage: 12.5,
      eintraege: [eintrag('e-urlaub', 'urlaub', 'U', 'Urlaub', 'genehmigt', MITTWOCH, '2026-12-11')],
    },
    {
      user_id: 'u-ben', name: 'Ben Krause', personalnummer: '1043', kolonne_id: null, kolonne_name: null, urlaub_rest_tage: 20,
      eintraege: [eintrag('e-krank', 'krank_lfz', 'K', 'Krank mit Lohnfortzahlung', 'angezeigt', '2026-12-08', MITTWOCH)],
    },
  ],
};

async function wegezeitZelle(page: Page) {
  const zelle = page.getByTestId(`planer-zelle-${NORA}-${MITTWOCH}`);
  await zelle.scrollIntoViewIfNeeded();
  await expect(zelle).toHaveAttribute('title', WEGEZEIT_TEXT);
  // Gelb statt rot: Hinweis, kein Blocker
  await expect(zelle.locator('svg[aria-label^="Konflikt: Wegezeit"]')).toHaveClass(/text-warning-600/);
  return zelle;
}

async function drawerOeffnen(page: Page) {
  await page.getByTestId('planer-fehlzeiten-oeffnen').click();
  const dialog = page.getByRole('dialog', { name: /Fehlzeiten/ });
  await expect(dialog).toBeVisible();
  // Die Team-Zeitachse startet im Zeitraum der Tafel
  await expect(dialog.getByText(/07\.12\. – 13\.12\.2026/)).toBeVisible();
  await expect(dialog.getByTestId('planer-fehlzeiten-seite')).toHaveAttribute('target', '_blank');
  return dialog;
}

test('Slice 1: Wegezeit-Hinweis, Fehlzeiten-Drawer und Statusfilter', async ({ page }, testInfo) => {
  const project = testInfo.project.name;
  if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });
  await setupAuth(page);
  await mockApi(page, { zusatzZeilen: [NORA_ZEILE] });
  let matrixVon = '';
  // Nach dem Mock registriert: diese Route gewinnt für die Team-Zeitachse.
  await page.route('**/api/v1/urlaubskonten/matrix**', (route) => {
    matrixVon = new URL(route.request().url()).searchParams.get('von') ?? '';
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MATRIX) });
  });
  await page.goto('/planer');
  await zeigeMobileTafel(page);
  await expect(page.getByTestId('planer-tafel').getByText('Nora Weber')).toBeVisible();

  await wegezeitZelle(page);
  await schuss(page, 'slice1-tafel-wegezeit', project);

  await page.getByTestId('planer-filter').click();
  await expect(page.getByLabel('Filter Status').locator('option')).toHaveText([
    'Alle Status', 'geplant', 'bestaetigt', 'abgesagt',
  ]);
  await schuss(page, 'slice1-filter', project);
  await page.getByTestId('planer-filter').click();

  const dialog = await drawerOeffnen(page);
  expect(matrixVon, 'Zeitachse beginnt mit der Tafel').toBe(MONTAG);
  for (let i = 0; i < 30; i += 1) {
    await page.keyboard.press(i % 2 ? 'Shift+Tab' : 'Tab');
    expect(
      await page.evaluate(() => Boolean(document.activeElement?.closest('[role="dialog"]'))),
      `Fokus nach ${i + 1} Tab-Schritten außerhalb des Drawers`,
    ).toBe(true);
  }
  await schuss(page, 'slice1-fehlzeiten-drawer', project);
  expect(await kontrastVerstoesse(page, '[role="dialog"]'), 'Kontrast Drawer hell').toEqual([]);

  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(page.getByTestId('planer-fehlzeiten-oeffnen')).toBeFocused();

  await dunkel(page);
  await wegezeitZelle(page);
  await schuss(page, 'slice1-tafel-wegezeit-dunkel', project);
  await drawerOeffnen(page);
  await schuss(page, 'slice1-fehlzeiten-drawer-dunkel', project);
  expect(await kontrastVerstoesse(page, '[role="dialog"]'), 'Kontrast Drawer dunkel').toEqual([]);
});
