import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { ComponentProps } from 'react';
import { MitarbeiterKontoLedger } from '../MitarbeiterKontoLedger';
import type { KontoBewegung } from '../../../services';

const GRUND = 'Korrektur laut Lohnabrechnung Dezember';

const bewegung = (id: string, patch: Partial<KontoBewegung> = {}): KontoBewegung => ({
  id,
  tenant_id: 't-1',
  user_id: 'u-1',
  konto_typ: 'urlaub',
  vorgangsart: 'korrektur',
  betrag: 2,
  periode_jahr: 2026,
  periode_monat: null,
  gueltig_am: '2026-12-10',
  grund: GRUND,
  storniert_bewegung_id: null,
  created_at: '2026-12-10T08:00:00Z',
  ...patch,
});

function html(ueberschrieben: Partial<ComponentProps<typeof MitarbeiterKontoLedger>> = {}) {
  return renderToStaticMarkup(
    <MitarbeiterKontoLedger
      rows={[]}
      einheit="Tage"
      jahr={2026}
      canBookAccounts
      stornierteIds={new Set()}
      stornoTargetId={null}
      stornoGrund=""
      onStartStorno={vi.fn()}
      onStornoGrundChange={vi.fn()}
      onConfirmStorno={vi.fn()}
      onCancelStorno={vi.fn()}
      {...ueberschrieben}
    />
  );
}

describe('MitarbeiterKontoLedger (#108)', () => {
  it('führt Datum, Vorgang, Betrag und Begründung in Tabelle und gestapelter Liste', () => {
    const AUSZAHLUNG = 'Auszahlung laut Lohnabrechnung November';
    const markup = html({
      rows: [bewegung('b-1'), bewegung('b-2', { betrag: -1.5, vorgangsart: 'auszahlung', grund: AUSZAHLUNG })],
    });
    for (const text of ['10.12.2026', 'Korrektur', 'Auszahlung', '+2,00', '-1,50', 'Tage']) {
      expect(markup).toContain(text);
    }
    // Once per rendering: the table from sm upwards, the stacked list below.
    expect(markup.split(GRUND)).toHaveLength(3);
    expect(markup.split(AUSZAHLUNG)).toHaveLength(3);
  });

  it('zeigt die Liste nur unterhalb von sm und die Tabelle ab sm', () => {
    const markup = html({ rows: [bewegung('b-1')] });
    const liste = markup.match(/<ul[^>]*aria-label="Kontobewegungen"[^>]*>/)?.[0];
    const tabelle = markup.match(/<div class="hidden[^"]*sm:block[^"]*">/) ?? null;
    expect(liste).toContain('sm:hidden');
    expect(tabelle).not.toBeNull();
    expect(markup).toContain('<table');
  });

  it('fragt den Stornogrund mit benannten Steuerelementen', () => {
    const markup = html({
      rows: [bewegung('b-1')],
      stornoTargetId: 'b-1',
      stornoGrund: 'Falsch',
    });
    expect(markup).toContain('aria-label="Stornogrund"');
    expect(markup).toContain('value="Falsch"');
    expect(markup).toContain('aria-label="Storno bestätigen"');
    expect(markup).toContain('aria-label="Storno abbrechen"');
  });

  it('storniert nur mit Buchungsrecht und nie eine Storno- oder bereits stornierte Zeile', () => {
    const rows = [
      bewegung('b-1'),
      bewegung('st-1', { vorgangsart: 'storno', betrag: -2, storniert_bewegung_id: 'b-2' }),
      bewegung('b-2', { betrag: 2 }),
    ];
    const markup = html({ rows, stornierteIds: new Set(['b-2']) });
    expect(markup.split('Stornieren')).toHaveLength(3);
    expect(markup).toContain('Stornobuchung');
    expect(markup).toContain('Storniert');

    const ohneRecht = html({ rows, stornierteIds: new Set(['b-2']), canBookAccounts: false });
    expect(ohneRecht).not.toContain('Stornieren');
    expect(ohneRecht).toContain('—');
  });

  it('nennt den Leertzustand in beiden Darstellungen', () => {
    expect(html().split('Keine Kontobewegungen im Jahr 2026.')).toHaveLength(3);
  });
});
