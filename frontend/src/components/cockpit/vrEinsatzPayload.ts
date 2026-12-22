/**
 * Übersetzung der VR-Zellauswahl in das Einsatz-Payload — dieselben Regeln wie der
 * 2D-EinsatzDialog: Haupt-Ressource der Zeile, Kolonne nur am Mitarbeiter.
 */
import type {
  BoardResponse,
  EinsatzOut,
  EinsatzPayload,
  Slot,
  ZeileOut,
} from '../../services/planungstafelService';
import { hauptRessourcePayload } from '../planungstafel/hauptRessource';
import type { VrFormular } from './vrRoomTypen';

/** Werte für die gewählte Zelle: vom vorhandenen Einsatz, sonst Zeilen-Defaults. */
export function formularFuer(
  einsatz: EinsatzOut | null,
  zeile: ZeileOut | undefined,
  board: BoardResponse | null,
  slot: Slot,
): VrFormular {
  if (einsatz) {
    return {
      auftrag_id: einsatz.auftrag_id,
      kolonne_id: einsatz.kolonne_id,
      maschine_id: einsatz.maschine_id,
      slot,
    };
  }
  return {
    auftrag_id: board?.optionen.auftraege[0]?.id ?? null,
    kolonne_id: zeile?.ressource_typ === 'mitarbeiter' ? zeile.kolonne_id : null,
    maschine_id: null,
    slot,
  };
}

export function payloadFuer(
  zeile: ZeileOut,
  datum: string,
  formular: VrFormular,
  rest: Pick<EinsatzOut, 'status' | 'start_zeit' | 'end_zeit' | 'notiz'> | null,
): EinsatzPayload {
  return {
    ...hauptRessourcePayload(zeile),
    datum,
    slot: formular.slot,
    status: rest?.status ?? 'geplant',
    auftrag_id: formular.auftrag_id,
    kolonne_id: zeile.ressource_typ === 'mitarbeiter' ? formular.kolonne_id : null,
    maschine_id: formular.maschine_id,
    start_zeit: rest?.start_zeit ?? null,
    end_zeit: rest?.end_zeit ?? null,
    notiz: rest?.notiz ?? null,
  };
}
