/**
 * KalenderPage — umschaltbare Ansichten fuer beliebige Zeitraeume (MS 11).
 *
 * Tag | Liste | Wochenkalender (Mo–So) | Monatsraster | Team-/Kolonnen-Matrix.
 * Die Matrix ist Sachbearbeitern vorbehalten (Backend: require_admin).
 * Die eigene Ansicht laedt die Historie des Zeitraums; die Matrix kommt
 * serverseitig inkl. Fehlbuchungen und Export-Sperre.
 */

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { CalendarRange, Users } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Card, CardContent, CardHeader, ErrorBanner, InfoTooltip, Spinner } from '../components/common';
import {
  AnsichtUmschalter,
  ListeAnsicht,
  MonatsRaster,
  ScopeAuswahl,
  TagesAnsicht,
  TeamMatrix,
  WochenKalender,
  ZeitraumWaehler,
} from '../components/kalender';
import {
  scopeKolonneId,
  scopeOptionen,
  type MatrixScope,
  type ScopeOption,
} from '../components/kalender/scope';
import { useAuth } from '../hooks';
import {
  getActiveTeams,
  getErrorMessage,
  getMitarbeiterOptionen,
  getTeamMatrix,
  getTimeEntries,
} from '../services';
import { formatDate } from '../utils';
import {
  entryLocalDate,
  monthsInRange,
  parseLocalDate,
  standardAnsicht,
  toIsoDate,
  weeksIntersecting,
  type KalenderAnsicht,
} from '../utils/kalender';
import type { TeamMatrix as TeamMatrixTyp, ZeitEntry } from '../types';

function standardZeitraum(): { von: string; bis: string } {
  const heute = new Date();
  return {
    von: toIsoDate(new Date(heute.getFullYear(), heute.getMonth(), 1)),
    bis: toIsoDate(new Date(heute.getFullYear(), heute.getMonth() + 1, 0)),
  };
}

const MAX_EINTRAEGE = 1000;

export const KalenderPage: React.FC = () => {
  const { user, isAdmin, isKolonnenführer } = useAuth();
  const teamErlaubt = isAdmin || isKolonnenführer;

  const [{ von, bis }, setZeitraum] = useState(standardZeitraum);
  // Standard je Rolle: die Verwaltung startet im Team, alle anderen in der
  // Woche. Ein bewusstes Umschalten bleibt danach bestehen.
  const [ansicht, setAnsicht] = useState<KalenderAnsicht>(() =>
    standardAnsicht(user?.rolle)
  );
  const [scope, setScope] = useState<MatrixScope>({ art: 'alle' });
  const [scopeAuswahl, setScopeAuswahl] = useState<ScopeOption[]>([]);
  const [entries, setEntries] = useState<ZeitEntry[]>([]);
  const [matrix, setMatrix] = useState<TeamMatrixTyp | null>(null);
  const [laedt, setLaedt] = useState(false);
  const [matrixLaedt, setMatrixLaedt] = useState(false);
  const [scopeLaedt, setScopeLaedt] = useState(false);
  const [scopeGeladen, setScopeGeladen] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [matrixFehler, setMatrixFehler] = useState<string | null>(null);
  const [scopeFehler, setScopeFehler] = useState<string | null>(null);

  const zeitraumGueltig = bis >= von;

  const laden = useCallback(async () => {
    if (!zeitraumGueltig) return;
    setLaedt(true);
    setFehler(null);
    try {
      const daten = await getTimeEntries({
        von_datum: von,
        bis_datum: bis,
        limit: MAX_EINTRAEGE,
      });
      setEntries(daten);
    } catch (error) {
      setFehler(getErrorMessage(error));
      setEntries([]);
    } finally {
      setLaedt(false);
    }
  }, [von, bis, zeitraumGueltig]);

  useEffect(() => {
    laden();
  }, [laden]);

  // Auswahloptionen fuer den Matrix-Umfang (einmal je Sitzung der Seite).
  useEffect(() => {
    if (!teamErlaubt || scopeGeladen) return;
    let aktiv = true;
    setScopeLaedt(true);
    setScopeFehler(null);
    // Die Kolonnennamen sind optional: ohne sie bleibt die Kolonne ueber ihre
    // Mitarbeiterzahl benannt — die Auswahl selbst funktioniert trotzdem.
    Promise.all([getMitarbeiterOptionen(), getActiveTeams().catch(() => [])])
      .then(([mitarbeiter, kolonnen]) => {
        if (!aktiv) return;
        setScopeAuswahl(scopeOptionen(mitarbeiter, kolonnen));
        setScopeGeladen(true);
      })
      .catch((error) => {
        if (aktiv) setScopeFehler(getErrorMessage(error));
      })
      .finally(() => {
        if (aktiv) setScopeLaedt(false);
      });
    return () => {
      aktiv = false;
    };
  }, [teamErlaubt, scopeGeladen]);

  useEffect(() => {
    if (ansicht !== 'team' || !teamErlaubt || !zeitraumGueltig) return;
    let aktiv = true;
    setMatrixLaedt(true);
    setMatrixFehler(null);
    getTeamMatrix(von, bis, scopeKolonneId(scope))
      .then((daten) => {
        if (aktiv) setMatrix(daten);
      })
      .catch((error) => {
        if (aktiv) {
          setMatrixFehler(getErrorMessage(error));
          setMatrix(null);
        }
      })
      .finally(() => {
        if (aktiv) setMatrixLaedt(false);
      });
    return () => {
      aktiv = false;
    };
  }, [ansicht, teamErlaubt, von, bis, zeitraumGueltig, scope]);

  const entriesByDay = useMemo(() => {
    const gruppe: Record<string, ZeitEntry[]> = {};
    for (const entry of entries) {
      const tag = entryLocalDate(entry.timestamp);
      gruppe[tag] = [...(gruppe[tag] ?? []), entry];
    }
    return gruppe;
  }, [entries]);

  const wochen = useMemo(
    () => (zeitraumGueltig ? weeksIntersecting(parseLocalDate(von), parseLocalDate(bis)) : []),
    [von, bis, zeitraumGueltig]
  );
  const monate = useMemo(
    () => (zeitraumGueltig ? monthsInRange(parseLocalDate(von), parseLocalDate(bis)) : []),
    [von, bis, zeitraumGueltig]
  );

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="flex items-center gap-2 text-3xl font-bold text-gray-900">
              <CalendarRange className="h-7 w-7 text-blue-600" aria-hidden />
              Kalender
            </h1>
            <p className="mt-1 max-w-2xl text-gray-600">
              Beliebige Zeiträume in fünf Ansichten: Tag, Liste, Wochenkalender
              (Mo–So), Monatsraster und Team-Matrix mit Status, Fehlbuchungen und
              Export-Sperre.
            </p>
          </div>
          <InfoTooltip
            title="Zeitraum & Ansichten"
            text="Der Zeitraum ist frei wählbar (z. B. 01.11.–28.12.). Die Tagesansicht listet jeden Tag mit Status und Nettozeit, die Wochenansicht zeigt Zeitblöcke von oben nach unten, die Matrix je Mitarbeiter eine Zelle pro Tag. Ein Schloss in der Zelle bedeutet: offener Korrekturantrag — der Tag ist für den Export gesperrt."
            align="right"
          />
        </div>

        <Card>
          <CardHeader>
            <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
              <AnsichtUmschalter
                ansicht={ansicht}
                onChange={setAnsicht}
                teamErlaubt={teamErlaubt}
              />
              <ZeitraumWaehler
                von={von}
                bis={bis}
                onChange={(neuesVon, neuesBis) => setZeitraum({ von: neuesVon, bis: neuesBis })}
              />
            </div>
          </CardHeader>
          <CardContent>
            <ErrorBanner message={fehler} className="mb-3" />

            {!zeitraumGueltig ? (
              <p className="py-6 text-center text-sm text-red-700">
                Bitte einen gültigen Zeitraum wählen.
              </p>
            ) : ansicht === 'team' ? (
              !teamErlaubt ? (
                <div className="flex flex-col items-center gap-2 py-10 text-center text-gray-600">
                  <Users className="h-8 w-8 text-gray-400" aria-hidden />
                  <p className="text-sm font-medium">Team-Matrix ist Sachbearbeitern vorbehalten</p>
                  <p className="text-xs">Admin oder Kolonnenführer sehen hier alle Mitarbeiter.</p>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <ScopeAuswahl
                      scope={scope}
                      optionen={scopeAuswahl}
                      onChange={setScope}
                      disabled={scopeLaedt}
                    />
                    <p className="text-xs text-gray-500">
                      Die Matrix filtert nach Kolonne — einzelne Mitarbeiter kann
                      das Backend nicht filtern.
                    </p>
                  </div>
                  <ErrorBanner message={scopeFehler} />
                  {matrixLaedt ? (
                    <Spinner size="md" />
                  ) : matrixFehler ? (
                    <ErrorBanner message={matrixFehler} />
                  ) : matrix ? (
                    <TeamMatrix matrix={matrix} />
                  ) : (
                    <p className="py-6 text-center text-sm text-gray-600">
                      Keine Matrix-Daten verfügbar.
                    </p>
                  )}
                </div>
              )
            ) : laedt ? (
              <Spinner size="md" />
            ) : ansicht === 'tag' ? (
              <TagesAnsicht entries={entries} von={von} bis={bis} />
            ) : ansicht === 'liste' ? (
              <ListeAnsicht entries={entries} von={von} bis={bis} />
            ) : ansicht === 'woche' ? (
              <div className="space-y-8">
                {wochen.map((woche) => (
                  <section key={toIsoDate(woche[0])} aria-label={`Woche ab ${toIsoDate(woche[0])}`}>
                    <h3 className="mb-2 text-sm font-semibold text-gray-900">
                      Woche {formatDate(toIsoDate(woche[0]))} – {formatDate(toIsoDate(woche[6]))}
                    </h3>
                    <WochenKalender tage={woche} entriesByDay={entriesByDay} von={von} bis={bis} />
                  </section>
                ))}
              </div>
            ) : (
              <MonatsRaster monate={monate} entriesByDay={entriesByDay} von={von} bis={bis} />
            )}

            {ansicht !== 'team' && entries.length >= MAX_EINTRAEGE && (
              <p className="mt-3 rounded border border-amber-200 bg-amber-50 p-2 text-xs text-amber-900">
                Die Ansicht zeigt die ersten {MAX_EINTRAEGE} Einträge des Zeitraums. Für ältere
                Daten bitte den Zeitraum verkleinern.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </MainLayout>
  );
};
