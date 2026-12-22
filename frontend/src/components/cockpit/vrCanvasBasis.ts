/**
 * Zeichen-Helfer der VR-Leitstand-Texturen: Tenant-Farben und Schrift aus den
 * Token der 3D-Bühne, Textur-Anlage und kurze Form-Helfer für Canvas 2D.
 */
import * as THREE from 'three';

export interface VrFarben {
  canvas: string;
  surface: string;
  sunken: string;
  border: string;
  borderStrong: string;
  text: string;
  textMuted: string;
  accent: string;
  accentText: string;
  success: string;
  warning: string;
  danger: string;
  info: string;
}

/** Defaults = dunkle Token der 3D-Bühne, falls ein Tenant-Wert fehlt. */
const STANDARD: VrFarben = {
  canvas: '#111513',
  surface: '#171D1A',
  sunken: '#0B0E0D',
  border: '#27352F',
  borderStrong: '#637A70',
  text: '#EBF0EE',
  textMuted: '#9FB0A8',
  accent: '#2EC492',
  accentText: '#43CA9D',
  success: '#86EFAC',
  warning: '#FCD34D',
  danger: '#FCA5A5',
  info: '#93C5FD',
};

export interface VrStil {
  farben: VrFarben;
  schrift: string;
}

/** Liest die Tenant-Token der Bühne (von VrStage inline gesetzt) und die Schrift der Seite. */
export function vrStilLesen(host: HTMLElement | null): VrStil {
  const stil = host ? getComputedStyle(host) : null;
  const token = (name: string, standard: string) => stil?.getPropertyValue(`--zr-${name}`).trim() || standard;
  return {
    farben: {
      canvas: token('canvas', STANDARD.canvas),
      surface: token('surface', STANDARD.surface),
      sunken: token('surface-sunken', STANDARD.sunken),
      border: token('border', STANDARD.border),
      borderStrong: token('border-strong', STANDARD.borderStrong),
      text: token('text', STANDARD.text),
      textMuted: token('text-muted', STANDARD.textMuted),
      accent: token('accent', STANDARD.accent),
      accentText: token('accent-text', STANDARD.accentText),
      success: token('success', STANDARD.success),
      warning: token('warning', STANDARD.warning),
      danger: token('danger', STANDARD.danger),
      info: token('info', STANDARD.info),
    },
    schrift: stil?.fontFamily || 'system-ui, sans-serif',
  };
}

export type Schrift = (gewicht: number, groesse: number) => string;

export function schriftArt(stil: VrStil): Schrift {
  return (gewicht, groesse) => `${gewicht} ${groesse}px ${stil.schrift}`;
}

export interface Flaeche {
  canvas: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  w: number;
  h: number;
}

/** Ein Canvas fester Größe; ein übergebenes Canvas wird wiederverwendet statt neu angelegt. */
export function flaeche(breite: number, hoehe: number, canvas: HTMLCanvasElement = document.createElement('canvas')): Flaeche {
  if (canvas.width !== breite) canvas.width = breite;
  if (canvas.height !== hoehe) canvas.height = hoehe;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas 2D ist nicht verfügbar');
  return { canvas, ctx, w: breite, h: hoehe };
}

/** Legt die Textur einmal an; nach dem Neuzeichnen genügt `needsUpdate`. */
export function textur(f: Flaeche, anisotropie: number): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(f.canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = anisotropie;
  return tex;
}

/** Schiefer-Grund mit einem ruhigen Glas-Schimmer oben links und feinem Rand. */
export function flaecheHintergrund(f: Flaeche, farben: VrFarben): void {
  const { ctx, w, h } = f;
  ctx.fillStyle = farben.surface;
  ctx.fillRect(0, 0, w, h);
  const schimmer = ctx.createLinearGradient(0, 0, w * 0.6, h);
  schimmer.addColorStop(0, mitAlpha(farben.text, 0.07));
  schimmer.addColorStop(0.55, mitAlpha(farben.text, 0));
  ctx.fillStyle = schimmer;
  ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = farben.border;
  ctx.lineWidth = 6;
  ctx.strokeRect(3, 3, w - 6, h - 6);
}

export function rundeEcken(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const e = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + e, y);
  ctx.arcTo(x + w, y, x + w, y + h, e);
  ctx.arcTo(x + w, y + h, x, y + h, e);
  ctx.arcTo(x, y + h, x, y, e);
  ctx.arcTo(x, y, x + w, y, e);
  ctx.closePath();
}

export function rahmen(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  staerke: number,
  farbe: string,
  strich?: number[],
): void {
  rundeEcken(ctx, x + staerke / 2, y + staerke / 2, w - staerke, h - staerke, 8);
  ctx.strokeStyle = farbe;
  ctx.lineWidth = staerke;
  ctx.setLineDash(strich ?? []);
  ctx.stroke();
  ctx.setLineDash([]);
}

/** Kürzt mit „…", wenn der Text breiter als `max` ist; `ctx.font` muss vorher gesetzt sein. */
export function kuerze(ctx: CanvasRenderingContext2D, inhalt: string, max: number): string {
  if (ctx.measureText(inhalt).width <= max) return inhalt;
  let text = inhalt;
  while (text.length > 1 && ctx.measureText(`${text}…`).width > max) text = text.slice(0, -1);
  return text.length <= 1 ? inhalt.trim() : `${text.trimEnd()}…`;
}

export function schreibe(
  ctx: CanvasRenderingContext2D,
  inhalt: string,
  x: number,
  y: number,
  font: string,
  farbe: string,
  align: CanvasTextAlign = 'left',
  max?: number,
): void {
  ctx.font = font;
  ctx.fillStyle = farbe;
  ctx.textAlign = align;
  ctx.textBaseline = 'alphabetic';
  ctx.fillText(max === undefined ? inhalt : kuerze(ctx, inhalt, max), x, y);
}

/** Halbtransparente Variante einer Hex-Farbe; andere Formate kommen unverändert zurück. */
export function mitAlpha(farbe: string, alpha: number): string {
  const m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(farbe);
  if (!m) return farbe;
  const hex = m[1].length === 3 ? [...m[1]].map((c) => c + c).join('') : m[1];
  const n = Number.parseInt(hex, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}

/** Status-Formen: hart = Dreieck, Hinweis = Raute — auch ohne Farbe unterscheidbar. */
export function dreieck(ctx: CanvasRenderingContext2D, x: number, y: number, groesse: number, farbe: string): void {
  ctx.fillStyle = farbe;
  ctx.beginPath();
  ctx.moveTo(x + groesse / 2, y);
  ctx.lineTo(x + groesse, y + groesse);
  ctx.lineTo(x, y + groesse);
  ctx.closePath();
  ctx.fill();
}

export function raute(ctx: CanvasRenderingContext2D, x: number, y: number, groesse: number, farbe: string): void {
  ctx.fillStyle = farbe;
  ctx.beginPath();
  ctx.moveTo(x + groesse / 2, y);
  ctx.lineTo(x + groesse, y + groesse / 2);
  ctx.lineTo(x + groesse / 2, y + groesse);
  ctx.lineTo(x, y + groesse / 2);
  ctx.closePath();
  ctx.fill();
}

/** Schrittschalter-Zeiger, gezeichnet statt Font-abhängiger ◂ ▸-Zeichen. */
export function pfeil(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  breite: number,
  hoehe: number,
  richtung: -1 | 1,
  farbe: string,
): void {
  const spitze = richtung === 1 ? x + breite : x;
  const basis = richtung === 1 ? x : x + breite;
  ctx.fillStyle = farbe;
  ctx.beginPath();
  ctx.moveTo(spitze, y + hoehe / 2);
  ctx.lineTo(basis, y);
  ctx.lineTo(basis, y + hoehe);
  ctx.closePath();
  ctx.fill();
}

/** Diagonale Schraffur als Muster (z. B. Abwesenheit) — einmal je Aufruf angelegt. */
export function schraffur(ctx: CanvasRenderingContext2D, farbe: string, abstand = 14): CanvasPattern | null {
  const muster = document.createElement('canvas');
  muster.width = abstand;
  muster.height = abstand;
  const m = muster.getContext('2d');
  if (!m) return null;
  m.strokeStyle = farbe;
  m.lineWidth = 3;
  m.beginPath();
  m.moveTo(-abstand / 2, abstand / 2);
  m.lineTo(abstand / 2, -abstand / 2);
  m.moveTo(0, abstand);
  m.lineTo(abstand, 0);
  m.moveTo(abstand / 2, abstand * 1.5);
  m.lineTo(abstand * 1.5, abstand / 2);
  m.stroke();
  return ctx.createPattern(muster, 'repeat');
}
