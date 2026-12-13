import { describe, it, expect } from 'vitest';
import { statistik_fenster, computeDashboardStats } from '../workStats';
import type { ZeitEntry } from '../../types';

function eintrag(typ: string, iso: string): ZeitEntry {
  return { id: iso + typ, typ, timestamp: iso } as ZeitEntry;
}

describe('statistik_fenster', () => {
  it('nutzt den frueheren von Monats- und Wochenanfang', () => {
    // 01.11.2026 ist ein Sonntag - die Woche beginnt am 26.10.
    const fenster = statistik_fenster(new Date(2026, 10, 1, 12, 0, 0));
    expect(fenster.monthStart).toBe('2026-11-01');
    expect(fenster.weekStart).toBe('2026-10-26');
    expect(fenster.von).toBe('2026-10-26');
  });

  it('nutzt den Monatsanfang, wenn die Woche spaeter beginnt', () => {
    // 15.11.2026 ist ein Sonntag - die Woche beginnt am 09.11.
    const fenster = statistik_fenster(new Date(2026, 10, 15, 12, 0, 0));
    expect(fenster.weekStart).toBe('2026-11-09');
    expect(fenster.von).toBe('2026-11-01');
  });
});

describe('computeDashboardStats', () => {
  const now = new Date(2026, 10, 1, 12, 0, 0);

  it('zaehlt die Tage der vorigen Woche mit, die im Monat liegen', () => {
    // Regression: geladen wurde nur ab Monatsanfang - die Tage vom
    // 26.10. bis 31.10. fehlten in der Wochenstatistik.
    const eintraege = [
      eintrag('kommen', '2026-10-26T08:00:00'),
      eintrag('gehen', '2026-10-26T16:00:00'),
      eintrag('kommen', '2026-11-01T08:00:00'),
      eintrag('gehen', '2026-11-01T16:00:00'),
    ];

    const stats = computeDashboardStats(eintraege, now);

    expect(stats.week_hours).toBe(16);
    expect(stats.month_hours).toBe(8);
  });

  it('leitet den Stempelstatus aus dem juengsten Eintrag ab', () => {
    const stats = computeDashboardStats(
      [eintrag('kommen', '2026-11-01T08:00:00')],
      now
    );
    expect(stats.current_status).toBe('checked_in');
  });
});
