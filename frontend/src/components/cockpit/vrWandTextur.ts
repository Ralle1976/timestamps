/**
 * Textur der Einsatz- und Schichtplanwand (S-VR-Planer): Ressourcen mit je vier
 * Schicht-Unterzeilen × Tage auf der gekrümmten Hauptfläche. Zeichnet nur bei
 * Datenänderung; die Anteile aus vrWallLayout sind zugleich die Trefferzonen.
 */
import type { AbwesenheitOut, EinsatzOut, ZeileOut } from '../../services/planungstafelService';
import { zeileUntertitel } from '../planungstafel/hauptRessource';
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
  schraffur,
  schreibe,
} from './vrCanvasBasis';
import { fokusTitel, konfliktEintraege, wandSeite, wandZeilen } from './vrBoardAuswahl';
import { istWochenende, tagLabel, tageZwischen, wocheLabel } from './vrKalender';
import type { VrRoomStand } from './vrRoomTypen';
import { SCHICHTEN_JE_ZEILE, SLOT_LABEL, SLOT_REIHENFOLGE, WAND, ZEILEN_JE_WAND } from './vrWallLayout';

export const WAND_TEX_BREITE = 2688;
export const WAND_TEX_HOEHE = 1280;

interface Mass {
  name: number;
  tag: number;
  schicht: number;
  zeile: number;
  kopf: number;
  fuss: number;
}

interface Rechteck {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Alles, was ein Zeichendurchlauf teilt: Fläche, Stil, Maße und die Schraffur-Muster. */
interface Pinsel {
  f: Flaeche;
  farben: VrFarben;
  schrift: Schrift;
  mass: Mass;
  warnung: CanvasPattern | null;
  grau: CanvasPattern | null;
}

export function zeichneWand(f: Flaeche, farben: VrFarben, schrift: Schrift, stand: VrRoomStand, heute: string): void {
  const { w, h } = f;
  flaecheHintergrund(f, farben);
  const tage = tageZwischen(stand.von, stand.bis);
  const schicht = ((WAND.fussVon - WAND.kopfBis) * h) / (ZEILEN_JE_WAND * SCHICHTEN_JE_ZEILE);
  const p: Pinsel = {
    f,
    farben,
    schrift,
    mass: {
      name: WAND.name * w,
      tag: ((1 - WAND.name) * w) / Math.max(1, tage.length),
      schicht,
      zeile: schicht * SCHICHTEN_JE_ZEILE,
      kopf: WAND.kopfBis * h,
      fuss: WAND.fussVon * h,
    },
    warnung: schraffur(f.ctx, mitAlpha(farben.warning, 0.4)),
    grau: schraffur(f.ctx, mitAlpha(farben.textMuted, 0.4)),
  };
  zeichneKopf(p, stand, tage, heute);

  if (stand.boardFehler) {
    zeichneHinweis(p, 'Fehler beim Laden der Planungstafel', stand.boardFehler, farben.danger);
    return;
  }
  if (!stand.board) {
    zeichneHinweis(p, 'Lade Planungstafel …', 'Die Wand erscheint, sobald das Board geantwortet hat.', farben.textMuted);
    return;
  }
  const alle = wandZeilen(stand.fokus, stand.board);
  const seite = wandSeite(alle, stand.zeilenSeite);
  if (seite.length === 0) {
    zeichneHinweis(p, 'Keine Zeilen für diesen Fokus', 'Andere Station antippen oder den Fokus aufheben.', farben.textMuted);
  }
  seite.forEach((zeile, r) => zeichneBlock(p, stand, zeile, r, tage));
  zeichneFuss(p, stand, alle.length);
}

function zeichneKopf(p: Pinsel, stand: VrRoomStand, tage: string[], heute: string): void {
  const { ctx, w } = p.f;
  const { farben, schrift, mass } = p;
  const konflikte = stand.board ? konfliktEintraege(stand.board).length : 0;
  schreibe(ctx, 'Einsatz- & Schichtplanwand', 36, 90, schrift(700, 62), farben.text);
  schreibe(ctx, fokusTitel(stand.fokus, stand.board) || 'Alle Ressourcen', w - 36, 90, schrift(600, 44), farben.accentText, 'right', w * 0.42);
  schreibe(ctx, wocheLabel(stand.von, stand.bis), 36, 158, schrift(600, 46), farben.text);

  const rechts = stand.umlegen
    ? 'Umlegen: Zielzelle anwählen'
    : konflikte > 0
      ? `▲ ${konflikte} ${konflikte === 1 ? 'Konflikt' : 'Konflikte'}`
      : stand.board ? 'Keine Konflikte' : '';
  schreibe(ctx, rechts, w - 36, 158, schrift(600, 42), stand.umlegen ? farben.accentText : konflikte > 0 ? farben.danger : farben.success, 'right');
  if (stand.nurKonflikte) schreibe(ctx, 'Filter: nur Konflikte', w - 36, 208, schrift(500, 30), farben.warning, 'right');

  ctx.fillStyle = farben.borderStrong;
  ctx.fillRect(0, mass.kopf - 3, w, 3);
  schreibe(ctx, 'Ressource', 36, mass.kopf - 26, schrift(600, 32), farben.textMuted);

  tage.forEach((tag, d) => {
    const x = mass.name + d * mass.tag;
    const istHeute = tag === heute;
    if (istHeute || istWochenende(tag)) {
      ctx.fillStyle = mitAlpha(farben.text, istHeute ? 0.07 : 0.03);
      ctx.fillRect(x, 226, mass.tag, mass.kopf - 226);
    }
    ctx.fillStyle = farben.border;
    ctx.fillRect(x - 1, 226, 2, mass.kopf - 226);
    const feiertag = stand.board?.feiertage?.[tag];
    schreibe(ctx, tagLabel(tag), x + 20, feiertag ? 272 : 292, schrift(700, 42), istHeute ? farben.accentText : farben.text);
    if (istHeute) schreibe(ctx, 'Heute', x + mass.tag - 20, 250, schrift(600, 26), farben.accentText, 'right');
    if (feiertag) schreibe(ctx, feiertag, x + 20, 314, schrift(500, 28), farben.warning, 'left', mass.tag - 40);
  });
}

function zeichneBlock(p: Pinsel, stand: VrRoomStand, zeile: ZeileOut, r: number, tage: string[]): void {
  const { ctx, w } = p.f;
  const { farben, schrift, mass } = p;
  const y = mass.kopf + r * mass.zeile;
  if (r % 2 === 1) {
    ctx.fillStyle = mitAlpha(farben.text, 0.03);
    ctx.fillRect(0, y, w, mass.zeile);
  }
  ctx.fillStyle = farben.borderStrong;
  ctx.fillRect(0, y, w, 3);
  ctx.fillRect(mass.name - 2, y, 2, mass.zeile);

  schreibe(ctx, zeile.name, 28, y + 42, schrift(700, 36), farben.text, 'left', mass.name - 60);
  const stunden = zeile.plan_stunden !== undefined && zeile.soll_stunden !== undefined
    ? ` · ${zeile.plan_stunden.toFixed(1)} / ${zeile.soll_stunden.toFixed(0)} h`
    : '';
  schreibe(ctx, zeileUntertitel(zeile) + stunden, 28, y + 74, schrift(500, 25), farben.textMuted, 'left', mass.name - 60);
  if (zeile.konflikte.length > 0) {
    dreieck(ctx, 28, y + 90, 18, farben.danger);
    const n = zeile.konflikte.length;
    schreibe(ctx, `${n} ${n === 1 ? 'Konflikt' : 'Konflikte'}`, 56, y + 108, schrift(600, 25), farben.danger, 'left', mass.name - 90);
  }

  SLOT_REIHENFOLGE.forEach((slot, s) => {
    const y2 = y + s * mass.schicht;
    if (s > 0) {
      ctx.fillStyle = mitAlpha(farben.borderStrong, 0.35);
      ctx.fillRect(mass.name, y2, w - mass.name, 1);
    }
    schreibe(ctx, SLOT_LABEL[slot], mass.name - 16, y2 + 26, schrift(600, 23), farben.textMuted, 'right');
  });

  tage.forEach((tag, d) => {
    const x = mass.name + d * mass.tag;
    SLOT_REIHENFOLGE.forEach((slot, s) => zeichneZelle(p, stand, zeile, tag, slot, x, y + s * mass.schicht));
  });
}

function zeichneZelle(p: Pinsel, stand: VrRoomStand, zeile: ZeileOut, tag: string, slot: (typeof SLOT_REIHENFOLGE)[number], x: number, y: number): void {
  const { ctx } = p.f;
  const { farben } = p;
  const z: Rechteck = { x: x + 4, y: y + 3, w: p.mass.tag - 8, h: p.mass.schicht - 6 };
  rundeEcken(ctx, z.x, z.y, z.w, z.h, 7);
  ctx.fillStyle = farben.canvas;
  ctx.fill();

  const abwesenheit = zeile.abwesenheiten.find((a) => a.von_datum <= tag && tag <= a.bis_datum);
  const einsatz = zeile.einsaetze.find((e) => e.datum === tag && e.slot === slot);
  const konflikt = zeile.konflikte.find((k) => k.datum === tag && k.slot === slot);
  const a = stand.auswahl;
  const ausgewaehlt = !!a && a.zeileId === zeile.zeile_id && a.datum === tag && a.slot === slot;
  const quelle = stand.umlegen !== null && einsatz?.id === stand.umlegen;

  if (abwesenheit) zeichneAbwesenheit(p, abwesenheit, z, slot === 'tag');
  if (einsatz) zeichneEinsatz(p, einsatz, z, !konflikt);

  if (konflikt) {
    const hart = konflikt.hart !== false;
    const farbe = hart ? farben.danger : farben.warning;
    if (!ausgewaehlt) rahmen(ctx, z.x, z.y, z.w, z.h, 3, farbe);
    (hart ? dreieck : raute)(ctx, z.x + z.w - 30, z.y + 6, 18, farbe);
  }
  if (ausgewaehlt) {
    rundeEcken(ctx, z.x, z.y, z.w, z.h, 7);
    ctx.fillStyle = mitAlpha(farben.accent, 0.16);
    ctx.fill();
    rahmen(ctx, z.x, z.y, z.w, z.h, 4, farben.accent);
  } else if (quelle) {
    rundeEcken(ctx, z.x, z.y, z.w, z.h, 7);
    ctx.fillStyle = mitAlpha(farben.accent, 0.26);
    ctx.fill();
    rahmen(ctx, z.x, z.y, z.w, z.h, 4, farben.accent, [12, 8]);
  }
}

function zeichneEinsatz(p: Pinsel, e: EinsatzOut, z: Rechteck, mitZeit: boolean): void {
  const { ctx } = p.f;
  const { farben, schrift } = p;
  rundeEcken(ctx, z.x + 3, z.y + 3, z.w - 6, z.h - 6, 5);
  ctx.fillStyle = mitAlpha(farben.text, 0.11);
  ctx.fill();
  ctx.fillStyle = e.status === 'bestaetigt' ? farben.accent : e.status === 'abgesagt' ? farben.danger : farben.borderStrong;
  ctx.fillRect(z.x + 3, z.y + 3, 6, z.h - 6);
  schreibe(ctx, e.auftrag_name ?? 'Ohne Auftrag', z.x + 20, z.y + 24, schrift(e.status === 'abgesagt' ? 500 : 700, 26), e.status === 'abgesagt' ? farben.textMuted : farben.text, 'left', z.w - 130);
  const info = e.status === 'abgesagt'
    ? 'abgesagt'
    : e.start_zeit && e.end_zeit ? `${e.start_zeit}–${e.end_zeit}` : e.maschine_name ?? '';
  if (info && mitZeit) schreibe(ctx, info, z.x + z.w - 14, z.y + 24, schrift(500, 21), farben.textMuted, 'right', 100);
}

function zeichneAbwesenheit(p: Pinsel, a: AbwesenheitOut, z: Rechteck, mitLabel: boolean): void {
  const { ctx } = p.f;
  const { farben, schrift } = p;
  const beantragt = a.genehmigt === false;
  const ton = beantragt ? farben.textMuted : farben.warning;
  const muster = beantragt ? p.grau : p.warnung;
  ctx.save();
  rundeEcken(ctx, z.x, z.y, z.w, z.h, 7);
  ctx.clip();
  ctx.fillStyle = mitAlpha(ton, 0.1);
  ctx.fillRect(z.x, z.y, z.w, z.h);
  if (muster) {
    ctx.fillStyle = muster;
    ctx.fillRect(z.x, z.y, z.w, z.h);
  }
  ctx.restore();
  if (mitLabel) schreibe(ctx, `${a.typ_label}${beantragt ? ' (beantragt)' : ''}`, z.x + 14, z.y + 24, schrift(600, 24), farben.text, 'left', z.w - 28);
}

function zeichneHinweis(p: Pinsel, titel: string, text: string, farbe: string): void {
  const { ctx, w } = p.f;
  const { farben, schrift, mass } = p;
  const x = mass.name + 40;
  const breite = w - mass.name - 80;
  rundeEcken(ctx, x, mass.kopf + 60, breite, 210, 16);
  ctx.fillStyle = mitAlpha(farbe, 0.1);
  ctx.fill();
  rahmen(ctx, x, mass.kopf + 60, breite, 210, 3, farbe);
  schreibe(ctx, titel, x + 36, mass.kopf + 142, schrift(700, 46), farbe, 'left', breite - 72);
  schreibe(ctx, text, x + 36, mass.kopf + 200, schrift(500, 32), farben.text, 'left', breite - 72);
}

function zeichneFuss(p: Pinsel, stand: VrRoomStand, gesamt: number): void {
  const { ctx, w } = p.f;
  const { farben, schrift, mass } = p;
  const y = mass.fuss + 44;
  ctx.fillStyle = farben.borderStrong;
  ctx.fillRect(0, mass.fuss, w, 3);
  let x = 36;
  const label = (text: string, farbe = farben.textMuted, gewicht = 500) => {
    ctx.font = schrift(gewicht, 27);
    const breite = ctx.measureText(text).width;
    schreibe(ctx, text, x, y, schrift(gewicht, 27), farbe);
    x += breite + 40;
  };
  dreieck(ctx, x, y - 21, 18, farben.danger);
  label('Konflikt (hart)');
  raute(ctx, x, y - 21, 18, farben.warning);
  label('Hinweis (weich)');
  if (p.warnung) {
    ctx.fillStyle = p.warnung;
    ctx.fillRect(x, y - 21, 28, 21);
    ctx.strokeStyle = farben.borderStrong;
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y - 21, 28, 21);
  }
  label('Abwesenheit');
  label('✓ bestätigt', farben.accent, 700);
  label(`Schichten je Zeile: ${SLOT_REIHENFOLGE.map((s) => SLOT_LABEL[s]).join(' · ')}`);

  const seiten = Math.max(1, Math.ceil(gesamt / ZEILEN_JE_WAND));
  const von = stand.zeilenSeite * ZEILEN_JE_WAND + 1;
  const bis = Math.min(gesamt, (stand.zeilenSeite + 1) * ZEILEN_JE_WAND);
  const zeile = gesamt === 0 ? 'Keine Zeilen' : `Zeilen ${von}–${bis} von ${gesamt} · Seite ${stand.zeilenSeite + 1}/${seiten}`;
  schreibe(ctx, `${stand.ladet ? 'lädt … · ' : ''}${zeile}`, w - 36, y, schrift(500, 27), farben.textMuted, 'right');
}
