import type { EinsatzOut, Slot, ZeileOut } from '../../services/planungstafelService';

/** Zelle des Grobplanungs-Rasters (Auftragsplaner). */
export interface DatumSlotZelle {
  zeile: ZeileOut;
  datum: string;
  slot: Slot | null;
  einsatz: EinsatzOut | null;
}
