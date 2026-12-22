/**
 * #225 – accounts of closed years show their year-end balance: the transfer
 * of such a year counts until 31 December, not until today. Before, the
 * transfer was listed but left out of the total as soon as its expiry date
 * had passed (20 + 5 - 5 shown as 15).
 *
 * Guided route, as a user takes it: /urlaubskonto (current year) → year of
 * the page set to last year → the row of Nina goes up (20 + 5 - 5 = 20) →
 * Bearbeiten → Änderungen speichern (the list keeps the balance) → back to
 * the current year. Then the same as Nina: her own card for last year.
 *
 * The app runs as Vite dev server. The answers come from
 * urlaubskonto-vorjahr-issue225-fixtures.ts, transcripts of the real backend
 * – or, with TIMESTAMPS_E2E_TOKEN, from the real backend itself, reached over
 * the proxy of the dev server (VITE_API_BASE_URL = dev server, VITE_API_URL
 * = backend): called up directly, the browser rejects the answers (CORS).
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { jahresFeld, jahrTippen, keinFehler } from './fix-122-fixtures';
import { textMessen, seitenUeberlauf, type Textmass } from './textmessung';
import { LAUFEND, VERFALL_AKTUELL, VERFALL_VORJAHR, VORJAHR } from './urlaubskonto-vorjahr-issue225-daten';
import { appOeffnen, kontenzeile, deDatum, tage } from './urlaubskonto-vorjahr-issue225-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-225-urlaubskonto-vorjahr');
const STAND = 'section[aria-labelledby="stand-heading"]';
const KONTEN = 'section[aria-labelledby="konten-heading"]';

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

/** Cells of an account row: name, Anspruch, Anteilig, Übertrag, Korrekturen, Verbraucht, Verbleibend, Verfall, Aktion. */
function zeilenText(
  name: string,
  anspruch: number,
  uebertrag: number,
  verbraucht: number,
  verfall: string
): string[] {
  return [
    name,
    tage(anspruch),
    tage(anspruch),
    tage(uebertrag),
    '0,0 Tage',
    tage(verbraucht),
    tage(anspruch + uebertrag - verbraucht),
    deDatum(verfall),
    'Bearbeiten',
  ];
}

/** The six cards of the own balance: label, value and unit per card. */
function kartenTexte(anspruch: number, uebertrag: number, verbraucht: number): RegExp[] {
  const karte = (label: string, wert: number) =>
    new RegExp(`^${label}\\s*${wert.toFixed(1).replace('.', ',')}\\s*Tage$`);
  return [
    karte('Jahresanspruch', anspruch),
    karte('Anspruch anteilig', anspruch),
    karte('Übertrag Vorjahr', uebertrag),
    karte('Korrekturen \\(\\+/-\\)', 0),
    karte('Verbraucht', verbraucht),
    karte('Verbleibend', anspruch + uebertrag - verbraucht),
  ];
}

async function jahrWechseln(page: Page, jahr: number): Promise<void> {
  const feld = jahresFeld(page);
  await jahrTippen(page, feld, String(jahr));
  await expect(feld).toHaveValue(String(jahr));
}

test.describe('#225 Urlaubskonto: abgeschlossene Jahre zählen ihren Übertrag bis Jahresende', () => {
  test('Admin: die Vorjahreszeile geht auf, auch nach Bearbeiten und Speichern', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page, 'admin');
    const abschnitt = page.locator(KONTEN);
    const nina = kontenzeile(page, 'Nina Neu');
    const alex = kontenzeile(page, 'Alex Admin');
    // The live backend gives the account its own id, so the path is not compared.
    const patch = () =>
      server.anfragen.find((a) => a.methode === 'PATCH' && a.pfad.startsWith('/urlaubskonten/'))?.body;

    // 1. The current year is open all year and has no transfer.
    await expect(nina.locator('td')).toHaveText(zeilenText('Nina Neu', 20, 0, 0, VERFALL_AKTUELL));

    // 2. Last year: the transfer expired by now, but it belonged to that year.
    await jahrWechseln(page, VORJAHR);
    await expect(page.getByRole('heading', { name: `Urlaubskonten aller Mitarbeiter (${VORJAHR})` })).toBeVisible();
    await expect(nina.locator('td')).toHaveText(zeilenText('Nina Neu', 20, 5, 5, VERFALL_VORJAHR));
    await expect(alex.locator('td')).toHaveText(zeilenText('Alex Admin', 30, 3, 0, VERFALL_VORJAHR));
    await foto(abschnitt, projekt, '1-konten-vorjahr');
    if (projekt === 'mobil') {
      // On a phone the table scrolls sideways: the remaining days are not in
      // the first picture, so a second one brings them into view.
      await nina.locator('td').nth(6).scrollIntoViewIfNeeded();
      await foto(abschnitt, projekt, '1-konten-vorjahr-verbleibend');
    }

    // 3. The admin opens the account and saves it unchanged: the list keeps the balance.
    await nina.getByRole('button', { name: 'Urlaubskonto von Nina Neu bearbeiten' }).click();
    const edit = page.getByTestId('urlaubskonto-edit-form');
    await expect(edit.getByLabel('Übertrag (Tage)')).toHaveValue('5');
    await edit.getByRole('button', { name: 'Änderungen speichern' }).click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(
      `Urlaubskonto für Nina Neu (${VORJAHR}) gespeichert.`
    );
    await expect(nina.locator('td')).toHaveText(zeilenText('Nina Neu', 20, 5, 5, VERFALL_VORJAHR));
    expect(patch()).toMatchObject({ jahresanspruch_tage: 20, uebertrag_tage: 5 });
    await keinFehler(page, 'nach dem Speichern');
    await foto(abschnitt, projekt, '2-konten-gespeichert');

    // 4. Back to the current year.
    await jahrWechseln(page, LAUFEND);
    await expect(nina.locator('td')).toHaveText(zeilenText('Nina Neu', 20, 0, 0, VERFALL_AKTUELL));

    // Every request of the list and of /me carried the year on the page.
    const jahre = (pfad: string) =>
      server.anfragen.filter((a) => a.methode === 'GET' && a.pfad === pfad).map((a) => Number(a.jahr));
    const wechsel = jahre('/urlaubskonten').filter((j, i, alle) => i === 0 || j !== alle[i - 1]);
    expect(wechsel).toEqual([LAUFEND, VORJAHR, LAUFEND]);
    for (const jahr of [...jahre('/urlaubskonten'), ...jahre('/urlaubskonten/me')]) {
      expect([LAUFEND, VORJAHR], 'Jahr der Anfrage').toContain(jahr);
    }

    bericht(projekt, 'admin', {
      live: server.live,
      schreibzugriffe: server.anfragen.filter((a) => a.methode !== 'GET'),
      jahre: jahre('/urlaubskonten'),
    });
    if (server.live) {
      fs.writeFileSync(
        path.join(AUSGABE, `live-mitschnitt-admin-${projekt}.json`),
        JSON.stringify(server.antworten, null, 2)
      );
    }
  });

  test('Nina: die eigene Karte zeigt den Jahresendestand, lesbar auf Desktop und Handy', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await appOeffnen(page, 'mitarbeiter');
    const stand = page.locator(STAND);
    const karten = stand.locator('div.grid > div');
    // The note next to the heading, not the card of the same name.
    const hinweis = stand.locator('p', { hasText: /Übertrag Vorjahr (gültig bis|verfallen am)/ });

    // 1. Current year: 20 days, nothing taken.
    await expect(stand.getByRole('heading')).toHaveText(`Mein Urlaubsstand ${LAUFEND}`);
    await expect(karten).toHaveText(kartenTexte(20, 0, 0));

    // 2. Last year: 20 + 5 - 5 = 20, not 15.
    await jahrWechseln(page, VORJAHR);
    await expect(stand.getByRole('heading')).toHaveText(`Mein Urlaubsstand ${VORJAHR}`);
    await expect(karten).toHaveText(kartenTexte(20, 5, 5));
    await expect(hinweis).toContainText(`Übertrag Vorjahr gültig bis ${deDatum(VERFALL_VORJAHR)} (§7 BUrlG)`);
    expect(await seitenUeberlauf(page)).toBeLessThanOrEqual(0);

    // Desktop: 1440 px and the narrowest three-column width. Mobile: Pixel 7 and a 390 px phone.
    const breiten =
      projekt === 'mobil'
        ? [[412, 915], [390, 844]]
        : [[1440, 900], [1024, 768]];
    const masse: Record<string, Textmass> = {};
    for (const [breite] of breiten) {
      await page.setViewportSize({ width: breite, height: 900 });
      for (const [name, ziel] of [
        ['ueberschrift', stand.getByRole('heading')],
        ['uebertrag', karten.nth(2)],
        ['verbleibend', karten.nth(5)],
      ] as const) {
        const messwert = await textMessen(ziel);
        masse[`${breite}px ${name}`] = messwert;
        expect(messwert.kontrast, `${breite}px: Kontrast ${name}`).toBeGreaterThanOrEqual(4.5);
        expect(messwert.verdeckt, `${breite}px: ${name} verdeckt`).toBeNull();
      }
      expect(await seitenUeberlauf(page), `${breite}px: Seite breiter als der Bildschirm`).toBeLessThanOrEqual(0);
      await foto(stand, projekt, `3-mein-vorjahr-${breite}`);
    }

    bericht(projekt, 'mitarbeiter', {
      live: server.live,
      masse,
      jahre: server.anfragen
        .filter((a) => a.methode === 'GET' && a.pfad === '/urlaubskonten/me')
        .map((a) => Number(a.jahr)),
    });
    if (server.live) {
      fs.writeFileSync(
        path.join(AUSGABE, `live-mitschnitt-mitarbeiter-${projekt}.json`),
        JSON.stringify(server.antworten, null, 2)
      );
    }
  });
});
