/**
 * S-UTC (#272) Wächter: heuteString() liefert den lokalen Kalendertag (Ortszeit),
 * nicht den UTC-Tag von toISOString(). Bei 20.12.2026 00:30 MEZ (= 19.12.2026 23:30 UTC)
 * muss heuteString() 2026-12-20 liefern; toISOString() liefert irrtümlich 2026-12-19.
 *
 * Der Test muss gegen den Originalfehler (toISOString) rot sein und nach Umstellung
 * auf heuteString() grün.
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { heuteString } from '../utils/planung';

afterEach(() => {
  vi.useRealTimers();
});

describe('S-UTC (#272) — lokaler Kalendertag statt UTC-Tag', () => {
  it('heuteString() liefert 2026-12-20 bei 20.12.2026 00:30 MEZ (23:30 UTC am 19.)', () => {
    // 20.12.2026 00:30 MEZ = 19.12.2026 23:30 UTC
    vi.setSystemTime(new Date('2026-12-19T23:30:00Z'));
    expect(heuteString()).toBe('2026-12-20');
  });

  it('toISOString() liefert bei gleicher Uhrzeit den falschen Tag (Originalfehler-Beleg)', () => {
    vi.setSystemTime(new Date('2026-12-19T23:30:00Z'));
    expect(new Date().toISOString().slice(0, 10)).toBe('2026-12-19');
  });
});
