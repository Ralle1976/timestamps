/**
 * Textur der vier Info-Panels (S-VR-Planer): Auswertung, Audit, Integrationen und Hilfe
 * als Karten und Tabellen aus den Live-Daten. API-Schlüssel erscheinen nur als Präfix
 * und Metadaten — der Schlüssel selbst wird nie geladen.
 */
import { LEGAL_COMPASS_ENTRIES, type LegalStatus } from '../../data/legalCompassContent';
import {
  type Flaeche,
  type Schrift,
  type VrFarben,
  flaecheHintergrund,
  mitAlpha,
  rundeEcken,
  schreibe,
} from './vrCanvasBasis';
import type { VrPanelId } from './vrPanels';
import type { VrRoomStand } from './vrRoomTypen';

export const INFO_TEX_BREITE = 2688;
export const INFO_TEX_HOEHE = 1280;
export type InfoPanelId = Extract<VrPanelId, 'auswertung' | 'audit' | 'integrationen' | 'hilfe'>;

export type InfoTon = 'normal' | 'akzent' | 'ok' | 'warnung' | 'gefahr';

export interface InfoKarte {
  label: string;
  wert: string;
  zusatz?: string;
  ton?: InfoTon;
}

export interface InfoZeile {
  zellen: string[];
  ton?: InfoTon;
}

export interface InfoSpalte {
  titel: string;
  anteil: number;
}

export interface InfoSeite {
  titel: string;
  untertitel: string;
  karten: InfoKarte[];
  spalten: InfoSpalte[];
  zeilen: InfoZeile[];
  fuss: string;
}

const anzahl = (n: number | undefined): string => (n === undefined ? '–' : String(n));
const stunden = (n: number | undefined): string => (n === undefined ? '–' : `${n.toFixed(1)} h`);
const tage = (n: number | undefined): string => (n === undefined ? '–' : `${n.toFixed(1)} Tage`);

function zeitLabel(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const z = (n: number): string => String(n).padStart(2, '0');
  return `${z(d.getDate())}.${z(d.getMonth() + 1)}.${d.getFullYear()} ${z(d.getHours())}:${z(d.getMinutes())}`;
}

/** Unter Karten ist weniger Platz für Tabellen. */
const zeilenLimit = (seite: InfoSeite): number => (seite.karten.length > 0 ? 10 : 14);

function auswertungSeite(stand: VrRoomStand): InfoSeite {
  // Teil-Antworten (z. B. die Fehlerseite eines Proxies als JSON) dürfen die Wand nicht reißen.
  const k = stand.kpi;
  const ma = k?.monatsabschluss;
  const exp = k?.export;
  const url = k?.urlaub;
  const offeneSchichten = k?.heute?.offene_schichten;
  return {
    titel: 'Auswertung & DATEV',
    untertitel: 'Monatsabschluss, Export und Zeitkonten — live aus der Schaltzentrale',
    karten: [
      { label: 'Monatsabschluss', wert: ma ? `${ma.abgeschlossen} / ${ma.gesamt}` : '–', zusatz: ma ? `Stufe ${ma.stufe_nummer}: ${ma.stufe}` : undefined, ton: 'akzent' },
      {
        label: 'DATEV-Export',
        wert: k ? (exp?.gesperrt ? 'gesperrt' : 'offen') : '–',
        zusatz: k ? (exp?.letzter_lauf ? `Letzter Lauf ${zeitLabel(exp.letzter_lauf)}` : 'Noch kein Lauf') : undefined,
        ton: exp?.gesperrt ? 'gefahr' : 'ok',
      },
      { label: 'Überstunden', wert: stunden(k?.ueberstunden_stunden) },
      { label: 'Resturlaub', wert: tage(url?.resturlaub_tage) },
      { label: 'Offene Urlaubsanträge', wert: tage(url?.offene_antraege_tage), ton: 'warnung' },
      { label: 'Offene Schichten heute', wert: anzahl(offeneSchichten), ton: offeneSchichten ? 'warnung' : 'ok' },
    ],
    spalten: [],
    zeilen: [],
    fuss: stand.kpiFehler ?? 'Details und Export in der 2D-Ansicht: „In 2D öffnen“.',
  };
}

function auditSeite(stand: VrRoomStand): InfoSeite {
  const k = stand.kpi;
  const integritaet = k?.audit?.integritaet_prozent;
  const warnung = (n: number | undefined): InfoTon => (n ? 'warnung' : 'ok');
  const gesperrt = k?.export?.gesperrt;
  return {
    titel: 'GoBD-Audit',
    untertitel: 'Hash-Chain, Korrekturen und offene Posten',
    karten: [
      { label: 'Hash-Chain-Integrität', wert: integritaet === undefined ? '–' : `${integritaet.toFixed(1)} %`, ton: integritaet !== undefined && integritaet < 100 ? 'gefahr' : 'ok' },
      { label: 'Audit-Einträge', wert: anzahl(k?.audit?.eintraege) },
      { label: 'Hinweise offen', wert: anzahl(k?.hinweise?.offen), ton: warnung(k?.hinweise?.offen) },
      { label: 'Korrekturen offen', wert: anzahl(k?.korrekturen?.offen), ton: warnung(k?.korrekturen?.offen) },
      { label: 'Korrekturen in Rückfrage', wert: anzahl(k?.korrekturen?.rueckfrage) },
      { label: 'Export-Sperre', wert: k ? (gesperrt ? 'gesperrt' : 'nicht gesperrt') : '–', ton: gesperrt ? 'gefahr' : 'ok' },
    ],
    spalten: [{ titel: 'Nicht berechenbare Kennzahl', anteil: 1 }],
    zeilen: (k?.fehler ?? []).map((name) => ({ zellen: [name], ton: 'gefahr' })),
    fuss: 'Prüfbericht und Verfahrensdoku in der 2D-Ansicht: „In 2D öffnen“.',
  };
}

const SCOPE_LABEL: Record<string, string> = { read: 'Lesen', read_write: 'Lesen & Schreiben', admin: 'Admin' };

function integrationenSeite(stand: VrRoomStand): InfoSeite {
  const keys = stand.apiKeys;
  const zeilen: InfoZeile[] = keys.map((k) => ({
    zellen: [
      k.name,
      SCOPE_LABEL[k.scope] ?? k.scope,
      `${k.prefix}…`,
      k.letzte_nutzung_am ? zeitLabel(k.letzte_nutzung_am) : 'noch nie',
      k.gueltig_bis ? zeitLabel(k.gueltig_bis).slice(0, 10) : 'unbegrenzt',
      k.is_active ? 'aktiv' : 'deaktiviert',
    ],
    ton: k.is_active ? 'ok' : 'normal',
  }));
  const seite: InfoSeite = {
    titel: 'API & Integrationen',
    untertitel: 'API-Schlüssel des Mandanten — nur Präfix und Metadaten, nie der Schlüssel',
    karten: [
      { label: 'Schlüssel gesamt', wert: String(keys.length) },
      { label: 'davon aktiv', wert: String(keys.filter((k) => k.is_active).length), ton: 'akzent' },
      { label: 'davon Admin', wert: String(keys.filter((k) => k.scope === 'admin').length) },
    ],
    spalten: [
      { titel: 'Name', anteil: 0.22 },
      { titel: 'Scope', anteil: 0.16 },
      { titel: 'Präfix', anteil: 0.14 },
      { titel: 'Zuletzt genutzt', anteil: 0.2 },
      { titel: 'Gültig bis', anteil: 0.14 },
      { titel: 'Status', anteil: 0.14 },
    ],
    zeilen,
    fuss: '',
  };
  const weitere = zeilen.length - zeilenLimit(seite);
  seite.fuss = stand.apiKeysFehler
    ?? (weitere > 0 ? `${weitere} weitere in der 2D-Ansicht.` : 'Neue Schlüssel entstehen in der 2D-Ansicht — dort wird der Schlüssel genau einmal angezeigt.');
  return seite;
}

const STATUS_TON: Record<LegalStatus, InfoTon> = { validiert: 'ok', im_ausbau: 'warnung', offen: 'normal' };

function hilfeSeite(): InfoSeite {
  return {
    titel: 'Hilfe & Rechtskompass',
    untertitel: 'Bedienung im Raum und die Rechtsfragen der Zeiterfassung',
    karten: [
      { label: 'Desktop', wert: 'Klick', zusatz: 'Ziehen dreht den Blick', ton: 'akzent' },
      { label: 'Controller', wert: 'Laser + Trigger', zusatz: 'Laser auf die Fläche, Trigger drücken' },
      { label: 'Touch', wert: 'Tippen', zusatz: 'Wischen dreht den Blick' },
    ],
    spalten: [{ titel: 'Thema', anteil: 0.5 }, { titel: 'Norm', anteil: 0.28 }, { titel: 'Status', anteil: 0.22 }],
    zeilen: LEGAL_COMPASS_ENTRIES.map((e) => ({ zellen: [e.titel, e.norm, e.statusLabel], ton: STATUS_TON[e.status] })),
    fuss: 'Panels wechseln im Raum, ohne die VR-Session zu beenden. Nur „VR verlassen“ und „In 2D öffnen“ beenden sie.',
  };
}

/** Inhalt eines Info-Panels — rein logisch, damit Tests ihn ohne Canvas prüfen können. */
export function infoSeite(panel: InfoPanelId, stand: VrRoomStand): InfoSeite {
  switch (panel) {
    case 'auswertung':
      return auswertungSeite(stand);
    case 'audit':
      return auditSeite(stand);
    case 'integrationen':
      return integrationenSeite(stand);
    default:
      return hilfeSeite();
  }
}

const TON: Record<InfoTon, (farben: VrFarben) => string> = {
  normal: (f) => f.text,
  akzent: (f) => f.accentText,
  ok: (f) => f.success,
  warnung: (f) => f.warning,
  gefahr: (f) => f.danger,
};

export function zeichneInfo(f: Flaeche, farben: VrFarben, schrift: Schrift, panel: InfoPanelId, stand: VrRoomStand): void {
  const { ctx, w, h } = f;
  const seite = infoSeite(panel, stand);
  flaecheHintergrund(f, farben);
  schreibe(ctx, seite.titel, 36, 96, schrift(700, 62), farben.text);
  schreibe(ctx, seite.untertitel, 36, 156, schrift(500, 36), farben.textMuted, 'left', w - 72);
  ctx.fillStyle = farben.borderStrong;
  ctx.fillRect(0, 194, w, 3);

  let y = 230;
  if (seite.karten.length > 0) {
    const reihen = Math.ceil(seite.karten.length / 3);
    const breite = (w - 72 - 48) / 3;
    const hoehe = seite.zeilen.length > 0 ? 210 : Math.min(440, (h - 110 - y) / reihen - 24);
    seite.karten.forEach((karte, i) => {
      const x = 36 + (i % 3) * (breite + 24);
      const oben = y + Math.floor(i / 3) * (hoehe + 24);
      rundeEcken(ctx, x, oben, breite, hoehe, 18);
      ctx.fillStyle = farben.sunken;
      ctx.fill();
      const ton = TON[karte.ton ?? 'normal'](farben);
      ctx.fillStyle = ton;
      ctx.fillRect(x, oben + 18, 8, hoehe - 36);
      schreibe(ctx, karte.label, x + 40, oben + 64, schrift(600, 32), farben.textMuted, 'left', breite - 80);
      schreibe(ctx, karte.wert, x + 40, oben + 134, schrift(700, 60), karte.ton ? ton : farben.text, 'left', breite - 80);
      if (karte.zusatz) schreibe(ctx, karte.zusatz, x + 40, oben + 178, schrift(500, 28), farben.textMuted, 'left', breite - 80);
    });
    y += reihen * (hoehe + 24);
  }

  if (seite.spalten.length > 0) {
    const x0 = 36;
    const breite = w - 72;
    const kanten: number[] = [];
    seite.spalten.forEach((s, i) => kanten.push((kanten[i - 1] ?? x0) + breite * s.anteil));
    const zelle = (text: string, i: number, yPos: number, font: string, ton: string): void => {
      const x = kanten[i - 1] ?? x0;
      schreibe(ctx, text, x + 24, yPos, font, ton, 'left', kanten[i] - x - 48);
    };
    seite.spalten.forEach((s, i) => zelle(s.titel, i, y + 36, schrift(600, 28), farben.textMuted));
    y += 54;
    ctx.fillStyle = farben.borderStrong;
    ctx.fillRect(x0, y, breite, 2);
    seite.zeilen.slice(0, zeilenLimit(seite)).forEach((zeile, r) => {
      const unten = y + r * 66;
      if (r % 2 === 1) {
        ctx.fillStyle = mitAlpha(farben.text, 0.03);
        ctx.fillRect(x0, unten, breite, 66);
      }
      if (zeile.ton) {
        ctx.fillStyle = TON[zeile.ton](farben);
        ctx.fillRect(x0, unten + 12, 6, 42);
      }
      zeile.zellen.forEach((text, i) => zelle(text, i, unten + 44, schrift(500, 30), farben.text));
    });
  }
  schreibe(ctx, seite.fuss, 36, h - 40, schrift(500, 30), farben.textMuted, 'left', w - 72);
}
