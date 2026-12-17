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
import { getErrorMessage } from '../services/api';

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
    authValidated = true;
    set({ user: data.user, isAuthenticated: true, isLoading: false, error: null });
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
          authValidated = true;
          set({ user: data.user, isAuthenticated: true, isLoading: false, error: null });
        } catch (error) {
          set({ isLoading: false });
          throw error;
        }
      },

      completeMfaLogin: (data: LoginResponse) => {
        setTokens(data.access_token, data.refresh_token);
        authValidated = true;
        set({ user: data.user, isAuthenticated: true, isLoading: false, error: null });
      },


      demoLogin: async (rolle: DemoRolle) => {
        set({ isLoading: true, error: null });
        try {
          const data = await demoLoginApi(rolle);
          setTokens(data.access_token, data.refresh_token);
          authValidated = true;
          set({ user: data.user, isAuthenticated: true, isLoading: false, error: null });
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
        set({ user: null, isAuthenticated: false, isLoading: false, error: null });
      },

      setUser: (user: AuthUser | null) => {
        set({ user, isAuthenticated: !!user });
      },

      clearError: () => {
        set({ error: null });
      },

      checkAuth: async () => {
        if (!getAccessToken()) {
          authValidated = false;
          set({ user: null, isAuthenticated: false, isLoading: false });
          return;
        }
        if (authValidated) return;

        if (!get().isAuthenticated) {
          set({ isLoading: true });
        }
        try {
          const user = await fetchMe();
          authValidated = true;
          set({ user, isAuthenticated: true, isLoading: false });
        } catch {
          // /me endete trotz Refresh-Versuch in 401 — api.ts hat bereits
          // Tokens gelöscht und zum Login-Portal des Kontos redirected; hier nur Zustand leeren.
          authValidated = false;
          set({ user: null, isAuthenticated: false, isLoading: false });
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
