import { describe, expect, it } from 'vitest';
import type { CockpitKpi } from '../../../types';
import { lageKarten } from '../vrFluegelTextur';
import { board, controller, konflikt, kpi } from './vrFixtures';

describe('lageKarten', () => {
  it('ohne KPI Striche, mit KPI die Live-Werte; Konflikte zählt sie aus dem Board', async () => {
    const antwort = board();
    antwort.zeilen[0].konflikte.push(konflikt());
    const { c } = controller(antwort);
    expect(lageKarten(c.stand).map((k) => k.wert)).toEqual(['–', '–', '– · 0 krank', '0 · 0 hart', '–', '–']);

    await c.boardLaden();
    c.setKpi(kpi({
      mitarbeiter: { gesamt: 38, aktiv: 34, heute_im_dienst: 27, heute_offen: 3 },
      urlaub: { offene_antraege_tage: 3, resturlaub_tage: 18 },
    }));
    expect(lageKarten(c.stand)).toEqual([
      { label: 'Im Dienst', wert: '27', ton: 'akzent' },
      { label: 'Offene Schichten heute', wert: '2', ton: 'warnung' },
      { label: 'Anträge offen', wert: '4 · 1 krank', ton: 'normal' },
      { label: 'Konflikte dieser Woche', wert: '1 · 1 hart', ton: 'gefahr' },
      { label: 'Überstunden', wert: '12.5 h', ton: 'normal' },
      { label: 'Resturlaub', wert: '18 Tage', ton: 'normal' },
    ]);
  });

  it('eine Teil-Antwort des KPI-Endpunkts reißt den Flügel nicht: überall Striche, nirgends undefined', () => {
    const { c } = controller();
    c.setKpi({ mitarbeiter: { heute_im_dienst: 3 } } as unknown as CockpitKpi);
    const karten = lageKarten(c.stand);

    expect(karten.map((k) => k.wert)).toEqual(['3', '–', '– · 0 krank', '0 · 0 hart', '–', '–']);
    expect(karten.every((k) => !k.wert.includes('undefined'))).toBe(true);
  });
});
