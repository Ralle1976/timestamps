/**
 * Authentication Store
 * Zustand store für die eigengehostete Auth (Backend-Router /api/v1/auth/*).
 *
 * Tokens liegen im localStorage (siehe services/tokenStorage.ts — XSS-Tradeoff
 * dort dokumentiert). user.rolle kommt direkt aus der DB (Login-/Me-Response)
 * und ist die einzige Quelle für isAdmin/isKolonnenführer.
 */

import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import {
  login as loginApi,
  adminLogin as adminLoginApi,
  demoLogin as demoLoginApi,
  logoutApi,
  fetchMe,
  type DemoRolle,
} from '../services/authService';
import { loginWithPasskeyApi } from '../services/passkeyService';
import { getAccessToken, setTokens, clearTokens } from '../services/tokenStorage';
import { getErrorStatus, getErrorMessage } from '../services/api';

import type { AuthUser, MfaLoginChallenge, LoginResponse } from '../types';

/**
 * Wird von login() geworfen, wenn das Backend eine 2FA-Challenge liefert
 * (mfa_required statt Token-Pair). LoginForm fängt sie und rendert MfaGate.
 */
export class MfaChallengeRequired extends Error {
  constructor(readonly challenge: MfaLoginChallenge) {
    super('mfa_challenge');
    this.name = 'MfaChallengeRequired';
  }
}

interface AuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  // Letzte Sitzungsprüfung, die nicht an einer 401 scheiterte (Netzwerk, 5xx,
  // Rate-Limit). Sagt nichts über die Anmeldung — ProtectedRoute zeigt ihn mit
  // „Erneut versuchen“, statt ins Login zu schicken.
  checkAuthError: string | null;
  // Die Sitzungsprüfung dieser Seitenladung hat noch nicht geantwortet.
  checkAuthPending: boolean;

  // Actions
  login: (email: string, password: string, tenantSlug?: string) => Promise<void>;
  adminLogin: (email: string, password: string, tenantSlug?: string) => Promise<void>;
  loginWithPasskey: (
    portal: 'employee' | 'admin',
    email?: string,
    tenantSlug?: string
  ) => Promise<void>;
  completeMfaLogin: (data: LoginResponse) => void;
  demoLogin: (rolle: DemoRolle) => Promise<void>;
  logout: () => Promise<void>;
  setUser: (user: AuthUser | null) => void;
  clearError: () => void;
  checkAuth: () => Promise<void>;
}

// ProtectedRoute ruft checkAuth bei jedem Mount — nach erfolgreicher
// Validierung einmal pro Session überspringen (spart /auth/me-Calls).
let authValidated = false;
// Wechselt bei jeder Bestätigung und jedem Abmelden: Antwortet eine ältere
// Prüfung erst danach, gehört sie zur vorherigen Sitzung und wird verworfen.
let sitzung = 0;

function sitzungBestaetigen(): void {
  authValidated = true;
  sitzung += 1;
}

async function runPasswordLogin(
  set: (partial: Partial<AuthState>) => void,
  authenticate: (email: string, password: string, tenantSlug?: string) => Promise<LoginResponse>,
  email: string,
  password: string,
  tenantSlug?: string
): Promise<void> {
  set({ isLoading: true, error: null });
  try {
    const data = await authenticate(email, password, tenantSlug);
    if (!('access_token' in data)) {
      set({ isLoading: false });
      throw new MfaChallengeRequired(data);
    }
    setTokens(data.access_token, data.refresh_token);
    sitzungBestaetigen();
    set({ user: data.user, isAuthenticated: true, isLoading: false, error: null, checkAuthError: null, checkAuthPending: false });
  } catch (error) {
    set({ isLoading: false });
    throw error;
  }
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,
      checkAuthError: null,
      checkAuthPending: true,
      login: (email: string, password: string, tenantSlug?: string) =>
        runPasswordLogin(set, loginApi, email, password, tenantSlug),

      adminLogin: (email: string, password: string, tenantSlug?: string) =>
        runPasswordLogin(set, adminLoginApi, email, password, tenantSlug),

      loginWithPasskey: async (
        portal: 'employee' | 'admin',
        email?: string,
        tenantSlug?: string
      ) => {
        set({ isLoading: true, error: null });
        try {
          const data = await loginWithPasskeyApi(portal, email, tenantSlug);
          setTokens(data.access_token, data.refresh_token);
          sitzungBestaetigen();
          set({ user: data.user, isAuthenticated: true, isLoading: false, error: null, checkAuthError: null, checkAuthPending: false });
        } catch (error) {
          set({ isLoading: false });
          throw error;
        }
      },

      completeMfaLogin: (data: LoginResponse) => {
        setTokens(data.access_token, data.refresh_token);
        sitzungBestaetigen();
        set({ user: data.user, isAuthenticated: true, isLoading: false, error: null, checkAuthError: null, checkAuthPending: false });
      },


      demoLogin: async (rolle: DemoRolle) => {
        set({ isLoading: true, error: null });
        try {
          const data = await demoLoginApi(rolle);
          setTokens(data.access_token, data.refresh_token);
          sitzungBestaetigen();
          set({ user: data.user, isAuthenticated: true, isLoading: false, error: null, checkAuthError: null, checkAuthPending: false });
        } catch (error) {
          const message = getErrorMessage(error);
          set({ user: null, isAuthenticated: false, isLoading: false, error: message });
          throw error;
        }
      },

      logout: async () => {
        // Best-effort: Server invalidiert das Refresh-Token; lokal wird
        // auf jeden Fall gelöscht, deshalb Fehler hier bewusst geschluckt.
        try {
          await logoutApi();
        } catch {
          // ignore — Tokens sind danach lokal ohnehin weg
        }
        clearTokens();
        authValidated = false;
        sitzung += 1;
        set({ user: null, isAuthenticated: false, isLoading: false, error: null, checkAuthError: null, checkAuthPending: false });
      },

      setUser: (user: AuthUser | null) => {
        set({ user, isAuthenticated: !!user });
      },

      clearError: () => {
        set({ error: null });
      },

      checkAuth: async () => {
        // Bis zum ersten Ergebnis ist checkAuthPending wahr: geschützte Routen
        // warten, statt am gespeicherten isAuthenticated ins Login zu schicken
        // oder die Seite vor der bestätigten Rolle zu rendern.
        if (!getAccessToken()) {
          authValidated = false;
          set({ user: null, isAuthenticated: false, isLoading: false, checkAuthError: null, checkAuthPending: false });
          return;
        }
        if (authValidated) {
          set({ checkAuthPending: false });
          return;
        }

        const sitzungBeiStart = sitzung;
        // Beim Wiederholen räumt der Ladezustand den Hinweis beiseite.
        if (!get().isAuthenticated || get().checkAuthError) {
          set({ isLoading: true, checkAuthError: null, checkAuthPending: true });
        }
        try {
          const user = await fetchMe();
          if (sitzungBeiStart !== sitzung) return;
          sitzungBestaetigen();
          set({ user, isAuthenticated: true, isLoading: false, checkAuthError: null, checkAuthPending: false });
        } catch (error) {
          if (sitzungBeiStart !== sitzung) return;
          // /me endete trotz Refresh-Versuch in 401 — api.ts hat bereits
          // Tokens gelöscht und zum Login-Portal des Kontos redirected; hier nur Zustand leeren.
          if (getErrorStatus(error) === 401) {
            authValidated = false;
            set({ user: null, isAuthenticated: false, isLoading: false, checkAuthError: null, checkAuthPending: false });
            return;
          }
          // Netzwerk, 5xx oder Rate-Limit sagen nichts über die Sitzung: Tokens und
          // gespeicherte Anmeldung bleiben, die Prüfung lässt sich wiederholen.
          set({ isLoading: false, checkAuthError: getErrorMessage(error), checkAuthPending: false });
        }
      },
    }),
    {
      name: 'auth-storage',
      partialize: (state) => ({
        user: state.user,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
