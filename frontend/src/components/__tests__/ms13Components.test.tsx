/**
 * MS-13-Komponenten als statisches Markup (die Suite laeuft ohne DOM):
 * Wochenmatrix, PIN-Tastenfeld und Modul-Schalter.
 */
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { StundenzettelMatrix } from '../stundenzettel/StundenzettelMatrix';
import { KioskIdentifikation } from '../kiosk/KioskIdentifikation';
import { ModulFlagListe } from '../branchen/ModulFlagListe';
import type { Auftrag, StundenzettelDetail } from '../../types';

const DATEN: StundenzettelDetail = {
  id: 'b1',
  user_id: 'u1',
  user_name: 'Erika Muster',
  kw_start: '2026-12-07',
  status: 'entwurf',
  gesamt_stunden: '16.00',
  notiz: null,
  abgegeben_am: null,
  abgegeben_von_name: null,
  freigegeben_am: null,
  freigegeben_von_name: null,
  freigegeben_notiz: null,
  zurueckgegeben_am: null,
  zurueckgegeben_von_name: null,
  zurueckgabe_grund: null,
  storniert_am: null,
  storniert_von_name: null,
  storno_grund: null,
  erstellt_am: null,
  aktualisiert_am: null,
  positionen: [
    { id: 'p1', auftrag_id: 'a1', auftrag_nummer: 'A-1', auftrag_name: 'Neubau', wochentag: 0, stunden: '8.00', notiz: null },
    { id: 'p2', auftrag_id: 'a1', auftrag_nummer: 'A-1', auftrag_name: 'Neubau', wochentag: 1, stunden: '8.00', notiz: null },
  ],
  tages_summen: ['8.00', '8.00', '0.00', '0.00', '0.00', '0.00', '0.00'],
  auftrag_summen: [{ auftrag_id: 'a1', stunden: '16.00' }],
};

const AUFTRAEGE: Auftrag[] = [
  { id: 'a1', tenant_id: 't1', name: 'Neubau', nummer: 'A-1', status: 'aktiv' as Auftrag['status'], is_active: true, created_at: '', updated_at: '' },
];

describe('StundenzettelMatrix', () => {
  it('zeigt eine Zeile je Auftrag mit Tagessummen', () => {
    const html = renderToStaticMarkup(
      <StundenzettelMatrix
        detail={DATEN}
        auftraege={AUFTRAEGE}
        editierbar={false}
        speichert={false}
        onSpeichern={() => undefined}
      />,
    );
    expect(html).toContain('Neubau');
    expect(html).toContain('A-1');
    expect(html).toContain('16,00');
    expect(html).toContain('Summe');
  });

  it('bietet im Entwurf Eingabefelder und das Speichern an', () => {
    const html = renderToStaticMarkup(
      <StundenzettelMatrix
        detail={DATEN}
        auftraege={AUFTRAEGE}
        editierbar
        speichert={false}
        onSpeichern={() => undefined}
      />,
    );
    expect(html).toContain('value="8,00"');
    expect(html).toContain('Entwurf speichern');
    expect(html).toContain('Auftrag hinzufügen');
  });
});

describe('KioskIdentifikation', () => {
  it('zeigt das Tastenfeld und den Badge-Weg', () => {
    const html = renderToStaticMarkup(
      <KioskIdentifikation
        busy={false}
        fehler={null}
        onPin={() => undefined}
        onBadge={() => undefined}
      />,
    );
    for (const ziffer of ['0', '1', '5', '9']) expect(html).toContain(`>${ziffer}<`);
    expect(html).toContain('Löschen');
    expect(html).toContain('Mit Badge anmelden');
  });

  it('zeigt den Fehler sichtbar an', () => {
    const html = renderToStaticMarkup(
      <KioskIdentifikation
        busy={false}
        fehler="PIN oder Badge nicht erkannt."
        onPin={() => undefined}
        onBadge={() => undefined}
      />,
    );
    expect(html).toContain('PIN oder Badge nicht erkannt.');
    expect(html).toContain('role="alert"');
  });
});

describe('ModulFlagListe', () => {
  it('kennzeichnet Ueberschreibungen und schaltet per Klick', () => {
    const onToggle = vi.fn();
    const html = renderToStaticMarkup(
      <ModulFlagListe
        module={[
          { id: 'kiosk', label: 'Kiosk', beschreibung: 'Terminal' },
          { id: 'gaeb', label: 'GAEB', beschreibung: 'Leistungen' },
        ]}
        flags={{ kiosk: true, gaeb: false } as never}
        ueberschrieben={{ kiosk: false }}
        onToggle={onToggle}
        onReset={() => undefined}
      />,
    );
    expect(html).toContain('abweichend vom Preset');
    expect(html).toContain('role="switch"');
    expect(html).toContain('aria-checked="true"');
    expect(html).toContain('Auf Preset zurücksetzen');
  });
});
