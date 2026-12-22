/**
 * #222 – a deputy who left the company stays visible and is saved as chosen.
 *
 * Guided route, as the admin takes it: /urlaubskonto → the row of Nina names
 * her deputy Ben with the addition "(ausgeschieden)" → Bearbeiten: the select
 * shows "Ben Bande (ausgeschieden)", although the employees no longer list him →
 * Änderungen speichern, unchanged, sends Ben → Bearbeiten: Tom Teilzeit →
 * save sends Tom → Bearbeiten: "— kein Vertreter —" → save sends null and the
 * row shows no deputy. Then the help names the rule.
 *
 * Before the fix the row showed no deputy and the select showed nothing, while
 * the form still sent Ben's id.
 *
 * The app runs as Vite dev server. The answers come from
 * urlaubskonto-vertreter-222-fixtures.ts, transcripts of the real backend
 * – or, with TIMESTAMPS_E2E_TOKEN, from the real backend itself (seeded once
 * with live_stack.py vorbereiten), reached over the proxy of the dev server
 * (VITE_API_BASE_URL = dev server, VITE_API_URL = backend): called up
 * directly, the browser rejects the answers (CORS).
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { keinFehler } from './fix-122-fixtures';
import { textMessen, seitenUeberlauf, type Textmass } from './textmessung';
import { BEN_ID, LAUFEND, TOM_ID, VERFALL } from './urlaubskonto-vertreter-222-daten';
import {
  appOeffnen,
  deDatum,
  kontenzeile,
  serverSchliessen,
  tage,
  vertreterFuss,
  type Server,
} from './urlaubskonto-vertreter-222-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-222-urlaubskonto-vertreter');
const KONTEN = 'section[aria-labelledby="konten-heading"]';
const KEINER = '— kein Vertreter —';
const HINWEIS_TITEL = 'Der Vertreter ist ausgeschieden – eine andere Person als Vertreter wählen';

async function foto(ziel: Locator, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  await ziel.scrollIntoViewIfNeeded();
  await ziel.screenshot({ path: path.join(AUSGABE, `${projekt}-${name}.png`) });
}

/** Measured values per step for the QA report (one JSON per project). */
function bericht(projekt: string, name: string, inhalt: unknown): void {
  fs.mkdirSync(AUSGABE, { recursive: true });
  const datei = path.join(AUSGABE, `bericht-${projekt}.json`);
  const alt: Record<string, unknown> = fs.existsSync(datei)
    ? JSON.parse(fs.readFileSync(datei, 'utf8'))
    : {};
  fs.writeFileSync(datei, JSON.stringify({ ...alt, [name]: inhalt }, null, 2));
}

/** Mobile as tested in the evening: dark colour scheme. */
async function farbschema(page: Page, projekt: string): Promise<void> {
  await page.emulateMedia({ colorScheme: projekt === 'mobil' ? 'dark' : 'light' });
}

/** Cells of an account row: Mitarbeiter, Anspruch, Anteilig, Übertrag, Korrekturen, Verbraucht, Verbleibend, Verfall, Aktion. Nothing taken. */
function zeilenText(name: string | RegExp, anspruch: number): (string | RegExp)[] {
  return [
    name,
    tage(anspruch),
    tage(anspruch),
    tage(0),
    '0,0 Tage',
    tage(0),
    tage(anspruch),
    deDatum(VERFALL),
    'Bearbeiten',
  ];
}

/** The bodies of the saves, in order (the live backend gives the account its own id). */
function speicherungen(server: Server): Record<string, unknown>[] {
  return server.anfragen
    .filter((a) => a.methode === 'PATCH' && a.pfad.startsWith('/urlaubskonten/'))
    .map((a) => a.body as Record<string, unknown>);
}

async function hilfeKarte(page: Page): Promise<Locator> {
  await page.goto('/hilfe', { waitUntil: 'domcontentloaded' });
  await page.getByRole('searchbox', { name: 'Hilfe durchsuchen' }).fill('Urlaubskonto');
  const module = page.locator('section[aria-labelledby="module-heading"]');
  return module.locator(':scope > div > *').filter({ hasText: 'Admins legen je Mitarbeiter und Jahr ein Konto an' });
}

/** On the phone the table scrolls sideways, and Bearbeiten rolls it: pictures start at the column of the names. */
async function tabelleNachLinks(page: Page): Promise<void> {
  await page.getByTestId('urlaubskonten-admin-scroll').evaluate((el) => el.scrollTo({ left: 0 }));
}

// The help page still sends requests when a test is over, see serverSchliessen.
test.afterEach(async ({ page }) => {
  await serverSchliessen(page);
});

test.describe('#222 Urlaubskonto: ein ausgeschiedener Vertreter bleibt sichtbar und wird so gespeichert, wie er gewählt ist', () => {
  test('Admin: Tabelle und Formular nennen Ben, jedes Speichern trägt die gewählte Person', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page);
    const abschnitt = page.locator(KONTEN);
    const nina = kontenzeile(page, 'Nina Neu');
    const mitBen = /^Nina Neu\s+Vertreter: Ben Bande \(ausgeschieden\)$/;
    const gespeichert = `Urlaubskonto für Nina Neu (${LAUFEND}) gespeichert.`;
    const startGroesse = page.viewportSize();
    if (!startGroesse) throw new Error('Viewport des Projekts unbekannt');

    // 1. The list names the deputy who left, with his mark; Nina herself is not marked.
    await expect(page.getByRole('heading', { name: `Urlaubskonten aller Mitarbeiter (${LAUFEND})` })).toBeVisible();
    await expect(nina.locator('td')).toHaveText(zeilenText(mitBen, 20));
    await expect(kontenzeile(page, 'Alex Admin').locator('td')).toHaveText(
      zeilenText(/^Alex Admin\s+Vertreter: Nina Neu$/, 30)
    );
    await expect(kontenzeile(page, 'Tom Teilzeit').locator('td')).toHaveText(zeilenText('Tom Teilzeit', 15));
    const fuss = vertreterFuss(nina);
    const zusatz = fuss.locator('span', { hasText: '(ausgeschieden)' });
    await expect(zusatz).toHaveCount(1);
    await expect(zusatz).toHaveAttribute('title', HINWEIS_TITEL);
    // The addition belongs to the deputy line: the name line says nothing about it.
    await expect(nina.locator('td').first().locator('div').first()).not.toContainText(/ausgeschieden/i);
    await foto(abschnitt, projekt, '1-konten-ben');

    // 2. The cause: the selectable employees no longer carry Ben.
    const anlage = page.getByTestId('urlaubskonto-create-form').getByLabel('Vertreter (optional)');
    await expect(anlage.locator('option')).toHaveText([KEINER, 'Alex Admin', 'Nina Neu', 'Tom Teilzeit']);

    // 3. Bearbeiten: the select shows Ben with his mark and carries his id.
    const bearbeiten = nina.getByRole('button', { name: 'Urlaubskonto von Nina Neu bearbeiten' });
    await bearbeiten.click();
    const edit = page.getByTestId('urlaubskonto-edit-form');
    // (The label wraps the select; its text carries the options, so not exact.)
    const wahl = edit.getByLabel('Vertreter');
    await expect(edit.getByRole('heading')).toHaveText(`Konto bearbeiten: Nina Neu (${LAUFEND})`);
    await expect(wahl).toHaveValue(BEN_ID);
    await expect(wahl.locator('option:checked')).toHaveText('Ben Bande (ausgeschieden)');
    await expect(wahl.locator('option')).toHaveText([
      KEINER,
      'Ben Bande (ausgeschieden)',
      'Alex Admin',
      'Tom Teilzeit',
    ]);

    // Desktop: 1440 px and the narrowest three-column width. Mobile: Pixel 7 and a 390 px phone.
    const breiten: [number, number][] =
      projekt === 'mobil'
        ? [
            [412, 915],
            [390, 844],
          ]
        : [
            [1440, 900],
            [1024, 768],
          ];
    const masse: Record<string, Textmass> = {};
    const kisten: Record<string, unknown> = {};
    const speichern = edit.getByRole('button', { name: 'Änderungen speichern' });
    for (const [breite, hoehe] of breiten) {
      await page.setViewportSize({ width: breite, height: hoehe });
      for (const [name, ziel] of [
        ['vertreter-fuss', fuss],
        ['zusatz', zusatz],
        ['select', wahl],
      ] as const) {
        const messwert = await textMessen(ziel);
        masse[`${breite}px ${name}`] = messwert;
        expect(messwert.kontrast, `${breite}px: Kontrast ${name}`).toBeGreaterThanOrEqual(4.5);
        expect(messwert.verdeckt, `${breite}px: ${name} verdeckt`).toBeNull();
        const kiste = await ziel.boundingBox();
        if (!kiste) throw new Error(`${breite}px: ${name} ohne Box`);
        kisten[`${breite}px ${name}`] = kiste;
        expect(kiste.x, `${breite}px: ${name} ragt links hinaus`).toBeGreaterThanOrEqual(0);
        expect(kiste.x + kiste.width, `${breite}px: ${name} ragt rechts hinaus`).toBeLessThanOrEqual(breite);
      }
      expect(await seitenUeberlauf(page), `${breite}px: Seite breiter als der Bildschirm`).toBeLessThanOrEqual(0);
      // Bearbeiten and the measurements scrolled the table sideways.
      await tabelleNachLinks(page);
      await foto(abschnitt.locator('div.overflow-hidden').first(), projekt, `1-konten-ben-${breite}`);
      await foto(edit, projekt, `2-formular-ben-${breite}`);
      // The phone keeps the navigation at the lower edge: centred, the save button must lie free of it.
      const speichernFrei = await textMessen(speichern);
      masse[`${breite}px speichern`] = speichernFrei;
      expect(speichernFrei.verdeckt, `${breite}px: Speichern verdeckt`).toBeNull();
      fs.mkdirSync(AUSGABE, { recursive: true });
      await page.screenshot({ path: path.join(AUSGABE, `${projekt}-2-formular-speichern-${breite}.png`) });
    }
    await page.setViewportSize(startGroesse);

    // 4. Saved unchanged: Ben stays, and the request says so.
    await speichern.click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(gespeichert);
    await expect(edit).toHaveCount(0);
    await expect(nina.locator('td')).toHaveText(zeilenText(mitBen, 20));
    expect(speicherungen(server)[0]).toMatchObject({ jahresanspruch_tage: 20, uebertrag_tage: 0, vertreter_id: BEN_ID });
    await keinFehler(page, 'nach dem Speichern');
    await tabelleNachLinks(page);
    await foto(abschnitt, projekt, '3-konten-gespeichert');

    // 5. Another person: the select offers the active employees, the request carries Tom.
    await bearbeiten.click();
    await expect(wahl).toHaveValue(BEN_ID);
    await wahl.selectOption({ label: 'Tom Teilzeit' });
    await speichern.click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(gespeichert);
    await expect(nina.locator('td')).toHaveText(zeilenText(/^Nina Neu\s+Vertreter: Tom Teilzeit$/, 20));
    await expect(nina.locator('td').first().locator('span', { hasText: /ausgeschieden/i })).toHaveCount(0);
    await expect(kontenzeile(page, 'Alex Admin').locator('td')).toHaveText(
      zeilenText(/^Alex Admin\s+Vertreter: Nina Neu$/, 30)
    );
    await tabelleNachLinks(page);
    await foto(abschnitt, projekt, '4-konten-tom');

    // 6. No deputy: only now the row loses the line.
    await bearbeiten.click();
    await expect(wahl).toHaveValue(TOM_ID);
    await wahl.selectOption('');
    await speichern.click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(gespeichert);
    await expect(nina.locator('td')).toHaveText(zeilenText('Nina Neu', 20));
    await expect(vertreterFuss(nina)).toHaveCount(0);
    await keinFehler(page, 'am Ende');
    await tabelleNachLinks(page);
    await foto(abschnitt, projekt, '5-konten-keiner');

    // Every save carried what the select showed.
    expect(speicherungen(server).map((b) => b.vertreter_id)).toEqual([BEN_ID, TOM_ID, null]);
    // The page read the list again after every save.
    const folge = server.anfragen
      .filter((a) => a.pfad === '/urlaubskonten' || (a.methode === 'PATCH' && a.pfad.startsWith('/urlaubskonten/')))
      .map((a) => a.methode)
      // The dev server mounts the page twice (React StrictMode): two reads in a row count as one.
      .filter((m, i, alle) => m !== 'GET' || alle[i - 1] !== 'GET');
    expect(folge).toEqual(['GET', 'PATCH', 'GET', 'PATCH', 'GET', 'PATCH', 'GET']);

    bericht(projekt, 'admin', { live: server.live, speicherungen: speicherungen(server), masse, kisten });
    if (server.live) {
      fs.writeFileSync(
        path.join(AUSGABE, `live-mitschnitt-admin-${projekt}.json`),
        JSON.stringify(server.antworten, null, 2)
      );
    }
  });

  test('Hilfe: der Admin-Schritt des Moduls nennt die Regel', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    await appOeffnen(page);

    const karte = await hilfeKarte(page);
    await expect(karte).toHaveCount(1);
    await expect(karte).toContainText('Scheidet er aus, bleibt er eingetragen und ist in Tabelle und Bearbeiten-Formular mit „ausgeschieden“ gekennzeichnet.');
    await expect(karte).toContainText('Speichern Sie das Formular unverändert, bleibt er Vertreter – wählen Sie dort eine andere Person oder „— kein Vertreter —“.');

    const messwert = await textMessen(karte);
    expect(messwert.kontrast, 'Kontrast der Karte').toBeGreaterThanOrEqual(4.5);
    expect(messwert.verdeckt, 'Karte verdeckt').toBeNull();
    expect(await seitenUeberlauf(page), 'Seite breiter als der Bildschirm').toBeLessThanOrEqual(1);
    await foto(karte, projekt, '6-hilfe');
    bericht(projekt, 'hilfe', { masse: messwert });
  });
});
