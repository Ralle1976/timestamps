/**
 * Zustandstypen des VR-Leitstands (S-VR-Planer).
 */
import type { BoardResponse, Slot } from '../../services/planungstafelService';
import type { CockpitKpi } from '../../types';
import type { ApiKeySummary } from '../../types/integration';
import type { VrFokus } from './vrBoardAuswahl';
import type { VrPanelId } from './vrPanels';
import type { Zelle } from './vrWallLayout';

export interface VrAuswahl extends Zelle {
  /** Einsatz in der Zelle; null = leere Zelle, es wird ein neuer angelegt. */
  einsatzId: string | null;
}

/** Werte des In-World-Aktionspanels für die gewählte Zelle. */
export interface VrFormular {
  auftrag_id: string | null;
  kolonne_id: string | null;
  maschine_id: string | null;
  slot: Slot;
}

export interface VrMeldung {
  typ: 'ok' | 'fehler';
  text: string;
}

export interface VrRoomStand {
  activeVrPanel: VrPanelId;
  von: string;
  bis: string;
  nurKonflikte: boolean;
  zeilenSeite: number;
  fokus: VrFokus | null;
  auswahl: VrAuswahl | null;
  formular: VrFormular;
  /** Einsatz, der auf die nächste gewählte Zelle umgelegt wird. */
  umlegen: string | null;
  /** Der erste Klick auf „Stornieren" fragt nach, der zweite storniert. */
  stornoBestaetigt: boolean;
  busy: boolean;
  ladet: boolean;
  meldung: VrMeldung | null;
  board: BoardResponse | null;
  boardFehler: string | null;
  kpi: CockpitKpi | null;
  kpiFehler: string | null;
  apiKeys: ApiKeySummary[];
  apiKeysFehler: string | null;
}
