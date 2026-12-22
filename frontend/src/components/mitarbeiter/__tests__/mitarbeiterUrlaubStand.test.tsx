import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MitarbeiterUrlaubStand } from '../MitarbeiterUrlaubStand';
import type { KontoStand } from '../../../services';

const STAND: KontoStand = {
  jahr: 2026,
  jahresanspruch_tage: 30,
  anspruch_anteilig_tage: 22.5,
  uebertrag_tage: 5,
  bewegungen_tage: 1,
  uebertrag_verfallen: false,
  verfallen_am: '2027-03-31',
  verbraucht_tage: 12.5,
  verbleibend_tage: 16,
  gesamtkontingent_tage: 35,
};

function html(stand?: KontoStand | null, fehler: string | null = null) {
  return renderToStaticMarkup(<MitarbeiterUrlaubStand stand={stand} fehler={fehler} />);
}

describe('MitarbeiterUrlaubStand (#108)', () => {
  it('zeigt Anspruch anteilig, Übertrag, Verbrauch und Verbleibend mit Verfallsdatum', () => {
    const markup = html(STAND);
    for (const karte of [
      'Anspruch anteilig',
      '22,5',
      'Übertrag Vorjahr',
      '5,0',
      'Verbraucht',
      '12,5',
      'Verbleibend',
      '16,0',
    ]) {
      expect(markup).toContain(karte);
    }
    expect(markup).toContain('Übertrag Vorjahr gültig bis 31.03.2027 (§7 BUrlG)');
    expect(markup).toContain('aria-label="Stand des Urlaubskontos"');
  });

  it('nennt den Übertrag als verfallen, sobald sein Stichdatum vorbei ist', () => {
    expect(html({ ...STAND, uebertrag_verfallen: true })).toContain(
      'Übertrag Vorjahr verfallen am 31.03.2027 (§7 BUrlG)'
    );
  });

  it('färbt den Rest nach Vorzeichen wie unter „Mein Konto“', () => {
    expect(html({ ...STAND, verbleibend_tage: -0.5 })).toContain('text-danger-600');
    expect(html(STAND)).toContain('text-success-600');
  });

  it('sagt ohne Konto, dass keines angelegt ist, statt Karten oder Fehler zu zeigen', () => {
    const markup = html(null);
    expect(markup).toContain('Kein Urlaubskonto');
    expect(markup).toContain('kein Urlaubskonto angelegt');
    expect(markup).not.toContain('Verbleibend');
    expect(markup).not.toContain('konnte nicht geladen werden');
  });

  it('zeigt einen Ladefehler am Platz des Standes', () => {
    expect(html(null, 'HTTP 500')).toContain(
      'Urlaubskonto konnte nicht geladen werden: HTTP 500'
    );
  });

  it('rendert nichts, solange der Stand noch nicht geladen ist', () => {
    expect(html(undefined)).toBe('');
  });
});
