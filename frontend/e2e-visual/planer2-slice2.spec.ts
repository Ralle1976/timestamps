/**
 * Planer 2.0, Slice 2 — Woche kopieren (Vorschau → Übernehmen), der
 * Ersatz-Assistent am Konfliktbanner mit 1-Klick-Übertragen und die Badges
 * der Tafel (Bedienpflicht, Wegezeit, Horizont). Screenshot je Theme und
 * Größe (1440×900, 390×844) plus Kontrast- und Fokus-Check im echten Render.
 *
 * Das Board kommt aus dem zustandsbehafteten Mock (ms14-api-fixtures.ts); die
 * drei Assistent-Endpunkte antwortet diese Spec mit dem Wortlaut des Servers.
 */
import { expect, test, type Locator, type Page } from '@playwright/test';
import type { WocheKopierenRequest, WocheKopierenResponse } from '../src/services/planungstafelAssistentService';
import { kontrastVerstoesse } from './kontrast-audit';
import { dunkel, schuss, zeigeMobileTafel } from './planer2-helfer';
import { mockApi, setupAuth } from './ms14-api-fixtures';
import {
  AUFTRAG_HALLE, AUFTRAG_NORD, BOARD, CEM, DANA, KOLLONNE_B, MASCHINE_BAGGER,
} from './ms10-fixtures';

const MONTAG = '2026-12-07';
const MITTWOCH = '2026-12-09';
const DONNERSTAG = '2026-12-10';
const NAECHSTE_WOCHE = '2026-12-14';

const NORA = 'mit-nora-weber';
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

/** Einsatz-ID aus der Fixture — der Server nennt seine Hinweise je Einsatz-ID. */
function einsatzId(zeilen: { zeile_id: string; einsaetze: { id: string }[] }[], zeile: string, n = 0): string {
  const id = zeilen.find((z) => z.zeile_id === zeile)?.einsaetze[n]?.id;
  if (!id) throw new Error(`Fixture ohne Einsatz: ${zeile}`);
  return id;
}

const KOPIERT: WocheKopierenResponse = {
  dry_run: true, quell_von: MONTAG, ziel_von: NAECHSTE_WOCHE,
  uebernommen: [
    { quell_einsatz_id: 'q-anna', name: 'Anna Schmitt', datum: '2026-12-17', slot: 'tag', auftrag_name: 'Werkhalle 2', einsatz_id: null },
    { quell_einsatz_id: 'q-cem', name: 'Cem Yilmaz', datum: '2026-12-17', slot: 'nacht', auftrag_name: 'Baustelle Nord', einsatz_id: null },
    { quell_einsatz_id: 'q-dana', name: 'Dana Klein', datum: '2026-12-18', slot: 'tag', auftrag_name: 'Werkhalle 2', einsatz_id: null },
  ],
  uebersprungen: [
    {
      quell_einsatz_id: 'q-ben', name: 'Ben Weber', datum: '2026-12-17', slot: 'tag', auftrag_name: 'Baustelle Süd',
      einsatz_id: null, typ: 'abwesenheit', grund: 'Urlaub: Ben Weber ist vom 17.12.2026 bis 18.12.2026 abwesend',
    },
    {
      quell_einsatz_id: 'q-frida', name: 'Frida Wolf', datum: '2026-12-18', slot: 'frueh', auftrag_name: 'Baustelle Nord',
      einsatz_id: null, typ: 'ruhezeit', grund: 'Ruhezeit unter 11 h für Frida Wolf: Einsatz am Vortag',
    },
  ],
};

/** Die drei Assistent-Endpunkte — nach dem Mock registriert, darum vor ihm dran. */
function assistentApi(page: Page) {
  const hinweise = [
    { typ: 'qualifikation', einsatz_id: einsatzId(BOARD.ressourcen_zeilen, MASCHINE_BAGGER), text: 'Kein qualifizierter Bediener für Bagger 1 am 10.12.2026 (erforderlich: Kranführer)' },
    { typ: 'horizont', einsatz_id: einsatzId(BOARD.zeilen, DANA, 4), text: 'Außerhalb des Horizonts: Dana Klein sieht freigegebene Termine 2 Tage voraus (bis 10.12.2026), der Einsatz liegt am 11.12.2026.' },
  ];
  page.route('**/api/v1/planungstafel/hinweise**', (route) => route.fulfill({
    json: { von: MONTAG, bis: '2026-12-13', hinweise },
  }));
  page.route('**/api/v1/planungstafel/ersatzvorschlag**', (route) => route.fulfill({
    json: {
      einsatz_id: new URL(route.request().url()).searchParams.get('einsatz_id'),
      konflikte: ['Mitarbeiter ist im selben Slot doppelt eingeteilt'],
      vorschlaege: [
        {
          mitarbeiter_id: CEM, name: 'Cem Yilmaz', kolonne_id: KOLLONNE_B, kolonne_name: 'B',
          gleiche_kolonne: false, entfernung_m: null, hinweise: [],
        },
        {
          mitarbeiter_id: DANA, name: 'Dana Klein', kolonne_id: null, kolonne_name: null,
          gleiche_kolonne: false, entfernung_m: 4200,
          hinweise: ['Wegezeit: nur 15 min Lücke zum nächsten Einsatz (Fahrt ca. 21 min)'],
        },
      ],
    },
  }));
  const anfragen: WocheKopierenRequest[] = [];
  page.route('**/api/v1/planungstafel/woche-kopieren', async (route) => {
    if (route.request().method() === 'OPTIONS') return route.fallback();
    const body = (await route.request().postDataJSON()) as WocheKopierenRequest;
    anfragen.push(body);
    const dryRun = body.dry_run !== false;
    await route.fulfill({
      json: {
        ...KOPIERT, dry_run: dryRun, quell_von: body.quell_von, ziel_von: body.ziel_von,
        uebernommen: KOPIERT.uebernommen.map((e, i) => ({ ...e, einsatz_id: dryRun ? null : `neu-${i + 1}` })),
      },
    });
  });
  return anfragen;
}

/** Tab und Shift+Tab bleiben im Dialog — dieselbe Prüfung wie beim Fehlzeiten-Drawer (Slice 1). */
async function fokusBleibt(page: Page, dialog: Locator, schritte: number) {
  for (let i = 0; i < schritte; i++) {
    await page.keyboard.press(i % 4 === 3 ? 'Shift+Tab' : 'Tab');
    expect(await dialog.evaluate((el) => el.contains(document.activeElement)), `Fokus nach Schritt ${i + 1}`).toBe(true);
  }
}

const BADGE_IDS = ['planer-badge-wegezeit', 'planer-badge-horizont', 'planer-badge-qualifikation'];

/** Icon, Symbol und Text der drei Badges — im Chip (der erste Treffer) und in der Legende. */
async function badgeKontrast(page: Page, thema: string) {
  const bereiche = [...BADGE_IDS.map((id) => `[data-testid="${id}"]`), '[aria-label="Legende"]'];
  for (const bereich of bereiche) {
    expect(await kontrastVerstoesse(page, bereich), `Kontrast ${bereich} ${thema}`).toEqual([]);
  }
}

test('Slice 2: Woche kopieren, Ersatz-Assistent und Badges', async ({ page }, testInfo) => {
  const project = testInfo.project.name;
  if (project === 'mobil') await page.setViewportSize({ width: 390, height: 844 });

  await setupAuth(page, 'zu');
  await mockApi(page, { zusatzZeilen: [NORA_ZEILE] });
  const kopierAnfragen = assistentApi(page);
  await page.goto('/planer');
  await zeigeMobileTafel(page);
  const tafel = page.getByTestId('planer-tafel');
  await expect(tafel.getByText('Anna Schmitt')).toBeVisible();

  // Banner: Annas Doppelbelegung ist der einzige Mitarbeiter-Einsatz mit hartem Konflikt.
  const banner = page.getByTestId('planer-konflikt-banner');
  const suchen = page.getByTestId('planer-ersatz-suchen');
  await expect(banner.getByRole('heading')).toHaveText('1 Mitarbeiter-Einsatz mit Konflikt');
  await expect(suchen).toHaveCount(1);
  await expect(tafel.getByTestId('planer-ersatz-zelle')).toHaveCount(1);

  // Badges im Chip: Icon, Symbol und Text — Wegezeit kennt das Board, Horizont und Bedienpflicht der Server.
  const wegezeit = tafel.getByTestId('planer-badge-wegezeit');
  await expect(wegezeit).toHaveCount(1);
  await expect(wegezeit).toHaveAttribute('title', WEGEZEIT_TEXT);
  await expect(wegezeit.getByText('Wegezeit knapp')).toBeVisible();
  const horizont = tafel.getByTestId('planer-badge-horizont');
  await expect(horizont).toHaveCount(1);
  await expect(horizont.getByText('Außerhalb des Horizonts')).toBeVisible();
  const pflicht = tafel.getByTestId('planer-badge-qualifikation');
  await expect(pflicht).toHaveCount(1);
  await expect(pflicht.getByText('Bedienpflicht fehlt')).toBeVisible();
  await badgeKontrast(page, 'hell');

  if (project === 'mobil') await banner.scrollIntoViewIfNeeded();
  await schuss(page, 'slice2-tafel', project);
  for (const [name, badge] of [['wegezeit', wegezeit], ['horizont', horizont], ['bedienpflicht', pflicht]] as const) {
    await badge.evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'center' }));
    await schuss(page, `slice2-badges-${name}`, project);
  }

  // Auftragsplaner: derselbe Hinweis unter dem Eintrag des Auftrags.
  await page.getByTestId('planer-mode-auftraege').click();
  const auftragsBadge = page.getByTestId('planer-badge-wegezeit');
  await expect(auftragsBadge).toHaveCount(1);
  expect(await kontrastVerstoesse(page, '[data-testid="planer-badge-wegezeit"]'), 'Kontrast Auftragsplaner hell').toEqual([]);
  await auftragsBadge.scrollIntoViewIfNeeded();
  await schuss(page, 'slice2-auftragsplaner', project);
  await page.getByTestId('planer-mode-board').click();
  await expect(tafel.getByText('Anna Schmitt')).toBeVisible();

  const oeffner = page.getByTestId('planer-woche-kopieren-oeffnen');
  const klonDialog = page.getByTestId('planer-woche-kopieren-dialog');
  const vorschau = async () => {
    await oeffner.click();
    await expect(klonDialog).toBeVisible();
    await expect(page.getByTestId('planer-woche-kopieren-quelle')).toBeFocused();
    await expect(page.getByTestId('planer-woche-kopieren-quelle')).toHaveValue(MONTAG);
    await page.getByTestId('planer-woche-kopieren-vorschau').click();
    await expect(page.getByTestId('planer-woche-kopieren-uebernommen').locator('li')).toHaveCount(3);
    await expect(page.getByTestId('planer-woche-kopieren-uebersprungen').locator('li')).toHaveCount(2);
    await expect(page.getByTestId('planer-woche-kopieren-uebernehmen')).toHaveText('3 Einsätze übernehmen');
  };

  await vorschau();
  await schuss(page, 'slice2-woche-kopieren', project);
  expect(await kontrastVerstoesse(page, '[role="dialog"]'), 'Kontrast Woche kopieren hell').toEqual([]);
  await fokusBleibt(page, klonDialog, 24);
  expect(await page.evaluate(() => document.body.style.overflow), 'Seite hinter dem Dialog scrollt nicht').toBe('hidden');
  await page.keyboard.press('Escape');
  await expect(klonDialog).toHaveCount(0);
  await expect(oeffner).toBeFocused();

  // Ersatz-Assistent vom Banner: Konflikt, freie Kandidaten, Übertragen.
  await suchen.click();
  const ersatz = page.getByTestId('planer-ersatz-dialog');
  await expect(ersatz.getByRole('heading')).toHaveText('Ersatz für Werkhalle 2');
  await expect(ersatz.getByTestId('planer-ersatz-kandidat')).toHaveCount(2);
  await expect(ersatz.getByText('Mitarbeiter ist im selben Slot doppelt eingeteilt')).toBeVisible();
  await schuss(page, 'slice2-ersatz', project);
  expect(await kontrastVerstoesse(page, '[role="dialog"]'), 'Kontrast Ersatz hell').toEqual([]);
  await fokusBleibt(page, ersatz, 24);
  await page.keyboard.press('Escape');
  await expect(ersatz).toHaveCount(0);
  await expect(suchen).toBeFocused();
  expect(await page.evaluate(() => document.body.style.overflow)).toBe('');

  // Dunkelmodus wird beim Start gelesen — deshalb neu laden.
  await dunkel(page);
  await expect(banner).toBeVisible();
  await expect(pflicht).toHaveCount(1);
  await badgeKontrast(page, 'dunkel');
  if (project === 'mobil') await banner.scrollIntoViewIfNeeded();
  await schuss(page, 'slice2-tafel-dunkel', project);
  await pflicht.evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'center' }));
  await schuss(page, 'slice2-badges-bedienpflicht-dunkel', project);

  await page.getByTestId('planer-mode-auftraege').click();
  await expect(auftragsBadge).toHaveCount(1);
  expect(await kontrastVerstoesse(page, '[data-testid="planer-badge-wegezeit"]'), 'Kontrast Auftragsplaner dunkel').toEqual([]);
  await auftragsBadge.scrollIntoViewIfNeeded();
  await schuss(page, 'slice2-auftragsplaner-dunkel', project);
  await page.getByTestId('planer-mode-board').click();

  await vorschau();
  await schuss(page, 'slice2-woche-kopieren-dunkel', project);
  expect(await kontrastVerstoesse(page, '[role="dialog"]'), 'Kontrast Woche kopieren dunkel').toEqual([]);
  await page.keyboard.press('Escape');
  await expect(klonDialog).toHaveCount(0);

  // Der echte Transfer: ein PUT auf den Einsatz — der Mitarbeiter wechselt, alles andere bleibt.
  await suchen.click();
  await expect(ersatz.getByTestId('planer-ersatz-kandidat')).toHaveCount(2);
  await schuss(page, 'slice2-ersatz-dunkel', project);
  expect(await kontrastVerstoesse(page, '[role="dialog"]'), 'Kontrast Ersatz dunkel').toEqual([]);
  const put = page.waitForRequest((r) => r.method() === 'PUT' && r.url().includes('/planungstafel/einsaetze/'));
  await ersatz.locator(`[data-mitarbeiter-id="${CEM}"]`).getByTestId('planer-ersatz-uebertragen').click();
  expect((await put).postDataJSON()).toMatchObject({
    mitarbeiter_id: CEM, ressource_id: null, datum: DONNERSTAG, slot: 'tag', auftrag_id: AUFTRAG_HALLE,
    // Die Kolonne gehoert dem Mitarbeiter: Cem ist in Kolonne B, nicht in Annas A.
    kolonne_id: KOLLONNE_B,
  });
  await expect(ersatz).toHaveCount(0);
  // Der Konflikt ist gelöst: Banner und Dreieck verschwinden, die Meldung nennt von → auf.
  await expect(banner).toHaveCount(0);
  await expect(tafel.getByTestId('planer-ersatz-zelle')).toHaveCount(0);
  await expect(page.getByText('von Anna Schmitt auf Cem Yilmaz übertragen.')).toBeVisible();

  // Das echte Kopieren: erst die Vorschau, dann ein Aufruf ohne dry_run.
  await vorschau();
  await page.getByTestId('planer-woche-kopieren-uebernehmen').click();
  await expect(page.getByTestId('planer-woche-kopieren-ergebnis')).toHaveText(
    `3 Einsätze in die Woche vom 14.12.2026 kopiert, 2 übersprungen.`,
  );
  await expect(page.getByTestId('planer-woche-kopieren-uebernehmen')).toHaveCount(0);
  expect(kopierAnfragen).toEqual([
    { quell_von: MONTAG, ziel_von: NAECHSTE_WOCHE, dry_run: true },
    { quell_von: MONTAG, ziel_von: NAECHSTE_WOCHE, dry_run: true },
    { quell_von: MONTAG, ziel_von: NAECHSTE_WOCHE, dry_run: true },
    { quell_von: MONTAG, ziel_von: NAECHSTE_WOCHE, dry_run: false },
  ]);
});
