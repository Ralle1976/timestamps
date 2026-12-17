import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import axios, { type AxiosAdapter, type InternalAxiosRequestConfig } from 'axios';
import { apiClient, authClient, getErrorMessage, getPortalWechsel } from '../api';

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
});
