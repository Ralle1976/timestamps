/**
 * Drag-Interaktion der Planungstafel (MS 10 SOLL-Ressourcenplaner).
 * Modi: create (leere Zellen aufziehen), move (Block in andere Zeile/
 * anderes Datum ziehen), resize (Block nach rechts erweitern). Ein
 * mousedown/up ohne Wechsel bleibt Klick (Dialog fuer Einzelzelle).
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import type { DatumSlotZelle } from './BoardGrid';

export type DragModus = 'create' | 'move' | 'resize';
export interface DragInfo {
  modus: DragModus;
  zeileId: string;
  von: string;
  bis: string;
  slot: string | null;
  einsatz: DatumSlotZelle['einsatz'];
  ziel: DatumSlotZelle;
}

interface DragIntern {
  start: DatumSlotZelle;
  ziel: DatumSlotZelle;
  modus: DragModus;
}

export function useDragSelect(
  onKlick: (zelle: DatumSlotZelle) => void,
  onCommit: (info: DragInfo) => void,
) {
  const [drag, setDrag] = useState<DragIntern | null>(null);
  const dragRef = useRef<DragIntern | null>(null);

  const klassifiziere = (start: DatumSlotZelle, ziel: DatumSlotZelle): DragModus => {
    if (ziel.zeile.mitarbeiter_id !== start.zeile.mitarbeiter_id) return 'move';
    if (start.einsatz && ziel.datum > start.einsatz.datum) return 'resize';
    if (ziel.datum !== start.einsatz?.datum && start.einsatz) return 'move';
    return 'create';
  };

  const mousedown = useCallback((zelle: DatumSlotZelle) => {
    dragRef.current = { start: zelle, ziel: zelle, modus: 'create' };
    setDrag(dragRef.current);
  }, []);

  const mouseenter = useCallback((zelle: DatumSlotZelle) => {
    const d = dragRef.current;
    if (!d) return;
    const modus = d.start.zeile.mitarbeiter_id === zelle.zeile.mitarbeiter_id
      && d.start.datum === zelle.datum && d.start.slot === zelle.slot
      ? d.modus
      : klassifiziere(d.start, zelle);
    dragRef.current = { ...d, ziel: zelle, modus };
    setDrag(dragRef.current);
  }, []);

  const mouseup = useCallback(() => {
    const d = dragRef.current;
    dragRef.current = null;
    setDrag(null);
    if (!d) return;
    const gleicheZelle = d.start.zeile.mitarbeiter_id === d.ziel.zeile.mitarbeiter_id
      && d.start.datum === d.ziel.datum && d.start.slot === d.ziel.slot;
    if (gleicheZelle) {
      onKlick(d.start);
      return;
    }
    const info: DragInfo = {
      modus: d.modus,
      zeileId: d.modus === 'move' ? d.ziel.zeile.mitarbeiter_id : d.start.zeile.mitarbeiter_id,
      von: d.modus === 'resize' ? (d.start.einsatz?.datum ?? d.start.datum) : d.start.datum,
      bis: d.ziel.datum,
      slot: d.ziel.slot ?? d.start.slot,
      einsatz: d.modus === 'create' ? null : d.start.einsatz,
      ziel: d.ziel,
    };
    if (info.bis < info.von) [info.von, info.bis] = [info.bis, info.von];
    onCommit(info);
  }, [onKlick, onCommit]);

  useEffect(() => {
    const up = () => {
      if (dragRef.current) mouseup();
    };
    document.addEventListener('mouseup', up);
    return () => document.removeEventListener('mouseup', up);
  }, [mouseup]);

  const rangeInfo = useCallback((zelle: DatumSlotZelle): DragInfo | null => {
    const d = dragRef.current;
    if (!d) return null;
    const modus = d.start.zeile.mitarbeiter_id === zelle.zeile.mitarbeiter_id
      && d.start.datum === zelle.datum && d.start.slot === zelle.slot
      ? d.modus : klassifiziere(d.start, zelle);
    let von = modus === 'resize' ? (d.start.einsatz?.datum ?? d.start.datum) : d.start.datum;
    let bis = zelle.datum;
    if (bis < von) [von, bis] = [bis, von];
    return {
      modus,
      zeileId: modus === 'move' ? zelle.zeile.mitarbeiter_id : d.start.zeile.mitarbeiter_id,
      von, bis,
      slot: zelle.slot ?? d.start.slot,
      einsatz: modus === 'create' ? null : d.start.einsatz,
      ziel: zelle,
    };
  }, []);

  const istImRange = useCallback((zeileId: string, datum: string, slot: string | null): boolean => {
    const d = dragRef.current;
    if (!d || !drag) return false;
    if (d.modus === 'move') {
      return zeileId === d.ziel.zeile.mitarbeiter_id && datum === d.ziel.datum
        && (!slot || slot === (d.ziel.slot ?? d.start.slot));
    }
    if (zeileId !== d.start.zeile.mitarbeiter_id) return false;
    const von = d.modus === 'resize' ? (d.start.einsatz?.datum ?? d.start.datum) : d.start.datum;
    const ziel = d.ziel.datum;
    const lo = von < ziel ? von : ziel;
    const hi = von < ziel ? ziel : von;
    return datum >= lo && datum <= hi;
  }, [drag]);

  return { mousedown, mouseenter, mouseup, rangeInfo, istImRange, dragInfo: drag };
}
