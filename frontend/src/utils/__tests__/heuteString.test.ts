import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  heuteString,
  istAbgelaufen,
  satzGueltigkeit,
  zaehleAbgelaufene,
} from '../planung';
import { pruefeZeitraum } from '../zeitraum';
import { standardFilter } from '../../components/audit/forensikUtils';
import { standardSpec } from '../../components/analytics/wunschberichtUtils';
import type { RessourceQualifikation } from '../../types/planung';

describe('planung: heuteString und Datumsvergleiche (#81)', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 11, 17, 12, 0, 0));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('liefert ISO yyyy-MM-dd statt dd.MM.yyyy', () => {
    expect(heuteString(new Date(2026, 11, 17, 12, 0, 0))).toBe('2026-12-17');
    expect(heuteString(new Date(2026, 0, 5, 8, 30, 0))).toBe('2026-01-05');
    expect(heuteString()).toBe('2026-12-17');
  });

  it('prueft istAbgelaufen und zaehleAbgelaufene taggenau gegen heute', () => {
    expect(istAbgelaufen('2020-01-01')).toBe(true);
    expect(istAbgelaufen('2026-12-16')).toBe(true);
    expect(istAbgelaufen('2026-12-17')).toBe(false);
    expect(istAbgelaufen('2026-12-18')).toBe(false);
    expect(istAbgelaufen(null)).toBe(false);

    const qualis = [
      { id: '1', gueltig_bis: '2020-01-01' },
      { id: '2', gueltig_bis: '2026-12-17' },
      { id: '3', gueltig_bis: '2027-05-01' },
    ] as unknown as RessourceQualifikation[];
    expect(zaehleAbgelaufene(qualis)).toBe(1);
  });

  it('bestimmt satzGueltigkeit korrekt ueber ISO-Datumsgrenzen', () => {
    expect(satzGueltigkeit({ gueltig_von: '2020-01-01', gueltig_bis: '2099-12-31' })).toBe('gueltig');
    expect(satzGueltigkeit({ gueltig_von: '2020-01-01', gueltig_bis: '2026-12-01' })).toBe('abgelaufen');
    expect(satzGueltigkeit({ gueltig_von: '2026-12-18', gueltig_bis: null })).toBe('zukuenftig');
  });

  it('erzeugt gueltige Standardzeitraeume fuer Forensik und Wunschbericht', () => {
    const filter = standardFilter();
    expect(filter.von).toBe('2026-11-17');
    expect(filter.bis).toBe('2026-12-17');
    expect(pruefeZeitraum(filter.von, filter.bis, 366)).toBeNull();

    const spec = standardSpec();
    expect(spec.von).toBe('2026-11-17');
    expect(spec.bis).toBe('2026-12-17');
    expect(pruefeZeitraum(spec.von, spec.bis, 366)).toBeNull();
  });
});
