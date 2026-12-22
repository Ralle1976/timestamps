/**
 * #237 – opening the app while the server is unreachable (or /auth/me answers
 * 5xx) signed people out: checkAuth cleared the stored sign-in on every error,
 * ProtectedRoute sent them to the login, and the stored "not signed in" sent
 * them there again on the next open – although /auth/me then succeeded.
 *
 * Guided route, as an admin takes it: open /cockpit with the server gone →
 * notice with „Erneut versuchen“, sign-in and tokens kept → „Erneut versuchen“
 * while the server is still gone → the same notice → server back → „Erneut
 * versuchen“ → the cockpit without a new login → reload → the cockpit without
 * the notice. Variants: only /auth/me answers 500; a 401 still ends the
 * session; an expired access token whose refresh fails for a passing reason;
 * the legacy storage (tokens without a stored sign-in); the app opened over
 * "/", with and without a stored sign-in, also while a request hangs; inside a
 * running session a navigation with the server gone stays on the page.
 *
 * OmniParser is not available on this runner: the photos go to
 * visual-proof/qa-237-auth-sitzungspruefung and are read there; where the
 * notice stands, its size, contrast and who owns the focus go into the report.
 */
import { expect, test, type Page } from '@playwright/test';
import { ADMIN } from './urlaubskonto-fenster-issue117-daten';
import {
  pruefungen,
  sitzungEinrichten,
  stand,
  type Server,
  type Stand,
} from './auth-sitzungspruefung-issue237-fixtures';
import {
  bericht,
  ERNEUT,
  farbschema,
  foto,
  HINWEIS,
  hinweisPruefen,
} from './auth-sitzungspruefung-issue237-nachweis';

const TITEL = 'Anmeldung konnte nicht geprüft werden';
const SERVER_WEG = 'Der Server ist nicht erreichbar. Bitte Verbindung prüfen und erneut versuchen.';
const SERVER_500 = 'Der Server hat einen internen Fehler (HTTP 500). Bitte später erneut versuchen.';

const ANGEMELDET = { isAuthenticated: true, user: ADMIN.email };
const OHNE_SITZUNG = { isAuthenticated: false, user: null };

// What has to stand at the end of a step, read from page and storage.
const IM_COCKPIT: Stand = { pfad: '/cockpit', sitzung: ANGEMELDET, tokens: true, hinweis: false, login: false };
const HINWEIS_MIT_SITZUNG: Stand = { ...IM_COCKPIT, hinweis: true };
const HINWEIS_OHNE_SITZUNG: Stand = { ...HINWEIS_MIT_SITZUNG, sitzung: OHNE_SITZUNG };
const ABGEMELDET: Stand = { pfad: '/admin/login', sitzung: OHNE_SITZUNG, tokens: false, hinweis: false, login: true };

const hinweis = (page: Page) => page.locator(HINWEIS);
const erneut = (page: Page) => hinweis(page).getByRole('button', { name: ERNEUT });
const cockpit = (page: Page) => page.locator('#hauptinhalt');

type Lauf = { name: string; inhalt: Record<string, unknown> };

/** One report per project; written at the end of each test – also when an assertion fails. */
const laeufe = new Map<string, Lauf>();
test.beforeEach(async ({ page }, testInfo) => {
  await farbschema(page, testInfo.project.name);
});
test.afterEach(async ({ page }, testInfo) => {
  const lauf = laeufe.get(testInfo.project.name);
  if (!lauf) return;
  lauf.inhalt.ende = await stand(page);
  bericht(testInfo.project.name, lauf.name, lauf.inhalt);
  laeufe.delete(testInfo.project.name);
});

function laufStarten(testInfo: { project: { name: string } }, name: string): Lauf {
  const lauf = { name, inhalt: {} as Record<string, unknown> };
  laeufe.set(testInfo.project.name, lauf);
  return lauf;
}

/** Waits until no further request arrives over a measuring span. */
async function ruhig(page: Page, server: Server): Promise<void> {
  await expect
    .poll(async () => {
      const vorher = server.anfragen.length;
      await page.waitForTimeout(400);
      return server.anfragen.length - vorher;
    })
    .toBe(0);
}

/** Opens /cockpit, waits until the session check is answered and the page has settled. */
async function cockpitOeffnen(page: Page, server: Server): Promise<Stand> {
  await page.goto('/cockpit');
  await expect.poll(() => pruefungen(server)).toBeGreaterThan(0);
  await ruhig(page, server);
  return stand(page);
}

/** „Erneut versuchen“ with the server still failing: the notice comes back and nothing is lost. */
async function erneutTrotzFehler(page: Page, server: Server, meldung: string): Promise<Stand> {
  const vorher = pruefungen(server);
  await erneut(page).click();
  await expect.poll(() => pruefungen(server)).toBeGreaterThan(vorher);
  await expect(erneut(page)).toBeEnabled();
  await expect(hinweis(page)).toContainText(meldung);
  return stand(page);
}

test.describe('#237 Sitzungsprüfung bei API-Ausfall: Angemeldete bleiben angemeldet', () => {
  test('Server nicht erreichbar beim Öffnen: Hinweis statt Login, die Sitzung bleibt, Wiederanbindung genügt', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    const lauf = laufStarten(testInfo, 'server_weg');
    const server = await sitzungEinrichten(page);
    const weg: Record<string, Stand> = {};
    lauf.inhalt.weg = weg;

    weg.oeffnen = await cockpitOeffnen(page, server);
    expect(weg.oeffnen, 'der Hinweis bleibt auf /cockpit').toEqual(HINWEIS_MIT_SITZUNG);
    await expect(hinweis(page)).toContainText(TITEL);
    lauf.inhalt.hinweis = await hinweisPruefen(page, projekt, '1-hinweis-server-weg');

    weg.erneutOffline = await erneutTrotzFehler(page, server, SERVER_WEG);
    expect(weg.erneutOffline, 'auch der zweite Fehlschlag lässt die Sitzung stehen').toEqual(weg.oeffnen);

    server.lage = 'online';
    await erneut(page).click();
    await expect(cockpit(page)).toBeVisible();
    weg.wiederOnline = await stand(page);
    expect(weg.wiederOnline, 'der Weg zurück führt in die Leitstelle').toEqual(IM_COCKPIT);
    await foto(page, projekt, '2-nach-wiederanbindung');

    await page.reload();
    await expect(cockpit(page)).toBeVisible();
    await expect(hinweis(page)).toHaveCount(0);
    weg.neuGeladen = await stand(page);
    expect(weg.neuGeladen).toEqual(IM_COCKPIT);
  });

  test('Nur /auth/me antwortet 500: der Hinweis nennt die Ursache, die Sitzung bleibt', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    const lauf = laufStarten(testInfo, 'me_500');
    const server = await sitzungEinrichten(page);
    const weg: Record<string, Stand> = {};
    lauf.inhalt.weg = weg;
    server.lage = { me: 500 };

    weg.oeffnen = await cockpitOeffnen(page, server);
    expect(weg.oeffnen).toEqual(HINWEIS_MIT_SITZUNG);
    await expect(hinweis(page)).toContainText(SERVER_500);
    lauf.inhalt.hinweis = await hinweisPruefen(page, projekt, '3-hinweis-me-500');

    weg.erneut = await erneutTrotzFehler(page, server, SERVER_500);
    expect(weg.erneut).toEqual(weg.oeffnen);

    server.lage = 'online';
    await erneut(page).click();
    await expect(cockpit(page)).toBeVisible();
    weg.wiederOnline = await stand(page);
    expect(weg.wiederOnline).toEqual(IM_COCKPIT);
  });

  test('Eine 401 auf /auth/me beendet die Sitzung weiterhin', async ({ page }, testInfo) => {
    const lauf = laufStarten(testInfo, 'kontrolle_401');
    const server = await sitzungEinrichten(page);
    server.lage = { me: 401 };

    await page.goto('/cockpit');
    await expect(page.getByRole('button', { name: 'Anmelden', exact: true })).toBeVisible();
    lauf.inhalt.ende = await stand(page);
    expect(lauf.inhalt.ende, 'nur die 401 meldet ab').toEqual(ABGEMELDET);
  });

  test('Altlast – Tokens ohne gespeicherte Anmeldung, Server online: kein Umweg übers Login', async ({ page }, testInfo) => {
    const lauf = laufStarten(testInfo, 'altlast_online');
    const server = await sitzungEinrichten(page, { angemeldet: false });
    server.lage = 'online';

    // The first render must not send to the login before the check has decided.
    lauf.inhalt.online = await cockpitOeffnen(page, server);
    expect(lauf.inhalt.online, 'die Prüfung holt die Sitzung zurück').toEqual(IM_COCKPIT);
  });

  test('Altlast – Tokens ohne gespeicherte Anmeldung, Server weg: der Hinweis, kein Login', async ({ page }, testInfo) => {
    const lauf = laufStarten(testInfo, 'altlast_ausfall');
    const server = await sitzungEinrichten(page, { angemeldet: false });
    const weg: Record<string, Stand> = {};
    lauf.inhalt.weg = weg;

    weg.oeffnen = await cockpitOeffnen(page, server);
    expect(weg.oeffnen, 'der Hinweis, nicht das Login-Formular').toEqual(HINWEIS_OHNE_SITZUNG);
    await expect(hinweis(page)).toContainText(TITEL);

    server.lage = 'online';
    await erneut(page).click();
    await expect(cockpit(page)).toBeVisible();
    weg.wiederOnline = await stand(page);
    expect(weg.wiederOnline, 'nach der Wiederanbindung ist die Sitzung da').toEqual(IM_COCKPIT);
  });

  // The app is usually opened over "/", which resolves the start route on its own.
  const WURZEL: [string, Parameters<typeof sitzungEinrichten>[1], Stand][] = [
    ['wurzel_gespeichert', {}, HINWEIS_MIT_SITZUNG],
    ['wurzel_altlast', { angemeldet: false }, HINWEIS_OHNE_SITZUNG],
  ];
  for (const [name, anfang, erwartet] of WURZEL) {
    test(`App über / geöffnet, Server weg (${name}): der Hinweis, Wiederanbindung führt in die Leitstelle`, async ({ page }, testInfo) => {
      const lauf = laufStarten(testInfo, name);
      const server = await sitzungEinrichten(page, anfang);
      const weg: Record<string, Stand> = {};
      lauf.inhalt.weg = weg;

      await page.goto('/');
      await expect(hinweis(page)).toContainText(TITEL);
      await ruhig(page, server);
      weg.oeffnen = await stand(page);
      expect(weg.oeffnen, 'der Hinweis auf der Startseite, kein Login').toEqual({ ...erwartet, pfad: '/' });

      server.lage = 'online';
      await erneut(page).click();
      await expect(cockpit(page)).toBeVisible();
      weg.wiederOnline = await stand(page);
      expect(weg.wiederOnline).toEqual(IM_COCKPIT);
    });
  }

  test('Access-Token abgelaufen, der Refresh scheitert vorübergehend: der Hinweis, die Tokens bleiben', async ({ page }, testInfo) => {
    const lauf = laufStarten(testInfo, 'refresh_ausfall');
    const server = await sitzungEinrichten(page);
    const weg: Record<string, Stand> = {};
    lauf.inhalt.weg = weg;
    server.lage = { me: 401, refresh: 'ausfall' };

    weg.oeffnen = await cockpitOeffnen(page, server);
    expect(weg.oeffnen, 'der Hinweis, nicht das Login').toEqual(HINWEIS_MIT_SITZUNG);
    await expect(hinweis(page)).toContainText(SERVER_WEG);

    server.lage = 'online';
    await erneut(page).click();
    await expect(cockpit(page)).toBeVisible();
    weg.wiederOnline = await stand(page);
    expect(weg.wiederOnline).toEqual(IM_COCKPIT);
  });

  test('Startseite, Server weg, eine Anfrage hängt: der Hinweis wartet nicht auf sie', async ({ page }, testInfo) => {
    const lauf = laufStarten(testInfo, 'wurzel_haengt');
    await sitzungEinrichten(page, { angemeldet: false, haengt: ['/auth/demo-status'] });

    await page.goto('/');
    await expect(hinweis(page)).toContainText(TITEL);
    lauf.inhalt.ende = await stand(page);
    expect(lauf.inhalt.ende, 'der Hinweis, obwohl der Demo-Status noch aussteht').toEqual({
      ...HINWEIS_OHNE_SITZUNG,
      pfad: '/',
    });
  });

  test('Laufende Sitzung: die Navigation bei nicht erreichbarem Server bleibt auf der Seite', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'gemessen am Desktop 1440 × 900 wie im Audit');
    const lauf = laufStarten(testInfo, 'laufende_sitzung');
    const server = await sitzungEinrichten(page);
    server.lage = 'online';
    await page.goto('/cockpit');
    await expect(cockpit(page)).toBeVisible();
    await expect.poll(() => pruefungen(server)).toBeGreaterThan(0);

    server.lage = 'ausfall';
    await page.getByRole('link', { name: /Urlaubskonto/ }).first().click();
    await expect(page).toHaveURL(/\/urlaubskonto/);
    await page.waitForTimeout(1500);
    lauf.inhalt.ende = await stand(page);
    expect(lauf.inhalt.ende, 'die laufende Sitzung bleibt auf der Seite').toEqual({
      ...IM_COCKPIT,
      pfad: '/urlaubskonto',
    });
  });
});
