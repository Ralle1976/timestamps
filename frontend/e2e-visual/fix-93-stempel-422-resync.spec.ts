/**
 * #93 – Stempelkarte bleibt nach einem 422 des Stempelfolge-Gates (#90) veraltet.
 *
 * Szenario: Ein zweites Gerät hat inzwischen gestempelt. Diese Seite kennt nur
 * den alten Stand, ihr Stempel wird vom Gate abgelehnt. Danach müssen Karte,
 * Header-Leiste und Liste ohne Neuladen den Server-Stand zeigen, der Toast
 * den Grund nennen, und der Stempel-Weg muss sich fortsetzen lassen
 * (Pause → Pause beenden → Feierabend).
 *
 * Die App läuft als Vite-Dev-Server, alle API-Antworten kommen aus
 * fix-93-resync-fixtures.ts (Gate wie im Backend nachgebildet).
 */
import { test, expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {
  DISPONENT_USER,
  MA_USER,
  MELDUNG,
  karte,
  markieren,
  ohneNeuladen,
  seiteOeffnen,
  stempeln,
  toast,
  type Typ,
} from './fix-93-resync-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-93-resync');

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

/** Mobil wie am Abend getestet: dunkles Farbschema. */
async function farbschema(page: Page, projekt: string): Promise<void> {
  await page.emulateMedia({ colorScheme: projekt === 'mobil' ? 'dark' : 'light' });
}

interface Uebergang {
  name: string;
  anfang: Typ[];
  zweitesGeraet: Typ[];
  tippen: string;
  toast: string;
  badge: string;
  aktiv: string[];
  header: string;
}

/** Geschwister-Übergänge: gleiche Ursache, gleiche Wirkung wie der Hauptfall. */
const UEBGAENGE: Uebergang[] = [
  {
    name: 'Pause läuft bereits',
    anfang: ['kommen'],
    zweitesGeraet: ['pause_start'],
    tippen: 'pause-start',
    toast: MELDUNG.pauseLaueft,
    badge: 'Aktuell in der Pause',
    aktiv: ['pause-ende', 'gehen'],
    header: 'Pause beenden',
  },
  {
    name: 'Bereits ausgestempelt',
    anfang: ['kommen'],
    zweitesGeraet: ['gehen'],
    tippen: 'gehen',
    toast: MELDUNG.bereitsAusgestempelt,
    badge: 'Nicht eingestempelt',
    aktiv: ['kommen'],
    header: 'Arbeit starten',
  },
  {
    name: 'Kommen während Pause',
    anfang: [],
    zweitesGeraet: ['kommen', 'pause_start'],
    tippen: 'kommen',
    toast: MELDUNG.inPause,
    badge: 'Aktuell in der Pause',
    aktiv: ['pause-ende', 'gehen'],
    header: 'Pause beenden',
  },
  {
    name: 'Keine aktive Pause',
    anfang: ['kommen', 'pause_start'],
    zweitesGeraet: ['pause_ende'],
    tippen: 'pause-ende',
    toast: MELDUNG.keineAktivePause,
    badge: 'Eingestempelt — Arbeitszeit läuft',
    aktiv: ['pause-start', 'dienstgang', 'gehen'],
    header: 'Feierabend',
  },
];

test.describe('#93 Resync nach abgelehntem Stempel', () => {
  test('Dashboard: Karte zieht nach, Pause → Pause beenden → Feierabend ohne Neuladen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const { server, protokoll } = await seiteOeffnen(page, MA_USER, [], '/dashboard');
    const badge = page.getByTestId('stamp-status-badge');
    await expect(page.getByTestId('stamp-btn-kommen')).toBeEnabled();
    const vorher = await karte(page);
    expect(vorher).toEqual({ badge: 'Nicht eingestempelt', aktiv: ['kommen'] });
    await markieren(page);
    await foto(page, projekt, '1-karte-veraltet');

    // Zweites Gerät stempelt inzwischen "Kommen"; diese Seite erfährt es nicht.
    stempeln(server, 'kommen');
    await page.getByTestId('stamp-btn-kommen').click();
    await toast(page, MELDUNG.bereitsEingestempelt);

    // Der Kern von #93: ohne Neuladen zeigt die Karte den Server-Stand.
    await expect(badge).toHaveText('Eingestempelt — Arbeitszeit läuft');
    await expect(page.getByTestId('stamp-btn-kommen')).toHaveCount(0);
    await expect(page.getByTestId('header-stamp-primary')).toContainText('Feierabend');
    const nach422 = await karte(page);
    expect(nach422).toEqual({ badge: 'Eingestempelt — Arbeitszeit läuft', aktiv: ['pause-start', 'dienstgang', 'gehen'] });
    await ohneNeuladen(page, 'nach dem 422');
    await foto(page, projekt, '2-nach-422-karte-aktuell');

    // Der abgelehnte Stempel löst das Nachziehen aus: Tagesliste (100),
    // Statistikfenster (1000) und Listenbereich (50). Reihenfolge des Aufrufs
    // ist nicht festgelegt (zwei parallele Laden), deshalb als Menge.
    const clockins = protokoll.filter((z) => z.pfad === '/zeiterfassung/clockin');
    const fenster = protokoll
      .slice(protokoll.indexOf(clockins[0]) + 1)
      .filter((z) => z.method === 'GET' && z.pfad === '/zeiterfassung/history')
      .map((z) => Number(z.limit));
    const fensterNach422 = [...fenster.slice(0, 3)].sort((a, b) => a - b);
    expect(fensterNach422, 'History-Fenster nach dem 422').toEqual([50, 100, 1000]);

    // Der Stempel-Weg geht an derselben Stelle weiter.
    await page.getByTestId('stamp-btn-pause-start').click();
    await toast(page, 'Pause gestartet');
    await expect(badge).toHaveText('Aktuell in der Pause');
    await expect(page.getByTestId('stamp-btn-pause-ende')).toBeEnabled();
    await foto(page, projekt, '3-pause-aktiv');

    await page.getByTestId('stamp-btn-pause-ende').click();
    await expect(badge).toHaveText('Eingestempelt — Arbeitszeit läuft');

    await page.getByTestId('stamp-btn-gehen').click();
    await toast(page, 'Ausgestempelt — Feierabend erfasst');
    await expect(badge).toHaveText('Nicht eingestempelt');
    await expect(page.getByTestId('stamp-btn-kommen')).toBeEnabled();
    await ohneNeuladen(page, 'nach Feierabend');
    await foto(page, projekt, '4-feierabend');

    expect(server.eintraege.map((e) => e.typ)).toEqual(['gehen', 'pause_ende', 'pause_start', 'kommen']);
    const clockinStatus = protokoll.filter((z) => z.pfad === '/zeiterfassung/clockin').map((z) => z.status);
    expect(clockinStatus).toEqual([422, 200, 200, 200]);
    bericht(projekt, 'dashboard-stempel-weg', { vorher, toast: MELDUNG.bereitsEingestempelt, nach422, clockinStatus, historyFensterNach422: fensterNach422 });
  });

  for (const s of UEBGAENGE) {
    test(`Dashboard: ${s.name}`, async ({ page }, testInfo) => {
      const projekt = testInfo.project.name;
      await farbschema(page, projekt);
      const { server } = await seiteOeffnen(page, MA_USER, s.anfang, '/dashboard');
      const knopf = page.getByTestId(`stamp-btn-${s.tippen}`);
      await expect(knopf).toBeEnabled();
      const vorher = await karte(page);
      await markieren(page);
      s.zweitesGeraet.forEach((typ) => stempeln(server, typ));

      await knopf.click();
      await toast(page, s.toast);
      await expect(page.getByTestId('stamp-status-badge')).toHaveText(s.badge);
      const nachher = await karte(page);
      expect(nachher).toEqual({ badge: s.badge, aktiv: s.aktiv });
      await expect(page.getByTestId('header-stamp-primary')).toContainText(s.header);
      await ohneNeuladen(page, s.name);
      await foto(page, projekt, `uebergang-${s.tippen}`);
      bericht(projekt, `uebergang-${s.tippen}`, { vorher, toast: s.toast, nachher, header: s.header });
    });
  }

  test('Zeiterfassung: Liste zeigt den Stempel des zweiten Geräts, Toast nennt den Grund', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const { server } = await seiteOeffnen(page, MA_USER, [], '/time-tracking');
    await expect(page.getByText(/Keine Einträge im Zeitraum/)).toBeVisible();
    await expect(page.getByTestId('stamp-btn-kommen')).toBeEnabled();
    await markieren(page);
    stempeln(server, 'kommen');

    await page.getByTestId('stamp-btn-kommen').click();
    await toast(page, MELDUNG.bereitsEingestempelt);
    await expect(page.getByTestId('stamp-status-badge')).toHaveText('Eingestempelt — Arbeitszeit läuft');
    // Liste der Seite (Listenbereich, über setHistoryRange) folgt. Der Toast
    // trägt den Grund; der Inline-Hinweis des Stores weicht dem Laden, das
    // die neu eingehängte Zeile beim Einhängen startet (vorheriges Verhalten).
    await expect(page.getByText(/Keine Einträge im Zeitraum/)).toHaveCount(0);
    await expect(page.locator('[aria-label="Eintrag stornieren"]')).toHaveCount(1);
    await ohneNeuladen(page, 'Zeiterfassung');
    await page.locator('[aria-label="Eintrag stornieren"]').first().scrollIntoViewIfNeeded();
    await foto(page, projekt, '5-zeiterfassung-liste');
    bericht(projekt, 'zeiterfassung-liste', { eintraege: 1, toast: MELDUNG.bereitsEingestempelt });
  });

  test('Cockpit: Panel zieht nach ohne Neuladen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const { server } = await seiteOeffnen(page, DISPONENT_USER, [], '/cockpit');
    const primary = page.getByTestId('cockpit-stamp-primary');
    await expect(primary).toContainText('Einstempeln (Kommen)');
    await markieren(page);
    stempeln(server, 'kommen');

    await primary.click();
    await toast(page, MELDUNG.bereitsEingestempelt);
    await expect(primary).toContainText('Ausstempeln (Gehen)');
    await expect(page.getByTestId('cockpit-stamp-pause')).toBeEnabled();
    await expect(page.getByTestId('cockpit-meine-zeit-panel')).toContainText('Arbeitszeit läuft');
    await ohneNeuladen(page, 'Cockpit');
    await foto(page, projekt, '6-cockpit-panel');
    bericht(projekt, 'cockpit-panel', { vorher: 'Einstempeln (Kommen)', nachher: 'Ausstempeln (Gehen)', toast: MELDUNG.bereitsEingestempelt });
  });
});
