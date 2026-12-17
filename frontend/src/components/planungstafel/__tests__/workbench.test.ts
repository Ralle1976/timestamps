import { readFileSync } from 'node:fs';
import type { KeyboardEvent } from 'react';
import { describe, expect, it, vi } from 'vitest';
import type { EinsatzOut, ZeileOut } from '../../../services/planungstafelService';
import { vorschauKonflikte } from '../konfliktPreview';
import { auslastung, sollAmTag, statusVon, summeAuslastung, tagesSumme } from '../workbench/auslastung';
import {
  horizontEnde, horizontNav, horizontStart, horizontTitel, isoKalenderwoche,
  wochenImZeitraum,
} from '../workbench/kalenderRaster';
import { radioTasten } from '../workbench/radioTasten';
import { SLOT_KURZ, zeitBereich, zeitKonflikte } from '../workbench/schichtZeiten';
import { spurenBauen } from '../workbench/spuren';
import { board, einsatz, WOCHENTAGE, zeile } from './planerHelfer';

describe('kalenderRaster', () => {
  it('rechnet ISO-Kalenderwochen ueber den Jahreswechsel', () => {
    expect(isoKalenderwoche('2026-12-29')).toEqual({ kw: 53, jahr: 2026 });
    expect(isoKalenderwoche('2027-01-04')).toEqual({ kw: 1, jahr: 2027 });
    expect(isoKalenderwoche('2027-01-01')).toEqual({ kw: 53, jahr: 2026 });
  });

  it('laesst Woche und 2 Wochen am Montag beginnen, den Monat am Ersten', () => {
    expect(horizontStart('woche', '2026-12-16')).toBe('2026-12-14');
    expect(horizontEnde('woche', '2026-12-14')).toBe('2026-12-20');
    expect(horizontStart('zweiwochen', '2026-12-20')).toBe('2026-12-14');
    expect(horizontEnde('zweiwochen', '2026-12-14')).toBe('2026-12-27');
    expect(horizontStart('monat', '2026-12-16')).toBe('2026-12-01');
    expect(horizontEnde('monat', '2026-12-01')).toBe('2026-12-31');
    expect(horizontNav('monat', '2026-12-01', 1)).toBe('2027-01-01');
    expect(horizontNav('monat', '2027-01-01', -1)).toBe('2026-12-01');
    expect(horizontNav('woche', '2026-12-28', 1)).toBe('2027-01-04');
  });

  it('teilt den Monat in volle Kalenderwochen mit abgeschnittenen Raendern', () => {
    const wochen = wochenImZeitraum('2026-12-01', '2026-12-31');
    expect(wochen.map((w) => w.kw)).toEqual([49, 50, 51, 52, 53]);
    expect(wochen[0].tage).toEqual(['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06']);
    expect(wochen[4].tage).toEqual(['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31']);
    expect(wochen[2].tage[0]).toBe('2026-12-14');
  });

  it('beschriftet die Horizonte', () => {
    expect(horizontTitel('woche', '2026-12-14', '2026-12-20')).toBe('KW 51 · 14.–20.12.');
    expect(horizontTitel('zweiwochen', '2026-12-14', '2026-12-27')).toBe('KW 51–52 · 14.–27.12.');
    expect(horizontTitel('zweiwochen', '2026-12-28', '2027-01-10')).toBe('KW 53–1 · 28.12.–10.01.');
    expect(horizontTitel('monat', '2026-12-01', '2026-12-31')).toBe('Dezember 2026');
  });
});

describe('schichtZeiten', () => {
  it('nimmt Slot-Standardzeiten oder echte Zeiten, Nacht ueber Mitternacht', () => {
    expect(zeitBereich({ slot: 'nacht', start_zeit: null, end_zeit: null })).toEqual([22, 30]);
    expect(zeitBereich({ slot: 'tag', start_zeit: '22:00:00', end_zeit: '06:00:00' })).toEqual([22, 30]);
    // Ende == Beginn ist ein Null-Einsatz, kein 24-h-Einsatz
    expect(zeitBereich({ slot: 'tag', start_zeit: '22:00:00', end_zeit: '22:00:00' })).toEqual([22, 22]);
    expect(SLOT_KURZ.spaet).toBe('Spät');
  });

  it('rechnet Wegezeit und Ueberlappung auch gegen den Vortag und Folgetag', () => {
    const bestehend = [
      einsatz('e0', '2026-12-13', 'nacht', 'a2', 'Baustelle Süd'),
      einsatz('e1', '2026-12-13', 'spaet', 'a3', 'Werkhalle', {
        start_zeit: '14:00:00', end_zeit: '06:30:00',
      }),
      einsatz('e2', '2026-12-11', 'nacht', 'a4', 'Altbaustelle'),
    ];
    const neu = (slot: EinsatzOut['slot'], datum = '2026-12-14') => zeitKonflikte(bestehend, {
      datum, slot, start_zeit: null, end_zeit: null, auftrag_id: 'a1',
    });
    expect(neu('frueh')).toEqual([
      { text: 'Keine Wegezeit zu Baustelle Süd', hart: false },
      { text: 'Zeiten überschneiden sich mit Werkhalle', hart: true },
    ]);
    expect(neu('tag')).toEqual([]);
    expect(neu('nacht')).toEqual([]);
    expect(zeitKonflikte([einsatz('e9', '2026-12-15', 'frueh', 'a2', 'Nord')], {
      datum: '2026-12-14', slot: 'nacht', start_zeit: null, end_zeit: null, auftrag_id: 'a1',
    })).toEqual([{ text: 'Keine Wegezeit zu Nord', hart: false }]);
  });

  it('meldet Wegezeit unter 30 Minuten als Hinweis', () => {
    const bestehend = [einsatz('e1', '2026-12-14', 'frueh', 'a2', 'Baustelle Süd')];
    const neu = (slot: EinsatzOut['slot'], auftragId: string | null = 'a1') => zeitKonflikte(bestehend, {
      datum: '2026-12-14', slot, start_zeit: null, end_zeit: null, auftrag_id: auftragId,
    });
    expect(neu('spaet')).toEqual([{ text: 'Keine Wegezeit zu Baustelle Süd', hart: false }]);
    expect(neu('tag')).toEqual([{ text: 'Zeiten überschneiden sich mit Baustelle Süd', hart: true }]);
    expect(neu('frueh')).toEqual([]);
    expect(neu('spaet', 'a2')).toEqual([]);
    expect(neu('spaet', null)).toEqual([]);
    expect(neu('nacht')).toEqual([]);
  });

  it('rechnet Luecken mit echten Zeiten in Minuten', () => {
    const bestehend = [einsatz('e1', '2026-12-14', 'frueh', 'a2', 'Werkhalle', {
      start_zeit: '06:00:00', end_zeit: '13:45:00',
    })];
    expect(zeitKonflikte(bestehend, {
      datum: '2026-12-14', slot: 'spaet', start_zeit: null, end_zeit: null, auftrag_id: 'a1',
    })).toEqual([{ text: 'Nur 15 min Wegezeit zu Werkhalle', hart: false }]);
  });

  it('prueft die Ruhezeit auch gegen Einsaetze vor dem Sichtfenster', () => {
    const zeileMitVortag = zeile('m-anna', 'Anna', {
      vortag_einsaetze: [einsatz('e0', '2026-12-13', 'nacht', 'a2', 'Baustelle Süd')],
    });
    const regeln = (z: ZeileOut) => vorschauKonflikte(z, [z], '2026-12-14', '2026-12-14', 'frueh', null)
      .map((k) => k.regel);
    expect(regeln(zeileMitVortag)).toContain('Ruhezeit');
    expect(regeln(zeile('m-anna', 'Anna'))).not.toContain('Ruhezeit');
  });

  it('rechnet Ruhezeit ab Vortagsende in echten Stunden', () => {
    const regeln = (vortag: EinsatzOut, slot: string) => vorschauKonflikte(
      zeile('m-anna', 'Anna', { vortag_einsaetze: [vortag] }), [], '2026-12-14', '2026-12-14', slot, null,
    ).map((k) => k.regel);
    const frueh = einsatz('f', '2026-12-13', 'frueh', 'a2', 'Süd', {
      start_zeit: '06:00:00', end_zeit: '14:00:00',
    });
    const spaet = einsatz('s', '2026-12-13', 'spaet', 'a2', 'Süd', {
      start_zeit: '14:00:00', end_zeit: '22:00:00',
    });
    const nacht = einsatz('n', '2026-12-13', 'nacht', 'a2', 'Süd');
    expect(regeln(frueh, 'tag')).not.toContain('Ruhezeit'); // 18 h
    expect(regeln(spaet, 'tag')).toContain('Ruhezeit'); // 10 h
    expect(regeln(spaet, 'spaet')).not.toContain('Ruhezeit'); // 16 h
    expect(regeln(nacht, 'frueh')).toContain('Ruhezeit'); // 0 h
    expect(regeln(nacht, 'nacht')).not.toContain('Ruhezeit'); // 16 h
  });
});

describe('auslastung', () => {
  const feiertage: Record<string, string> = { '2026-12-25': '1. Weihnachtstag' };
  const tag = (stunden: number) => Array.from({ length: Math.round(stunden / 8) }, (_, i) => (
    einsatz(`e${i}`, '2026-12-15', 'tag', 'a1', 'Nord')
  ));

  it('unterscheidet unterbucht, passt und ueberbucht mit 15 min Toleranz', () => {
    expect(statusVon(0, 8, 1)).toBe('unterbucht');
    expect(statusVon(7.5, 8, 1)).toBe('unterbucht');
    expect(statusVon(7.75, 8, 1)).toBe('passt');
    expect(statusVon(8, 8, 1)).toBe('passt');
    expect(statusVon(16, 8, 1)).toBe('ueberbucht');
    expect(auslastung(zeile('m1', 'A', { einsaetze: tag(8) }), ['2026-12-15'], feiertage))
      .toEqual({ plan: 8, soll: 8, status: 'passt' });
  });

  it('setzt Soll auf 0 fuer Wochenende, Feiertag und Abwesenheit', () => {
    const z = zeile('m1', 'A', {
      abwesenheiten: [{ von_datum: '2026-12-16', bis_datum: '2026-12-16', typ: 'urlaub', typ_label: 'Urlaub' }],
      soll_pro_tag: { '2026-12-17': 6 },
    });
    expect(sollAmTag(z, '2026-12-16', feiertage)).toBe(0);
    expect(sollAmTag(z, '2026-12-17', feiertage)).toBe(6);
    expect(sollAmTag(z, '2026-12-19', feiertage)).toBe(0);
    expect(sollAmTag(z, '2026-12-25', feiertage)).toBe(0);
    expect(sollAmTag(z, '2026-12-15', feiertage)).toBe(8);
    expect(auslastung(z, ['2026-12-19'], feiertage).status).toBe('frei');
  });

  it('summiert die Woche mit Toleranz je Soll-Tag', () => {
    const voll = zeile('m1', 'A', { einsaetze: WOCHENTAGE.flatMap((d) => [einsatz(`v${d}`, d, 'tag', 'a1', 'Nord')]) });
    expect(auslastung(voll, WOCHENTAGE, feiertage)).toEqual({ plan: 40, soll: 40, status: 'passt' });
    const fast = zeile('m2', 'B', { einsaetze: [
      ...WOCHENTAGE.slice(0, 4).flatMap((d) => [einsatz(`v${d}`, d, 'tag', 'a1', 'Nord')]),
      einsatz('kurz', WOCHENTAGE[4], 'tag', 'a1', 'Nord', { start_zeit: '08:00:00', end_zeit: '15:45:00' }),
    ] });
    expect(auslastung(fast, WOCHENTAGE, feiertage)).toEqual({ plan: 39.75, soll: 40, status: 'passt' });
    expect(auslastung({ ...fast, einsaetze: fast.einsaetze.map((e, i) => (
      i === 4 ? { ...e, end_zeit: '14:00:00' } : e
    )) }, WOCHENTAGE, feiertage).status).toBe('unterbucht');
  });

  it('bildet Tagessumme und Zeitraum-Summe ueber Blatt-Zeilen', () => {
    const zeilen = [zeile('m1', 'A', { einsaetze: tag(8) }), zeile('m2', 'B')];
    expect(tagesSumme(zeilen, '2026-12-15', feiertage)).toEqual({ plan: 8, soll: 16, status: 'unterbucht' });
    expect(summeAuslastung(zeilen, ['2026-12-15'], feiertage)).toEqual({ plan: 8, soll: 16, status: 'unterbucht' });
  });
});

describe('spuren', () => {
  it('listet Mitarbeiter, Kolonnen als Aggregat und Geraete in einer Tafel', () => {
    const b = board({
      zeilen: [zeile('m-anna', 'Anna', { kolonne_id: 'k-a' }), zeile('m-ben', 'Ben')],
      ressourcen_zeilen: [zeile('r-sprinter', 'Sprinter', { ressource_typ: 'fahrzeug', mitarbeiter_id: null })],
    });
    const alle = spurenBauen(b, 'alle');
    expect(alle.map((s) => [s.typ, s.zielId])).toEqual([
      ['mitarbeiter', 'm-anna'], ['mitarbeiter', 'm-ben'], ['kolonne', 'k-a'], ['fahrzeug', 'r-sprinter'],
    ]);
    expect(alle[2].mitglieder.map((m) => m.name)).toEqual(['Anna']);
    expect(spurenBauen(b, 'fahrzeug').map((s) => s.id)).toEqual(['r-sprinter']);
  });

  it('zählt eine Kolonne mit allen Mitgliedern — auch den hinter dem Tafel-Filter', () => {
    const b = board({
      zeilen: [zeile('m-anna', 'Anna', { kolonne_id: 'k-a' })],
      optionen: { ...board().optionen, kolonnen: [{ id: 'k-a', name: 'Kolonne A', mitglieder_zaehler: 3 }] },
    });
    expect(spurenBauen(b, 'kolonne')[0]).toMatchObject({ ausgeblendet: 2, untertitel: '1 von 3 Mitgliedern sichtbar' });
    expect(spurenBauen(board(), 'kolonne')[0]).toMatchObject({ ausgeblendet: 0, untertitel: '0 Mitglieder' });
  });
});

describe('radioTasten', () => {
  const IDS = ['woche', 'zweiwochen', 'monat', 'quartal'];
  const taste = (key: string, aktuell: string) => {
    const focus = vi.fn();
    const waehlen = vi.fn();
    const preventDefault = vi.fn();
    radioTasten(IDS, aktuell, waehlen).onKeyDown({
      key, preventDefault, currentTarget: { querySelector: () => ({ focus }) },
    } as unknown as KeyboardEvent<HTMLElement>);
    return { waehlen, preventDefault, focus };
  };

  it('wählt mit den Pfeiltasten den Nachbarn — am Ende beginnt es vorn', () => {
    expect(taste('ArrowRight', 'quartal').waehlen).toHaveBeenCalledWith('woche');
    expect(taste('ArrowLeft', 'woche').waehlen).toHaveBeenCalledWith('quartal');
    expect(taste('ArrowDown', 'woche').waehlen).toHaveBeenCalledWith('zweiwochen');
    expect(taste('ArrowUp', 'monat').waehlen).toHaveBeenCalledWith('zweiwochen');
    expect(taste('ArrowRight', 'woche').focus).toHaveBeenCalledOnce();
  });

  it('lässt andere Tasten in Ruhe und hält nur die gewählte Taste im Tabstopp', () => {
    expect(taste('Tab', 'woche').waehlen).not.toHaveBeenCalled();
    expect(taste('Tab', 'woche').preventDefault).not.toHaveBeenCalled();
    const tasten = radioTasten(IDS, 'zweiwochen', vi.fn());
    expect(IDS.map((id) => tasten.tabIndex(id))).toEqual([-1, 0, -1, -1]);
  });
});

describe('Auslastungs-Texte: Kontrast gegen die echten Theme-Werte', () => {
  const indexCss = readFileSync(new URL('../../../index.css', import.meta.url), 'utf8');
  const planerCss = readFileSync(new URL('../../../theme/planerFarben.css', import.meta.url), 'utf8');

  function hex(wert: string): string {
    const wertTrim = wert.trim();
    if (wertTrim.startsWith('#')) return wertTrim;
    return `#${wertTrim.split(/\s+/).map((v) => Number(v).toString(16).padStart(2, '0')).join('')}`;
  }
  function erster(css: string, name: string): string {
    const m = css.match(new RegExp(`${name}:\\s*([^;]+);`));
    if (!m) throw new Error(`${name} fehlt`);
    return hex(m[1]);
  }
  function imBlock(css: string, block: RegExp, name: string): string {
    const m = css.match(block);
    if (!m) throw new Error(`Block ${block} fehlt`);
    return erster(m[1], name);
  }
  function luminanz(c: string): number {
    const n = Number.parseInt(c.slice(1), 16);
    const kanal = (v: number) => {
      const x = v / 255;
      return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
    };
    return 0.2126 * kanal(n >> 16) + 0.7152 * kanal((n >> 8) & 255) + 0.0722 * kanal(n & 255);
  }
  function kontrast(a: string, b: string): number {
    const [hell, dunkel] = [luminanz(a), luminanz(b)].sort((x, y) => y - x);
    return (hell + 0.05) / (dunkel + 0.05);
  }

  const dunkelBlock = /\[data-theme="dark"\]\s*\{([^}]*)\}/;
  const themes = {
    hell: {
      flaeche: erster(indexCss, '--zr-surface'),
      getoent: erster(indexCss, '--zr-surface-sunken'),
      unter: erster(planerCss, '--zr-plan-under-rgb'),
      ueber: erster(indexCss, '--zr-danger'),
      neutral: erster(indexCss, '--zr-text-muted'),
    },
    dunkel: {
      flaeche: imBlock(indexCss, dunkelBlock, '--zr-surface'),
      getoent: imBlock(indexCss, dunkelBlock, '--zr-surface-sunken'),
      unter: imBlock(planerCss, dunkelBlock, '--zr-plan-under-rgb'),
      ueber: imBlock(indexCss, dunkelBlock, '--zr-danger'),
      neutral: imBlock(indexCss, dunkelBlock, '--zr-text-muted'),
    },
  };

  it.each(Object.entries(themes))('%s: unter, ueber und neutral >= 4,5:1 auf Flaeche und Wochenende', (_, werte) => {
    for (const text of [werte.unter, werte.ueber, werte.neutral]) {
      expect(kontrast(text, werte.flaeche)).toBeGreaterThanOrEqual(4.5);
      expect(kontrast(text, werte.getoent)).toBeGreaterThanOrEqual(4.5);
    }
  });
});
