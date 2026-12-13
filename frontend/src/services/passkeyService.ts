/**
 * Passkey-Service (/api/v1/auth/passkeys/*) — Registrierung, Liste, Loeschen,
 * 2FA-Abschluss und passwortloser Passkey-Login via WebAuthn.
 */
import { apiClient, authClient } from './api';
import { getAccessToken } from './tokenStorage';
import {
  bestaetigePasskeyImBrowser,
  erstellePasskeyImBrowser,
  type ServerCreationOptions,
  type ServerRequestOptions,
} from '../utils/webauthn';
import type { LoginResponse, PasskeyItem } from '../types';

interface OptionsEnvelope<T> {
  options: T;
  challenge_token: string;
}

export function fetchPasskeys(): Promise<PasskeyItem[]> {
  return apiClient.get<PasskeyItem[]>('/auth/passkeys').then((res) => res.data);
}

export function deletePasskey(id: string): Promise<void> {
  return apiClient.delete(`/auth/passkeys/${encodeURIComponent(id)}`).then(() => undefined);
}

export async function registerPasskey(
  geraeteName: string,
  bearerOverride?: string
): Promise<PasskeyItem> {
  const token = bearerOverride ?? getAccessToken();
  if (!token) throw new Error('Nicht angemeldet.');
  const headers = { Authorization: `Bearer ${token}` };

  const startRes = await authClient.post<OptionsEnvelope<ServerCreationOptions>>(
    '/auth/passkeys/register/options',
    undefined,
    { headers }
  );
  const created = await erstellePasskeyImBrowser(startRes.data.options);
  const verifyRes = await authClient.post<PasskeyItem>(
    '/auth/passkeys/register/verify',
    {
      challenge_token: startRes.data.challenge_token,
      ...created,
      geraete_name: geraeteName.trim() || 'Smartphone / Gerät',
    },
    { headers }
  );
  return verifyRes.data;
}

export async function verifyPasskeyMfaLogin(mfaToken: string): Promise<LoginResponse> {
  const startRes = await authClient.post<OptionsEnvelope<ServerRequestOptions>>(
    '/auth/passkeys/mfa/options',
    { mfa_token: mfaToken }
  );
  const assertion = await bestaetigePasskeyImBrowser(startRes.data.options);
  const verifyRes = await authClient.post<LoginResponse>('/auth/passkeys/mfa/verify', {
    mfa_token: mfaToken,
    challenge_token: startRes.data.challenge_token,
    ...assertion,
  });
  return verifyRes.data;
}

export async function loginWithPasskeyApi(
  portal: 'employee' | 'admin',
  email?: string,
  tenantSlug?: string
): Promise<LoginResponse> {
  const startRes = await authClient.post<OptionsEnvelope<ServerRequestOptions>>(
    '/auth/passkeys/login/options',
    {
      portal,
      ...(email ? { email } : {}),
      ...(tenantSlug ? { tenant_slug: tenantSlug } : {}),
    }
  );
  const assertion = await bestaetigePasskeyImBrowser(startRes.data.options);
  const verifyRes = await authClient.post<LoginResponse>('/auth/passkeys/login/verify', {
    portal,
    challenge_token: startRes.data.challenge_token,
    ...assertion,
  });
  return verifyRes.data;
}
