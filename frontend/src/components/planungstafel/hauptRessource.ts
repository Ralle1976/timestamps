/**
 * Haupt-Ressource einer Board-Zeile (Mitarbeiter vs. Fahrzeug/Maschine):
 * Zeilenauswahl je Typ und die Payload-Zuordnung fuer dragCommit und den
 * EinsatzDialog — genau eines von mitarbeiter_id / ressource_id ist gesetzt.
 */
import type { BoardResponse, HauptRessourceTyp, ZeileOut } from '../../services/planungstafelService';

/** Zeilen des Boards, die zum gewählten Typ gehören (Mitarbeiter = board.zeilen). */
export function zeilenFuerTyp(board: BoardResponse, typ: HauptRessourceTyp): ZeileOut[] {
  if (typ === 'mitarbeiter') return board.zeilen;
  return board.ressourcen_zeilen.filter((z) => z.ressource_typ === typ);
}

/** ID der Haupt-Ressource einer Zeile (Mitarbeiter-ID bzw. Ressourcen-ID). */
export function hauptRessourceId(zeile: ZeileOut): string {
  return zeile.ressource_typ === 'mitarbeiter'
    ? zeile.mitarbeiter_id ?? zeile.zeile_id
    : zeile.zeile_id;
}

export function hauptRessourcePayload(
  zeile: ZeileOut,
): { mitarbeiter_id: string | null; ressource_id: string | null } {
  if (zeile.ressource_typ === 'mitarbeiter') {
    return { mitarbeiter_id: zeile.mitarbeiter_id, ressource_id: null };
  }
  return { mitarbeiter_id: null, ressource_id: zeile.zeile_id };
}

/** Payload-Zuordnung aus Typ + gewählter ID (z. B. aus dem EinsatzDialog). */
export function hauptRessourcePayloadAusTyp(
  typ: HauptRessourceTyp,
  id: string,
): { mitarbeiter_id: string | null; ressource_id: string | null } {
  if (typ === 'mitarbeiter') return { mitarbeiter_id: id, ressource_id: null };
  return { mitarbeiter_id: null, ressource_id: id };
}

/** Untertitel eines Zeilenkopfs je Ressourcentyp (Kennzeichen/Kategorie). */
export function zeileUntertitel(zeile: ZeileOut): string {
  if (zeile.ressource_typ === 'fahrzeug') {
    return [zeile.kennzeichen, zeile.kategorie].filter(Boolean).join(' · ') || '—';
  }
  if (zeile.ressource_typ === 'maschine') {
    return zeile.kennzeichen ? `Maschine · ${zeile.kennzeichen}` : 'Maschine';
  }
  return zeile.kolonne_name ?? zeile.abteilung ?? '—';
}
