/**
 * Offener Ersatz-Assistent (Planer 2.0, Slice 2): die Workbench gibt nur den
 * Einsatz durch — der Name des Mitarbeiters, der bisher eingeplant war,
 * wird hier im Board gesucht.
 */
import type { BoardResponse, EinsatzOut } from '../../../services/planungstafelService';
import type { ErsatzKandidat } from '../../../services/planungstafelAssistentService';
import ErsatzAssistent from './ErsatzAssistent';

function zeilenName(board: BoardResponse, einsatzId: string): string {
  return board.zeilen.find((z) => z.einsaetze.some((e) => e.id === einsatzId))?.name ?? 'Unbekannt';
}

export default function ErsatzDialog({ board, einsatz, onUebertragen, onClose }: {
  board: BoardResponse;
  einsatz: EinsatzOut;
  onUebertragen(einsatz: EinsatzOut, kandidat: ErsatzKandidat): Promise<void>;
  onClose(): void;
}) {
  return (
    <ErsatzAssistent
      einsatz={einsatz}
      name={zeilenName(board, einsatz.id)}
      onUebertragen={onUebertragen}
      onClose={onClose}
    />
  );
}