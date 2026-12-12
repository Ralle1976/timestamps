import { describe, it, expect } from 'vitest';
import { formatHours, formatDuration } from '../dateFormat';

describe('formatHours', () => {
  it('rundet auf volle Stunden ohne Rest', () => {
    expect(formatHours(8)).toBe('8 Std');
  });

  it('zeigt Restminuten', () => {
    expect(formatHours(7.5)).toBe('7 Std 30 Min');
  });

  it('erzeugt nie 60 Minuten', () => {
    // Regression: Math.round((hours - wholeHours) * 60) ergab 60 -
    // "1 Std 60 Min" statt "2 Std".
    expect(formatHours(1.999)).toBe('2 Std');
    expect(formatHours(7.9997)).toBe('8 Std');
    expect(formatHours(0.9999)).toBe('1 Std');
  });

  it('behandelt 0 und negative Werte', () => {
    expect(formatHours(0)).toBe('0 Std');
    expect(formatHours(-1)).toBe('0 Std');
  });
});

describe('formatDuration', () => {
  it('zeigt Stunden und Minuten', () => {
    expect(formatDuration(90)).toBe('1 Std 30 Min');
  });

  it('zeigt reine Minuten unter einer Stunde', () => {
    expect(formatDuration(45)).toBe('45 Min');
  });

  it('rundet Bruchminuten und vermeidet 60 Minuten', () => {
    expect(formatDuration(89.5)).toBe('1 Std 30 Min');
  });

  it('klemmt negative Werte auf 0', () => {
    expect(formatDuration(-10)).toBe('0 Min');
  });
});
