/**
 * Auth Service
 * Eigenbau-Auth gegen das Backend (Contract C1):
 * POST /auth/login, /auth/refresh (Rotation), /auth/logout (204),
 * GET /auth/me, POST /auth/change-password,
 * POST /auth/password-reset-request (202), /auth/password-reset-confirm (200).
 *
 * login/refresh/logout laufen über den plainen authClient OHNE Interceptoren
 * (sonst würde ein 401 beim Login den Refresh-Interceptor triggern).
 * me/change-password nutzen apiClient und profitieren von Bearer + Auto-Refresh.
 */

import { authClient, apiClient, getErrorStatus } from './api';
import { getAccessToken } from './tokenStorage';
import type { AuthUser, LoginResponse, PasswordResetResponse } from '../types';

export type DemoRolle =
  | 'admin'
  | 'kolonnenfuehrer'
  | 'kolonnenfuehrer_multi'
  | 'mitarbeiter'
  | 'mitarbeiter_auftrag';

export interface DemoStatus {
  demo_mode: boolean;
  reset_interval: string;
  shared_tenant_slug?: string | null;
  shared_tenant_name?: string | null;
  sandbox_active?: boolean;
  sandbox_slug?: string | null;
  sandbox_expires_at?: string | null;
  sandbox_ttl_sec?: number | null;
  privacy_notice?: string;
}

export interface DemoSandboxResponse {
  demo_mode: boolean;
  sandbox_active: boolean;
  sandbox_id: string;
  sandbox_slug: string;
  sandbox_expires_at: string;
  sandbox_ttl_sec: number;
  clone_duration_ms: number;
  privacy_notice: string;
  tokens?: LoginResponse | null;
}

export function fetchDemoStatus(): Promise<DemoStatus> {
  return authClient
    .get<DemoStatus>('/auth/demo-status')
    .then((res) => res.data)
    .catch(() => ({
      demo_mode: import.meta.env.VITE_DEMO_MODE === 'true',
      reset_interval: '60 Min. (private Sandbox)',
      sandbox_active: false,
    }));
}

export function startDemoSandbox(rolle?: string): Promise<DemoSandboxResponse> {
  return authClient
    .post<DemoSandboxResponse>('/auth/demo-sandbox', rolle ? { rolle } : {})
    .then((res) => res.data);
}

export function resetDemoSandbox(rolle?: string): Promise<DemoSandboxResponse> {
  return authClient
    .post<DemoSandboxResponse>('/auth/demo-sandbox/reset', rolle ? { rolle } : {})
    .then((res) => res.data);
}

export interface DemoSandboxDeleteResponse {
  deleted: boolean;
  sandbox_id: string | null;
  message: string;
}

export function deleteDemoSandbox(): Promise<DemoSandboxDeleteResponse> {
  return authClient
    .delete<DemoSandboxDeleteResponse>('/auth/demo-sandbox')
    .then((res) => res.data);
}

export function demoLogin(rolle: DemoRolle): Promise<LoginResponse> {
  return authClient
    .post<LoginResponse>('/auth/demo-login', { rolle })
    .then((res) => res.data);
}

function _loginAt(
  endpoint: '/auth/login' | '/auth/admin/login',
  email: string,
  password: string,
  tenantSlug?: string
): Promise<LoginResponse> {
  return authClient
    .post<LoginResponse>(endpoint, {
      email,
      password,
      ...(tenantSlug ? { tenant_slug: tenantSlug } : {}),
    })
    .then((res) => res.data);
}

export function login(email: string, password: string, tenantSlug?: string): Promise<LoginResponse> {
  return _loginAt('/auth/login', email, password, tenantSlug);
}

export function adminLogin(
  email: string,
  password: string,
  tenantSlug?: string
): Promise<LoginResponse> {
  return _loginAt('/auth/admin/login', email, password, tenantSlug);
}

export function refreshTokens(refreshToken: string): Promise<LoginResponse> {
  return authClient
    .post<LoginResponse>('/auth/refresh', { refresh_token: refreshToken })
    .then((res) => res.data);
}

/** Best-effort: Server invalidiert das Refresh-Token; lokale Tokens werden trotzdem gelöscht. */
export function logoutApi(): Promise<void> {
  const token = getAccessToken();
  if (!token) return Promise.resolve();
  return authClient
    .post('/auth/logout', undefined, { headers: { Authorization: `Bearer ${token}` } })
    .then(() => undefined);
}

export function fetchMe(): Promise<AuthUser> {
  return apiClient.get<AuthUser>('/auth/me').then((res) => res.data);
}

export function changePassword(oldPassword: string, newPassword: string): Promise<void> {
  return apiClient
    .post('/auth/change-password', { old_password: oldPassword, new_password: newPassword })
    .then(() => undefined);
}

/**
 * Passwort-Reset anfordern (öffentlich, immer 202 — kein Existenz-Hinweis).
 * Bei 429 (Rate-Limit 3/min) wird ein verständlicher Fehler geworfen.
 */
export function requestPasswordReset(email: string, tenantSlug?: string): Promise<string> {
  return authClient
    .post<PasswordResetResponse>('/auth/password-reset-request', {
      email,
      ...(tenantSlug ? { tenant_slug: tenantSlug } : {}),
    })
    .then((res) => res.data.message)
    .catch((error: unknown) => {
      if (getErrorStatus(error) === 429) {
        throw new Error('Zu viele Anfragen — bitte versuchen Sie es in einer Minute erneut');
      }
      throw error;
    });
}

/** Passwort-Reset bestätigen (öffentlich): 200, 400 bei ungültigem/abgelaufenem Token, 422 bei Validierung. */
export function confirmPasswordReset(token: string, newPassword: string): Promise<string> {
  return authClient
    .post<PasswordResetResponse>('/auth/password-reset-confirm', {
      token,
      new_password: newPassword,
    })
    .then((res) => res.data.message);
}
