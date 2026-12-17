/**
 * Live-Konflikt-Vorschau (MS 10 SOLL-Ressourcenplaner).
 * Clientseitige Vorpruefung beim Ziehen/Serien-Anlegen — hart geprueft
 * wird zusaetzlich serverseitig beim Speichern. Regeln: Abwesenheit
 * (Urlaub/Krank), Doppelbelegung, Maschinen-Doppelbelegung,
 * Maschinenschein-Heuristik (kein Qualifikationsprofil) und
 * Ruhezeit < 11 h ab Vortagsende (echte Zeiten oder Slot-Standardzeiten).
 */
import type { Slot, ZeileOut } from '../../services/planungstafelService';
import { feiertageFuer, istSonntag, type Bundesland } from './feiertage';
import { RUHEZEIT_MIN_STUNDEN, SLOT_STD, zeitBereich, zeitKonflikte } from './workbench/schichtZeiten';

export interface VorschauKonflikt { regel: string; text: string; hart: boolean; }

export function addTageIso(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** Spiegel von ruhezeit_verletzt() im Backend: Ende am Vortag, Start am Zieltag. */
function ruhzeitVerletzt(zeile: ZeileOut, datum: string, slot: string): boolean {
  // vortag_einsaetze: Einsaetze vor dem Sichtfenster, damit auch der erste
  // Sichttag auf Ruhezeit geprueft wird.
  const vorher = [...(zeile.vortag_einsaetze ?? []), ...zeile.einsaetze].filter(
    (e) => e.datum === addTageIso(datum, -1) && e.status !== 'abgesagt',
  );
  const zielStart = (SLOT_STD[slot as Slot] ?? SLOT_STD.tag)[0];
  return vorher.some((v) => zielStart + 24 - zeitBereich(v)[1] < RUHEZEIT_MIN_STUNDEN);
}

/** Konflikt-Vorschau fuer (Zeile, Zeitraum, Slot, Maschine) — mit Auftrag auch Wegezeit. */
export function vorschauKonflikte(
  zeile: ZeileOut,
  alleZeilen: ZeileOut[],
  vonDatum: string, bisDatum: string, slot: string, maschineId: string | null,
  land: Bundesland = 'DE',
  auftragId: string | null = null,
): VorschauKonflikt[] {
  const out: VorschauKonflikt[] = [];
  const feiertage = feiertageFuer(vonDatum, bisDatum, land);
  // Abwesenheit/Ruhezeit/Maschinenschein sind Mitarbeiter-Regeln —
  // Fahrzeug-/Maschinen-Zeilen kennen nur Doppelbelegung.
  const istMitarbeiter = zeile.ressource_typ === 'mitarbeiter';
  for (const abw of zeile.abwesenheiten) {
    if (istMitarbeiter && abw.bis_datum >= vonDatum && abw.von_datum <= bisDatum) {
      // "angezeigt" ist beantragt, nicht genehmigt — der Server legt trotzdem an: Hinweis statt Sperre.
      const offen = abw.genehmigt === false;
      out.push({
        regel: 'Abwesenheit',
        text: `${abw.typ_label} ${abw.von_datum}–${abw.bis_datum}${offen ? ' (noch nicht genehmigt)' : ''}`,
        hart: !offen,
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
    if (istMitarbeiter && ruhzeitVerletzt(zeile, d, slot)) {
      out.push({ regel: 'Ruhezeit', text: `${d}: Ruhezeit < 11 h (Folgetag ${slot})`, hart: true });
    }
    for (const k of zeitKonflikte([...(zeile.vortag_einsaetze ?? []), ...zeile.einsaetze], {
      datum: d, slot: slot as Slot, start_zeit: null, end_zeit: null, auftrag_id: auftragId,
    })) {
      out.push({ regel: k.hart ? 'Überlappung' : 'Wegezeit', text: `${d}: ${k.text}`, hart: k.hart });
    }
  }
  if (istMitarbeiter && maschineId) {
    for (const andere of alleZeilen) {
      if (andere.zeile_id === zeile.zeile_id) continue;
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
      .every((k) => !['Abwesenheit', 'Doppelbelegung', 'Maschinenkonflikt', 'Ruhezeit', 'Überlappung'].includes(k.regel))
      && Object.keys(feiertage).filter((f) => f >= d0 && f <= dN).length === 0
      && [d0, dN].every((d) => !istSonntag(d));
    if (kandidat) return { von: d0, bis: dN };
  }
  return null;
}
