/**
 * BMF-Reisepauschalen-Service (Wave 10B): Pfade und Payloads von Abfrage,
 * Import, Abruf und Jahres-Bestaetigung sowie das Lesen der JSON-Datei.
 */
import type { AxiosResponse } from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  bestaetigeBmf,
  fetchBmfAktualitaet,
  fetchBmfPauschalen,
  importiereBmfDokument,
  liesBmfDatei,
  syncBmfAusQuelle,
  type BmfAktualitaetZeitraum,
} from '../bmfService';
import { apiClient } from '../api';

const KENNUNG = 'bmf-standard-2026';

function antwort<T>(data: T): AxiosResponse<T> {
  return { data } as unknown as AxiosResponse<T>;
}

const zeitraum: BmfAktualitaetZeitraum = {
  status: 'standard',
  bezugsdatum: '2026-12-15',
  bezugsjahr: 2026,
  bestaetigt: false,
  geladen: false,
  veraltet: true,
  warnung: 'Hinweis: Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr',
  hinweis: 'BMF-Pauschalen 2026: mitgelieferter Standard vom 2026-01-01',
  stand_jahr: 2026,
  bmf_schreiben_datum: '2026-01-01',
  stand_datum: '2026-01-01',
  gueltig_ab: '2026-01-01',
  quelle_url: null,
  quelle_hinweis: 'BMF-Schreiben',
  quelle_typ: 'fixture',
  kennung: KENNUNG,
  pruefsumme: 'abc',
  bestaetigt_am: null,
  bestaetigt_von: null,
  jahre: [],
  abschnitte: [],
  fallback: false,
};

afterEach(() => {
  vi.restoreAllMocks();
});

describe('Aktualität und Tabellenstand', () => {
  it('prueft ohne Zeitraum ab heute und reicht einen Zeitraum als Query durch', async () => {
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue(antwort(zeitraum));

    await fetchBmfAktualitaet();
    await fetchBmfAktualitaet({ von_datum: '2026-11-01', bis_datum: '2026-11-30' });

    expect(get).toHaveBeenNthCalledWith(1, '/vma/aktualitaet', { params: {} });
    expect(get).toHaveBeenNthCalledWith(2, '/vma/aktualitaet', {
      params: { von_datum: '2026-11-01', bis_datum: '2026-11-30' },
    });
  });

  it('listet die Laendersaetze mit und ohne Bezugsdatum', async () => {
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue(antwort({ pauschalen: [] }));

    await fetchBmfPauschalen();
    await fetchBmfPauschalen('2026-12-31');

    expect(get).toHaveBeenNthCalledWith(1, '/aussendienst/vma-pauschalen', { params: undefined });
    expect(get).toHaveBeenNthCalledWith(2, '/aussendienst/vma-pauschalen', {
      params: { bezugsdatum: '2026-12-31' },
    });
  });
});

describe('Schreibwege (Admin)', () => {
  it('ruft die am Server konfigurierte Quelle ab', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(
      antwort({ kennung: KENNUNG, anzahl: 3, ersetzt: false })
    );

    const ergebnis = await syncBmfAusQuelle();

    expect(post).toHaveBeenCalledWith('/vma/sync', { quelle: 'url' });
    expect(ergebnis.kennung).toBe(KENNUNG);
  });

  it('importiert das gelesene Dokument unveraendert', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(
      antwort({ kennung: KENNUNG, anzahl: 3, ersetzt: true })
    );
    const dokument = { kennung: KENNUNG, pauschalen: [{ code: 'AT' }] };

    const ergebnis = await importiereBmfDokument(dokument);

    expect(post).toHaveBeenCalledWith('/vma/sync', { quelle: 'dokument', dokument });
    expect(ergebnis.ersetzt).toBe(true);
  });

  it('bestaetigt genau Jahr und Kennung', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(
      antwort({ ...zeitraum, status: 'bestaetigt' })
    );

    const ergebnis = await bestaetigeBmf(2026, KENNUNG);

    expect(post).toHaveBeenCalledWith('/vma/aktualitaet/bestaetigen', {
      jahr: 2026,
      kennung: KENNUNG,
    });
    expect(ergebnis.status).toBe('bestaetigt');
  });
});

describe('liesBmfDatei', () => {
  it('liefert das geparste Dokument', async () => {
    const dokument = { kennung: KENNUNG, pauschalen: [{ code: 'DE', land: 'Deutschland' }] };

    expect(await liesBmfDatei(new Blob([JSON.stringify(dokument)]))).toEqual(dokument);
  });

  it('ignoriert eine BOM am Dateianfang', async () => {
    const dokument = { kennung: KENNUNG, pauschalen: [] };

    expect(await liesBmfDatei(new Blob(['\uFEFF' + JSON.stringify(dokument)]))).toEqual(dokument);
  });

  it('meldet ungültiges JSON mit Hinweis auf die .json-Datei', async () => {
    await expect(liesBmfDatei(new Blob(['{kein json']))).rejects.toThrow(
      'Die Datei enthält kein gültiges JSON. Bitte die unveränderte .json-Datei wählen.'
    );
  });

  it('meldt einen Lesefehler der Oberflaeche', async () => {
    const datei = { text: () => Promise.reject(new Error('aborted')) } as unknown as Blob;

    await expect(liesBmfDatei(datei)).rejects.toThrow('Die Datei konnte nicht gelesen werden.');
  });
});
