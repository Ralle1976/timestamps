/**
 * Ressourcen-Spuren der Tafel (Planer 2.0): Mitarbeiter, Kolonne, Fahrzeug
 * und Maschine in einer Liste. Die Kolonne-Spur ist ein Aggregat ueber ihre
 * Mitglieder und zaehlt in keiner Summe mit.
 */
import type { ComponentType } from 'react';
import type { BoardResponse, HauptRessourceTyp, ZeileOut } from '../../../services/planungstafelService';
import { zeileUntertitel } from '../hauptRessource';
import { CrewIcon, MachineIcon, VehicleIcon, WorkerIcon } from '../ResourceIcons';

export type SpurTyp = HauptRessourceTyp | 'kolonne';
export type SpurFilter = 'alle' | SpurTyp;

/** Symbol je Spur-Typ — im Kopf, im Filter und in der Bedienleiste dasselbe. */
export const SPUR_ICON: Record<SpurTyp, ComponentType<{ className?: string }>> = {
  mitarbeiter: WorkerIcon, kolonne: CrewIcon, fahrzeug: VehicleIcon, maschine: MachineIcon,
};

export const SPUR_FILTER: { id: SpurFilter; label: string }[] = [
  { id: 'alle', label: 'Alle' },
  { id: 'mitarbeiter', label: 'Mitarbeiter' },
  { id: 'kolonne', label: 'Kolonnen' },
  { id: 'fahrzeug', label: 'Fahrzeuge' },
  { id: 'maschine', label: 'Maschinen' },
];

export interface Spur {
  id: string;
  typ: SpurTyp;
  name: string;
  untertitel: string;
  /** ID des Zuweisungsziels: Mitarbeiter-, Kolonne- oder Ressourcen-ID. */
  zielId: string;
  /** Blatt-Spur: die Board-Zeile. */
  zeile: ZeileOut | null;
  /** Nur bei Kolonnen: Mitglieder. */
  mitglieder: ZeileOut[];
  /** Nur bei Kolonnen: Mitglieder hinter dem Tafel-Filter — der Server setzt sie trotzdem ein. */
  ausgeblendet: number;
}

function blatt(zeile: ZeileOut): Spur {
  return {
    id: zeile.zeile_id,
    typ: zeile.ressource_typ,
    name: zeile.name,
    untertitel: zeileUntertitel(zeile),
    zielId: zeile.mitarbeiter_id ?? zeile.zeile_id,
    zeile,
    mitglieder: [],
    ausgeblendet: 0,
  };
}

export function spurenBauen(board: BoardResponse, filter: SpurFilter): Spur[] {
  if (filter === 'mitarbeiter') return board.zeilen.map(blatt);
  if (filter === 'fahrzeug' || filter === 'maschine') {
    return board.ressourcen_zeilen.filter((z) => z.ressource_typ === filter).map(blatt);
  }
  const kolonnen: Spur[] = board.optionen.kolonnen.map((k) => {
    const mitglieder = board.zeilen.filter((z) => z.kolonne_id === k.id);
    const ausgeblendet = Math.max((k.mitglieder_zaehler ?? mitglieder.length) - mitglieder.length, 0);
    return {
      id: `kolonne:${k.id}`,
      typ: 'kolonne',
      name: k.name,
      untertitel: ausgeblendet
        ? `${mitglieder.length} von ${k.mitglieder_zaehler} Mitgliedern sichtbar`
        : `${mitglieder.length} Mitglieder`,
      zielId: k.id,
      zeile: null,
      mitglieder,
      ausgeblendet,
    };
  });
  if (filter === 'kolonne') return kolonnen;
  return [
    ...board.zeilen.map(blatt),
    ...kolonnen,
    ...board.ressourcen_zeilen.map(blatt),
  ];
}

/** Alle Blatt-Zeilen fuer Summen und Konfliktpruefungen. */
export function blattZeilen(board: BoardResponse): ZeileOut[] {
  return [...board.zeilen, ...board.ressourcen_zeilen];
}

/** Harte und weiche Konflikte aller Zeilen — fuer Kopf und Bedienleiste. */
export function konfliktStand(zeilen: ZeileOut[]): { hart: number; weich: number } {
  return zeilen.reduce(
    (n, z) => ({
      hart: n.hart + z.konflikte.filter((k) => k.hart !== false).length,
      weich: n.weich + z.konflikte.filter((k) => k.hart === false).length,
    }),
    { hart: 0, weich: 0 },
  );
}
