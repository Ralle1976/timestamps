import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { translateKey } from '../../../i18n/core';
import type { CockpitKpi } from '../../../types';
import { CockpitKpiBlock } from '../CockpitKpiBlock';
import { kpi } from './vrFixtures';

const text = (key: string): string => translateKey('de', `cockpit.kpi.${key}`);
const render = (antwort: unknown, fehler: string | null = null): string =>
  renderToStaticMarkup(<CockpitKpiBlock kpi={antwort as CockpitKpi} fehler={fehler} />);

describe('CockpitKpiBlock', () => {
  it('eine leere oder teilweise KPI-Antwort zeigt den Hinweis statt abzustürzen', () => {
    const teilweise: unknown[] = [
      {},
      { ...kpi(), mitarbeiter: undefined },
      { ...kpi(), monatsabschluss: { stufe: null } },
      { ...kpi(), fehler: undefined },
    ];
    for (const antwort of teilweise) {
      const html = render(antwort);
      expect(html).toContain(text('unavailable'));
      expect(html).not.toContain(text('employeesTotal'));
    }
  });

  it('ohne vollständige Antwort steht der Abruf-Fehler im Hinweis', () => {
    const html = render({}, 'Cockpit-Kennzahlen nicht erreichbar');
    expect(html).toContain('Cockpit-Kennzahlen nicht erreichbar');
    expect(html).not.toContain(text('unavailable'));
  });

  it('eine vollständige Antwort rendert die Kennzahlen', () => {
    const html = render(kpi());
    expect(html).toContain(text('employeesTotal'));
    expect(html).toContain('>42<');
    expect(html).not.toContain(text('unavailable'));
  });

  it('nicht berechenbare Kennzahlen bleiben Striche', () => {
    const html = render(kpi({ fehler: ['mitarbeiter'] }));
    expect(html).toContain(text('uncomputable').replace('{{list}}', 'mitarbeiter'));
    expect(html).toContain(text('notComputableShort'));
  });
});
