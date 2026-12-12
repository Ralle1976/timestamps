/**
 * Farbthemen + Farbmodi der Planungstafel (MS 10).
 * Barrierefreiheit: Farbe traegt nie allein Information — jede Zelle
 * bekommt Symbol (Icon-Zeichen) UND Text (Label/Kuerzel/Stundenzahl).
 * Themen: hell, dunkel, kontrast (hoher Kontrast fuer Aushang/Sehschwaeche).
 */
import type { BoardResponse, EinsatzOut, ZeileOut } from '../../services/planungstafelService';

export type Thema = 'hell' | 'dunkel' | 'kontrast';
export type Farbmodus = 'status' | 'auftrag' | 'qualifikation' | 'auslastung';
export type Zoom = 'stunde' | 'tag' | 'woche' | 'zweiwochen' | 'vierwochen' | 'monat' | 'quartal';
export type Zeilenhoehe = 'kompakt' | 'komfort';

/** Stunde zeigt einen Kalendertag als 24 Stundenspalten (BoardGrid). */
export const ZOOM_TAGE: Record<Zoom, number> = {
  stunde: 1, tag: 1, woche: 7, zweiwochen: 14, vierwochen: 28, monat: 31, quartal: 90,
};

export const SLOT_LABEL: Record<string, string> = {
  tag: 'Tag', frueh: 'Früh', spaet: 'Spät', nacht: 'Nacht',
};

/** Themenrahmen: Tabellen-/Textfarben je Thema. */
export const THEMEN: Record<Thema, {
  seite: string; tabelle: string; kopf: string; zeileKopf: string;
  abwesend: string; konflikt: string; badge: string;
}> = {
  hell: {
    seite: 'bg-surface text-ink',
    tabelle: 'border-ink-border',
    kopf: 'bg-surface-sunken text-ink',
    zeileKopf: 'bg-surface text-ink',
    abwesend: 'bg-surface-sunken text-ink',
    konflikt: 'ring-2 ring-inset ring-danger-600',
    badge: 'bg-surface/90 text-ink border border-ink-strong',
  },
  dunkel: {
    seite: 'bg-[#14161A] text-[#ECEBE6]',
    tabelle: 'border-[#2E333A]',
    kopf: 'bg-[#1B1E23] text-[#ECEBE6]',
    zeileKopf: 'bg-[#1B1E23] text-[#ECEBE6]',
    abwesend: 'bg-[#101216] text-[#A8A69E]',
    konflikt: 'ring-2 ring-[#FCA5A5]',
    badge: 'bg-[#1B1E23]/90 text-[#ECEBE6] border border-[#6B7484]',
  },
  kontrast: {
    seite: 'bg-black text-white',
    tabelle: 'border-white',
    kopf: 'bg-black text-white',
    zeileKopf: 'bg-black text-white',
    abwesend: 'bg-neutral-800 text-white',
    konflikt: 'ring-4 ring-yellow-300',
    badge: 'bg-black text-white border-2 border-white',
  },
};

/** Deterministische Farb-Palette (keine Zufallsfarben — stabile Farbe je Entitaet). */
const PALETTE_HARM = [
  'bg-sky-700', 'bg-emerald-700', 'bg-amber-600', 'bg-violet-700',
  'bg-rose-700', 'bg-teal-700', 'bg-orange-700', 'bg-indigo-700',
];

const STATUS_FARBE: Record<string, string> = {
  geplant: 'bg-sky-700',
  bestaetigt: 'bg-emerald-700',
  abgesagt: 'bg-slate-500',
};

function hashStr(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h;
}

function farbeFuer(key: string | null): string {
  if (!key) return 'bg-slate-500';
  const idx = hashStr(key) % PALETTE_HARM.length;
  return PALETTE_HARM[idx];
}

function kuerzel(name: string | null, nummer?: string | null): string {
  if (nummer) return nummer;
  if (!name) return '—';
  return name.split(/\s+/).map((w) => w[0]).join('').slice(0, 3).toUpperCase() || '—';
}

export interface ZellKontext {
  einsatz: EinsatzOut | null;
  zeile: ZeileOut;
  optionen: BoardResponse['optionen'];
  modus: Farbmodus;
  stunden?: number;
}

/**
 * Zell-Darstellung je Farbmodus: Hintergrundfarbe + PFLICHT-Badge mit
 * Symbol + Text. Farbe ist Hinweis, Text ist Quelle.
 */
export function zellInhalt(ctx: ZellKontext): {
  bg: string; symbol: string; text: string;
} {
  const { einsatz, zeile, modus } = ctx;
  if (!einsatz) return { bg: '', symbol: '', text: '' };

  switch (modus) {
    case 'status': {
      const bg = STATUS_FARBE[einsatz.status] ?? 'bg-slate-500';
      const symbol = einsatz.status === 'bestaetigt' ? '✓' : einsatz.status === 'abgesagt' ? '✕' : '•';
      return { bg, symbol, text: `${SLOT_LABEL[einsatz.slot] ?? einsatz.slot}` };
    }
    case 'auftrag': {
      return {
        bg: farbeFuer(einsatz.auftrag_id),
        symbol: '▣',
        text: kuerzel(einsatz.auftrag_name),
      };
    }
    case 'qualifikation': {
      const bg = farbeFuer(zeile.qualifikation_id);
      return { bg, symbol: '⚙', text: zeile.qualifikation_name ?? 'Ohne' };
    }
    case 'auslastung': {
      const h = ctx.stunden ?? 0;
      const bg = h === 0 ? 'bg-slate-400' : h <= 8 ? 'bg-emerald-700' : h <= 10 ? 'bg-amber-600' : 'bg-rose-700';
      return { bg, symbol: h === 0 ? '—' : '⏱', text: `${h}h` };
    }
  }
}

/** Abwesenheits-Zelle (Planer-Sicht: Typ-Code + Label fuer barrierefreie Darstellung). */
export function abwInhalt(zeile: ZeileOut, datum: string): { code: string; typ: string } | null {
  const a = zeile.abwesenheiten.find(
    (ab) => ab.von_datum <= datum && datum <= ab.bis_datum,
  );
  return a ? { code: a.typ, typ: a.typ_label } : null;
}

/** Zeilenhoehe-Layout. */
export const ZEILENHOEHE_CLASS: Record<Zeilenhoehe, string> = {
  kompakt: 'h-10 text-xs',
  komfort: 'h-16 text-sm',
};
