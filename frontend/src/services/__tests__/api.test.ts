import { describe, it, expect } from 'vitest';
import axios from 'axios';
import { getErrorMessage } from '../api';

function axiosFehler(antwort?: { status: number; data?: unknown; headers?: unknown }) {
  if (antwort) {
    return new axios.AxiosError(
      'Request failed with status code ' + antwort.status,
      'ERR_BAD_RESPONSE',
      undefined,
      undefined,
      { status: antwort.status, data: antwort.data, headers: antwort.headers } as never
    );
  }
  return new axios.AxiosError('Network Error', 'ERR_NETWORK', undefined, undefined, undefined);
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
