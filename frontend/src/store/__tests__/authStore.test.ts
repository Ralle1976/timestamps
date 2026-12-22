/**
 * Auth-Store #237: Nur eine 401 auf /auth/me beendet die Sitzung. Netzwerk,
 * 5xx und Rate-Limit sagen nichts über die Anmeldung — Tokens und Nutzer
 * bleiben, der Fehler meldet sich über checkAuthError, bis die Prüfung
 * wiederholt wird. getErrorStatus/getErrorMessage sind die echten aus api.ts.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AxiosError, type AxiosResponse } from 'axios';
import type { AuthUser, LoginResponse } from '../../types';

const fetchMe = vi.fn();
const logoutApi = vi.fn();
const getAccessToken = vi.fn();

vi.mock('../../services/authService', () => ({
  fetchMe: (...args: unknown[]) => fetchMe(...args),
  logoutApi: (...args: unknown[]) => logoutApi(...args),
  login: vi.fn(),
  adminLogin: vi.fn(),
  demoLogin: vi.fn(),
}));
vi.mock('../../services/passkeyService', () => ({ loginWithPasskeyApi: vi.fn() }));
vi.mock('../../services/tokenStorage', () => ({
  getAccessToken: (...args: unknown[]) => getAccessToken(...args),
  setTokens: vi.fn(),
  clearTokens: vi.fn(),
}));

import * as authService from '../../services/authService';
import * as passkeyService from '../../services/passkeyService';
import { useAuthStore } from '../authStore';

const NUTZER: AuthUser = {
  id: '12345678-1234-1234-1234-123456789013',
  email: 'admin@demo.local',
  vorname: 'Alex',
  nachname: 'Admin',
  rolle: 'admin',
  tenant_id: '87654321-4321-4321-4321-210987654321',
  erfasst_eigene_zeit: false,
};

const LOGIN: LoginResponse = {
  access_token: 'neu',
  refresh_token: 'neu-refresh',
  token_type: 'bearer',
  user: NUTZER,
};

const SERVER_WEG = 'Der Server ist nicht erreichbar. Bitte Verbindung prüfen und erneut versuchen.';
const ANGEMELDET = { user: NUTZER, isAuthenticated: true, isLoading: false, checkAuthError: null, checkAuthPending: false };

/** Wie axios ihn ohne Antwort meldet. */
const netzwerk = () => new AxiosError('Network Error', 'ERR_NETWORK');

/** Wie axios eine beantwortete Anfrage meldet. */
const http = (status: number, detail?: string) =>
  new AxiosError(`Request failed with status code ${status}`, 'ERR_BAD_RESPONSE', undefined, undefined, {
    status,
    data: detail === undefined ? {} : { detail },
  } as AxiosResponse);

function aufgeschoben<T>() {
  let aufloesen!: (wert: T) => void;
  let ablehnen!: (fehler: unknown) => void;
  const versprechen = new Promise<T>((ja, nein) => {
    aufloesen = ja;
    ablehnen = nein;
  });
  return { versprechen, aufloesen, ablehnen };
}

const stand = () => useAuthStore.getState();

beforeEach(async () => {
  fetchMe.mockReset();
  logoutApi.mockReset().mockResolvedValue(undefined);
  getAccessToken.mockReset().mockReturnValue('visual-proof-token');
  // logout setzt die Modul-Variable authValidated zurück; sein eigener Aufruf zählt nicht.
  await stand().logout();
  logoutApi.mockClear();
  useAuthStore.setState({ ...ANGEMELDET, error: null, checkAuthPending: true });
});

describe('authStore.checkAuth', () => {
  it('bestätigt die gespeicherte Anmeldung', async () => {
    fetchMe.mockResolvedValue(NUTZER);

    await stand().checkAuth();

    expect(stand()).toMatchObject(ANGEMELDET);
  });

  it.each([
    ['Netzwerkfehler', netzwerk(), SERVER_WEG],
    [
      'HTTP 500',
      http(500, 'Internal Server Error'),
      'Der Server hat einen internen Fehler (HTTP 500). Bitte später erneut versuchen.',
    ],
    [
      'HTTP 503',
      http(503),
      'Der Server hat einen internen Fehler (HTTP 503). Bitte später erneut versuchen.',
    ],
    ['HTTP 429', http(429), 'Zu viele Anfragen. Bitte etwa 60 Sekunden warten und erneut versuchen.'],
  ])('%s: die Anmeldung bleibt, der Fehler wird gemeldet, niemand meldet ab', async (_, fehler, meldung) => {
    fetchMe.mockRejectedValue(fehler);

    await stand().checkAuth();

    expect(stand()).toMatchObject({ ...ANGEMELDET, checkAuthError: meldung });
    expect(logoutApi).not.toHaveBeenCalled();
  });

  it('HTTP 401: die Sitzung endet — api.ts hat die Tokens gelöscht und umgeleitet', async () => {
    fetchMe.mockRejectedValue(http(401, 'Token abgelaufen'));

    await stand().checkAuth();

    expect(stand()).toMatchObject({ user: null, isAuthenticated: false, isLoading: false, checkAuthError: null, checkAuthPending: false });
  });

  it('ohne Token gibt es nichts zu prüfen: kein Aufruf, nicht angemeldet, kein Hinweis', async () => {
    getAccessToken.mockReturnValue(null);

    await stand().checkAuth();

    expect(fetchMe).not.toHaveBeenCalled();
    expect(stand()).toMatchObject({ user: null, isAuthenticated: false, isLoading: false, checkAuthError: null, checkAuthPending: false });
  });

  it('Erneut versuchen: der Hinweis weicht dem Ladezustand, ein Erfolg bestätigt die Anmeldung', async () => {
    fetchMe.mockRejectedValueOnce(netzwerk()).mockResolvedValueOnce(NUTZER);
    await stand().checkAuth();
    expect(stand().checkAuthError).toBe(SERVER_WEG);

    const pruefung = stand().checkAuth();
    expect(stand()).toMatchObject({ isLoading: true, checkAuthError: null, checkAuthPending: true });
    await pruefung;

    expect(stand()).toMatchObject(ANGEMELDET);
    expect(fetchMe).toHaveBeenCalledTimes(2);
  });

  it('eine 401 beim Wiederholen beendet die Sitzung', async () => {
    fetchMe.mockRejectedValueOnce(netzwerk()).mockRejectedValueOnce(http(401, 'Token abgelaufen'));

    await stand().checkAuth();
    await stand().checkAuth();

    expect(stand()).toMatchObject({ user: null, isAuthenticated: false, isLoading: false, checkAuthError: null, checkAuthPending: false });
  });

  it('eine bereits bestätigte Sitzung wird nicht erneut geprüft', async () => {
    fetchMe.mockResolvedValueOnce(NUTZER);
    await stand().checkAuth();
    fetchMe.mockRejectedValue(netzwerk());

    await stand().checkAuth();

    expect(fetchMe).toHaveBeenCalledTimes(1);
    expect(stand()).toMatchObject(ANGEMELDET);
  });

  it('eine bestätigte Sitzung meldet auch nach setUser(null) nichts mehr als ausstehend', async () => {
    fetchMe.mockResolvedValueOnce(NUTZER);
    await stand().checkAuth();

    stand().setUser(null);
    await stand().checkAuth();

    expect(stand()).toMatchObject({ isAuthenticated: false, checkAuthPending: false });
  });

  it('eine parallele Prüfung, die nach der Bestätigung fehlschlägt, stellt den Hinweis nicht auf', async () => {
    const erste = aufgeschoben<AuthUser>();
    const zweite = aufgeschoben<AuthUser>();
    fetchMe.mockReturnValueOnce(erste.versprechen).mockReturnValueOnce(zweite.versprechen);

    const erstePruefung = stand().checkAuth();
    const zweitePruefung = stand().checkAuth();
    erste.aufloesen(NUTZER);
    await erstePruefung;
    zweite.ablehnen(netzwerk());
    await zweitePruefung;

    expect(stand()).toMatchObject(ANGEMELDET);
  });

  it('eine verspätete Bestätigung nach dem Abmelden holt die Sitzung nicht zurück', async () => {
    const spaet = aufgeschoben<AuthUser>();
    fetchMe.mockReturnValueOnce(spaet.versprechen);

    const pruefung = stand().checkAuth();
    await stand().logout();
    spaet.aufloesen(NUTZER);
    await pruefung;

    expect(stand()).toMatchObject({ user: null, isAuthenticated: false, checkAuthError: null, checkAuthPending: false });
  });

  it('ein verspäteter Fehlschlag nach dem Abmelden stellt den Hinweis nicht auf', async () => {
    const spaet = aufgeschoben<AuthUser>();
    fetchMe.mockReturnValueOnce(spaet.versprechen);

    const pruefung = stand().checkAuth();
    await stand().logout();
    spaet.ablehnen(netzwerk());
    await pruefung;

    expect(stand()).toMatchObject({ user: null, isAuthenticated: false, checkAuthError: null });
  });
});

describe('authStore: der Hinweis verschwindet mit der nächsten Anmeldung', () => {
  const ANMELDUNGEN: [string, () => Promise<void> | void][] = [
    ['login', () => stand().login('admin@demo.local', 'geheim')],
    ['adminLogin', () => stand().adminLogin('admin@demo.local', 'geheim')],
    ['loginWithPasskey', () => stand().loginWithPasskey('admin')],
    ['demoLogin', () => stand().demoLogin('admin')],
    ['completeMfaLogin', () => stand().completeMfaLogin(LOGIN)],
  ];

  beforeEach(() => {
    fetchMe.mockRejectedValueOnce(netzwerk());
    vi.mocked(authService.login).mockResolvedValue(LOGIN);
    vi.mocked(authService.adminLogin).mockResolvedValue(LOGIN);
    vi.mocked(authService.demoLogin).mockResolvedValue(LOGIN);
    vi.mocked(passkeyService.loginWithPasskeyApi).mockResolvedValue(LOGIN);
  });

  it.each(ANMELDUNGEN)('%s räumt den Hinweis weg', async (_, anmelden) => {
    await stand().checkAuth();
    expect(stand().checkAuthError).toBe(SERVER_WEG);

    await anmelden();

    expect(stand()).toMatchObject(ANGEMELDET);
  });

  it.each(ANMELDUNGEN)('%s beendet das Warten der ersten Seitenladung', async (_, anmelden) => {
    expect(stand().checkAuthPending).toBe(true);

    await anmelden();

    expect(stand().checkAuthPending).toBe(false);
  });

  it('Abmelden räumt den Hinweis weg', async () => {
    await stand().checkAuth();
    expect(stand().checkAuthError).toBe(SERVER_WEG);

    await stand().logout();

    expect(stand()).toMatchObject({ user: null, isAuthenticated: false, isLoading: false, checkAuthError: null, checkAuthPending: false });
  });
});
