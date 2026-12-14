/**
 * MS-7-Typen: Pflicht-2FA (TOTP) und Zeitmodell-Engine.
 * Verifiziert gegen backend/app/schemas/mfa.py, settings.py, zeitmodell.py.
 */

// ===== 2FA & Passkeys =====
export type MfaChallengeTyp = 'setup_required' | 'totp' | 'passkey';
export type MfaMethode = 'totp' | 'passkey';

/** Login-Antwort, wenn die Pflicht-2FA greift (KEINE Tokens!). */
export interface MfaLoginChallenge {
  mfa_required: MfaChallengeTyp;
  mfa_token: string;
  verfuegbare_methoden?: MfaMethode[];
}

export interface MfaSetupResponse {
  secret: string;
  otpauth_uri: string;
}

export interface MfaVerifyResponse {
  message: string;
  recovery_codes: string[];
}

export interface MfaStatusResponse {
  pflicht: boolean;
  enabled: boolean;
  pflicht_rollen: string[];
  has_passkey?: boolean;
  passkey_anzahl?: number;
}

export interface PasskeyItem {
  id: string;
  geraete_name: string;
  transports?: string[] | null;
  created_at: string;
  letzte_nutzung?: string | null;
}

export interface MfaPolicy {
  mfa_pflicht_aktiv: boolean;
  mfa_pflicht_alle_rollen: boolean;
  mfa_pflicht_rollen: string[];
}

// ===== Zeitmodelle =====
export type ZeitmodellTyp = 'woche' | 'monat' | 'jahr' | 'saison' | 'gleitzeit';

export interface Zeitmodell {
  id: string;
  tenant_id: string;
  name: string;
  typ: ZeitmodellTyp;
  konfiguration: Record<string, unknown>;
  is_active: boolean;
}

export interface Zuweisung {
  id: string;
  mitarbeiter_id: string;
  zeitmodell_id: string;
  gueltig_von: string;
  gueltig_bis: string | null;
  grund: string | null;
}

export interface ZuweisungUpdatePayload {
  gueltig_von?: string;
  gueltig_bis?: string | null;
  clear_gueltig_bis?: boolean;
  grund?: string;
}

export interface PrognoseResponse {
  soll_stunden: number;
}

export const ZEITMODELL_TYPEN: { wert: ZeitmodellTyp; label: string }[] = [
  { wert: 'woche', label: 'Wochenmodell' },
  { wert: 'monat', label: 'Monatsmodell' },
  { wert: 'jahr', label: 'Jahresmodell' },
  { wert: 'saison', label: 'Saisonmodell (z. B. BRTV Bau)' },
  { wert: 'gleitzeit', label: 'Gleitzeit (Rahmen-/Kernzeit)' },
];
