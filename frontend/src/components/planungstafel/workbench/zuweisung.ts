/**
 * Zustand der Zuweisung (Planer 2.0): nichts wird vor "Bestaetigen"
 * gespeichert. Gewaehlt sind Zellen (Spur × Tag) — was angemalt ist, wird
 * geplant. Der Zeitraum der Aktionsleiste umschließt die Auswahl und gilt
 * fuer neu hinzugenommene Spuren.
 */
import type { EinsatzOut, Slot } from '../../../services/planungstafelService';
import { isoWochentag, tageZwischen } from './kalenderRaster';

export interface Zeitraum {
  von: string;
  bis: string;
  /** ISO-Wochentage 0 = Montag … 6 = Sonntag. */
  wochentage: number[];
}

export interface ZuweisenState extends Zeitraum {
  modus: 'zuweisen';
  auftragId: string | null;
  /** Gewaehlte Zellen "spurId|datum" (zellSchluessel), sortiert. */
  zellen: string[];
  slot: Slot;
  /** Notiz an jedem Einsatz der Auswahl, z. B. der Name einer Projektphase. */
  notiz?: string | null;
  /** Zellen mit eigener Notiz (zellSchluessel → Text), z. B. der Meilenstein einer Phase. */
  zellNotizen?: Record<string, string>;
}

export interface VerschiebenState {
  modus: 'verschieben';
  einsatz: EinsatzOut;
  zielSpurId: string;
  zielDatum: string;
  slot: Slot;
}

export type WorkbenchState = { modus: 'leer' } | ZuweisenState | VerschiebenState;

export type Aktion =
  | { typ: 'reset' }
  | { typ: 'auftragWaehlen'; auftragId: string | null; bereich: Zeitraum }
  | { typ: 'auftragAendern'; auftragId: string | null }
  /** Auftrag per Drag & Drop abgelegt: diese Spur, dieser Bereich; `aufChip` = auf einen vorhandenen Einsatz. */
  | {
    typ: 'auftragAblegen'; auftragId: string; spurId: string; bereich: Zeitraum; slot: Slot; aufChip: boolean;
  }
  /** Zelle einzeln oder mit der Maus ueberstrichen; `entfernen` ab einer gewaehlten Zelle. */
  | { typ: 'zellenMalen'; spurId: string; von: string; bis: string; slot: Slot; entfernen: boolean }
  /** Zeitraum der Aktionsleiste: jede gewaehlte Spur behaelt ihre Wochentage. */
  | { typ: 'bereichSetzen'; von: string; bis: string }
  /** Nach einem Teil-Erfolg beim Speichern: diese Zellen sind gespeichert, der Rest bleibt. */
  | { typ: 'zellenWeg'; zellen: string[] }
  /** Schaltet den Wochentag in allen gewaehlten Spuren: unvollstaendig wird ergaenzt. */
  | { typ: 'wochentagToggle'; tag: number }
  | { typ: 'slotSetzen'; slot: Slot }
  /** Haken im Spur-Kopf: Spur mit dem Zeitraum der Aktionsleiste dazu oder raus. */
  | { typ: 'spurToggle'; spurId: string; bereich: Zeitraum }
  /** Muster aus dem Serien-Dialog: ersetzt die Auswahl, mit Notiz je Einsatz und optional je Zelle. */
  | {
    typ: 'musterSetzen'; auftragId: string; zellen: string[]; bereich: Zeitraum; slot: Slot;
    notiz?: string | null; zellNotizen?: Record<string, string>;
  }
  | { typ: 'notizLoeschen' }
  | { typ: 'verschiebenStarten'; einsatz: EinsatzOut; spurId: string; datum: string; slot: Slot };

export const ALLE_WOCHENTAGE = [0, 1, 2, 3, 4, 5, 6];
export const MONTAG_BIS_FREITAG = [0, 1, 2, 3, 4];

export function zellSchluessel(spurId: string, datum: string): string {
  return `${spurId}|${datum}`;
}

export function zellSpur(zelle: string): string {
  return zelle.slice(0, zelle.lastIndexOf('|'));
}

export function zellDatum(zelle: string): string {
  return zelle.slice(zelle.lastIndexOf('|') + 1);
}

/** Tage eines Zeitraums nach seinen Wochentagen. */
export function bereichTage(bereich: Zeitraum): string[] {
  return tageZwischen(bereich.von, bereich.bis)
    .filter((d) => bereich.wochentage.includes(isoWochentag(d)));
}

export function spurIds(zellen: string[]): string[] {
  return [...new Set(zellen.map(zellSpur))];
}

/** Zeitraum, begrenzt auf den Horizont der Tafel; ganz außerhalb ist null. */
export function bereichKlemmen(bereich: Zeitraum, von: string, bis: string): Zeitraum | null {
  const neu = { ...bereich, von: bereich.von < von ? von : bereich.von, bis: bereich.bis > bis ? bis : bereich.bis };
  return neu.von <= neu.bis ? neu : null;
}

/** Zeitraum, der alle Zellen umschließt. */
function huelle(zellen: string[], fallback: Zeitraum): Zeitraum {
  // Nur den Zeitraum, nie das ganze fallback — sonst holt es die gerade geleerten Zellen zurück.
  if (!zellen.length) return { von: fallback.von, bis: fallback.bis, wochentage: fallback.wochentage };
  const daten = zellen.map(zellDatum).sort();
  return {
    von: daten[0], bis: daten[daten.length - 1],
    wochentage: [...new Set(daten.map(isoWochentag))].sort((x, y) => x - y),
  };
}

function mitZellen(state: ZuweisenState, zellen: string[], fallback: Zeitraum = state): ZuweisenState {
  const sortiert = [...new Set(zellen)].sort();
  if (sortiert.join() === state.zellen.join()) {
    // Gleiche Zellen: nur ein anderer Zeitraum ist ein Schritt — sonst bleibt der Stand selbst.
    return fallback.von === state.von && fallback.bis === state.bis ? state : { ...state, ...fallback };
  }
  return { ...state, zellen: sortiert, ...huelle(sortiert, fallback) };
}

export function reducer(state: WorkbenchState, a: Aktion): WorkbenchState {
  switch (a.typ) {
    case 'reset':
      return { modus: 'leer' };
    case 'auftragWaehlen': {
      // Ohne Auftrag Gemalestes behalten: der Pinsel darf vor der Auftragswahl kommen.
      if (state.modus === 'zuweisen' && (state.auftragId === a.auftragId || !state.auftragId || !state.zellen.length)) {
        return state.auftragId === a.auftragId ? state : { ...state, auftragId: a.auftragId };
      }
      const frisch: ZuweisenState = {
        modus: 'zuweisen', auftragId: a.auftragId, zellen: [], ...a.bereich, slot: 'tag',
      };
      return frisch;
    }
    case 'auftragAendern':
      return state.modus === 'zuweisen' && state.auftragId !== a.auftragId
        ? { ...state, auftragId: a.auftragId }
        : state;
    case 'auftragAblegen': {
      const tage = bereichTage(a.bereich).map((d) => zellSchluessel(a.spurId, d));
      // Gleicher oder noch kein Auftrag: Zellen kommen dazu. Ein anderer Auftrag startet neu.
      if (state.modus === 'zuweisen' && (state.auftragId === a.auftragId || state.auftragId === null)) {
        // Die laufende Auswahl behält ihre Schicht — ein besetzter Ziel-Slot steht als Konflikt in der Vorschau.
        // Nur ein gezielter Drop auf einen vorhandenen Einsatz nimmt dessen Schicht.
        const basis: ZuweisenState = {
          ...state, auftragId: a.auftragId,
          slot: state.zellen.length && !a.aufChip ? state.slot : a.slot,
        };
        return mitZellen(basis, [...state.zellen, ...tage]);
      }
      const frisch: ZuweisenState = { modus: 'zuweisen', auftragId: a.auftragId, zellen: tage.sort(), ...a.bereich, slot: a.slot };
      return frisch;
    }
    case 'zellenMalen': {
      const neu = tageZwischen(a.von, a.bis).map((d) => zellSchluessel(a.spurId, d));
      if (state.modus !== 'zuweisen') {
        return {
          modus: 'zuweisen', auftragId: null, zellen: neu, slot: a.slot,
          ...huelle(neu, { von: a.von, bis: a.bis, wochentage: ALLE_WOCHENTAGE }),
        };
      }
      return mitZellen(
        state,
        a.entfernen ? state.zellen.filter((z) => !neu.includes(z)) : [...state.zellen, ...neu],
      );
    }
    case 'bereichSetzen': {
      if (state.modus !== 'zuweisen') return state;
      const [von, bis] = a.von <= a.bis ? [a.von, a.bis] : [a.bis, a.von];
      const zellen: string[] = [];
      for (const s of spurIds(state.zellen)) {
        const wochentage = state.zellen.filter((z) => zellSpur(z) === s).map((z) => isoWochentag(zellDatum(z)));
        for (const d of tageZwischen(von, bis)) {
          if (wochentage.includes(isoWochentag(d))) zellen.push(zellSchluessel(s, d));
        }
      }
      return mitZellen(state, zellen, { von, bis, wochentage: state.wochentage });
    }
    case 'zellenWeg':
      return state.modus === 'zuweisen' ? mitZellen(state, state.zellen.filter((z) => !a.zellen.includes(z))) : state;
    case 'wochentagToggle': {
      if (state.modus !== 'zuweisen') return state;
      const spuren = spurIds(state.zellen);
      // Tage im Zeitraum der Aktionsleiste — auch wenn der Wochentag noch gar nicht im Muster steht.
      const muster = tageZwischen(state.von, state.bis).filter((d) => isoWochentag(d) === a.tag);
      if (!muster.length) return state;
      const komplett = spuren.every((s) => muster.every((d) => state.zellen.includes(zellSchluessel(s, d))));
      const geaendert = spuren.flatMap((s) => muster.map((d) => zellSchluessel(s, d)));
      const zellen = komplett
        ? state.zellen.filter((z) => !geaendert.includes(z))
        : [...state.zellen, ...geaendert];
      // Der letzte Wochentag bleibt — leeren gibt nur Abbrechen.
      return zellen.length ? mitZellen(state, zellen) : state;
    }
    case 'slotSetzen':
      return state.modus !== 'leer' && state.slot !== a.slot ? { ...state, slot: a.slot } : state;
    case 'spurToggle': {
      const frisch: ZuweisenState = { modus: 'zuweisen', auftragId: null, zellen: [], ...a.bereich, slot: 'tag' };
      const basis = state.modus === 'zuweisen' ? state : frisch;
      const drin = basis.zellen.some((z) => zellSpur(z) === a.spurId);
      return mitZellen(
        basis,
        drin ? basis.zellen.filter((z) => zellSpur(z) !== a.spurId)
          : [...basis.zellen, ...bereichTage(basis).map((d) => zellSchluessel(a.spurId, d))],
      );
    }
    case 'musterSetzen':
      return {
        modus: 'zuweisen', auftragId: a.auftragId, zellen: [...new Set(a.zellen)].sort(), ...a.bereich,
        slot: a.slot, notiz: a.notiz ?? null, zellNotizen: a.zellNotizen,
      };
    case 'notizLoeschen':
      return state.modus === 'zuweisen' && (state.notiz || state.zellNotizen)
        ? { ...state, notiz: null, zellNotizen: undefined }
        : state;
    case 'verschiebenStarten':
      return {
        modus: 'verschieben', einsatz: a.einsatz, zielSpurId: a.spurId, zielDatum: a.datum, slot: a.slot,
      };
  }
}

export function zelleGewaehlt(state: WorkbenchState, spurId: string, datum: string): boolean {
  return state.modus === 'zuweisen' && state.zellen.includes(zellSchluessel(spurId, datum));
}

/** Spuren mit mindestens einer gewaehlten Zelle. */
export function gewaehlteSpuren(state: WorkbenchState): string[] {
  return state.modus === 'zuweisen' ? spurIds(state.zellen) : [];
}

export const MAX_RUECKGAENGIG = 20;

/** Auswahl mit Rueckgaengig-Vorschub; bis zum Bestaetigen ist nichts gespeichert. */
export interface Verlauf {
  state: WorkbenchState;
  frueher: WorkbenchState[];
}

export const LEER: Verlauf = { state: { modus: 'leer' }, frueher: [] };

export function verlaufReducer(v: Verlauf, a: Aktion | { typ: 'rueckgaengig' }): Verlauf {
  if (a.typ === 'rueckgaengig') {
    const [alt, ...rest] = v.frueher;
    return alt ? { state: alt, frueher: rest } : v;
  }
  const neu = reducer(v.state, a);
  if (neu === v.state) return v;
  return { state: neu, frueher: [v.state, ...v.frueher].slice(0, MAX_RUECKGAENGIG) };
}
