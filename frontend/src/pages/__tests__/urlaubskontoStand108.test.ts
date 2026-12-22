import { describe, expect, it } from 'vitest';
import { AxiosHeaders, AxiosError } from 'axios';
import { fetchKontoStandOrError } from '../urlaubskontoUtils';
import type { KontoStand } from '../../services/urlaubskontoService';

const STAND: KontoStand = {
  jahr: 2026,
  jahresanspruch_tage: 30,
  anspruch_anteilig_tage: 30,
  uebertrag_tage: 5,
  uebertrag_verfallen: false,
  verfallen_am: '2027-03-31',
  verbraucht_tage: 12,
  verbleibend_tage: 23,
  gesamtkontingent_tage: 35,
};

/** Wie das Backend antwortet: 5xx mit Starlettes Standardtext, sonst mit einer Begründung. */
function httpFehler(status: number) {
  return new AxiosError('Fehler', 'ERR_BAD_RESPONSE', undefined, undefined, {
    status,
    statusText: 'Fehler',
    headers: new AxiosHeaders(),
    config: { headers: new AxiosHeaders() },
    data: { detail: status >= 500 ? 'Internal Server Error' : 'Nicht gefunden' },
  });
}

describe('fetchKontoStandOrError (#108)', () => {
  it('liefert den Stand des gewünschten Mitarbeiters und Jahres', async () => {
    const aufrufe: Array<[string, number]> = [];
    const erg = await fetchKontoStandOrError('u-1', 2027, async (userId, jahr) => {
      aufrufe.push([userId, jahr]);
      return STAND;
    });
    expect(erg).toEqual({ stand: STAND, fehler: '' });
    expect(aufrufe).toEqual([['u-1', 2027]]);
  });

  it('meldet ein fehlendes Konto als keins, nicht als Fehler', async () => {
    const erg = await fetchKontoStandOrError('u-1', 2026, () => Promise.reject(httpFehler(404)));
    expect(erg).toEqual({ stand: null, fehler: '' });
  });

  it('meldet Server- und Netzwerkfehler als Fehler', async () => {
    const erg = await fetchKontoStandOrError('u-1', 2026, () => Promise.reject(httpFehler(500)));
    expect(erg.stand).toBeNull();
    expect(erg.fehler).toContain('HTTP 500');

    const offline = await fetchKontoStandOrError(
      'u-1',
      2026,
      () => Promise.reject(new AxiosError('Network Error', 'ERR_NETWORK'))
    );
    expect(offline.fehler).toContain('nicht erreichbar');
  });
});
