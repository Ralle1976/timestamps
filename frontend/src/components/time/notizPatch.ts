/**
 * Notiz-Korrektur an einer Zeitbuchung: PATCH-Feld nach gewählter Ebene.
 * Eine Korrektur erreicht nur das Feld der gewählten Ebene; das andere bleibt
 * unangetastet, weil PATCH nicht gesendete Felder nicht setzt.
 */
import type { NotizSichtbarkeit } from '../../types';

export function notizPatch(
  sichtbarkeit: NotizSichtbarkeit,
  text: string,
): { kunden_leistungsbeschreibung: string } | { intern_notiz: string } {
  return sichtbarkeit === 'kundenrelevant'
    ? { kunden_leistungsbeschreibung: text }
    : { intern_notiz: text };
}
