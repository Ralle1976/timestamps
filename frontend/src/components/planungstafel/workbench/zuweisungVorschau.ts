/**
 * Vorschau der Zuweisung (Planer 2.0): Einsaetze, uebersprungene
 * Fehlzeiten und Konflikte aus dem geladenen Board — dieselben Regeln wie
 * der Server (Spec §4). Der Batch-Endpunkt kennt einen Zeitraum fuer alle
 * Ziele, deshalb werden Zellen in exakte Anfragen zerlegt.
 */
import type {
  BoardResponse, EinsatzOut, Slot, ZeileOut, ZuweisungRequest, ZuweisungZiel,
} from '../../../services/planungstafelService';
import type { Bundesland } from '../feiertage';
import { vorschauKonflikte } from '../konfliktPreview';
import { stunden, stundenText } from './auslastung';
import { addTage, amMonatsanfangTeilen, isoWochentag, tagMonat, tageZwischen } from './kalenderRaster';
import { SLOTS } from './schichtZeiten';
import { blattZeilen, spurenBauen, type Spur } from './spuren';
import {
  ALLE_WOCHENTAGE, bereichTage, zellDatum, zellSchluessel, zellSpur,
  type VerschiebenState, type ZuweisenState,
} from './zuweisung';

/** Obergrenze des Batch-Endpunkts nach Kolonne-Erweiterung. */
export const MAX_EINSAETZE = 500;
/** Der Endpunkt nimmt Zeiträume bis (bis − von) = 62 Tage, also 63 Tage je Anfrage. */
export const MAX_TAGE_ANFRAGE = 63;

export interface VorschauKonflikt {
  spurId: string;
  name: string;
  regel: string;
  text: string;
  hart: boolean;
  /** Tag des Konflikts; null bei Hinweisen ohne Tag (Reststunden, Qualifikation). */
  datum: string | null;
}

/** Ein Zeitraum, der so an den Server geht. */
export interface Anfrage {
  von: string;
  bis: string;
  wochentage: number[];
  tage: string[];
  spuren: Spur[];
  /** Erst mit gewaehltem Auftrag; null sonst. */
  request: ZuweisungRequest | null;
  /** Eigene Notiz dieser Anfrage; ohne bleibt die Notiz der Auswahl. */
  notiz?: string;
}

export interface ZuweisungVorschau {
  posten: { spurId: string; name: string; datum: string; slot: Slot }[];
  uebersprungen: { name: string; grund: string; datum: string }[];
  konflikte: VorschauKonflikt[];
  blockiert: boolean;
  stunden: number;
  anfragen: Anfrage[];
  /** Kolonne mit nicht planbaren Mitgliedern, z. B. "Kolonne A: 3 von 5". */
  kolonneHinweis: string | null;
}

function zielFuerSpur(spur: Spur): ZuweisungZiel {
  if (spur.typ === 'kolonne') return { kolonne_id: spur.zielId };
  if (spur.typ === 'mitarbeiter') return { mitarbeiter_id: spur.zielId };
  return { ressource_id: spur.zielId };
}

export function einsatzFinden(board: BoardResponse, id: string): EinsatzOut | null {
  return blattZeilen(board).flatMap((z) => z.einsaetze).find((e) => e.id === id) ?? null;
}

/** Naechster freier Slot am Tag, bevorzugt der vorgegebene. */
export function ersterFreierSlot(zeile: ZeileOut | null, datum: string, bevorzugt: Slot = 'tag'): Slot {
  const belegt = new Set(
    (zeile?.einsaetze ?? []).filter((e) => e.datum === datum && e.status !== 'abgesagt').map((e) => e.slot),
  );
  if (!belegt.has(bevorzugt)) return bevorzugt;
  return SLOTS.find((s) => !belegt.has(s)) ?? bevorzugt;
}

/** Zusammenhaengende Absaetze sortierter Tage. */
function absaetzeVon(daten: string[]): [string, string][] {
  const out: [string, string][] = [];
  let von = daten[0];
  for (let i = 1; i <= daten.length; i++) {
    if (i === daten.length || addTage(daten[i - 1], 1) !== daten[i]) {
      out.push([von, daten[i - 1]]);
      von = daten[i];
    }
  }
  return out;
}

/**
 * Zellen → Anfragen. Spuren mit gleichem Zeitraum und gleichen Wochentagen
 * teilen sich eine Anfrage. Entspricht die Auswahl einer Spur nicht genau
 * ihrem Wochentag-Muster, werden zusammenhaengende Absaetze daraus. Zu lange
 * Zeiträume teilt der Endpunkt am Monatsanfang; Zellen mit eigener Notiz
 * gehen einzeln, denn eine Anfrage traegt nur eine Notiz.
 */
export function anfragenBauen(state: ZuweisenState, board: BoardResponse): Anfrage[] {
  const gruppen = new Map<string, Anfrage>();
  const eigen = state.zellNotizen ?? {};
  const rein = (spur: Spur, [von, bis]: [string, string], wochentage: number[], notiz?: string) => {
    const key = `${notiz ?? ''}|${von}|${bis}|${wochentage.join(',')}`;
    const tage = tageZwischen(von, bis).filter((d) => wochentage.includes(isoWochentag(d)));
    if (!tage.length) return;
    const besta = gruppen.get(key);
    if (besta) besta.spuren.push(spur);
    else gruppen.set(key, { von, bis, wochentage, spuren: [spur], request: null, notiz, tage });
  };
  for (const spur of spurenBauen(board, 'alle')) {
    const zellen = state.zellen.filter((z) => zellSpur(z) === spur.id);
    for (const z of zellen.filter((z) => eigen[z])) {
      rein(spur, [zellDatum(z), zellDatum(z)], [isoWochentag(zellDatum(z))], eigen[z]);
    }
    const daten = zellen.filter((z) => !eigen[z]).map(zellDatum).sort();
    if (!daten.length) continue;
    const von = daten[0];
    const bis = daten[daten.length - 1];
    const wochentage = [...new Set(daten.map(isoWochentag))].sort((x, y) => x - y);
    if (bereichTage({ von, bis, wochentage }).join() === daten.join()) {
      for (const stueck of amMonatsanfangTeilen(von, bis, MAX_TAGE_ANFRAGE)) rein(spur, stueck, wochentage);
    } else {
      for (const [a, b] of absaetzeVon(daten)) {
        for (const stueck of amMonatsanfangTeilen(a, b, MAX_TAGE_ANFRAGE)) rein(spur, stueck, ALLE_WOCHENTAGE);
      }
    }
  }
  const anfragen = [...gruppen.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([, g]) => g);
  if (state.auftragId) {
    for (const g of anfragen) {
      const notiz = g.notiz ?? state.notiz;
      g.request = {
        von: g.von, bis: g.bis, slot: state.slot, auftrag_id: state.auftragId, maschine_id: null,
        wochentage: g.wochentage, ziele: g.spuren.map(zielFuerSpur),
        ...(notiz ? { notiz } : {}),
      };
    }
  }
  return anfragen;
}

export function zuweisungVorschau(
  state: ZuweisenState, board: BoardResponse, land: Bundesland = 'DE',
): ZuweisungVorschau {
  const auftrag = board.auftrags_dock?.find((a) => a.id === state.auftragId) ?? null;
  const alleZeilen = blattZeilen(board);
  const posten: ZuweisungVorschau['posten'] = [];
  const uebersprungen: ZuweisungVorschau['uebersprungen'] = [];
  const konflikte: VorschauKonflikt[] = [];
  const kolonneTeile: string[] = [];
  const schonGeplant = new Set<string>();
  const anfragen = anfragenBauen(state, board);

  for (const anfrage of anfragen) {
    let anfragePosten = 0;
    for (const spur of anfrage.spuren) {
      const blaetter = spur.zeile ? [spur.zeile] : spur.mitglieder;
      let geplant = 0;
      for (const zeile of blaetter) {
        let hatPosten = false;
        for (const tag of anfrage.tage) {
          // Nur genehmigte Abwesenheiten überspringen — "angezeigt" ist ein Hinweis (siehe unten).
          const abw = zeile.abwesenheiten.find(
            (a) => a.genehmigt !== false && a.von_datum <= tag && tag <= a.bis_datum,
          );
          if (abw) {
            uebersprungen.push({ name: zeile.name, grund: abw.typ_label, datum: tag });
            continue;
          }
          hatPosten = true;
          anfragePosten += 1;
          posten.push({ spurId: spur.id, name: zeile.name, datum: tag, slot: state.slot });
          if (schonGeplant.has(`${zeile.zeile_id}|${tag}`)) {
            // Kolonne und eines ihrer Mitglieder gleichzeitig gewaehlt.
            konflikte.push({
              spurId: spur.id, name: zeile.name, regel: 'Doppelbelegung', hart: true, datum: tag,
              text: 'zweifach gewählt (eigen und über die Kolonne)',
            });
          }
          schonGeplant.add(`${zeile.zeile_id}|${tag}`);
          for (const k of vorschauKonflikte(
            zeile, alleZeilen, tag, tag, state.slot, null, land, state.auftragId,
          )) {
            konflikte.push({
              spurId: spur.id, name: zeile.name, regel: k.regel, hart: k.hart, datum: tag,
              text: k.text.replace(/^\d{4}-\d{2}-\d{2}: /, ''),
            });
          }
        }
        if (hatPosten) geplant += 1;
        // Qualifikation ist eine Eigenschaft der Spur, kein Tageskonflikt — einmal je Mitglied.
        if (hatPosten && spur.typ === 'mitarbeiter' && auftrag?.qualifikationen.length
          && !(zeile.qualifikation_name && auftrag.qualifikationen.includes(zeile.qualifikation_name))) {
          konflikte.push({
            spurId: spur.id, name: zeile.name, regel: 'Qualifikation', hart: false, datum: null,
            text: `bisher eingeplant mit ${auftrag.qualifikationen.join(', ')} — ${zeile.qualifikation_name ?? 'keine Qualifikation hinterlegt'}`,
          });
        }
      }
      if (spur.typ === 'kolonne' && geplant < spur.mitglieder.length + spur.ausgeblendet) {
        kolonneTeile.push(`${spur.name}: ${geplant} von ${spur.mitglieder.length + spur.ausgeblendet}`);
      }
      // Der Server setzt auch die ausgeblendeten Mitglieder ein — ungeprüft darf das nicht passieren.
      if (spur.ausgeblendet > 0) {
        konflikte.push({
          spurId: spur.id, name: spur.name, regel: 'Tafel-Filter', hart: true, datum: anfrage.tage[0],
          text: `${spur.ausgeblendet} ${spur.ausgeblendet === 1 ? 'Mitglied' : 'Mitglieder'} nicht sichtbar — Vorschau unvollständig, Filter aufheben`,
        });
      }
    }
    if (anfragePosten > MAX_EINSAETZE) {
      konflikte.push({
        spurId: '', name: '', regel: 'Zu groß', hart: true, datum: null,
        text: `${anfragePosten} Einsätze in einem Zeitraum — höchstens ${MAX_EINSAETZE} je Zuweisung`,
      });
    }
  }

  const stundenGesamt = posten.length * stunden({ slot: state.slot, start_zeit: null, end_zeit: null });
  if (auftrag?.rest_stunden != null && stundenGesamt > auftrag.rest_stunden) {
    konflikte.push({
      spurId: '', name: auftrag.name, regel: 'Reststunden', hart: false, datum: null,
      text: `Rest ${stundenText(auftrag.rest_stunden)} h, geplant werden ${stundenText(stundenGesamt)} h`,
    });
  }
  return {
    posten, uebersprungen, konflikte, anfragen,
    blockiert: konflikte.some((k) => k.hart), stunden: stundenGesamt,
    kolonneHinweis: kolonneTeile.join('; ') || null,
  };
}

export function verschiebenVorschau(
  state: VerschiebenState, board: BoardResponse, land: Bundesland = 'DE',
): { zeile: ZeileOut | null; konflikte: VorschauKonflikt[]; blockiert: boolean } {
  const spur = spurenBauen(board, 'alle').find((s) => s.id === state.zielSpurId);
  if (!spur) return { zeile: null, konflikte: [], blockiert: true };
  if (!spur.zeile) {
    // Die Kolonne ist ein Aggregat — ein Einsatz braucht ein bestimmtes Ziel.
    return {
      zeile: null, blockiert: true,
      konflikte: [{
        spurId: spur.id, name: spur.name, regel: 'Nicht möglich', hart: true, datum: state.zielDatum,
        text: 'Einsätze lassen sich nur auf Mitarbeiter, Fahrzeuge oder Maschinen verschieben.',
      }],
    };
  }
  const ohne = (z: ZeileOut) => ({ ...z, einsaetze: z.einsaetze.filter((e) => e.id !== state.einsatz.id) });
  const zeile = ohne(spur.zeile);
  const konflikte = vorschauKonflikte(
    zeile, blattZeilen(board).map(ohne), state.zielDatum, state.zielDatum, state.slot,
    state.einsatz.maschine_id, land, state.einsatz.auftrag_id,
  ).map((k) => ({
    spurId: spur.id, name: spur.name, regel: k.regel,
    text: k.text.replace(/^\d{4}-\d{2}-\d{2}: /, ''), hart: k.hart, datum: state.zielDatum,
  }));
  return { zeile: spur.zeile, konflikte, blockiert: konflikte.some((k) => k.hart) };
}

/** Markierung einer Zelle der Vorschau: Staerke fuer den Ring, Text fuer Icon und Tooltip. */
export interface ZellMark {
  hart: boolean;
  text: string;
}

/** Zellen-Schluessel (Spur|Tag) -> staerkste Markierung der Vorschau. */
export function konfliktJeZelle(konflikte: VorschauKonflikt[]): Map<string, ZellMark> {
  const out = new Map<string, ZellMark>();
  for (const k of konflikte) {
    if (!k.datum || !k.spurId) continue;
    const key = zellSchluessel(k.spurId, k.datum);
    if (out.get(key)?.hart) continue;
    // tagMonat endet auf "12." — vor der Schicht-Klammer steht der Punkt stoerend.
    const tag = tagMonat(k.datum).replace(/\.$/, '');
    out.set(key, { hart: k.hart, text: `${k.regel} — ${k.text.replace(k.datum, tag)}` });
  }
  return out;
}

/** Zellen der ersten `anzahl` Anfragen — sie sind gespeichert und verlassen die Auswahl. */
export function gespeicherteZellen(anfragen: Anfrage[], anzahl: number): string[] {
  return anfragen.slice(0, anzahl).flatMap((a) => a.spuren.flatMap((s) => a.tage.map((d) => zellSchluessel(s.id, d))));
}
