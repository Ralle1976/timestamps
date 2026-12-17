/**
 * ForensikTimeline — Zeitstempel-korrelierte Audit-Forensik (Wave 11).
 *
 * Container: hält Filter und Antwort einer Zeitachse aus audit_change_history,
 * MitarbeiterHistorie, Zeitmodell-Wechseln, Korrekturen und Stempelungen
 * (read-only, nur Admin und Prüfer). Die Anzeige lebt in ForensikZeitachse.
 *
 * Geladen wird beim ersten Öffnen und auf ausdrückliche Suche - nicht pro
 * Tastenanschlag.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { getErrorMessage, getForensikZeitachse, getMitarbeiterListe, type ForensikAntwort } from '../../services';
import { MAX_ZEITRAUM_TAGE, pruefeZeitraum, verschiebeTag } from '../../utils/zeitraum';
import { ForensikZeitachse } from './ForensikZeitachse';
import { LIMIT, gleicherFilter, standardFilter, type ForensikFilter } from './forensikUtils';

export function ForensikTimeline() {
  const [filter, setFilter] = useState<ForensikFilter>(standardFilter);
  const [geladener, setGeladener] = useState<ForensikFilter | null>(null);
  const [daten, setDaten] = useState<ForensikAntwort | null>(null);
  const [loading, setLoading] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [mitarbeiterOptionen, setMitarbeiterOptionen] = useState<ReadonlyArray<{ id: string; name: string }>>([]);
  const [mitarbeiterFehler, setMitarbeiterFehler] = useState(false);
  // Nummer der laufenden Suche: eine verspätete Antwort einer älteren Suche wird verworfen
  const folge = useRef(0);
  const mounted = useRef(true);
  const initialGeladen = useRef(false);
  const mitarbeiterGeladen = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const laden = useCallback(async (abfrage: ForensikFilter) => {
    if (pruefeZeitraum(abfrage.von, abfrage.bis, MAX_ZEITRAUM_TAGE) !== null) return;
    const nummer = ++folge.current;
    setLoading(true);
    setFehler(null);
    try {
      const antwort = await getForensikZeitachse({
        von: abfrage.von,
        bis: abfrage.bis,
        mitarbeiter_id: abfrage.mitarbeiterId || undefined,
        typen: abfrage.typen.length > 0 ? abfrage.typen.join(',') : undefined,
        nur_anomalien: abfrage.nurAnomalien || undefined,
        limit: LIMIT,
      });
      if (!mounted.current || nummer !== folge.current) return;
      setDaten(antwort);
      setGeladener(abfrage);
    } catch (error) {
      if (!mounted.current || nummer !== folge.current) return;
      // Eine alte Liste darf nicht als Ergebnis der neuen Suche durchgehen
      setDaten(null);
      setGeladener(null);
      setFehler(getErrorMessage(error));
    } finally {
      if (mounted.current && nummer === folge.current) setLoading(false);
    }
  }, []);

  const anfang = useRef(filter);
  useEffect(() => {
    if (initialGeladen.current) return;
    initialGeladen.current = true;
    void laden(anfang.current);
  }, [laden]);

  useEffect(() => {
    if (mitarbeiterGeladen.current) return;
    mitarbeiterGeladen.current = true;
    // Auch ausgetretene Mitarbeiter: ihre Änderungen stehen weiter in der Zeitachse
    getMitarbeiterListe(true)
      .then((liste) => {
        if (mounted.current) setMitarbeiterOptionen(liste);
      })
      .catch(() => {
        if (mounted.current) setMitarbeiterFehler(true);
      });
  }, []);

  const verschieben = (tage: number) => {
    // Ohne Datum gibt es nichts zu verschieben; es gilt dann der Standardzeitraum
    const basis = filter.von && filter.bis ? filter : standardFilter();
    const neu = {
      ...filter,
      von: verschiebeTag(basis.von, tage),
      bis: verschiebeTag(basis.bis, tage),
    };
    setFilter(neu);
    void laden(neu);
  };

  return (
    <ForensikZeitachse
      filter={filter}
      mitarbeiterOptionen={mitarbeiterOptionen}
      mitarbeiterFehler={mitarbeiterFehler}
      geaendert={geladener !== null && !gleicherFilter(filter, geladener)}
      loading={loading}
      fehler={fehler}
      daten={daten}
      onFilter={(aenderung) => setFilter((bisher) => ({ ...bisher, ...aenderung }))}
      onSuchen={() => void laden(filter)}
      onVerschieben={verschieben}
    />
  );
}
