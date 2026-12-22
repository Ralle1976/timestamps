/**
 * Textur der In-VR-Konflikt-Inbox (D1): harte Konflikte zuerst, höchstens zwölf Einträge.
 * Die Reihenfolge ist die von inboxListe() — ein Treffer über inboxEintragAt öffnet
 * genau den gezeichneten Eintrag.
 */
import { zeileUntertitel } from '../planungstafel/hauptRessource';
import { inboxListe, type KonfliktEintrag } from './vrBoardAuswahl';
import {
  type Flaeche,
  type Schrift,
  type VrFarben,
  dreieck,
  flaecheHintergrund,
  mitAlpha,
  rahmen,
  raute,
  rundeEcken,
  schreibe,
} from './vrCanvasBasis';
import { tagLabel, wocheLabel } from './vrKalender';
import type { VrRoomStand } from './vrRoomTypen';
import { INBOX, INBOX_EINTRAEGE, SLOT_LABEL } from './vrWallLayout';

export const INBOX_TEX_BREITE = 2688;
export const INBOX_TEX_HOEHE = 1280;

interface Mass {
  kopf: number;
  fuss: number;
}

function hinweis(f: Flaeche, farben: VrFarben, schrift: Schrift, mass: Mass, titel: string, text: string, farbe: string): void {
  const { ctx, w } = f;
  const x = 40;
  const breite = w - 80;
  const y = mass.kopf + 60;
  rundeEcken(ctx, x, y, breite, 230, 16);
  ctx.fillStyle = mitAlpha(farbe, 0.1);
  ctx.fill();
  rahmen(ctx, x, y, breite, 230, 3, farbe);
  schreibe(ctx, titel, x + 36, y + 96, schrift(700, 50), farbe, 'left', breite - 72);
  schreibe(ctx, text, x + 36, y + 160, schrift(500, 34), farben.text, 'left', breite - 72);
}

function zeichneEintrag(
  f: Flaeche,
  farben: VrFarben,
  schrift: Schrift,
  eintrag: KonfliktEintrag,
  index: number,
  y: number,
  hoehe: number,
): void {
  const { ctx, w } = f;
  if (index % 2 === 1) {
    ctx.fillStyle = mitAlpha(farben.text, 0.03);
    ctx.fillRect(0, y, w, hoehe);
  }
  const hart = eintrag.konflikt.hart !== false;
  const form = hart ? dreieck : raute;
  const ton = hart ? farben.danger : farben.warning;
  form(ctx, 40, y + hoehe / 2 - 13, 26, ton);
  const { zeile, konflikt } = eintrag;
  schreibe(ctx, zeile.name, 100, y + 36, schrift(700, 34), farben.text, 'left', 540);
  schreibe(ctx, zeileUntertitel(zeile), 100, y + 68, schrift(500, 26), farben.textMuted, 'left', 540);
  schreibe(ctx, tagLabel(konflikt.datum), 690, y + 46, schrift(600, 34), farben.text, 'left', 300);
  schreibe(ctx, SLOT_LABEL[konflikt.slot as keyof typeof SLOT_LABEL] ?? konflikt.slot, 1030, y + 46, schrift(500, 30), farben.textMuted, 'left', 170);
  schreibe(ctx, konflikt.text, 1240, y + 46, schrift(500, 34), farben.text, 'left', w - 1280);
  ctx.fillStyle = farben.border;
  ctx.fillRect(0, y + hoehe - 1, w, 1);
}

export function zeichneInbox(f: Flaeche, farben: VrFarben, schrift: Schrift, stand: VrRoomStand): void {
  const { ctx, w, h } = f;
  flaecheHintergrund(f, farben);
  const mass: Mass = { kopf: INBOX.kopfBis * h, fuss: INBOX.fussVon * h };
  const eintraege = inboxListe(stand.board);
  const hart = eintraege.filter((e) => e.konflikt.hart !== false).length;
  schreibe(ctx, 'Konflikt-Inbox (D1)', 36, 96, schrift(700, 62), farben.text);
  schreibe(ctx, wocheLabel(stand.von, stand.bis), 36, 166, schrift(500, 40), farben.textMuted);
  if (stand.board) {
    const text = eintraege.length === 0 ? 'Keine Konflikte' : hart > 0 ? `${eintraege.length} Konflikte · ${hart} hart` : `${eintraege.length} Hinweise`;
    schreibe(ctx, text, w - 36, 132, schrift(700, 50), eintraege.length === 0 ? farben.success : hart > 0 ? farben.danger : farben.warning, 'right');
  }
  ctx.fillStyle = farben.borderStrong;
  ctx.fillRect(0, mass.kopf - 3, w, 3);

  if (stand.boardFehler) {
    hinweis(f, farben, schrift, mass, 'Fehler beim Laden der Konflikte', stand.boardFehler, farben.danger);
    return;
  }
  if (!stand.board) {
    hinweis(f, farben, schrift, mass, 'Lade Konflikte …', 'Die Inbox erscheint, sobald das Board geantwortet hat.', farben.textMuted);
    return;
  }
  if (eintraege.length === 0) {
    hinweis(f, farben, schrift, mass, 'Keine Konflikte in dieser Woche', 'Einsätze und Abwesenheiten überschneiden sich nicht.', farben.success);
    return;
  }
  const hoehe = (mass.fuss - mass.kopf) / INBOX_EINTRAEGE;
  eintraege.slice(0, INBOX_EINTRAEGE).forEach((eintrag, i) => zeichneEintrag(f, farben, schrift, eintrag, i, mass.kopf + i * hoehe, hoehe));
  schreibe(ctx, 'Eintrag antippen: öffnet die Zelle in der Schichtplanwand.', 36, mass.fuss + 44, schrift(500, 28), farben.textMuted);
  schreibe(ctx, `${Math.min(eintraege.length, INBOX_EINTRAEGE)} von ${eintraege.length} angezeigt`, w - 36, mass.fuss + 44, schrift(500, 28), farben.textMuted, 'right');
}
