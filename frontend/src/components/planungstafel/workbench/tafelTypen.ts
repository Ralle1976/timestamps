/**
 * Gemeinsame Typen der Tafel (Planer 2.0): Kalender-Daten, Spaltenbreiten
 * und die Handler, die Kopf, Zeile und Lanes verbinden.
 */
import type { DragEvent, PointerEvent } from 'react';
import type { EinsatzOut, Slot } from '../../../services/planungstafelService';
import type { Farbmodus } from './farben';
import type { Horizont, Woche } from './kalenderRaster';
import type { Spur } from './spuren';

export interface TafelDaten {
  horizont: Horizont;
  start: string;
  ende: string;
  tage: string[];
  wochen: Woche[];
  feiertage: Record<string, string>;
  farbmodus: Farbmodus;
  heute: string;
  /** Spalte mit Wochensumme bei zwei Wochen und im Monat. */
  mitKwSpalte: boolean;
}

/** Mindestbreite der Tafel inklusive Spur-Kopf; darunter scrollt sie seitlich. */
export const TAFEL_MIN: Record<Horizont, string> = {
  woche: 'min-w-[720px]', zweiwochen: 'min-w-[1044px]', monat: 'min-w-[1120px]',
  quartal: 'min-w-[1854px]',
};

/** Schicht-Bänder statt Chips: die Tagesspalte ist zu schmal für Chip-Text. */
export const BAENDER: Record<Horizont, boolean> = {
  woche: false, zweiwochen: false, monat: true, quartal: true,
};
export const SPUR_KOPF = 'w-[116px] sm:w-[200px] xl:w-[216px]';

/** Schicht-Kennzeichen eines Chips (F/T/S/N); gefüllt statt hohl bedeutet bestätigt. */
export const SLOT_BADGE = 'inline-flex h-[14px] w-[14px] shrink-0 items-center justify-center rounded-[3px] border text-[10px] font-bold leading-none';

/** Leere Auswahl als fester Bezug, damit Memo-Vergleiche ruhig bleiben. */
export const KEINE_AUSWAHL: Set<string> = new Set();

export interface DropZiel {
  spur: Spur;
  /** Tag der Zelle; null = Spur-Kopf (ganzer sichtbarer Zeitraum). */
  datum: string | null;
  /** Slot des Chips, auf dem abgelegt wurde — sonst null. */
  aufChipSlot: Slot | null;
}

/** Ziel, auf das ein Einsatz-Chip gezogen wird. */
export interface VerschiebeZiel { spurId: string; datum: string; slot: Slot }

/** Handler der Workbench, die RessourcenLanes braucht. */
export interface WorkbenchAktionen {
  /** Zelle einzeln oder mit der Maus ueberstrichen; ab einer gewaehlten Zelle wird radiert. */
  malen(spurId: string, von: string, bis: string, entfernen: boolean): void;
  spurToggle(spur: Spur): void;
  einsatzKlick(einsatz: EinsatzOut): void;
  einsatzDragStart(einsatz: EinsatzOut, spurId: string, e: DragEvent): void;
  drop(ziel: DropZiel, e: DragEvent): void;
  /** Öffnet den Ersatz-Assistenten für einen Mitarbeiter-Einsatz mit hartem Konflikt. */
  ersatzOeffnen?(einsatz: EinsatzOut): void;
}

/** Handler einer Tafel-Zeile; RessourcenLanes leitet sie an die Workbench weiter. */
export interface ZellAktionen {
  down(e: PointerEvent<HTMLTableCellElement>): void;
  move(e: PointerEvent<HTMLTableCellElement>): void;
  up(e: PointerEvent<HTMLTableCellElement>): void;
  abbruch(): void;
  einsatzKlick(einsatz: EinsatzOut): void;
  einsatzDragStart(einsatz: EinsatzOut, spurId: string, e: DragEvent): void;
  spurToggle(spur: Spur): void;
  dragOver(e: DragEvent<HTMLElement>): void;
  dragLeave(): void;
  drop(e: DragEvent<HTMLElement>): void;
  ersatzOeffnen?(einsatz: EinsatzOut): void;
}
