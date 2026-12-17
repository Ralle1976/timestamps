/**
 * Format-Helfer der BMF-Pauschalen als reine Funktionen: die Oberfläche hält
 * nur den Suchbegriff, gefiltert wird hier.
 */
import { describe, expect, it } from 'vitest';
import type { BmfVersionInfo } from '../../../services/bmfService';
import {
  filterPauschalen,
  formatBetrag,
  formatPruefzeitpunkt,
  formatiereDatumsangaben,
  verdichteAbschnitte,
  jahresAuswahl,
  jahresLabel,
  quelleHostname,
  schnellVergleichLaender,
  sichereQuelleUrl,
} from '../bmfFormat';
import { BESTAETIGT, FEHLT, PAUSCHALEN, info, zeitraum } from './bmfFixtures';

describe('Format-Helfer', () => {
  it('wandelt ISO-Daten im Hinweistext ins deutsche Format', () => {
    expect(formatiereDatumsangaben('Stand 2026-01-01, gültig ab 2027-01-01.')).toBe(
      'Stand 01.01.2026, gültig ab 01.01.2027.'
    );
    expect(formatiereDatumsangaben('ohne Datum')).toBe('ohne Datum');
  });

  it('nennt ein Jahr oder die Spanne eines Zeitraums', () => {
    const uebergreifend = zeitraum({
      bezugsdatum: '2027-01-31',
      bezugsjahr: 2027,
      jahre: [info(), { ...FEHLT, status: 'standard' }],
    });

    expect(jahresLabel(zeitraum())).toBe('2026');
    expect(jahresLabel(uebergreifend)).toBe('2026–2027');
    expect(jahresLabel(zeitraum({ jahre: [] }))).toBe('2026');
  });

  it('setzt im Betrag ein Komma', () => {
    expect(formatBetrag('52.00')).toBe('52,00');
    expect(formatBetrag('7.5')).toBe('7,5');
  });

  it('findet Land und Stadt ohne Rücksicht auf Gross-/Kleinschreibung, ss für ß und Rand', () => {
    const gb = { ...PAUSCHALEN[1], code: 'GB', land: 'Großbritannien', stadt: null };
    const saetze = (suche: string) =>
      filterPauschalen([...PAUSCHALEN, gb], suche).map((eintrag) => eintrag.code);

    expect(saetze('  Österreich ')).toEqual(['AT']);
    expect(saetze('frankreich')).toEqual(['FR']);
    expect(saetze('zürich')).toEqual(['CH-ZH']);
    expect(saetze('Paris')).toEqual(['FR']);
    // ein Laendercode ist kein Suchbegriff
    expect(saetze('CH-ZH')).toEqual([]);
    expect(saetze('grossbritannien')).toEqual(['GB']);
    expect(saetze('GROSSBRITANNIEN')).toEqual(['GB']);
    expect(saetze('Groß')).toEqual(['GB']);
    expect(filterPauschalen(PAUSCHALEN, '   ')).toEqual(PAUSCHALEN);
  });

  it('fasst aufeinanderfolgende Abschnitte desselben Standes zusammen', () => {
    const erster = info({ bezugsdatum: '2026-01-01' });
    const gleicher = info({ bezugsdatum: '2026-03-01' });
    const anderer = { ...BESTAETIGT, kennung: 'bmf-2026-reform', bezugsdatum: '2026-07-01' };

    expect(
      verdichteAbschnitte([erster, gleicher, anderer, { ...anderer, bezugsdatum: '2026-10-01' }])
    ).toEqual([erster, anderer]);
    expect(verdichteAbschnitte([])).toEqual([]);
  });

  it('bietet das Folgejahr und die geladenen Jahre an, mindestens vier', () => {
    const version = (gueltig_ab: string): BmfVersionInfo => ({
      kennung: 'k',
      gueltig_ab,
      stand_datum: '2026-01-01',
      quelle_hinweis: 'Herkunft',
      quelle_url: null,
      quelle_typ: 'fixture',
      pruefsumme: 'abc',
      importiert_am: null,
      ist_standard: true,
    });
    const naechstes = new Date().getFullYear() + 1;

    expect(jahresAuswahl([], naechstes)).toEqual([
      naechstes,
      naechstes - 1,
      naechstes - 2,
      naechstes - 3,
    ]);
    // ein frueher geladener Stand zieht die Auswahl nach unten, das Folgejahr bleibt zuerst
    const frueh = jahresAuswahl([version('2020-01-01')], naechstes);
    expect(frueh[frueh.length - 1]).toBe(2020);
    expect(frueh[0]).toBe(naechstes);
    // ein Stand, der erst spaeter gilt, ist schon vorher waehlbar
    const spaeter = version(`${naechstes + 2}-01-01`);
    expect(jahresAuswahl([spaeter], naechstes).slice(0, 2)).toEqual([
      naechstes + 2,
      naechstes + 1,
    ]);
    // ein frisch importierter Stand, der erst nach dem Laden in der Liste steht: das Jahr bleibt waehlbar
    expect(jahresAuswahl([], naechstes + 4)).toEqual([
      naechstes + 4,
      naechstes + 3,
      naechstes + 2,
      naechstes + 1,
    ]);
  });

  it('validiert http(s)-Quellen, extrahiert den Hostnamen und formatiert Pruefzeitpunkte', () => {
    expect(sichereQuelleUrl('https://www.bundesfinanzministerium.de/bmf.html')).toBe(
      'https://www.bundesfinanzministerium.de/bmf.html'
    );
    expect(sichereQuelleUrl('javascript:alert(1)')).toBeNull();
    expect(sichereQuelleUrl(null)).toBeNull();
    expect(quelleHostname('https://www.bundesfinanzministerium.de/test')).toBe(
      'bundesfinanzministerium.de'
    );
    expect(formatPruefzeitpunkt('2026-12-15')).toBe('15.12.2026');
    expect(formatPruefzeitpunkt('2026-12-15T09:12:00')).toBe('15.12.2026 09:12');
    expect(formatPruefzeitpunkt(null)).toBeNull();
  });

  it('stellt DE/AT/CH/FR samt Staedtevarianten fuer den Schnell-Vergleich zusammen', () => {
    const tabelle = [
      ...PAUSCHALEN,
      {
        code: 'CH-BERN',
        land: 'Schweiz',
        stadt: 'Bern',
        vma_24h_eur: '82.00',
        vma_8h_eur: '55.00',
        uebernachtung_eur: '195.00',
        waehrung: 'EUR',
      },
      {
        code: 'CH-GENF',
        land: 'Schweiz',
        stadt: 'Genf',
        vma_24h_eur: '70.00',
        vma_8h_eur: '47.00',
        uebernachtung_eur: '197.00',
        waehrung: 'EUR',
      },
    ];
    const vergleich = schnellVergleichLaender(tabelle);
    expect(vergleich.map((eintrag) => eintrag.code)).toEqual(['DE', 'AT', 'CH', 'FR']);
    const ch = vergleich.find((eintrag) => eintrag.code === 'CH');
    expect(ch?.primary.code).toBe('CH-ZH');
    expect(ch?.varianten.map((v) => v.code)).toEqual(['CH-BERN', 'CH-GENF']);
  });
});
