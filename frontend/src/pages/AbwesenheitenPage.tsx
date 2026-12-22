/**
 * AbwesenheitenPage (MS 12 — Redesign Handwerk-Cockpit)
 * - Horizontale Mitarbeiter-Zeitachsen-Matrix (Urlaub & Fehlzeiten auf einen Blick)
 * - DACH-Abwesenheitskatalog mit Lohn-Wertung (inkl. Krank ohne LFZ > 6 W. & Überstundenabbau)
 * - Mandantweite Betriebsferien
 */

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Palmtree, Ban, RotateCcw, Trash2, Plus, CalendarOff } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, ErrorBanner } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { AbwesenheitsMatrix } from '../components/urlaub/AbwesenheitsMatrix';
import { useAuth, useJahrFeld } from '../hooks';
import { getErrorMessage } from '../services';
import {
  getJahresKatalog,
  updateAbwesenheitsart,
  createBetriebsferien,
  deleteBetriebsferien,
  type Abwesenheitsart,
  type Betriebsferien,
  type JahresKatalog,
} from '../services/abwesenheitService';
import { fehlzeitStyleFuer } from '../utils/fehlzeiten';

const KATEGORIE_LABEL: Record<string, string> = {
  urlaub: 'Urlaub',
  krank: 'Krankheit',
  bildung: 'Bildung',
  schutz: 'Schutzzeiten',
  ausgleich: 'Zeitkonto / Ausgleich',
  sonstiges: 'Sonstiges',
};

export const AbwesenheitenPage: React.FC = () => {
  const { isAdmin } = useAuth();
  const { jahr, jahrText, onJahrChange, onJahrBlur } = useJahrFeld();
  const [katalog, setKatalog] = useState<JahresKatalog | null>(null);
  const [error, setError] = useState('');
  const [busyCode, setBusyCode] = useState<string | null>(null);

  // Betriebsferien-Form
  const [fVon, setFVon] = useState('');
  const [fBis, setFBis] = useState('');
  const [fName, setFName] = useState('');
  const [fFehler, setFFehler] = useState('');

  const laden = useCallback(async () => {
    setError('');
    try {
      setKatalog(await getJahresKatalog(jahr));
    } catch (e) {
      setKatalog(null);
      setError(getErrorMessage(e));
    }
  }, [jahr]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const ferien = useMemo(() => katalog?.betriebsferien ?? [], [katalog]);

  // Die Matrix zeigt die Betriebsferien: Ändern sie sich, muss sie neu lesen (#221).
  const [ferienVersion, setFerienVersion] = useState(0);

  const toggleAktiv = useCallback(async (art: Abwesenheitsart) => {
    setBusyCode(art.code);
    setError('');
    try {
      const neu = await updateAbwesenheitsart(art.code, { aktiv: !art.aktiv });
      setKatalog((prev) =>
        prev
          ? { ...prev, katalog: prev.katalog.map((a) => (a.code === neu.code ? neu : a)) }
          : prev
      );
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusyCode(null);
    }
  }, []);

  const ferienAnlegen = useCallback(
    async (ev: React.FormEvent) => {
      ev.preventDefault();
      setFFehler('');
      if (!fVon || !fBis) {
        setFFehler('Bitte Von- und Bis-Datum angeben.');
        return;
      }
      try {
        const neu = await createBetriebsferien({
          von_datum: fVon,
          bis_datum: fBis,
          bezeichnung: fName || undefined,
        });
        setKatalog((prev) =>
          prev
            ? {
                ...prev,
                betriebsferien: [...prev.betriebsferien, neu].sort((a, b) =>
                  a.von_datum.localeCompare(b.von_datum)
                ),
              }
            : prev
        );
        setFVon('');
        setFBis('');
        setFName('');
        setFerienVersion((v) => v + 1);
      } catch (e) {
        setFFehler(getErrorMessage(e));
      }
    },
    [fVon, fBis, fName]
  );

  const ferienLoeschen = useCallback(async (item: Betriebsferien) => {
    setError('');
    try {
      await deleteBetriebsferien(item.id);
      setKatalog((prev) =>
        prev ? { ...prev, betriebsferien: prev.betriebsferien.filter((f) => f.id !== item.id) } : prev
      );
      setFerienVersion((v) => v + 1);
    } catch (e) {
      setError(getErrorMessage(e));
    }
  }, []);

  return (
    <MainLayout>
      <div className="space-y-6">
        {/* Seitenkopf */}
        <div className="flex flex-col gap-3 rounded-lg border border-ink-border border-l-[3px] border-l-primary-600 bg-surface px-4 py-4 shadow-[0_1px_2px_rgba(0,0,0,0.05)] sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div>
            <div className="flex items-center gap-2">
              <Palmtree className="h-5 w-5 text-primary-ink" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight text-ink">
                Abwesenheiten &amp; Betriebsferien
              </h1>
            </div>
            <p className="mt-0.5 text-sm text-ink-muted">
              Zeitachsen-Übersicht, Fehlzeiten-Katalog mit Lohn-Wertung (EFZG / BUrlG) und Betriebssperrzeiten.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex min-h-[40px] items-center gap-2 rounded-md border border-ink-strong/60 bg-surface-canvas px-3 py-1.5 text-sm text-ink">
              <span className="font-medium text-ink-muted">Jahr</span>
              <input
                type="number"
                min={2000}
                max={2100}
                value={jahrText}
                onChange={onJahrChange}
                onBlur={onJahrBlur}
                className="w-20 rounded border border-ink-border bg-surface px-2 py-0.5 text-sm font-semibold tabular-nums text-ink"
                aria-label="Jahr"
              />
            </label>
            <ScenarioPickerLauncher variant="compact" initialCategory="zeiterfassung" buttonLabel="Assistent" />
          </div>
        </div>

        {error && <ErrorBanner message={error} />}

        {/* Mitarbeiter-Zeitachsen-Matrix direkt auf der Abwesenheiten-Seite */}
        <AbwesenheitsMatrix initialSpanne="2w" compactTitle reloadKey={ferienVersion} />

        {/* Betriebsferien */}
        <section
          aria-labelledby="ferien-heading"
          className="space-y-3 rounded-lg border border-ink-border bg-surface p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
        >
          <div className="flex items-center gap-2">
            <CalendarOff className="h-4 w-4 text-primary-ink" aria-hidden="true" />
            <h2 id="ferien-heading" className="text-lg font-semibold text-ink">
              Betriebsferien {jahr}
            </h2>
          </div>

          {ferien.length === 0 ? (
            <p className="text-sm text-ink-muted">Keine Betriebsferien für {jahr} hinterlegt.</p>
          ) : (
            <ul className="divide-y divide-ink-border rounded-md border border-ink-border">
              {ferien.map((f) => (
                <li key={f.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-sm">
                  <div>
                    <span className="font-semibold text-ink">{f.bezeichnung}</span>
                    <span className="ms-2 text-ink-muted tabular-nums">
                      {f.von_datum} – {f.bis_datum}
                    </span>
                  </div>
                  {isAdmin && (
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => ferienLoeschen(f)}
                      aria-label={`${f.bezeichnung} löschen`}
                    >
                      <Trash2 className="me-1.5 h-4 w-4" aria-hidden="true" /> Löschen
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}

          {isAdmin && (
            <form
              onSubmit={ferienAnlegen}
              className="flex flex-wrap items-end gap-3 rounded-md border border-ink-border bg-surface-canvas p-3.5"
            >
              <label className="text-xs font-medium text-ink">
                Von
                <input
                  type="date"
                  value={fVon}
                  onChange={(e) => setFVon(e.target.value)}
                  className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="text-xs font-medium text-ink">
                Bis
                <input
                  type="date"
                  value={fBis}
                  onChange={(e) => setFBis(e.target.value)}
                  className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="text-xs font-medium text-ink">
                Bezeichnung
                <input
                  type="text"
                  value={fName}
                  onChange={(e) => setFName(e.target.value)}
                  placeholder="z. B. Betriebsruhe Winter"
                  maxLength={200}
                  className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                />
              </label>
              <Button type="submit">
                <Plus className="me-1.5 h-4 w-4" aria-hidden="true" /> Betriebsferien anlegen
              </Button>
              {fFehler && <p className="w-full text-sm text-danger-600">{fFehler}</p>}
            </form>
          )}
          <p className="text-xs text-ink-muted">
            Betriebsferien sperren den Betrieb vollständig: Tage zählen nicht als Arbeitstage für den Urlaubskonto-Verbrauch.
          </p>
        </section>

        {/* Abwesenheitskatalog als strukturierte Tabelle */}
        <section
          aria-labelledby="katalog-heading"
          className="space-y-3 rounded-lg border border-ink-border bg-surface p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="katalog-heading" className="text-lg font-semibold text-ink">
              Abwesenheitskatalog &amp; Lohn-Wertung
            </h2>
            <span className="text-xs text-ink-muted tabular-nums">
              {(katalog?.katalog ?? []).length} Arten im Mandanten
            </span>
          </div>

          <div
            tabIndex={0}
            role="region"
            aria-label="Abwesenheitskatalog"
            className="overflow-x-auto rounded-md border border-ink-border"
          >
            <table className="min-w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-ink-border bg-surface-sunken text-left text-xs font-semibold text-ink">
                  <th className="px-3.5 py-2.5">Kürzel &amp; Art</th>
                  <th className="px-3 py-2.5">Kategorie</th>
                  <th className="px-3 py-2.5">Lohn-Wertung</th>
                  <th className="px-3 py-2.5">Workflow</th>
                  {isAdmin && <th className="px-3.5 py-2.5 text-right">Status</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-border">
                {(katalog?.katalog ?? []).map((art) => {
                  const style = fehlzeitStyleFuer(art.code);
                  return (
                    <tr
                      key={art.code}
                      className={art.aktiv ? 'bg-surface hover:bg-surface-canvas/70' : 'bg-surface-canvas opacity-60'}
                    >
                      <td className="px-3.5 py-2.5">
                        <div className="flex items-start gap-2.5">
                          <span
                            className={`mt-0.5 inline-flex min-w-[28px] shrink-0 items-center justify-center rounded border px-1.5 py-0.5 text-[11px] font-bold leading-none ${style.badgeClass}`}
                          >
                            {style.kuerzel}
                          </span>
                          <div>
                            <div className="font-semibold text-ink">{art.bezeichnung}</div>
                            {art.hinweis && (
                              <p className="mt-0.5 text-xs text-ink-muted">{art.hinweis}</p>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-2.5 text-xs text-ink-muted">
                        {KATEGORIE_LABEL[art.kategorie] ?? art.kategorie}
                      </td>
                      <td className="px-3 py-2.5">
                        <span
                          className={
                            art.bezahlt
                              ? 'inline-flex rounded border border-success-600/30 bg-success-50 px-2 py-0.5 text-xs font-medium text-success-600'
                              : 'inline-flex rounded border border-warning-600/30 bg-warning-50 px-2 py-0.5 text-xs font-medium text-warning-600'
                          }
                        >
                          {art.code === 'krank_ohne_lfz'
                            ? 'Unbezahlt AG · Krankengeld'
                            : art.code === 'fza'
                              ? 'Zeitkonto-Abbau'
                              : art.bezahlt
                                ? 'Bezahlt'
                                : 'Unbezahlt'}
                        </span>
                        {art.max_tage_jahr != null && (
                          <span className="ms-1.5 text-xs text-ink-muted tabular-nums">
                            (max. {art.max_tage_jahr} T/J)
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-xs text-ink-muted">
                        {art.genehmigung_noetig ? 'Antrag (Genehmigung)' : 'Anzeige (§5 EFZG)'}
                      </td>
                      {isAdmin && (
                        <td className="px-3.5 py-2.5 text-right">
                          <Button
                            variant={art.aktiv ? 'secondary' : 'success'}
                            size="sm"
                            onClick={() => toggleAktiv(art)}
                            disabled={busyCode === art.code}
                            aria-label={art.aktiv ? `${art.bezeichnung} deaktivieren` : `${art.bezeichnung} aktivieren`}
                          >
                            {art.aktiv ? (
                              <Ban className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                            ) : (
                              <RotateCcw className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                            )}
                            {art.aktiv ? 'Deaktivieren' : 'Aktivieren'}
                          </Button>
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </MainLayout>
  );
};
