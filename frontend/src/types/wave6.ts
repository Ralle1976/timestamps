/**
 * Wave 6 Types
 * ArbZG-Zeitzone + Clock-Drift-Policy (GET/PUT /settings/arbzg,
 * /settings/clock-drift) sowie Auftrag.arbzg_zeitzone.
 */

export interface ArbzgZeitzoneSettings {
  arbzg_zeitzone: string;
}

export interface ClockDriftSettings {
  clock_drift_warn_sec: number | null;
  clock_drift_block_sec: number | null;
}

export type ZeitquelleModus = 'system_ntp' | 'ntp_abgleich';

export interface ZeitquelleSettings {
  zeitquelle_modus: ZeitquelleModus;
  zeitserver_hosts: string;
  hosts_liste?: string[];
}

export interface ZeitquelleTestResponse {
  erreichbar: boolean;
  abgleich_quelle: string | null;
  drift_ms: number | null;
  ntp_utc: string | null;
  server_utc: string;
  fehler: string | null;
  gepruefte_hosts: string[];
}
