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
import { Card, CardContent, CardHeader, ErrorBanner, InfoTooltip, LogikCheckBanner, Spinner } from '../components/common';
import { auditTeamMatrix } from '../utils/logikAudit';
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
  LEERER_MATRIX_FILTER,
  collectMatrixFilterOptions,
  filterTeamMatrix,
  hatAktivenMatrixFilter,
  scopeKolonneId,
  scopeOptionen,
  type MatrixScope,
  type MitarbeiterMetaInfo,
  type ScopeOption,
  type TeamMatrixFilter,
} from '../components/kalender/scope';
import { useAuth } from '../hooks';
import {
  getActiveTeams,
  getErrorMessage,
  getMitarbeiterListe,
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
  const [matrixFilter, setMatrixFilter] = useState<TeamMatrixFilter>(LEERER_MATRIX_FILTER);
  const [mitarbeiterMeta, setMitarbeiterMeta] = useState<Map<string, MitarbeiterMetaInfo>>(
    () => new Map(),
  );
  const [alleKolonnen, setAlleKolonnen] = useState<{ id: string; name: string }[]>([]);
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
    const ladeMeta =
      isAdmin && typeof getMitarbeiterListe === 'function'
        ? getMitarbeiterListe(false).catch(() => [])
        : Promise.resolve([]);
    Promise.all([getMitarbeiterOptionen(), getActiveTeams().catch(() => []), ladeMeta])
      .then(([mitarbeiter, kolonnen, vollListe]) => {
        if (!aktiv) return;
        setScopeAuswahl(scopeOptionen(mitarbeiter, kolonnen));
        setAlleKolonnen(kolonnen.map((k) => ({ id: k.id, name: k.name })));
        const meta = new Map<string, MitarbeiterMetaInfo>();
        for (const m of mitarbeiter) {
          meta.set(m.id, { id: m.id, name: m.name, kolonne_id: m.kolonne_id ?? null });
        }
        for (const emp of vollListe) {
          meta.set(emp.id, {
            id: emp.id,
            name: emp.name,
            kolonne_id: emp.kolonne_id ?? null,
            abteilung: emp.abteilung ?? null,
          });
        }
        setMitarbeiterMeta(meta);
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
  }, [teamErlaubt, scopeGeladen, isAdmin]);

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

  const gefilterteMatrix = useMemo(
    () => (matrix ? filterTeamMatrix(matrix, matrixFilter, mitarbeiterMeta) : null),
    [matrix, matrixFilter, mitarbeiterMeta],
  );
  const matrixOptionen = useMemo(
    () => collectMatrixFilterOptions(matrix, mitarbeiterMeta),
    [matrix, mitarbeiterMeta],
  );
  const verfuegbareKolonnen = useMemo(() => {
    const merged = new Map<string, string>();
    for (const k of alleKolonnen) merged.set(k.id, k.name);
    for (const k of matrixOptionen.kolonnen) merged.set(k.id, k.name);
    return Array.from(merged.entries())
      .map(([id, name]) => ({ id, name }))
      .sort((a, b) => a.name.localeCompare(b.name, 'de'));
  }, [alleKolonnen, matrixOptionen.kolonnen]);
  const teamFindings = useMemo(
    () =>
      auditTeamMatrix({
        gesamtMitarbeiter: matrix?.mitarbeiter.length ?? 0,
        sichtbareMitarbeiter: gefilterteMatrix?.mitarbeiter.length ?? 0,
        kolonneFilter: matrixFilter.kolonneFilter,
        abteilungFilter: matrixFilter.abteilungFilter,
        mitarbeiterFilter: matrixFilter.mitarbeiterId,
        suchtext: matrixFilter.suchtext,
        mitarbeiterOhneKolonneAnzahl: matrixOptionen.ohneKolonneCount,
        eintraegeAnzahl: entries.length,
        maxEintraege: MAX_EINTRAEGE,
      }),
    [matrix, gefilterteMatrix, matrixFilter, matrixOptionen.ohneKolonneCount, entries.length],
  );

  const resetMatrixFilter = () => {
    setMatrixFilter(LEERER_MATRIX_FILTER);
    setScope({ art: 'alle' });
  };

  return (
    <MainLayout>
      <div className="min-w-0 space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="flex items-center gap-2 text-3xl font-bold text-ink">
              <CalendarRange className="h-7 w-7 text-primary-ink" aria-hidden />
              Kalender
            </h1>
            <p className="mt-1 max-w-2xl text-ink-muted">
              Beliebige Zeiträume in fünf Ansichten: Tag, Liste, Wochenkalender
              (Mo–So), Monatsraster und Team-Matrix mit Status, Fehlbuchungen und
              Export-Sperre.
            </p>
          </div>
          <InfoTooltip
            title="Zeitraum & Ansichten"
            text="Der Zeitraum ist frei wählbar (z. B. 01.11.–28.12.). Die Tagesansicht listet jeden Tag mit Status und Nettozeit, die Wochenansicht zeigt Zeitblöcke von oben nach unten, die Matrix je Mitarbeiter eine Zelle pro Tag. Ein Schloss in der Zelle bedeutet: offener Korrekturantrag — der Tag ist für den Export gesperrt. Antippen oder Klicken einer Zelle zeigt Fehlbuchungen, Hinweise und Sperrgrund der Zelle."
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
                <div className="flex flex-col items-center gap-2 py-10 text-center text-ink-muted">
                  <Users className="h-8 w-8 text-ink-muted" aria-hidden />
                  <p className="text-sm font-medium">Team-Matrix ist Sachbearbeitern vorbehalten</p>
                  <p className="text-xs">Admin oder Kolonnenführer sehen hier alle Mitarbeiter.</p>
                </div>
              ) : (
                <div className="min-w-0 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <ScopeAuswahl
                      scope={scope}
                      optionen={scopeAuswahl}
                      onChange={(naechsterScope) => {
                        setScope(naechsterScope);
                        setMatrixFilter((prev) => ({
                          ...prev,
                          kolonneFilter:
                            naechsterScope.art === 'kolonne' ? naechsterScope.kolonneId : '',
                        }));
                      }}
                      disabled={scopeLaedt}
                    />
                    {hatAktivenMatrixFilter(matrixFilter) && (
                      <button
                        type="button"
                        onClick={resetMatrixFilter}
                        className="min-h-[44px] rounded-md border border-ink-border bg-surface px-3 text-xs font-semibold text-ink hover:bg-surface-sunken"
                      >
                        Matrix-Filter zurücksetzen
                      </button>
                    )}
                  </div>
                  <ErrorBanner message={scopeFehler} />
                  {matrixLaedt ? (
                    <Spinner size="md" />
                  ) : matrixFehler ? (
                    <ErrorBanner message={matrixFehler} />
                  ) : gefilterteMatrix ? (
                    <TeamMatrix
                      matrix={gefilterteMatrix}
                      emptyText={
                        matrix && matrix.mitarbeiter.length > 0
                          ? '0 Treffer mit den gewählten Matrix-Filtern.'
                          : undefined
                      }
                      topControls={
                        <div className="space-y-3">
                          <div
                            className="grid grid-cols-1 gap-2 rounded-lg border border-ink-border bg-surface-sunken p-3 sm:grid-cols-2 lg:grid-cols-4"
                            aria-label="Team-Matrix-Filter"
                            data-testid="team-matrix-filter-bar"
                          >
                            <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                              <span>Kolonne / Ohne Kolonne</span>
                              <select
                                aria-label="Kolonne oder Ohne Kolonne"
                                data-testid="team-matrix-kolonne-filter"
                                value={matrixFilter.kolonneFilter}
                                onChange={(e) => {
                                  const val = e.target.value;
                                  setMatrixFilter((prev) => ({ ...prev, kolonneFilter: val }));
                                  if (!val || val === '__ohne__') {
                                    setScope({ art: 'alle' });
                                  } else {
                                    setScope({ art: 'kolonne', kolonneId: val });
                                  }
                                }}
                                className="min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-sm text-ink"
                              >
                                <option value="">Alle Kolonnen</option>
                                <option value="__ohne__">
                                  Ohne Kolonne ({matrixOptionen.ohneKolonneCount})
                                </option>
                                {verfuegbareKolonnen.map((k) => (
                                  <option key={k.id} value={k.id}>
                                    {k.name}
                                  </option>
                                ))}
                              </select>
                            </label>

                            <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                              <span>Abteilung</span>
                              <select
                                aria-label="Abteilung filtern"
                                data-testid="team-matrix-abteilung-filter"
                                value={matrixFilter.abteilungFilter}
                                onChange={(e) =>
                                  setMatrixFilter((prev) => ({
                                    ...prev,
                                    abteilungFilter: e.target.value,
                                  }))
                                }
                                className="min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-sm text-ink"
                              >
                                <option value="">
                                  {matrixOptionen.abteilungen.length > 0
                                    ? 'Alle Abteilungen'
                                    : 'Keine Abteilung gepflegt'}
                                </option>
                                {matrixOptionen.abteilungen.map((abt) => (
                                  <option key={abt} value={abt}>
                                    {abt}
                                  </option>
                                ))}
                              </select>
                            </label>

                            <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                              <span>Einzelner Mitarbeiter</span>
                              <select
                                aria-label="Mitarbeiter filtern"
                                data-testid="team-matrix-mitarbeiter-filter"
                                value={matrixFilter.mitarbeiterId}
                                onChange={(e) =>
                                  setMatrixFilter((prev) => ({
                                    ...prev,
                                    mitarbeiterId: e.target.value,
                                  }))
                                }
                                className="min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-sm text-ink"
                              >
                                <option value="">Alle Mitarbeiter ({matrixOptionen.mitarbeiter.length})</option>
                                {matrixOptionen.mitarbeiter.map((m) => (
                                  <option key={m.id} value={m.id}>
                                    {m.name}
                                    {m.kolonne_name ? ` (${m.kolonne_name})` : ' (ohne Kolonne)'}
                                  </option>
                                ))}
                              </select>
                            </label>

                            <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                              <span>Schnellsuche</span>
                              <input
                                type="search"
                                value={matrixFilter.suchtext}
                                onChange={(e) =>
                                  setMatrixFilter((prev) => ({ ...prev, suchtext: e.target.value }))
                                }
                                placeholder="Name oder Kolonne…"
                                aria-label="Mitarbeiter suchen"
                                data-testid="team-matrix-search"
                                className="min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-sm text-ink"
                              />
                            </label>
                          </div>

                          <LogikCheckBanner
                            findings={teamFindings}
                            onAction={(actionId) => {
                              if (actionId === 'reset-matrix-filter') resetMatrixFilter();
                            }}
                          />
                        </div>
                      }
                    />
                  ) : (
                    <p className="py-6 text-center text-sm text-ink-muted">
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
                {wochen.map((woche, idx) => {
                  const wocheIso = toIsoDate(woche[0]);
                  return (
                    <section key={wocheIso} aria-label={`Woche ab ${wocheIso}`}>
                      <h3 className="mb-2 text-sm font-semibold text-ink">
                        Woche {formatDate(wocheIso)} – {formatDate(toIsoDate(woche[6]))}
                      </h3>
                      <WochenKalender
                        tage={woche}
                        entriesByDay={entriesByDay}
                        von={von}
                        bis={bis}
                        storageKey={`kalender-wochenkalender-${wocheIso}`}
                        isPrimary={idx === 0}
                      />
                    </section>
                  );
                })}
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
