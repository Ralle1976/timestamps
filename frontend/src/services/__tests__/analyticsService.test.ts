/**
 * Analytics-Service: Content-Disposition-Parsing, Export-Request, Download.
 */
import type { AxiosResponse } from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  downloadAnalyticsExport,
  parseContentDisposition,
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
