import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import {
  horizontEnde, horizontNav, horizontStart, horizontTitel, tageZwischen, wochenImZeitraum,
} from '../workbench/kalenderRaster';
import TafelKopf from '../workbench/TafelKopf';

describe('Quartals-Horizont', () => {
  it('plant 13 volle Wochen ab Montag und springt um ein ganzes Quartal', () => {
    expect(horizontStart('quartal', '2026-12-16')).toBe('2026-12-14');
    expect(horizontEnde('quartal', '2026-12-14')).toBe('2027-03-14');
    expect(horizontTitel('quartal', '2026-12-14', '2027-03-14')).toBe('13 Wochen · 14.12.2026 – 14.03.2027');
    expect(horizontNav('quartal', '2026-12-14', 1)).toBe('2027-03-15');
    expect(horizontNav('quartal', '2026-12-14', -1)).toBe('2026-09-14');
    expect(wochenImZeitraum('2026-12-14', '2027-03-14')).toHaveLength(13);
  });

  it('beschriftet den Kopf mit Tageszahl, Kalenderwoche am Montag und Monatsnamen', () => {
    const start = '2026-12-14';
    const html = renderToStaticMarkup(createElement(TafelKopf, {
      blatt: [],
      daten: {
        horizont: 'quartal', start, ende: '2027-01-10', tage: tageZwischen(start, '2027-01-10'), wochen: [],
        feiertage: { '2026-12-25': '1. Weihnachtstag' }, farbmodus: 'status', heute: '', mitKwSpalte: false,
      },
    }));
    expect(html).toContain('aria-label="Mo 14.12.2026"');
    expect(html).toContain('Dez 2026');
    expect(html).toContain('KW 52');
    expect(html).toContain('KW 1');
    expect(html).toContain('Jan 2027');
    // Der Feiertag steht im Tooltip — die schmale Spalte zeigt nur die Zahl.
    expect(html).toContain('title="1. Weihnachtstag"');
    expect(html).not.toContain('Fr 25.<');
  });
});
