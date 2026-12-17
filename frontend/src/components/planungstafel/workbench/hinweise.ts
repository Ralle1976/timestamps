/**
 * Hinweise der Tafel (Planer 2.0, Slice 2): Badges je Einsatz — Wegezeit
 * kennt das Board selbst, Qualifikation und Horizont nennt der Server.
 * Ein Badge je Einsatz und Typ, harte zuerst.
 */
import type { BoardResponse } from '../../../services/planungstafelService';
import type { TafelHinweis } from '../../../services/planungstafelAssistentService';
import { blattZeilen } from './spuren';

export type BadgeTyp = 'qualifikation' | 'wegezeit' | 'horizont';

export interface TafelBadge {
  typ: BadgeTyp;
  /** Ausgeschriebener Grund — Tooltip und aria-label des Badges. */
  text: string;
  hart: boolean;
}

/** Feste Bedeutung je Typ: Symbol, Label und Härte — auch für die Legende. */
export const BADGE_META: Record<BadgeTyp, { symbol: string; label: string; hart: boolean }> = {
  qualifikation: { symbol: 'Q', label: 'Bedienpflicht fehlt', hart: true },
  wegezeit: { symbol: 'W', label: 'Wegezeit knapp', hart: false },
  horizont: { symbol: 'H', label: 'Außerhalb des Horizonts', hart: false },
};

/** Reihenfolge der Typen — Legende zeigt sie so, die Sortierung nutzt sie als Rang. */
export const BADGE_FOLGE: BadgeTyp[] = ['qualifikation', 'wegezeit', 'horizont'];

/** Leere Karte (Badges je Einsatz) als fester Bezug — Aufrufer ohne Hinweise rendern ruhig. */
export const KEINE_BADGE_KARTE: Map<string, TafelBadge[]> = new Map();
/** Leere Liste — fester Bezug für Einsätze ohne Hinweise. */
export const KEINE_BADGE_LISTE: TafelBadge[] = [];

function badgeReihe(liste: TafelBadge[]): TafelBadge[] {
  const folge = BADGE_FOLGE.indexOf.bind(BADGE_FOLGE);
  return [...liste].sort((a, b) => Number(b.hart) - Number(a.hart) || folge(a.typ) - folge(b.typ));
}

export function badgesBauen(board: BoardResponse, hinweise: TafelHinweis[]): Map<string, TafelBadge[]> {
  const out = new Map<string, TafelBadge[]>();
  const rein = (einsatzId: string, badge: TafelBadge) => {
    const liste = out.get(einsatzId);
    if (liste) {
      if (liste.some((b) => b.typ === badge.typ)) return;
      out.set(einsatzId, badgeReihe([...liste, badge]));
    } else {
      out.set(einsatzId, [badge]);
    }
  };
  // Wegezeit steht als Konflikt an der Zeile — gemeint ist der Einsatz des Tages und Slots.
  for (const zeile of blattZeilen(board)) {
    for (const k of zeile.konflikte) {
      if (k.typ !== 'wegezeit') continue;
      const einsatz = zeile.einsaetze.find((e) => e.datum === k.datum && e.slot === k.slot);
      if (einsatz) rein(einsatz.id, { typ: 'wegezeit', text: k.text, hart: false });
    }
  }
  // Qualifikation (hart) und Horizont (Hinweis) nennt der Server je Einsatz-ID.
  for (const h of hinweise) {
    if (h.typ !== 'qualifikation' && h.typ !== 'horizont') continue;
    rein(h.einsatz_id, { typ: h.typ, text: h.text, hart: h.typ === 'qualifikation' });
  }
  return out;
}