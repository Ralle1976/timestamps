/**
 * ProtectedRoute: Modul-Flag (MS 13) leitet abgeschaltete Module um, solange
 * der Mandantenstand geladen ist - und laesst sie vorher durch (fail-open).
 * Der Stempelbereich (MS 11) ist nur fuer Konten mit Stempel-Zugang sichtbar.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';

interface Hooks {
  authHook: {
    isAuthenticated: boolean;
    isLoading: boolean;
    checkAuthPending: boolean;
    checkAuthError: string | null;
    user: { rolle: string } | null;
    checkAuth: () => void;
    canStampTime: boolean;
  };
  flagsHook: { geladen: boolean; istAktiv: () => boolean };
}

const { authHook, flagsHook } = vi.hoisted<Hooks>(() => ({
  authHook: {
    isAuthenticated: true,
    isLoading: false,
    checkAuthPending: false,
    checkAuthError: null,
    user: { rolle: 'admin' },
    checkAuth: () => undefined,
    canStampTime: false,
  },
  flagsHook: { geladen: true, istAktiv: () => true },
}));

vi.mock('../../../hooks', () => ({
  useAuth: () => authHook,
  useModuleFlags: () => flagsHook,
}));

vi.mock('../../../layouts/MainLayout', () => ({
  MainLayout: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="main-layout-shell">{children}</div>
  ),
}));

import { ProtectedRoute } from '../ProtectedRoute';

const html = (props: { requiredRole?: 'admin' | 'kolonnenführer' | 'mitarbeiter'; allowedRoles?: ('admin' | 'kolonnenführer' | 'mitarbeiter' | 'disponent' | 'projektleiter' | 'sachbearbeiter_lohn' | 'pruefer_readonly')[]; moduleFlag?: 'kiosk'; requiresStamp?: boolean; requiresStampOrAdmin?: boolean }) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ProtectedRoute {...props}>
        <p>Seiteninhalt</p>
      </ProtectedRoute>
    </MemoryRouter>,
  );

describe('ProtectedRoute', () => {
  beforeEach(() => {
    Object.assign(authHook, {
      isAuthenticated: true,
      isLoading: false,
      checkAuthPending: false,
      checkAuthError: null,
      user: { rolle: 'admin' },
      canStampTime: false,
    });
    Object.assign(flagsHook, { geladen: true, istAktiv: () => true });
  });

  it('zeigt den Hinweis der Sitzungsprüfung statt ins Login zu schicken (#237)', () => {
    const meldung = 'Der Server ist nicht erreichbar. Bitte Verbindung prüfen und erneut versuchen.';
    Object.assign(authHook, { isAuthenticated: false, checkAuthError: meldung });

    // Navigate rendert nichts; hier darf weder Navigate noch der Seiteninhalt stehen.
    const markup = html({});
    expect(markup).toContain('Anmeldung konnte nicht geprüft werden');
    expect(markup).toContain(meldung);
    expect(markup).toContain('Erneut versuchen');
    expect(markup).not.toContain('Seiteninhalt');
  });

  it('zeigt den Hinweis auch über einer gespeicherten Anmeldung (#237)', () => {
    Object.assign(authHook, {
      isAuthenticated: true,
      checkAuthError: 'Der Server hat einen internen Fehler (HTTP 500). Bitte später erneut versuchen.',
    });

    const markup = html({});
    expect(markup).toContain('Anmeldung konnte nicht geprüft werden');
    expect(markup).not.toContain('Seiteninhalt');
  });

  it.each([
    ['ohne gespeicherte Anmeldung', false],
    ['mit gespeicherter Anmeldung', true],
  ])('lässt das erste Rendern %s warten, solange die Sitzungsprüfung kein Ergebnis hat (#237)', (_, isAuthenticated) => {
    Object.assign(authHook, { isAuthenticated, isLoading: false, checkAuthPending: true });

    // Navigate rendert nichts — hier muss der Ladezustand stehen, nicht die Seite.
    expect(html({})).not.toBe('');
    expect(html({})).not.toContain('Seiteninhalt');
  });

  it('leitet ohne Token, ohne Hinweis und ohne laufende Prüfung weiter ins Login', () => {
    Object.assign(authHook, { isAuthenticated: false, isLoading: false, checkAuthPending: false });

    expect(html({})).toBe('');
  });

  it('zeigt die Seite, wenn das Modul aktiv ist oder kein Flag gesetzt wurde', () => {
    expect(html({ moduleFlag: 'kiosk' })).toContain('Seiteninhalt');
    expect(html({})).toContain('Seiteninhalt');
  });

  it('leitet um, wenn das Modul abgeschaltet ist', () => {
    flagsHook.istAktiv = () => false;

    // Navigate rendert nichts; das Ziel waehlt der Router ausserhalb des Markups.
    expect(html({ moduleFlag: 'kiosk' })).toBe('');
  });

  it('laesst die Seite durch, solange der Mandantenstand nicht geladen ist', () => {
    flagsHook.geladen = false;
    flagsHook.istAktiv = () => false;

    expect(html({ moduleFlag: 'kiosk' })).toContain('Seiteninhalt');
  });

  it('prueft die Rolle weiterhin unabhaengig vom Modul-Flag', () => {
    authHook.user = { rolle: 'mitarbeiter' };

    expect(html({ requiredRole: 'admin', moduleFlag: 'kiosk' })).toContain('Zugriff verweigert');
  });

  it('sperrt den Stempelbereich fuer Konten ohne Stempel-Zugang', () => {
    expect(html({ requiresStamp: true })).toContain('Zugriff verweigert');
    expect(html({ requiresStamp: true })).not.toContain('Seiteninhalt');
  });

  it('zeigt den Stempelbereich fuer Konten mit Stempel-Zugang', () => {
    authHook.canStampTime = true;

    expect(html({ requiresStamp: true })).toContain('Seiteninhalt');
  });

  it('laesst Routen ohne Stempel-Anforderung unveraendert offen', () => {
    expect(html({})).toContain('Seiteninhalt');
    expect(html({ moduleFlag: 'kiosk' })).toContain('Seiteninhalt');
  });

  it('prueft allowedRoles fuer Backoffice-Auswertung (sperrt Feldrollen)', () => {
    const backoffice = ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'] as const;
    authHook.user = { rolle: 'kolonnenführer' };
    expect(html({ allowedRoles: [...backoffice] })).toContain('Zugriff verweigert');

    authHook.user = { rolle: 'mitarbeiter' };
    expect(html({ allowedRoles: [...backoffice] })).toContain('Zugriff verweigert');

    authHook.user = { rolle: 'disponent' };
    expect(html({ allowedRoles: [...backoffice] })).toContain('Seiteninhalt');
  });

  it('bietet Admin/Backoffice auf gesperrtem Stempelbereich Navigation zu Leitstelle und Planer', () => {
    authHook.user = { rolle: 'admin' };
    authHook.canStampTime = false;
    const markup = html({ requiresStamp: true });
    expect(markup).toContain('data-testid="main-layout-shell"');
    expect(markup).toContain('Zugriff verweigert');
    expect(markup).toContain('Zur Leitstelle');
    expect(markup).not.toContain('(/cockpit)');
    expect(markup).toContain('href="/cockpit"');
    expect(markup).toContain('href="/planer"');
  });

  it('rendert Zugriff verweigert für Rollen ohne Berechtigung innerhalb von MainLayout (#293)', () => {
    authHook.user = { rolle: 'mitarbeiter' };
    const markup = html({ requiredRole: 'admin' });
    expect(markup).toContain('data-testid="main-layout-shell"');
    expect(markup).toContain('Zugriff verweigert');
    expect(markup).toContain('Zurück zu meinem Bereich');
    expect(markup).not.toContain('(/cockpit)');
  });

  it('führt Feldrollen ohne Stempel-Zugang aus dem gesperrten Stempelbereich zur eigenen Zeitkarte', () => {
    authHook.user = { rolle: 'mitarbeiter' };
    authHook.canStampTime = false;
    const markup = html({ requiresStamp: true });
    expect(markup).toContain('href="/zeitkarten"');
    expect(markup).not.toContain('href="/dashboard"');
  });

  it('bietet sachbearbeiter_lohn und pruefer_readonly auf 403 keinen /planer-Link sondern /auswertung (#69)', () => {
    for (const rolle of ['sachbearbeiter_lohn', 'pruefer_readonly'] as const) {
      authHook.user = { rolle };
      authHook.canStampTime = false;
      const markup = html({ requiresStamp: true });
      expect(markup).toContain('href="/cockpit"');
      expect(markup).toContain('href="/auswertung"');
      expect(markup).not.toContain('href="/planer"');
    }
  });

  it('erlaubt Admin mit requiresStampOrAdmin den Zugriff auf /stundenzettel ohne Stempelrecht (#69/#67)', () => {
    authHook.user = { rolle: 'admin' };
    authHook.canStampTime = false;
    expect(html({ requiresStampOrAdmin: true })).toContain('Seiteninhalt');

    authHook.user = { rolle: 'mitarbeiter' };
    expect(html({ requiresStampOrAdmin: true })).toContain('Zugriff verweigert');
  });
});
