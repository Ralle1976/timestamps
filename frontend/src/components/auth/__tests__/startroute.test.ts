import { describe, expect, it } from 'vitest';
import { resolvePostLoginRoute } from '../../layout/demoUtils';
import { startrouteFor, type AuthUser, type UserRole } from '../../../types';

const konto = (rolle: UserRole, erfasst_eigene_zeit: boolean): AuthUser => ({
  id: 'u1',
  email: 'u@example.com',
  vorname: 'Ben',
  nachname: 'Becker',
  rolle,
  tenant_id: 't1',
  erfasst_eigene_zeit,
});

describe('Startroute', () => {
  it('führt Feldrollen ohne Stempel-Zugang zur eigenen Zeitkarte statt in den gesperrten Stempelbereich', () => {
    expect(startrouteFor(konto('mitarbeiter', false))).toBe('/zeitkarten');
    expect(startrouteFor(konto('kolonnenführer', false))).toBe('/zeitkarten');
  });

  it('behält die Startroute für Stempel-Konten und Verwaltungsrollen', () => {
    expect(startrouteFor(konto('mitarbeiter', true))).toBe('/dashboard');
    expect(startrouteFor(konto('kolonnenführer', true))).toBe('/dashboard');
    const backoffice = ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'] as const;
    for (const rolle of backoffice) {
      expect(startrouteFor(konto(rolle, false))).toBe('/cockpit');
      expect(startrouteFor(konto(rolle, true))).toBe('/cockpit');
    }
  });

  it('kehrt nach dem Login nicht auf Stempel-Routen zurück, wenn der Stempel-Zugang fehlt', () => {
    const ben = konto('mitarbeiter', false);
    for (const pathname of ['/dashboard', '/time-tracking', '/stundenzettel', '/m/stempeln', '/m/zeit']) {
      expect(resolvePostLoginRoute({ from: { pathname } }, ben)).toBe('/zeitkarten');
    }
    expect(resolvePostLoginRoute({ from: { pathname: '/antraege', search: '?tab=urlaub' } }, ben)).toBe(
      '/antraege?tab=urlaub',
    );
  });

  it('kehrt nach dem Login in den Stempelbereich zurück, solange der Stempel-Zugang besteht', () => {
    expect(resolvePostLoginRoute({ from: { pathname: '/dashboard' } }, konto('mitarbeiter', true))).toBe('/dashboard');
  });

  it('erlaubt Mitarbeitern Rueckkehr zu /schichtplan & /korrekturen und Admin zu /stundenzettel (#69)', () => {
    const ma = konto('mitarbeiter', true);
    expect(resolvePostLoginRoute({ from: { pathname: '/schichtplan' } }, ma)).toBe('/schichtplan');
    expect(resolvePostLoginRoute({ from: { pathname: '/korrekturen' } }, ma)).toBe('/korrekturen');
    expect(resolvePostLoginRoute({ from: { pathname: '/stundenzettel' } }, konto('admin', false))).toBe('/stundenzettel');
  });
});
