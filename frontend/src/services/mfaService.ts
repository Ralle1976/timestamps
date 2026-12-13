/**
 * MFA-Service (MS 7): Setup/Verify/Login-Verifikation/Status.
 *
 * setup/verify gehen mit access-Token (freiwilliges Setup) ODER mfa-Token
 * (Forced-Setup an der Anmeldung) - der Aufrufer setzt den Bearer selbst.
 * verify-login/recovery-login tragen den mfa-Token im Body (kein Bearer).
 * Status/Policy laufen ueber apiClient (auto-Refresh).
 */

import { apiClient, authClient, getErrorMessage } from './api';
import type {
  MfaSetupResponse,
  MfaVerifyResponse,
  MfaStatusResponse,
  MfaPolicy,
  LoginResponse,
  Freigabe,
} from '../types';

function bearer(token: string) {
  return { headers: { Authorization: `Bearer ${token}` } };
}

export function mfaSetup(token: string): Promise<MfaSetupResponse> {
  return authClient
    .post<MfaSetupResponse>('/auth/mfa/setup', undefined, bearer(token))
    .then((res) => res.data);
}

export function mfaVerify(token: string, code: string): Promise<MfaVerifyResponse> {
  return authClient
    .post<MfaVerifyResponse>('/auth/mfa/verify', { code }, bearer(token))
    .then((res) => res.data);
}

/** Login-Abschluss: mfa-Token + TOTP-Code -> Token-Pair. */
export function mfaVerifyLogin(
  mfaToken: string,
  code: string
): Promise<LoginResponse> {
  return authClient
    .post('/auth/mfa/verify-login', { mfa_token: mfaToken, code })
    .then((res) => res.data);
}

/** Login-Abschluss mit einmaligem Recovery-Code statt TOTP. */
export function mfaRecoveryLogin(
  mfaToken: string,
  recoveryCode: string
): Promise<LoginResponse> {
  return authClient
    .post('/auth/mfa/recovery-login', { mfa_token: mfaToken, recovery_code: recoveryCode })
    .then((res) => res.data);
}

export function mfaStatus(): Promise<MfaStatusResponse> {
  return apiClient.get<MfaStatusResponse>('/auth/mfa/status').then((res) => res.data);
}

// ===== Admin: MFA-Policy (422 bei unbekannter Rolle) =====
export function fetchMfaPolicy(): Promise<MfaPolicy> {
  return apiClient.get<MfaPolicy>('/settings/mfa-policy').then((res) => res.data);
}

export function saveMfaPolicy(policy: MfaPolicy): Promise<MfaPolicy> {
  return apiClient
    .put<MfaPolicy>('/settings/mfa-policy', {
      mfa_pflicht_aktiv: policy.mfa_pflicht_aktiv,
      mfa_pflicht_alle_rollen: policy.mfa_pflicht_alle_rollen,
      mfa_pflicht_rollen: policy.mfa_pflicht_alle_rollen ? null : policy.mfa_pflicht_rollen,
    })
    .then((res) => res.data)
    .catch((err: unknown) => {
      throw new Error(getErrorMessage(err));
    });
}

/** Admin-MFA-Reset als 4-Augen-Antrag (Freigabe durch Zweit-Person). */
export function mfaResetAnfordern(
  mitarbeiterId: string,
  grund: string
): Promise<Freigabe> {
  return apiClient
    .post('/vier-augen/anfordern', {
      aktion: 'mfa_reset',
      ziel_referenz: { mitarbeiter_id: mitarbeiterId },
      payload: { mitarbeiter_id: mitarbeiterId },
      grund,
    })
    .then((res) => res.data);
}
