/**
 * #122 – Jahresfeld leeren führt zu jahr=0, 422 mit englischem Rohtext und veraltetem Stand.
 *
 * Szenario: Hinter dem Jahresfeld stand `setJahr(Number(e.target.value))`. Ein
 * geleertes Feld wurde so zu 0, jedes getippte Zwischen-„2“ zu 2; die Anfragen
 * liefen mit diesem Jahr zum Server: 422 mit englischem Pydantic-Text, und wo
 * der Service ein Jahr von 0 als „nicht gesetzt“ behandelte, der Stand des
 * laufenden Jahres unter der Überschrift „(0)“. Betroffen: Urlaubskonto,
 * Abwesenheiten, Monatsabschluss.
 *
 * Die App läuft als Vite-Dev-Server, alle API-Antworten kommen aus
 * fix-122-fixtures.ts (Jahres-Validierung wie im Backend nachgebildet).
 */
import { test, expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {
  fehlerBanner,
  jahresFeld,
  jahrTippen,
  keinFehler,
  ruhig,
  seiteOeffnen,
  type Anfrage,
  type Server,
} from './fix-122-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-122-jahresfeld');

/** Pfade, die die drei Seiten mit dem Jahr aus dem Feld aufrufen. */
const JAHRES_PFADE = [
  '/urlaubskonten/me',
  '/urlaubskonten',
  '/urlaubskonten/bewegungen',
  '/abwesenheiten',
  '/monatsabschluesse/status',
  '/monatsabschluesse/periode-cockpit',
];

async function foto(page: Page, projekt: string, name: string): Promise<void> {
  await page.screenshot({ path: path.join(AUSGABE, `${projekt}-${name}.png`) });
}

/** Messwerte je Schritt für den QA-Bericht (ein JSON pro Projekt). */
function bericht(projekt: string, name: string, inhalt: unknown): void {
  fs.mkdirSync(AUSGABE, { recursive: true });
  const datei = path.join(AUSGABE, `bericht-${projekt}.json`);
  const alt: Record<string, unknown> = fs.existsSync(datei)
    ? JSON.parse(fs.readFileSync(datei, 'utf8'))
    : {};
  fs.writeFileSync(datei, JSON.stringify({ ...alt, [name]: inhalt }, null, 2));
}

/** Mobil wie beim QA-Lauf des Tickets: dunkles Farbschema. */
async function farbschema(page: Page, projekt: string): Promise<void> {
  await page.emulateMedia({ colorScheme: projekt === 'mobil' ? 'dark' : 'light' });
}

/** Das Jahr, mit dem die Seite startet (laufendes Jahr), und das Jahr davor. */
async function jahreLesen(page: Page): Promise<{ jahr: number; alt: number }> {
  const jahr = Number(await jahresFeld(page).inputValue());
  return { jahr, alt: jahr - 1 };
}

/** Anfragen an jahresabhängige Pfade seit `stand` (Beginn des Schritts). */
function jahrAnfragen(server: Server, stand: number): Anfrage[] {
  return server.protokoll.slice(stand).filter((a) => JAHRES_PFADE.includes(a.pfad));
}

function jahreSeit(server: Server, stand: number, pfad: string): (string | null)[] {
  return jahrAnfragen(server, stand)
    .filter((a) => a.pfad === pfad)
    .map((a) => a.jahr);
}

async function messung(page: Page, server: Server, stand: number): Promise<unknown> {
  return {
    jahrAnfragen: jahrAnfragen(server, stand),
    banner: await fehlerBanner(page).allTextContents(),
    feld: await jahresFeld(page).inputValue(),
  };
}

test.describe('Urlaubskonto', () => {
  test('geleertes Jahresfeld löst keine Anfrage aus und zeigt keinen Fehler', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteOeffnen(page, '/urlaubskonto');
    const feld = jahresFeld(page);
    const { jahr } = await jahreLesen(page);

    await expect(page.getByRole('heading', { name: `Mein Urlaubsstand ${jahr}` })).toBeVisible();
    await expect(page.getByText(`Korrektur ${jahr}`)).toBeVisible();

    const stand = server.protokoll.length;
    await feld.fill('');
    await ruhig(page, server);

    // vorher: „Urlaubskonten aller Mitarbeiter (0)“, zwei Banner mit
    // „Input should be greater than or equal to 2000“, die Karten beim alten Stand
    await keinFehler(page, 'Feld geleert');
    await expect(page.getByRole('heading', { name: `Urlaubskonten aller Mitarbeiter (${jahr})` })).toBeVisible();
    await expect(page.getByRole('heading', { name: `Mein Urlaubsstand ${jahr}` })).toBeVisible();
    expect(jahrAnfragen(server, stand)).toEqual([]);

    bericht(projekt, 'urlaubskonto-feld-leer', await messung(page, server, stand));
    await foto(page, projekt, '1-urlaubskonto-feld-leer');
  });

  test('Neues Jahr tippen lädt nur das fertige Jahr, Verlassen stellt das letzte Jahr her', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteOeffnen(page, '/urlaubskonto');
    const feld = jahresFeld(page);
    const { jahr, alt } = await jahreLesen(page);
    await expect(page.getByText(`Korrektur ${jahr}`)).toBeVisible();

    const stand = server.protokoll.length;

    // ein Jahr außerhalb des Bereichs wird nicht angefragt
    await jahrTippen(page, feld, '1999');
    await ruhig(page, server);
    await keinFehler(page, 'Jahr außerhalb des Bereichs');
    expect(jahrAnfragen(server, stand)).toEqual([]);
    await feld.blur();
    await expect(feld).toHaveValue(String(jahr));

    await jahrTippen(page, feld, String(alt));

    await expect(page.getByRole('heading', { name: `Mein Urlaubsstand ${alt}` })).toBeVisible();
    await expect(page.getByText(`Korrektur ${alt}`)).toBeVisible();
    await keinFehler(page, 'Jahr getippt');
    // vorher: Anfragen für 2, 20, 202, 1999 – jeder Zwischenstand ein 422
    expect(jahreSeit(server, stand, '/urlaubskonten/me')).toEqual([String(alt)]);
    expect(jahreSeit(server, stand, '/urlaubskonten')).toEqual([String(alt)]);
    expect(jahreSeit(server, stand, '/urlaubskonten/bewegungen')).toEqual([String(alt)]);
    bericht(projekt, 'urlaubskonto-jahr-getippt', await messung(page, server, stand));

    await feld.fill('');
    await feld.blur();
    await expect(feld).toHaveValue(String(alt));
    await expect(page.getByRole('heading', { name: `Mein Urlaubsstand ${alt}` })).toBeVisible();
    expect(jahrAnfragen(server, stand)).toHaveLength(3);

    await foto(page, projekt, '2-urlaubskonto-jahr-gewechselt');
  });

  test('Serverfehler erscheinen auf Deutsch und räumen den alten Stand ab', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteOeffnen(page, '/urlaubskonto');
    const feld = jahresFeld(page);
    const { jahr, alt } = await jahreLesen(page);
    await expect(page.getByText(`Korrektur ${jahr}`)).toBeVisible();

    // 422 aus dem Ledger-Formular: der Standardtext von Pydantic, auf Deutsch
    const formular = page.locator('form').filter({ has: page.getByRole('button', { name: /Buchen/ }) });
    // die Labels des Formulars sind nicht mit den Feldern verknüpft, daher der Placeholder
    await formular.getByPlaceholder('z. B. Abgeltung bei Austritt').fill('x'.repeat(501));
    await formular.getByRole('button', { name: /Buchen/ }).click();
    // vorher: „String should have at most 500 characters“
    const text = '„grund“ darf höchstens 500 Zeichen lang sein';
    await expect(page.getByRole('alert').filter({ hasText: text })).toBeVisible();
    bericht(projekt, 'urlaubskonto-ledger-422', { banner: await fehlerBanner(page).allTextContents() });
    await foto(page, projekt, '3-urlaubskonto-ledger-422');

    // 500 beim Jahreswechsel: nichts vom vorigen Jahr bleibt stehen
    for (const pfad of ['/urlaubskonten/me', '/urlaubskonten', '/urlaubskonten/bewegungen']) {
      server.defekt.add(pfad);
    }
    const stand = server.protokoll.length;
    await jahrTippen(page, feld, String(alt));
    await expect(page.getByRole('alert').filter({ hasText: 'HTTP 500' }).first()).toBeVisible();
    // vorher: die Ledger-Zeile „Korrektur <jahr>“ blieb unter dem Fehlerbanner stehen
    await expect(page.getByRole('heading', { name: /Mein Urlaubsstand/ })).toHaveCount(0);
    await expect(page.getByText(`Korrektur ${jahr}`)).toHaveCount(0);
    await expect(page.getByText('#101')).toHaveCount(0);
    bericht(projekt, 'urlaubskonto-serverfehler', await messung(page, server, stand));
    await foto(page, projekt, '4-urlaubskonto-serverfehler');

    // Es geht weiter: das nächste gültige Jahr lädt wieder
    server.defekt.clear();
    await jahrTippen(page, feld, String(jahr));
    await expect(page.getByRole('heading', { name: `Mein Urlaubsstand ${jahr}` })).toBeVisible();
    await expect(page.getByText(`Korrektur ${jahr}`)).toBeVisible();
    await keinFehler(page, 'Wiederhergestellt');
  });
});

test('Abwesenheiten: Jahresfeld ohne jahr=0, Fehler räumt den Katalog ab', async ({ page }, testInfo) => {
  const projekt = testInfo.project.name;
  await farbschema(page, projekt);
  const server = await seiteOeffnen(page, '/abwesenheiten');
  const feld = jahresFeld(page);
  const { jahr, alt } = await jahreLesen(page);

  await expect(page.getByRole('heading', { name: `Betriebsferien ${jahr}` })).toBeVisible();
  await expect(page.getByText('Erholungsurlaub').first()).toBeVisible();

  let stand = server.protokoll.length;
  await feld.fill('');
  await ruhig(page, server);
  // vorher: Überschrift „Betriebsferien 0“ über den Daten des laufenden Jahres
  await keinFehler(page, 'Feld geleert');
  await expect(page.getByRole('heading', { name: `Betriebsferien ${jahr}` })).toBeVisible();
  expect(jahrAnfragen(server, stand)).toEqual([]);
  bericht(projekt, 'abwesenheiten-feld-leer', await messung(page, server, stand));

  await feld.blur();
  await expect(feld).toHaveValue(String(jahr));

  stand = server.protokoll.length;
  await jahrTippen(page, feld, String(alt));
  await expect(page.getByRole('heading', { name: `Betriebsferien ${alt}` })).toBeVisible();
  await keinFehler(page, 'Jahr getippt');
  expect(jahreSeit(server, stand, '/abwesenheiten')).toEqual([String(alt)]);
  await foto(page, projekt, '5-abwesenheiten-jahr-gewechselt');

  server.defekt.add('/abwesenheiten');
  stand = server.protokoll.length;
  await jahrTippen(page, feld, String(jahr));
  await expect(page.getByRole('alert').filter({ hasText: 'HTTP 500' })).toBeVisible();
  // vorher: der Eintrag „Betriebsferien <alt>“ blieb unter dem Fehlerbanner stehen
  await expect(page.getByText(`Betriebsferien ${alt}`, { exact: true })).toHaveCount(0);
  await expect(page.getByText('Erholungsurlaub')).toHaveCount(0);
  bericht(projekt, 'abwesenheiten-serverfehler', await messung(page, server, stand));
  await foto(page, projekt, '6-abwesenheiten-serverfehler');
});

test('Monatsabschluss: Jahresfeld ohne jahr=0, Fehler räumt den Cockpit ab', async ({ page }, testInfo) => {
  const projekt = testInfo.project.name;
  await farbschema(page, projekt);
  const server = await seiteOeffnen(page, '/monatsabschluss');
  const feld = jahresFeld(page);
  const { jahr, alt } = await jahreLesen(page);

  // die Zeile gibt es als Mobil-Karte (auf dem Desktop versteckt) und in der Tabelle
  const zeile = page.getByText('Max Mustermann', { exact: true }).filter({ visible: true });
  await expect(zeile.first()).toBeVisible();
  await ruhig(page, server);

  let stand = server.protokoll.length;
  await feld.fill('');
  await ruhig(page, server);
  // vorher: zwei 422 (status, periode-cockpit) und ein Banner mit englischem Text
  await keinFehler(page, 'Feld geleert');
  expect(jahrAnfragen(server, stand)).toEqual([]);
  await expect(zeile.first()).toBeVisible();
  bericht(projekt, 'monatsabschluss-feld-leer', await messung(page, server, stand));

  await feld.blur();
  await expect(feld).toHaveValue(String(jahr));

  stand = server.protokoll.length;
  await jahrTippen(page, feld, String(alt));
  await expect
    .poll(() => jahreSeit(server, stand, '/monatsabschluesse/periode-cockpit'))
    .toEqual([String(alt)]);
  expect(jahreSeit(server, stand, '/monatsabschluesse/status')).toEqual([String(alt)]);
  await keinFehler(page, 'Jahr getippt');
  await expect(zeile.first()).toBeVisible();
  bericht(projekt, 'monatsabschluss-jahr-getippt', await messung(page, server, stand));

  server.defekt.add('/monatsabschluesse/status');
  stand = server.protokoll.length;
  await jahrTippen(page, feld, String(jahr));
  await expect(page.getByRole('alert').filter({ hasText: 'HTTP 500' })).toBeVisible();
  // vorher: die Cockpit-Zeile „Max Mustermann“ blieb unter dem Fehlerbanner stehen
  await expect(page.getByText('Max Mustermann')).toHaveCount(0);
  bericht(projekt, 'monatsabschluss-serverfehler', await messung(page, server, stand));
  await foto(page, projekt, '7-monatsabschluss-serverfehler');
});
