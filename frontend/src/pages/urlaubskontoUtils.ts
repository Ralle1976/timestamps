import { getErrorMessage, getErrorStatus } from '../services';
import type { KontoMitStand } from '../services/urlaubskontoService';

export interface MeinUrlaubskontoErgebnis {
  konto: KontoMitStand | null;
  fehler: string;
}

/**
 * Unterscheidet echtes "Kein Urlaubskonto vorhanden" (HTTP 404) von echten
 * Server-/Netzwerkfehlern (5xx, Timeout, Offline), damit Fehler niemals als
 * leerer Zustand getarnt werden (#56).
 */
export async function fetchMeinKontoOrError(
  jahr: number,
  fetcher: (j?: number) => Promise<KontoMitStand>,
): Promise<MeinUrlaubskontoErgebnis> {
  try {
    const konto = await fetcher(jahr);
    return { konto, fehler: '' };
  } catch (err) {
    if (getErrorStatus(err) === 404) {
      return { konto: null, fehler: '' };
    }
    return { konto: null, fehler: getErrorMessage(err) };
  }
}
