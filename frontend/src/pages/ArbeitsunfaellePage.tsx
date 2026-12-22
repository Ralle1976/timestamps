/**
 * ArbeitsunfaellePage (MS 15)
 * Uebersicht der Unfall-Dokumentationen mit Status-Filter; Detailansicht mit
 * BG-Meldung / Abschluss / Storno / PDF. Erfassung ueber UnfallForm,
 * Hintergrund: routers/arbeitsunfaelle.py (SGB VII §193).
 */

import React, { useCallback, useEffect, useState } from "react";
import { Plus } from "lucide-react";

import { BereichsHistorieButton } from "../components/audit";
import { BereichsLeitfaden, Button, Card, ErrorBanner } from "../components/common";
import { MainLayout } from "../layouts";
import { UnfallDetail, UnfallForm } from "../components/arbeitsunfall";
import { useAuth } from "../hooks";
import {
  fetchArbeitsunfaelle,
  getErrorMessage,
  getMitarbeiterOptionen,
} from "../services";
import type { Arbeitsunfall, ArbeitsunfallStatus } from "../types";
import type { MitarbeiterOption } from "../services/kalenderService";

const STATUS_CHIP: Record<
  ArbeitsunfallStatus,
  { label: string; klasse: string }
> = {
  erfasst: { label: "Erfasst", klasse: "bg-yellow-100 text-yellow-800" },
  gemeldet: { label: "BG-gemeldet", klasse: "bg-green-100 text-green-800" },
  abgeschlossen: {
    label: "Abgeschlossen",
    klasse: "bg-primary-100 text-primary-ink",
  },
  storniert: { label: "Storniert", klasse: "bg-red-100 text-red-800" },
};

const STATUS_FILTER: { wert: StatusFilter; label: string }[] = [
  { wert: "", label: "Alle Status" },
  { wert: "erfasst", label: "Erfasst" },
  { wert: "gemeldet", label: "BG-gemeldet" },
  { wert: "abgeschlossen", label: "Abgeschlossen" },
  { wert: "storniert", label: "Storniert" },
];

/** '' = alle Status. */
type StatusFilter = "" | ArbeitsunfallStatus;

export const ArbeitsunfaellePage: React.FC = () => {
  const { user, isReadOnly } = useAuth();
  const canWrite = !(isReadOnly || user?.rolle === "pruefer_readonly");
  const [liste, setListe] = useState<Arbeitsunfall[]>([]);
  const [mitarbeiter, setMitarbeiter] = useState<MitarbeiterOption[]>([]);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("");
  const [ausgewaehlt, setAusgewaehlt] = useState<Arbeitsunfall | null>(null);
  const [neu, setNeu] = useState(false);
  const [lade, setLade] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);

  const laden = useCallback(async () => {
    setLade(true);
    try {
      const [eintrage, personen] = await Promise.all([
        fetchArbeitsunfaelle(
          statusFilter ? { status: statusFilter } : undefined,
        ),
        getMitarbeiterOptionen(),
      ]);
      setListe(eintrage);
      setMitarbeiter(personen);
      setFehler(null);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLade(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void laden();
  }, [laden]);

  /** Detail-Aktionen (Meldung/Abschluss/Storno/Edit) spiegeln sich in der Liste. */
  const geaendert = (u: Arbeitsunfall) =>
    setListe((alt) => alt.map((e) => (e.id === u.id ? u : e)));

  return (
    <MainLayout>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold text-ink">
              Arbeitsunfälle
            </h1>
            <select
              aria-label="Nach Status filtern"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as StatusFilter)}
              className="rounded-md border border-ink-border px-2 py-1.5 text-sm"
            >
              {STATUS_FILTER.map((f) => (
                <option key={f.label} value={f.wert}>
                  {f.label}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <BereichsHistorieButton bereich="arbeitsunfaelle" label="Änderungshistorie Unfälle" />
            {canWrite && (
              <Button size="sm" onClick={() => setNeu(true)}>
                <Plus className="me-1 h-4 w-4" />
                Neu
              </Button>
            )}
          </div>
        </div>

        <BereichsLeitfaden
          kurzbeschreibung="Gesetzliche Dokumentation von Arbeits- und Wegeunfällen nach SGB VII §193 (immer aktiv, unabhängig von der Branchenauswahl)."
          schritte={[
            'Bei Arbeitsunfähigkeit > 3 Kalendertage (oder Todesfolge sofort) gilt die 3-Tage-Meldefrist an die Berufsgenossenschaft.',
            'Unfall erfassen, BG-Meldung markieren und den deterministischen PDF-Nachweis mit SHA-256 archivieren.',
            'Fehlerhafte Einträge werden nach GoBD mit Begründung storniert, niemals gelöscht.',
          ]}
        />

        {fehler && <ErrorBanner message={fehler} />}

        {canWrite && neu ? (
          <Card>
            <h2 className="mb-4 text-lg font-semibold text-ink">
              Neue Unfall-Dokumentation
            </h2>
            <UnfallForm
              mitarbeiter={mitarbeiter}
              onGespeichert={(u) => {
                setNeu(false);
                setAusgewaehlt(u);
                void laden();
              }}
              onAbbrechen={() => setNeu(false)}
            />
          </Card>
        ) : ausgewaehlt ? (
          <UnfallDetail
            unfall={ausgewaehlt}
            mitarbeiter={mitarbeiter}
            onGeaendert={geaendert}
            onZurueck={() => setAusgewaehlt(null)}
          />
        ) : (
          <>
            {lade && <p className="text-sm text-ink-muted">Lade …</p>}
            {!lade && liste.length === 0 && (
              <Card>
                <p className="text-sm text-ink-muted">
                  Keine Unfall-Dokumentationen vorhanden.
                </p>
              </Card>
            )}
            {!lade && liste.length > 0 && (
              <Card className="overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200 text-sm">
                  <thead>
                    <tr className="text-left text-xs uppercase tracking-wide text-ink-muted">
                      <th className="px-3 py-2">Nummer</th>
                      <th className="px-3 py-2">Person</th>
                      <th className="px-3 py-2">Zeitpunkt</th>
                      <th className="px-3 py-2">Ort</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2">Meldepflicht</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {liste.map((u) => {
                      const chip = STATUS_CHIP[u.status];
                      return (
                        <tr
                          key={u.id}
                          onClick={() => setAusgewaehlt(u)}
                          className="cursor-pointer hover:bg-surface-sunken"
                          data-testid="unfall-row"
                        >
                          <td className="px-3 py-2 font-mono text-xs">
                            {u.unfall_nummer}
                          </td>
                          <td className="px-3 py-2">{u.betroffener_name}</td>
                          <td className="px-3 py-2">
                            {new Date(u.ereignis_zeitpunkt).toLocaleString(
                              "de-DE",
                            )}
                          </td>
                          <td className="px-3 py-2">{u.ort}</td>
                          <td className="px-3 py-2">
                            <span
                              className={`rounded-full px-2 py-0.5 text-xs font-medium ${chip.klasse}`}
                            >
                              {chip.label}
                            </span>
                          </td>
                          <td className="px-3 py-2">
                            {u.meldepflichtig ? "Ja" : "Nein"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </Card>
            )}
          </>
        )}
      </div>
    </MainLayout>
  );
};
