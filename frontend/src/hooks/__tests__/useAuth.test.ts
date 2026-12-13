/**
 * useAuth: Rollen-Ableitungen (D-R1) — Einheitliches Selbst-Stempeln.
 * Jede schreibberechtigte Rolle (Admin, Projektleiter, Sachbearbeiter Lohn,
 * Kolonnenfuehrer, Mitarbeiter) stempelt bei gesetztem Flag direkt im Workspace;
 * nur pruefer_readonly bleibt strikt ausgeschlossen.
 */
import { describe, expect, it, vi } from 'vitest';
import type { AuthUser, UserRole } from '../../types';

interface AuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login: () => void;
  adminLogin: () => void;
  loginWithPasskey: () => void;
  demoLogin: () => void;
  logout: () => void;
  setUser: () => void;
  clearError: () => void;
  checkAuth: () => void;
}

const { authState } = vi.hoisted<{ authState: AuthState }>(() => ({
  authState: {
    user: null,
    isAuthenticated: true,
    isLoading: false,
    error: null,
    login: () => undefined,
    adminLogin: () => undefined,
    loginWithPasskey: () => undefined,
    demoLogin: () => undefined,
    logout: () => undefined,
    setUser: () => undefined,
    clearError: () => undefined,
    checkAuth: () => undefined,
  },
}));

vi.mock('../../store', () => ({
  useAuthStore: () => authState,
}));

import { useAuth } from '../useAuth';

function user(rolle: UserRole, erfasstEigeneZeit: boolean): AuthUser {
  return {
    id: '11111111-1111-1111-1111-111111111111',
    email: 'test@example.com',
    vorname: 'Max',
    nachname: 'Mustermann',
    rolle,
    tenant_id: '22222222-2222-2222-2222-222222222222',
    erfasst_eigene_zeit: erfasstEigeneZeit,
  };
}

describe('useAuth', () => {
  it('sperrt dem Admin das Selbst-Stempeln strikt im Admin-Konto', () => {
    authState.user = user('admin', true);

    const auth = useAuth();

    expect(auth.isAdmin).toBe(true);
    expect(auth.isBackoffice).toBe(true);
    expect(auth.canStampTime).toBe(false);
    expect(auth.canToggleOwnStamping).toBe(false);
    expect(auth.startroute).toBe('/cockpit');
  });

  it('gibt Projektleiter und Sachbearbeiter Lohn mit Flag den Stempel-Zugang, sperrt pruefer_readonly', () => {
    (['projektleiter', 'sachbearbeiter_lohn'] as UserRole[]).forEach((rolle) => {
      authState.user = user(rolle, true);

      const auth = useAuth();

      expect(auth.isBackoffice).toBe(true);
      expect(auth.canStampTime).toBe(true);
      expect(auth.canToggleOwnStamping).toBe(true);
    });

    authState.user = user('pruefer_readonly', true);
    const pruefer = useAuth();
    expect(pruefer.isBackoffice).toBe(true);
    expect(pruefer.isReadOnly).toBe(true);
    expect(pruefer.canStampTime).toBe(false);
    expect(pruefer.canToggleOwnStamping).toBe(false);
  });

  it('gibt Mitarbeitern mit Flag den Stempel-Zugang', () => {
    authState.user = user('mitarbeiter', true);

    const auth = useAuth();

    expect(auth.isBackoffice).toBe(false);
    expect(auth.canStampTime).toBe(true);
    expect(auth.startroute).toBe('/dashboard');
  });

  it('bleibt beim Kolonnenfuehrer beim Stempel-Zugang', () => {
    authState.user = user('kolonnenführer', true);

    const auth = useAuth();

    expect(auth.isBackoffice).toBe(false);
    expect(auth.canStampTime).toBe(true);
  });

  it('verweigert den Stempel-Zugang ohne Flag und sperrt Toggle fuer Admin', () => {
    authState.user = user('admin', false);
    const adminOff = useAuth();
    expect(adminOff.canStampTime).toBe(false);
    expect(adminOff.canToggleOwnStamping).toBe(false);

    authState.user = user('mitarbeiter', false);
    expect(useAuth().canStampTime).toBe(false);
  });
});
