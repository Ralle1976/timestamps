/**
 * Drag-and-Drop der Workbench (Planer 2.0): Auftrag aus dem Dock auf eine
 * Zelle, Einsatz-Chip auf eine andere Zelle.
 */
import type { DragEvent } from 'react';
import type { Slot } from '../../../services/planungstafelService';

export const MIME_AUFTRAG = 'application/x-timestamps-auftrag';
export const MIME_EINSATZ = 'application/x-timestamps-einsatz';

export interface EinsatzDrag {
  id: string;
  spurId: string;
  datum: string;
  slot: Slot;
}

/** Was zieht gerade? `types` ist waehrend dragover lesbar, getData erst im drop. */
export function dragTyp(e: DragEvent): 'auftrag' | 'einsatz' | null {
  if (e.dataTransfer.types.includes(MIME_EINSATZ)) return 'einsatz';
  if (e.dataTransfer.types.includes(MIME_AUFTRAG)) return 'auftrag';
  return null;
}

export function einsatzDragLesen(e: DragEvent): EinsatzDrag | null {
  try {
    const d = JSON.parse(e.dataTransfer.getData(MIME_EINSATZ)) as EinsatzDrag | null;
    return typeof d?.id === 'string' ? d : null;
  } catch {
    return null;
  }
}
