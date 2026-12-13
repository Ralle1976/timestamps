/**
 * Kalender-MS-11: Tagesansicht, Umfangs-Auswahl und die Statuslogik des Tages.
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ScopeAuswahl } from '../ScopeAuswahl';
import { TagesAnsicht } from '../TagesAnsicht';
import { scopeKolonneId, scopeOptionen } from '../scope';
import { tagesUebersicht } from '../tagesStatus';
import type { ZeitEntry } from '../../../types';

function entry(typ: ZeitEntry['typ'], zeit: string): ZeitEntry {
  return { id: `${typ}-${zeit}`, typ, timestamp: zeit };
}

describe('TagesAnsicht', () => {
  it('zeigt je Tag einen Abschnitt mit Status, Nettozeit und Einträgen', () => {
    const html = renderToStaticMarkup(
      <TagesAnsicht
        entries={[
          entry('kommen', '2026-12-01T08:00:00'),
          entry('gehen', '2026-12-01T16:00:00'),
        ]}
        von="2026-12-01"
        bis="2026-12-02"
      />
    );

    expect(html).toContain('Tag 01.12.2026');
    expect(html).toContain('8,00 h');
    expect(html).toContain('Kommen');
    expect(html).toContain('Gehen');
    // Der zweite Tag ohne Eintraege wird ebenfalls gezeigt.
    expect(html).toContain('Tag 02.12.2026');
    expect(html).toContain('Keine Einträge an diesem Tag.');
    expect(html.match(/aria-label="Tag /g)).toHaveLength(2);
  });

  it('nutzt die vorhandenen Status-Badges', () => {
    const html = renderToStaticMarkup(
      <TagesAnsicht
        entries={[entry('kommen', '2026-12-01T08:00:00')]}
        von="2026-12-01"
        bis="2026-12-01"
      />
    );

    // Offene Schicht (kommen ohne gehen) wird als "Offen" ausgewiesen.
    expect(html).toContain('Offen');
  });
});

describe('tagesUebersicht', () => {
  it('bewertet einen vollstaendigen Tag als vollstaendig', () => {
    const uebersicht = tagesUebersicht([
      entry('kommen', '2026-12-01T08:00:00'),
      entry('gehen', '2026-12-01T16:00:00'),
    ]);

    expect(uebersicht.status).toBe('vollstaendig');
    expect(uebersicht.nettoMinuten).toBe(480);
  });

  it('bewertet eine offene Schicht als offen', () => {
    const uebersicht = tagesUebersicht(
      [entry('kommen', '2026-12-01T08:00:00')],
      new Date('2026-12-01T10:00:00')
    );

    expect(uebersicht.status).toBe('offen');
    expect(uebersicht.nettoMinuten).toBe(120);
  });

  it('meldet einen Tag ohne Eintraege als frei', () => {
    expect(tagesUebersicht([])).toEqual({ status: 'frei', nettoMinuten: 0 });
  });
});

describe('Umfang der Team-Matrix', () => {
  it('bildet den kolonne_id-Filter aus dem Scope', () => {
    expect(scopeKolonneId({ art: 'alle' })).toBeUndefined();
    expect(scopeKolonneId({ art: 'kolonne', kolonneId: 'kolonne-1' })).toBe('kolonne-1');
  });

  it('bietet alle Mitarbeiter und je Kolonne eine Option', () => {
    const optionen = scopeOptionen(
      [
        { name: 'Max Mustermann', kolonne_id: 'k1' },
        { name: 'Anna Schmidt', kolonne_id: 'k1' },
        { name: 'Jens Becker', kolonne_id: null },
      ],
      [{ id: 'k1', name: 'Bau' }]
    );

    expect(optionen).toHaveLength(2);
    expect(optionen[0]).toMatchObject({ id: '', label: 'Alle Mitarbeiter', anzahl: 3 });
    expect(optionen[1]).toMatchObject({ id: 'k1', label: 'Kolonne: Bau (2)', anzahl: 2 });
  });

  it('rendert die Auswahl mit allen Optionen', () => {
    const html = renderToStaticMarkup(
      <ScopeAuswahl
        scope={{ art: 'alle' }}
        optionen={scopeOptionen(
          [{ name: 'Max Mustermann', kolonne_id: 'k1' }],
          [{ id: 'k1', name: 'Bau' }]
        )}
        onChange={() => undefined}
      />
    );

    expect(html).toContain('Alle Mitarbeiter');
    expect(html).toContain('Kolonne: Bau (1)');
    expect(html).toContain('value="k1"');
    expect(html).toContain('min-h-[44px]');
  });
});
