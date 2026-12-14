/**
 * MS 13 API types: Kiosk-Terminal and Pausenautomatik.
 *
 * Mirror of the backend routers /kiosk, /kiosk/verwaltung and
 * /pausen-automatik. Binding contract:
 * timestamps/docs/features/ms13-design.md, section 5. Timestamps ISO 8601.
 */

// ===== Kiosk (routers/kiosk.py, routers/kiosk_admin.py) =====
/** localStorage: das eingerichtete Terminal merkt sich seinen Mandanten. */
export const KIOSK_TERMINAL_STORAGE_KEY = 'timestamps-kiosk-terminal';

export interface KioskTerminalKonfiguration {
  tenant_id: string;
  tenant_name: string;
  terminal_name?: string;
}

export interface KioskSessionRequest {
  tenant_id: string;
  pin?: string;
  badge?: string;
}

export interface KioskMitarbeiter {
  id: string;
  vorname: string;
  nachname: string;
  hat_foto?: boolean;
}

export interface KioskSessionResponse {
  token: string;
  expires_in: number;
  mitarbeiter: KioskMitarbeiter;
}

export type KioskNaechsterSchritt = 'kommen' | 'pause_start' | 'pause_ende' | 'gehen';

export interface KioskStatus {
  mitarbeiter: KioskMitarbeiter;
  offene_schicht: { kommen_am: string } | null;
  laufende_pause: { seit: string } | null;
  letzter_stempel: { typ: string; timestamp: string; auftrag_name: string | null } | null;
  naechster_schritt: KioskNaechsterSchritt;
  /** Mit offener Schicht und ohne Pause sind zwei Schritte erlaubt. */
  erlaubte_schritte: KioskNaechsterSchritt[];
}

export interface KioskAuftrag {
  id: string;
  nummer: string | null;
  name: string;
}

export interface KioskStempelRequest {
  typ: KioskNaechsterSchritt;
  auftrag_id?: string;
}

export interface KioskPauseErgaenzt {
  pause_start: string;
  pause_ende: string;
  dauer_minuten: number;
  nach_sechs_stunden: boolean;
}

export interface KioskStempelResponse {
  id: string;
  typ: KioskNaechsterSchritt;
  timestamp: string;
  timestamp_gerundet: string;
  auftrag_id: string | null;
  pause_ergaenzt: KioskPauseErgaenzt | null;
  /** Alle Bloecke einer geteilten Pause; pause_ergaenzt ist der erste. */
  pausen_ergaenzt: KioskPauseErgaenzt[];
  warnungen: string[];
}

/** 409, wenn der Schritt zum aktuellen Zustand nicht passt. */
export interface KioskSchrittKonflikt {
  message: string;
  naechster_schritt: KioskNaechsterSchritt;
}

export interface KioskZugangAnsicht {
  mitarbeiter_id: string;
  vorname: string;
  nachname: string;
  pin_gesetzt: boolean;
  badge_ausgestellt_am: string | null;
  is_gesperrt: boolean;
  letzte_anmeldung: string | null;
}

export interface KioskVerwaltungResponse {
  zugaenge: KioskZugangAnsicht[];
  login_sperre: { fehlversuche: number; gesperrt_bis: string | null } | null;
}

export interface KioskPinRequest {
  pin: string;
}

/** badge_token wird genau einmal ausgeliefert. */
export interface KioskBadgeResponse {
  badge_token: string;
  /** Inhalt des QR-Codes (Prefix ZR1:). */
  qr_inhalt: string;
}

// ===== Pausenautomatik (routers/pausen_automatik.py) =====
export type PausePlatzierung = 'mitte' | 'fest';

export interface PausenAutomatikEinstellungen {
  aktiv: boolean;
  dauer_minuten: number;
  platzierung: PausePlatzierung;
  feste_uhrzeit: string;
}

export interface PausenAutomatikPruefenRequest {
  user_id?: string;
  von?: string;
  bis?: string;
}

export interface PausenAutomatikErgaenzung {
  user_id: string;
  user_name: string;
  tag: string;
  pause_start: string;
  pause_ende: string;
  dauer_minuten: number;
  nach_sechs_stunden: boolean;
}

export interface PausenAutomatikUebersprungen {
  user_id: string;
  user_name: string;
  tag: string;
  grund: string;
}

export interface PausenAutomatikErgebnis {
  gepruefte_tage: number;
  ergaenzt: PausenAutomatikErgaenzung[];
  uebersprungen: PausenAutomatikUebersprungen[];
}
