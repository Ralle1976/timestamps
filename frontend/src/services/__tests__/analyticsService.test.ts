/**
 * Analytics-Service: Content-Disposition-Parsing, Export-Request, Download.
 */
import type { AxiosResponse } from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  downloadAnalyticsExport,
  parseContentDisposition,
  savePortfolioExport,
  triggerBlobDownload,
} from '../analyticsService';
import { apiClient } from '../api';

const QUERY = { zeitraum: 'monat' as const, stichtag: '2026-11-26' };

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('parseContentDisposition', () => {
  it('bevorzugt filename* und dekodiert UTF-8', () => {
    const header =
      'attachment; filename="Monatsbericht_M_ller.pdf"; ' +
      "filename*=UTF-8''Monatsbericht_M%C3%BCller.pdf";

    expect(parseContentDisposition(header)).toBe('Monatsbericht_Müller.pdf');
  });

  it('faellt auf filename= zurueck', () => {
    expect(parseContentDisposition('attachment; filename="bericht.csv"')).toBe(
      'bericht.csv'
    );
  });

  it('liefert null bei fehlendem oder defektem Header', () => {
    expect(parseContentDisposition(undefined)).toBeNull();
    expect(parseContentDisposition('')).toBeNull();
    expect(parseContentDisposition('inline')).toBeNull();
  });

  it('faengt defekte Prozentkodierung ab', () => {
    const header = "attachment; filename*=UTF-8''%E0%A4%A";
    // decodeURIComponent wirft -> Fallback findet keinen filename=
    expect(parseContentDisposition(header)).toBeNull();
  });

  it('entfernt Pfadanteile aus dem Dateinamen', () => {
    expect(parseContentDisposition('attachment; filename="../../etc/passwd"')).toBe('passwd');
    expect(parseContentDisposition('attachment; filename="berichte\\bericht.csv"')).toBe(
      'bericht.csv'
    );
    expect(parseContentDisposition("attachment; filename*=UTF-8''ordner/TimeStamps_Bericht.csv")).toBe(
      'TimeStamps_Bericht.csv'
    );
    // nur Trennzeichen uebrig: kein brauchbarer Name, Aufrufer nutzt den Fallback
    expect(parseContentDisposition('attachment; filename="///"')).toBeNull();
  });
});

describe('savePortfolioExport', () => {
  function axiosFehler(status: number, daten: unknown): Error {
    // response.data ist bei responseType 'blob' auch im Fehlerfall ein Blob
    return Object.assign(new Error(`Request failed with status code ${status}`), {
      isAxiosError: true,
      response: { status, data: daten },
    });
  }

  it('uebersetzt einen Fehler-Blob mit detail-String in lesbaren Text', async () => {
    const blob = new Blob([JSON.stringify({ detail: 'von_datum darf nicht nach bis_datum liegen' })], {
      type: 'application/json',
    });
    vi.spyOn(apiClient, 'get').mockRejectedValue(axiosFehler(422, blob));

    await expect(
      savePortfolioExport('/analytics/leistungsnachweis', 'csv', {})
    ).rejects.toThrow('von_datum darf nicht nach bis_datum liegen');
  });

  it('baut aus einer Pydantic-422-Liste einen lesbaren Text', async () => {
    const blob = new Blob([
      JSON.stringify({
        detail: [
          { type: 'date_parse', loc: ['query', 'von_datum'], msg: 'Datum im Format JJJJ-MM-TT erwartet' },
          { type: 'missing', loc: ['query', 'bis_datum'], msg: 'Feld fehlt' },
        ],
      }),
    ]);
    vi.spyOn(apiClient, 'get').mockRejectedValue(axiosFehler(422, blob));

    await expect(
      savePortfolioExport('/analytics/fehlzeiten', 'xlsx', {})
    ).rejects.toThrow('Datum im Format JJJJ-MM-TT erwartet; Feld fehlt');
  });

  it('reicht den Original-Fehler durch, wenn der Blob kein JSON liefert', async () => {
    const fehler = axiosFehler(500, new Blob(['<html>Internal Server Error</html>'], { type: 'text/html' }));
    vi.spyOn(apiClient, 'get').mockRejectedValue(fehler);

    await expect(savePortfolioExport('/analytics/arbeitsnachweis', 'pdf', {})).rejects.toBe(fehler);
  });

  it('reicht Fehler ohne Blob-Antwort unverändert durch', async () => {
    const fehler = axiosFehler(0, undefined);
    vi.spyOn(apiClient, 'get').mockRejectedValue(fehler);

    await expect(savePortfolioExport('/analytics/leistungsnachweis', 'csv', {})).rejects.toBe(fehler);
  });
});

describe('downloadAnalyticsExport', () => {
  it('laedt CSV als Blob und liest den Dateinamen', async () => {
    const blob = new Blob(['a;b'], { type: 'text/csv' });
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: blob,
      headers: {
        'content-disposition': 'attachment; filename="TimeStamps_Monatsbericht.csv"',
      },
    } as unknown as AxiosResponse);

    const ergebnis = await downloadAnalyticsExport('csv', QUERY);

    expect(getSpy).toHaveBeenCalledWith(
      '/analytics/export/csv',
      expect.objectContaining({
        params: QUERY,
        responseType: 'blob',
      })
    );
    expect(ergebnis.filename).toBe('TimeStamps_Monatsbericht.csv');
    expect(ergebnis.blob).toBe(blob);
  });

  it('setzt bei DATEV die Kodierung (Default utf-8-sig)', async () => {
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: new Blob(['x']),
      headers: {},
    } as unknown as AxiosResponse);

    await downloadAnalyticsExport('datev', QUERY);

    expect(getSpy).toHaveBeenCalledWith(
      '/analytics/export/datev',
      expect.objectContaining({
        params: expect.objectContaining({ encoding: 'utf-8-sig' }),
      })
    );
  });

  it('nutzt einen Fallback-Dateinamen ohne Header', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: new Blob(['x']),
      headers: {},
    } as unknown as AxiosResponse);

    expect((await downloadAnalyticsExport('pdf', QUERY)).filename).toBe(
      'TimeStamps_Monatsbericht.pdf'
    );
    expect(
      (await downloadAnalyticsExport('pdf', { ...QUERY, zeitraum: 'woche' })).filename
    ).toBe('TimeStamps_Wochenbericht.pdf');
  });
});

describe('triggerBlobDownload', () => {
  it('erzeugt, klickt und raeumt den Objekt-URL wieder auf', () => {
    const link = {
      href: '',
      download: '',
      rel: '',
      click: vi.fn(),
      remove: vi.fn(),
    };
    const appendChild = vi.fn();
    vi.stubGlobal('document', {
      createElement: vi.fn(() => link),
      body: { appendChild },
    });
    const createObjectURL = vi.fn(() => 'blob:test');
    const revokeObjectURL = vi.fn();
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL });
    vi.useFakeTimers();

    triggerBlobDownload(new Blob(['x']), 'bericht.csv');

    expect(createObjectURL).toHaveBeenCalled();
    expect(link.href).toBe('blob:test');
    expect(link.download).toBe('bericht.csv');
    expect(link.rel).toBe('noopener');
    expect(appendChild).toHaveBeenCalledWith(link);
    expect(link.click).toHaveBeenCalledTimes(1);
    expect(link.remove).toHaveBeenCalledTimes(1);

    vi.runAllTimers();
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:test');
  });
});
