/**
 * Daten des Planers (Planer 2.0): Board laden, Einsätze speichern,
 * verschieben und in Serie zuweisen, gespeicherte Ansichten.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { getErrorMessage } from '../../../services';
import {
  createAnsicht, createEinsatz, createPlanerRessource, deleteAnsicht, getBoard,
  listAnsichten, einsaetzeBestaetigen, stornoEinsatz, updateEinsatz, zuweisen,
  type Ansicht, type BoardFilter, type BoardResponse, type EinsatzOut, type EinsatzPayload,
  type PlanerRessourceOut,
} from '../../../services/planungstafelService';
import { ersatzPayload, getHinweise, type ErsatzKandidat, type TafelHinweis } from '../../../services/planungstafelAssistentService';
import { hauptRessourcePayload } from '../hauptRessource';
import { tagMonatJahr } from './kalenderRaster';
import { spurenBauen } from './spuren';
import type { VerschiebeZiel } from './tafelTypen';
import { MAX_EINSAETZE, type Anfrage } from './zuweisungVorschau';

/** Feste leere Liste — fällt der Hinweis-Abruf aus, bleibt die Tafel unangetastet. */
const KEINE_HINWEISE: TafelHinweis[] = [];

/** Server-Meldungen als Nachsatz — höchstens drei ausgeschrieben, der Rest als Zahl. */
function konfliktText(meldungen: string[]): string {
  if (!meldungen.length) return '';
  return ` Der Server meldet ${meldungen.length} ${meldungen.length === 1 ? 'Konflikt' : 'Konflikte'}: ${meldungen.slice(0, 3).join(' · ')}${meldungen.length > 3 ? ` · +${meldungen.length - 3} weitere` : ''}`;
}

export function usePlanerDaten(von: string, bis: string, filterSchluessel: string) {
  const filter = useMemo<BoardFilter>(() => JSON.parse(filterSchluessel), [filterSchluessel]);
  const [board, setBoard] = useState<BoardResponse | null>(null);
  /** Nur Ladefehler — Fehler beim Speichern zeigt der Ort, der sie auslöst (Dialog, Bedienleiste). */
  const [error, setError] = useState('');
  /** Kein Fehler, aber wichtig: z. B. Konflikte, die nur der Server sieht. */
  const [hinweis, setHinweis] = useState('');
  /** Hinweise der Tafel (Badges) — parallel zum Board, aber optional. */
  const [tafelHinweise, setTafelHinweise] = useState<TafelHinweis[]>(KEINE_HINWEISE);
  const [ansichten, setAnsichten] = useState<Ansicht[]>([]);
  // Aufrufe können sich überholen — nur die jüngste Antwort darf landen.
  const folge = useRef(0);
  // Beim Speichern kann der Horizont wechseln — nachgeladen wird immer der aktuelle Zeitraum.
  const aktuell = useRef({ von, bis, filter });
  aktuell.current = { von, bis, filter };

  const laden = useCallback(async () => {
    const n = ++folge.current;
    const { von, bis, filter } = aktuell.current;
    try {
      // Hinweise sind optional — fällt ihr Abruf aus, bleibt die Tafel lesbar.
      const [b, h] = await Promise.all([
        getBoard(von, bis, filter),
        getHinweise(von, bis).then((r) => r.hinweise ?? KEINE_HINWEISE, () => KEINE_HINWEISE),
      ]);
      if (n === folge.current) {
        setError('');
        setBoard(b);
        setTafelHinweise(h);
      }
    } catch (err) {
      if (n === folge.current) setError(getErrorMessage(err));
    }
  }, []);

  useEffect(() => { void laden(); }, [laden, von, bis, filter]);

  const ansichtenLaden = useCallback(async () => {
    try {
      setAnsichten(await listAnsichten());
    } catch {
      // Ansichten sind optional — die Tafel bleibt ohne sie nutzbar
    }
  }, []);

  useEffect(() => { void ansichtenLaden(); }, [ansichtenLaden]);

  async function einsatzSpeichern(id: string | null, payload: EinsatzPayload, tage?: string[]) {
    setError('');
    setHinweis('');
    if (tage && tage.length > 1) {
      const res = await Promise.allSettled(tage.map((d) => createEinsatz({ ...payload, datum: d })));
      await laden();
      const fehler = res.filter((r) => r.status === 'rejected').length;
      if (fehler > 0) {
        throw new Error(`${fehler} von ${tage.length} Tagen konnten nicht geplant werden — Konflikt-Prüfung serverseitig (siehe Vorschau).`);
      }
      return;
    }
    if (id) await updateEinsatz(id, payload);
    else await createEinsatz(tage?.[0] ? { ...payload, datum: tage[0] } : payload);
    await laden();
  }

  async function einsatzStorno(id: string) {
    setError('');
    setHinweis('');
    await stornoEinsatz(id);
    await laden();
  }

  async function ressourceAnlegen(data: {
    typ: 'fahrzeug' | 'maschine'; name: string; kennzeichen?: string | null; kategorie?: string | null;
  }): Promise<PlanerRessourceOut> {
    const res = await createPlanerRessource(data);
    await laden();
    return res;
  }

  /**
   * Ein Zeitraum nach dem anderen. Bricht mit der Zahl der gespeicherten
   * Anfragen ab (`erledigt`), damit die Auswahl nicht Zellen zeigt, die
   * schon gespeichert sind.
   */
  async function zuweisungSenden(anfragen: Anfrage[]): Promise<number> {
    const requests = anfragen.flatMap((a) => (a.request ? [a.request] : []));
    setError('');
    setHinweis('');
    let erledigt = 0;
    const meldungen: string[] = [];
    try {
      for (const r of requests) {
        const res = await zuweisen(r);
        erledigt += 1;
        meldungen.push(...(res.konflikte ?? []).map((k) => k.text));
      }
    } catch (err) {
      const text = erledigt > 0
        ? `${erledigt} von ${requests.length} Zeiträumen gespeichert — ${getErrorMessage(err)}`
        : `Nicht gespeichert — ${getErrorMessage(err)}`;
      // Auch im Fehlerfall: was der Server bisher gemeldet hat, gehört in die Meldung am Ort.
      throw Object.assign(new Error(text + konfliktText(meldungen)), { erledigt });
    } finally {
      if (erledigt > 0) await laden();
    }
    // Der Server speichert trotz Konflikten und meldet sie — der Disponent muss es erfahren.
    if (meldungen.length) {
      setHinweis(`${erledigt} ${erledigt === 1 ? 'Zeitraum' : 'Zeiträume'} gespeichert.${konfliktText(meldungen)}`);
    }
    return erledigt;
  }

  async function einsatzVerschieben(einsatz: EinsatzOut, ziel: VerschiebeZiel) {
    const zeile = board ? spurenBauen(board, 'alle').find((s) => s.id === ziel.spurId)?.zeile : undefined;
    if (!zeile) throw new Error('Einsätze lassen sich nur auf Mitarbeiter, Fahrzeuge oder Maschinen verschieben.');
    setError('');
    setHinweis('');
    await updateEinsatz(einsatz.id, {
      ...hauptRessourcePayload(zeile),
      datum: ziel.datum,
      slot: ziel.slot,
      status: einsatz.status,
      auftrag_id: einsatz.auftrag_id,
      kolonne_id: zeile.ressource_typ === 'mitarbeiter' ? einsatz.kolonne_id : null,
      maschine_id: einsatz.maschine_id,
      start_zeit: einsatz.start_zeit,
      end_zeit: einsatz.end_zeit,
      notiz: einsatz.notiz,
    });
    await laden();
  }

  /**
   * Ersatz-Assistent: Der Einsatz wechselt auf einen anderen Mitarbeiter —
   * alles andere (Tag, Schicht, Auftrag, Maschine, Zeiten, Notiz) bleibt.
   * Die Kolonne gehoert dem Mitarbeiter: ohne eigene Kolonne bleibt der
   * Einsatz ohne (die Kolonne des bisherigen Mitarbeiters waere falsch).
   * Der Server sucht im ganzen Mandanten: Bei aktivem Tafel-Filter fehlt die
   * Zeile des Kandidaten im Board — Name und Kolonne kommen darum vom Server.
   */
  async function einsatzUmhaengen(einsatz: EinsatzOut, kandidat: ErsatzKandidat) {
    const alt = board?.zeilen.find((z) => z.einsaetze.some((e) => e.id === einsatz.id))?.name ?? 'Unbekannt';
    setError('');
    setHinweis('');
    await updateEinsatz(einsatz.id, ersatzPayload(einsatz, kandidat));
    await laden();
    setHinweis(`Einsatz am ${tagMonatJahr(einsatz.datum)} von ${alt} auf ${kandidat.name} übertragen.`);
  }

  /** Blöcke zu höchstens 500 Einsätzen — die Obergrenze des Endpunkts. */
  async function entwuerfeBestaetigen(ids: string[]): Promise<number> {
    let bestaetigt = 0;
    for (let i = 0; i < ids.length; i += MAX_EINSAETZE) {
      bestaetigt += await einsaetzeBestaetigen(ids.slice(i, i + MAX_EINSAETZE));
    }
    await laden();
    return bestaetigt;
  }

  // Fehler zeigt das Ansichten-Feld selbst; die Seite bleibt sonst still.
  async function ansichtSpeichern(name: string, konfig: Record<string, unknown>) {
    await createAnsicht(name, konfig);
    await ansichtenLaden();
  }

  async function ansichtLoeschen(id: string) {
    await deleteAnsicht(id);
    await ansichtenLaden();
  }

  const hinweisLoeschen = useCallback(() => setHinweis(''), []);

  return {
    board, error, hinweis, hinweise: tafelHinweise, hinweisLoeschen, ansichten, laden,
    einsatzSpeichern, einsatzStorno, ressourceAnlegen, zuweisungSenden, einsatzVerschieben,
    einsatzUmhaengen, entwuerfeBestaetigen, ansichtSpeichern, ansichtLoeschen,
  };
}
