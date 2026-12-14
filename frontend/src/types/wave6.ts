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
