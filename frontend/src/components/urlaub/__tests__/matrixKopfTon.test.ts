import { describe, it, expect } from 'vitest';
import { kopfZellenTon } from '../matrixKopfTon';

// Regression #124 Rework: Die sticky Datumskopfzellen trugen `bg-surface-sunken`
// bedingungslos. Im gebauten CSS liegt diese Klasse hinter `bg-danger-50` und
// `bg-primary-50`, also verschwand der Kollisions- und der Heute-Ton im Kopf.

const KOMBINATIONEN = [
  [false, false, false],
  [false, false, true],
  [false, true, false],
  [false, true, true],
  [true, false, false],
  [true, false, true],
  [true, true, false],
  [true, true, true],
] as const;

describe('kopfZellenTon', () => {
  it.each(KOMBINATIONEN)('gibt genau eine deckende Hintergrund-Klasse (heute=%s, wochenende=%s, kollision=%s)', (heute, wochenende, kollision) => {
    const klassen = kopfZellenTon(heute, wochenende, kollision).split(' ');
    expect(klassen.filter((k) => k.startsWith('bg-'))).toHaveLength(1);
    expect(klassen.filter((k) => k.startsWith('text-')).length).toBeLessThanOrEqual(1);
  });

  it('tönt einen Kollisionstag rot, wenn kein Kalenderzustand greift', () => {
    expect(kopfZellenTon(false, false, true)).toBe('bg-danger-50 text-danger-600');
  });

  it('lässt Heute vor Kollision und Wochenende Vorrang haben', () => {
    expect(kopfZellenTon(true, false, false)).toBe(
      'bg-primary-50 text-primary-ink ring-1 ring-inset ring-primary-600/40'
    );
    expect(kopfZellenTon(true, false, true)).toBe(kopfZellenTon(true, false, false));
    expect(kopfZellenTon(true, true, false)).toBe(kopfZellenTon(true, false, false));
  });

  it('lässt Wochenende vor Kollision Vorrang haben', () => {
    expect(kopfZellenTon(false, true, false)).toBe('bg-surface-sunken text-ink-muted');
    expect(kopfZellenTon(false, true, true)).toBe('bg-surface-sunken text-ink-muted');
  });

  it('gibt einem normalen Tag die deckende Basisfläche', () => {
    expect(kopfZellenTon(false, false, false)).toBe('bg-surface-sunken');
  });
});
