/**
 * Aussendienst-Service (MS 14): API-Vertrag für Felder, Regieberichte und
 * die Admin-Einstellungen. Reine Pfad-/Payload-Pruefung - die Komponenten
 * werden separat gerendert.
 */
import type { AxiosResponse } from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  applyBranchenPreset,
  createRegiebericht,
  fetchAussendienstFelder,
  fetchAussendienstStatus,
  fetchRegieberichte,
  fetchRegieberichtPdf,
  saveAussendienstFelder,
  saveAussendienstSettings,
  signRegiebericht,
  stornoRegiebericht,
} from '../aussendienstService';
import { apiClient } from '../api';

const BERICHT_ID = 'd0000000-0000-0000-0000-000000000001';

function antwort<T>(data: T): AxiosResponse<T> {
  return { data } as unknown as AxiosResponse<T>;
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('Aussendienst-Felder', () => {
  it('liest den Modul-Status', async () => {
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue(antwort({ aktiv: true, vma_8h_eur: '14.00', vma_24h_eur: '28.00' }));

    const status = await fetchAussendienstStatus();

    expect(get).toHaveBeenCalledWith('/aussendienst/status');
    expect(status.aktiv).toBe(true);
  });

  it('gibt null zurueck, wenn noch keine Felder gespeichert sind', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(antwort(null));
    expect(await fetchAussendienstFelder('z-1')).toBeNull();
  });

  it('schreibt Felder per PUT auf die Buchung', async () => {
    const put = vi.spyOn(apiClient, 'put').mockResolvedValue(antwort({}));

    await saveAussendienstFelder('z-1', {
      fahrtzeit_minuten: 45,
      fahrtzeit_bezahlt: false,
      kilometer: '120.5',
      material_notiz: '',
    });

    expect(put).toHaveBeenCalledWith('/aussendienst/buchungen/z-1', {
      fahrtzeit_minuten: 45,
      fahrtzeit_bezahlt: false,
      kilometer: '120.5',
      material_notiz: '',
    });
  });
});

describe('Regieberichte', () => {
  it('filtert die Liste optional nach Auftrag', async () => {
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue(antwort([]));

    await fetchRegieberichte();
    await fetchRegieberichte('a-1');

    expect(get).toHaveBeenNthCalledWith(1, '/aussendienst/regieberichte', {
      params: undefined,
    });
    expect(get).toHaveBeenNthCalledWith(2, '/aussendienst/regieberichte', {
      params: { auftrag_id: 'a-1' },
    });
  });

  it('legt einen Bericht an', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(antwort({}));

    await createRegiebericht({ auftrag_id: 'a-1', titel: 'Regie EG' });

    expect(post).toHaveBeenCalledWith('/aussendienst/regieberichte', {
      auftrag_id: 'a-1',
      titel: 'Regie EG',
    });
  });

  it('signiert mit PNG data-URL und Unterzeichner', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(antwort({}));
    const payload = { unterschrift_png: 'data:image/png;base64,AA', unterzeichner_name: 'K. Kunde' };

    await signRegiebericht(BERICHT_ID, payload);

    expect(post).toHaveBeenCalledWith(
      `/aussendienst/regieberichte/${BERICHT_ID}/signatur`,
      payload
    );
  });

  it('laedt das PDF als Blob', async () => {
    const blob = new Blob(['%PDF'], { type: 'application/pdf' });
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue(antwort(blob));

    expect(await fetchRegieberichtPdf(BERICHT_ID)).toBe(blob);
    expect(get).toHaveBeenCalledWith(`/aussendienst/regieberichte/${BERICHT_ID}/pdf`, {
      responseType: 'blob',
    });
  });

  it('storniert mit Pflicht-Grund als Query-Parameter', async () => {
    const del = vi.spyOn(apiClient, 'delete').mockResolvedValue(antwort(undefined));

    await stornoRegiebericht(BERICHT_ID, 'Falscher Kunde');

    expect(del).toHaveBeenCalledWith(`/aussendienst/regieberichte/${BERICHT_ID}`, {
      params: { grund: 'Falscher Kunde' },
    });
  });
});

describe('Einstellungen', () => {
  it('schaltet das Flag per PUT', async () => {
    const put = vi.spyOn(apiClient, 'put').mockResolvedValue(antwort({}));

    await saveAussendienstSettings(true);

    expect(put).toHaveBeenCalledWith('/settings/aussendienst', {
      aussendienst_pro_aktiv: true,
    });
  });

  it('wendet ein Branchen-Preset an', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(antwort({}));

    await applyBranchenPreset('handwerk');

    expect(post).toHaveBeenCalledWith('/settings/aussendienst/preset/handwerk');
  });
});
