import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import axios, { type AxiosAdapter, type InternalAxiosRequestConfig } from 'axios';
import { apiClient, authClient, getErrorMessage, getPortalWechsel } from '../api';
import * as telemetry from '../../utils/telemetry';

function axiosFehler(
  antwort?: { status: number; data?: unknown; headers?: unknown },
  config?: InternalAxiosRequestConfig
) {
  if (antwort) {
    return new axios.AxiosError(
      'Request failed with status code ' + antwort.status,
      'ERR_BAD_RESPONSE',
      config,
      undefined,
      { status: antwort.status, data: antwort.data, headers: antwort.headers } as never
    );
  }
  return new axios.AxiosError('Network Error', 'ERR_NETWORK', config, undefined, undefined);
}

describe('getErrorMessage', () => {
  it('zeigt die Backend-Nachricht', () => {
    const fehler = axiosFehler({ status: 422, data: { detail: 'Arbeitszeit ist zu lang' } });
    expect(getErrorMessage(fehler)).toBe('Arbeitszeit ist zu lang');
  });

  it('zeigt keine technische Fehlermeldung bei 5xx', () => {
    // Regression: der rohe Axios-Text ("Request failed with status code
    // 500") kam beim Mitarbeiter an.
    const fehler = axiosFehler({ status: 500, data: 'Internal Server Error' });
    const text = getErrorMessage(fehler);

    expect(text).not.toMatch(/status code/i);
    expect(text).toMatch(/500/);
    expect(text.length).toBeGreaterThan(0);
  });

  it('uebersetzt auch den Standardtext im JSON-Koerper des Backends bei 5xx', () => {
    // so antwortet global_exception_handler: {"detail": "Internal Server Error"}
    const fehler = axiosFehler({ status: 500, data: { detail: 'Internal Server Error', error: null } });
    expect(getErrorMessage(fehler)).toBe(
      'Der Server hat einen internen Fehler (HTTP 500). Bitte später erneut versuchen.'
    );
  });

  it('trennt HTTP 500 mit Korrelations-ID klar von nicht erreichbarem Server (#137)', () => {
    const fehler = axiosFehler({
      status: 500,
      data: { detail: 'Internal Server Error', error: null, request_id: 'req-137-abc' },
      headers: { 'x-request-id': 'req-137-abc' },
    });
    const text = getErrorMessage(fehler);
    expect(text).toBe(
      'Der Server hat einen internen Fehler (HTTP 500, Referenz: req-137-abc). Bitte später erneut versuchen.'
    );
    expect(text).not.toMatch(/Network Error/i);
    expect(text).not.toMatch(/nicht erreichbar/i);
  });

  it('erklaert einen nicht erreichbaren Server', () => {
    const text = getErrorMessage(axiosFehler());

    expect(text).not.toMatch(/Network Error/i);
    expect(text).toMatch(/nicht erreichbar/i);
  });

  it('behaelt die 429-Meldung mit Wartezeit', () => {
    const fehler = axiosFehler({ status: 429, headers: { 'retry-after': '30' } });
    expect(getErrorMessage(fehler)).toMatch(/30 Sekunden/);
  });

  it('verarbeitet FastAPI-Validierungslisten', () => {
    const fehler = axiosFehler({
      status: 422,
      data: { detail: [{ loc: ['body', 'von_datum'], msg: 'Field required' }] },
    });
    expect(getErrorMessage(fehler)).toBe('Field required');
  });

  it('faellt auf einen deutschen Text zurueck', () => {
    expect(getErrorMessage(new Error('Etwas stimmt nicht'))).toBe('Etwas stimmt nicht');
    expect(getErrorMessage('unbekannt')).toBe('Ein unbekannter Fehler ist aufgetreten');
  });
});

describe('getPortalWechsel', () => {
  it('erkennt am 403-Code, dass das Konto ins andere Portal gehoert', () => {
    const adminPortal = axiosFehler({
      status: 403,
      data: { detail: { message: 'Administratoren melden sich im Admin-Portal an.', code: 'admin_portal_required' } },
    });
    const mitarbeiterPortal = axiosFehler({ status: 403, data: { detail: { code: 'admin_role_required' } } });
    expect(getPortalWechsel(adminPortal)).toBe('admin');
    expect(getPortalWechsel(mitarbeiterPortal)).toBe('employee');
  });

  it('nimmt nur diese beiden Codes, nicht jeden Fehler', () => {
    expect(getPortalWechsel(axiosFehler({ status: 401, data: { detail: 'Ungültige Anmeldedaten' } }))).toBeNull();
    expect(getPortalWechsel(axiosFehler({ status: 403, data: { detail: 'Zugriff verweigert' } }))).toBeNull();
    expect(getPortalWechsel(axiosFehler())).toBeNull();
    expect(getPortalWechsel(new Error('unbekannt'))).toBeNull();
  });
});

describe('forceLogout (401 ohne gueltigen Refresh)', () => {
  const location = { pathname: '/mitarbeiter', hostname: 'zeit.example.com', href: '' };
  const store = new Map<string, string>();
  const originalAdapter = apiClient.defaults.adapter;
  const originalAuthAdapter = authClient.defaults.adapter;
  // Jeder Request antwortet mit 401, wie nach Ablauf der Session.
  const adapter: AxiosAdapter = (config) => Promise.reject(axiosFehler({ status: 401, data: {} }, config));

  beforeEach(() => {
    apiClient.defaults.adapter = adapter;
    authClient.defaults.adapter = adapter;
    location.href = '';
    store.clear();
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => store.get(key) ?? null,
      setItem: (key: string, value: string) => {
        store.set(key, value);
      },
      removeItem: (key: string) => {
        store.delete(key);
      },
    });
    vi.stubGlobal('window', { location });
  });

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter;
    authClient.defaults.adapter = originalAuthAdapter;
    vi.unstubAllGlobals();
  });

  const session = (rolle: string) =>
    store.set('auth-storage', JSON.stringify({ state: { user: { rolle }, isAuthenticated: true }, version: 0 }));

  it.each([
    ['admin', '/admin/login'],
    ['disponent', '/login'],
    ['pruefer_readonly', '/login'],
  ])('schickt die abgelaufene Session eines %s nach %s', async (rolle, ziel) => {
    session(rolle);
    await apiClient.get('/auth/me').catch(() => undefined);
    expect(location.href).toBe(ziel);
  });

  it('zieht die Rolle auch nach einem gescheiterten Refresh-Versuch', async () => {
    session('admin');
    store.set('timestamps_refresh_token', 'abgelaufen');
    await apiClient.get('/auth/me').catch(() => undefined);
    expect(location.href).toBe('/admin/login');
    expect(store.has('timestamps_refresh_token')).toBe(false);
  });

  it('faellt ohne bekannte Rolle auf das Mitarbeiter-Portal zurueck', async () => {
    await apiClient.get('/auth/me').catch(() => undefined);
    expect(location.href).toBe('/login');
  });

  // #237: Only the server rejecting the refresh token ends the session. A passing
  // failure keeps it, and the request ends with that reason instead of the 401.
  describe('mit vorübergehendem Fehler beim Refresh (#237)', () => {
    const mitTokens = () => {
      session('admin');
      store.set('timestamps_access_token', 'abgelaufen');
      store.set('timestamps_refresh_token', 'gueltig');
    };
    const refreshAntwortet = (status?: number) => {
      authClient.defaults.adapter = (config) =>
        Promise.reject(status ? axiosFehler({ status, data: {} }, config) : axiosFehler(undefined, config));
    };

    it.each([
      ['Netzwerkfehler', 0],
      ['HTTP 503', 503],
      ['HTTP 429', 429],
    ])('%s: Tokens und Anmeldung bleiben, kein Login', async (_, status) => {
      mitTokens();
      refreshAntwortet(status || undefined);

      const fehler = await apiClient.get('/auth/me').catch((f: unknown) => f);

      expect(location.href).toBe('');
      expect(store.get('timestamps_refresh_token')).toBe('gueltig');
      expect(axios.isAxiosError(fehler) ? fehler.response?.status : undefined).toBe(status || undefined);
    });

    it.each([400, 403])('HTTP %s vom Refresh ist endgültig: Tokens weg, Login', async (status) => {
      mitTokens();
      refreshAntwortet(status);

      await apiClient.get('/auth/me').catch(() => undefined);

      expect(location.href).toBe('/admin/login');
      expect(store.has('timestamps_refresh_token')).toBe(false);
    });
  });

  it('Cross-Origin 401 mit CORS-Headern triggert POST /auth/refresh und wiederholt den Request (#161)', async () => {
    session('mitarbeiter');
    store.set('timestamps_access_token', 'abgelaufen-jwt');
    store.set('timestamps_refresh_token', 'gueltig-refresh');

    const calls: string[] = [];
    apiClient.defaults.adapter = (config) => {
      calls.push(`${config.method?.toUpperCase()} ${config.url} auth=${String(config.headers?.Authorization ?? '')}`);
      if (config.headers?.Authorization === 'Bearer neues-access-jwt') {
        return Promise.resolve({
          data: { offen: 3 },
          status: 200,
          statusText: 'OK',
          headers: { 'access-control-allow-origin': 'http://localhost:5173' },
          config,
        });
      }
      return Promise.reject(
        axiosFehler(
          {
            status: 401,
            data: { detail: 'Token expired' },
            headers: {
              'access-control-allow-origin': 'http://localhost:5173',
              'access-control-allow-credentials': 'true',
              'x-request-id': 'req-161',
            },
          },
          config
        )
      );
    };

    const refreshCalls: Array<{ url?: string; data?: string }> = [];
    authClient.defaults.adapter = (config) => {
      refreshCalls.push({ url: config.url, data: String(config.data ?? '') });
      return Promise.resolve({
        data: { access_token: 'neues-access-jwt', refresh_token: 'neues-refresh-jwt' },
        status: 200,
        statusText: 'OK',
        headers: { 'access-control-allow-origin': 'http://localhost:5173' },
        config,
      });
    };

    const resp = await apiClient.get('/hinweise/zaehler');

    expect(resp.status).toBe(200);
    expect(resp.data).toEqual({ offen: 3 });
    expect(location.href).toBe('');
    expect(refreshCalls).toHaveLength(1);
    expect(refreshCalls[0].url).toBe('/auth/refresh');
    expect(refreshCalls[0].data).toContain('gueltig-refresh');
    expect(store.get('timestamps_access_token')).toBe('neues-access-jwt');
    expect(store.get('timestamps_refresh_token')).toBe('neues-refresh-jwt');
    expect(calls).toEqual([
      'GET /hinweise/zaehler auth=Bearer abgelaufen-jwt',
      'GET /hinweise/zaehler auth=Bearer neues-access-jwt',
    ]);
  });
});

describe('Interceptor: abgebrochene Anfragen sind kein Fehler', () => {
  const originalAdapter = apiClient.defaults.adapter;

  beforeEach(() => {
    vi.stubGlobal('localStorage', {
      getItem: () => null,
      setItem: () => undefined,
      removeItem: () => undefined,
    });
  });

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter;
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('reicht den Abbruch durch, ohne ihn in Konsole und Fehler-Trail zu melden', async () => {
    // So endet eine Anfrage, die ein AbortController gestoppt hat (Panel weg, neuere Anfrage laeuft).
    apiClient.defaults.adapter = (config) => Promise.reject(new axios.CanceledError('canceled', config));
    const konsole = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const trail = vi.spyOn(telemetry, 'recordApiFailure');

    const abbruch = await apiClient.get('/analytics/uebersicht').catch((fehler: unknown) => fehler);

    expect(axios.isCancel(abbruch)).toBe(true);
    expect(konsole).not.toHaveBeenCalled();
    expect(trail).not.toHaveBeenCalled();
  });
});
