import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { MitarbeiterSummary } from '../../../services';
import { VORGANG_LABELS, fmtDateDE, fmtDeNum } from '../kontoFormat';
import { MitarbeiterKontenTab } from '../MitarbeiterKontenTab';

const MA = { id: 'u-1', name: 'Max Mustermann', rolle: 'mitarbeiter' } as MitarbeiterSummary;

function html(aktiv: boolean, canBookAccounts = true) {
  return renderToStaticMarkup(
    <MitarbeiterKontenTab
      employee={MA}
      aktiv={aktiv}
      canBookAccounts={canBookAccounts}
      setFehler={vi.fn()}
      setHinweis={vi.fn()}
    />
  );
}

describe('MitarbeiterKontenTab (#108)', () => {
  it('rendert nichts, solange der Tab nicht gewählt ist', () => {
    expect(html(false)).toBe('');
  });

  it('hält Unterreiter, Jahreswahl und Ledger auch ohne Buchungsrecht bereit', () => {
    const markup = html(true, false);
    for (const text of [
      'data-testid="drawer-konten-tab"',
      'Überstundenkonto (Std)',
      'Urlaubskonto (Tage)',
      'Jahr:',
      'Kontobewegungen',
    ]) {
      expect(markup).toContain(text);
    }
    expect(markup).not.toContain('Bewegung verbuchen');
  });

  it('behält die Feldkennungen des Buchungsformulars', () => {
    const markup = html(true);
    for (const id of [
      'drawer-konto-vorgangsart',
      'drawer-konto-betrag',
      'drawer-konto-gueltig-am',
      'drawer-konto-monat',
      'drawer-konto-grund',
    ]) {
      expect(markup).toContain(`id="${id}"`);
    }
  });
});

describe('kontoFormat', () => {
  it('formatiert Beträge mit Komma und Vorzeichen nach Wahl', () => {
    expect(fmtDeNum(2, 2, true)).toBe('+2,00');
    expect(fmtDeNum(-1.5, 2, true)).toBe('-1,50');
    expect(fmtDeNum(-1.5)).toBe('-1,50');
    expect(fmtDeNum(3)).toBe('3,00');
  });

  it('schreibt Datumsangaben deutsch und fehlende als leer', () => {
    expect(fmtDateDE('2026-12-10')).toBe('10.12.2026');
    expect(fmtDateDE('2026-12-10T08:00:00Z')).toBe('10.12.2026');
    expect(fmtDateDE(null)).toBe('');
  });

  it('nennt jede Vorgangsart ausgeschrieben', () => {
    expect(VORGANG_LABELS.storno).toBe('Storno');
    expect(VORGANG_LABELS.uebertrag).toBe('Übertrag');
  });
});
