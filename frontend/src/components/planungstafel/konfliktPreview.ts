/**
 * Live-Konflikt-Vorschau (MS 10 SOLL-Ressourcenplaner).
 * Clientseitige Vorpruefung beim Ziehen/Serien-Anlegen — hart geprueft
 * wird zusaetzlich serverseitig beim Speichern. Regeln: Abwesenheit
 * (Urlaub/Krank), Doppelbelegung, Maschinen-Doppelbelegung,
 * Maschinenschein-Heuristik (kein Qualifikationsprofil) und
 * Ruhezeit < 11 h (echte Zeiten oder Slot-Standard-Heuristik).
 */
import type { ZeileOut } from '../../services/planungstafelService';
import { feiertageFuer, istSonntag, type Bundesland } from './feiertage';

export interface VorschauKonflikt { regel: string; text: string; hart: boolean; }

const SLOT_STD_START: Record<string, number> = { frueh: 6, spaet: 14, nacht: 22, tag: 8 };
/** Slot-Heuristik: Slots am Folgetag, die Ruhezeit <11h verletzen. */
const RUHE_VERBOT_FOLGETAG: Record<string, string[]> = {
  frueh: ['nacht'], spaet: ['frueh'], nacht: ['frueh', 'spaet', 'tag'], tag: ['nacht'],
};

export function addTageIso(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function stunde(s: string): number {
  return Number(s.slice(0, 2)) + Number(s.slice(3, 5)) / 60;
}

function ruhzeitVerletzungen(zeile: ZeileOut, datum: string, slot: string): boolean {
  const vortag = addTageIso(datum, -1);
  const vorher = zeile.einsaetze.filter(
    (e) => e.datum === vortag && e.status !== 'abgesagt',
  );
  const zielStart = SLOT_STD_START[slot] ?? 8;
  for (const v of vorher) {
    if (v.end_zeit) {
      const ende = stunde(v.end_zeit) + (stunde(v.end_zeit) < 12 ? 24 : 0);
      if (ende > zielStart && ende - zielStart < 11) return true;
    } else if ((RUHE_VERBOT_FOLGETAG[v.slot] ?? []).includes(slot)) {
      return true;
    }
  }
  return false;
}

/** Konflikt-Vorschau fuer (Mitarbeiter, Zeitraum, Slot, Maschine). */
export function vorschauKonflikte(
  zeile: ZeileOut,
  alleZeilen: ZeileOut[],
  vonDatum: string, bisDatum: string, slot: string, maschineId: string | null,
  land: Bundesland = 'DE',
): VorschauKonflikt[] {
  const out: VorschauKonflikt[] = [];
  const feiertage = feiertageFuer(vonDatum, bisDatum, land);
  for (const abw of zeile.abwesenheiten) {
    if (abw.bis_datum >= vonDatum && abw.von_datum <= bisDatum) {
      out.push({
        regel: 'Abwesenheit',
        text: `${abw.typ_label} ${abw.von_datum}–${abw.bis_datum}`,
        hart: true,
      });
    }
  }
  for (let d = vonDatum; d <= bisDatum; d = addTageIso(d, 1)) {
    const doppel = zeile.einsaetze.find(
      (e) => e.datum === d && e.slot === slot && e.status !== 'abgesagt',
    );
    if (doppel) out.push({ regel: 'Doppelbelegung', text: `${d} (${slot})`, hart: true });
    if (feiertage[d]) out.push({ regel: 'Feiertag', text: `${d}: ${feiertage[d]}`, hart: false });
    if (istSonntag(d)) out.push({ regel: 'Sonntag', text: d, hart: false });
    if (ruhzeitVerletzungen(zeile, d, slot)) {
      out.push({ regel: 'Ruhezeit', text: `${d}: Ruhezeit < 11 h (Folgetag ${slot})`, hart: true });
    }
  }
  if (maschineId) {
    for (const andere of alleZeilen) {
      if (andere.mitarbeiter_id === zeile.mitarbeiter_id) continue;
      const belegt = andere.einsaetze.find(
        (e) => e.maschine_id === maschineId && e.datum >= vonDatum
          && e.datum <= bisDatum && e.slot === slot && e.status !== 'abgesagt',
      );
      if (belegt) {
        out.push({
          regel: 'Maschinenkonflikt',
          text: `Maschine belegt durch ${andere.name} am ${belegt.datum}`,
          hart: true,
        });
      }
    }
    if (!zeile.qualifikation_id) {
      out.push({
        regel: 'Maschinenschein',
        text: 'Kein Qualifikationsprofil hinterlegt — Maschinenschein unklar',
        hart: false,
      });
    }
  }
  return out;
}

/**
 * 1-Klick-Ersatzvorschlag: erste freie Range gleicher Laenge ab
 * Range-Ende (nur Werktage ohne Feiertag/Abwesenheit/Doppelbelegung).
 */
export function ersatzvorschlag(
  zeile: ZeileOut,
  alleZeilen: ZeileOut[],
  vonDatum: string, bisDatum: string, slot: string, maschineId: string | null,
  land: Bundesland = 'DE',
): { von: string; bis: string } | null {
  const laenge = Math.round(
    (Date.parse(`${bisDatum}T00:00:00Z`) - Date.parse(`${vonDatum}T00:00:00Z`)) / 86400000,
  ) + 1;
  const feiertage = feiertageFuer(vonDatum, addTageIso(vonDatum, laenge + 60), land);
  const start = addTageIso(bisDatum, 1);
  for (let i = 0; i < 60; i++) {
    const d0 = addTageIso(start, i);
    const dN = addTageIso(d0, laenge - 1);
    const kandidat = vorschauKonflikte(zeile, alleZeilen, d0, dN, slot, maschineId, land)
      .every((k) => !['Abwesenheit', 'Doppelbelegung', 'Maschinenkonflikt', 'Ruhezeit'].includes(k.regel))
      && Object.keys(feiertage).filter((f) => f >= d0 && f <= dN).length === 0
      && [d0, dN].every((d) => !istSonntag(d));
    if (kandidat) return { von: d0, bis: dN };
  }
  return null;
}
