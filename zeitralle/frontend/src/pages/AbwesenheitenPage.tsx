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
import { AbwesenheitsMatrix } from '../components/urlaub/AbwesenheitsMatrix';
import { useAuth } from '../hooks';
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
  const [jahr, setJahr] = useState(() => new Date().getFullYear());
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
      setError(getErrorMessage(e));
    }
  }, [jahr]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const ferien = useMemo(() => katalog?.betriebsferien ?? [], [katalog]);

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
    } catch (e) {
      setError(getErrorMessage(e));
    }
  }, []);

  return (
    <MainLayout>
      <div className="space-y-6">
        {/* Seitenkopf */}
        <div className="flex flex-col gap-3 rounded-lg border border-[#D8D2C6] border-l-[3px] border-l-[#C2410C] bg-white px-4 py-4 shadow-[0_1px_2px_rgba(0,0,0,0.05)] sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div>
            <div className="flex items-center gap-2">
              <Palmtree className="h-5 w-5 text-[#C2410C]" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight text-[#1C1B18]">
                Abwesenheiten &amp; Betriebsferien
              </h1>
            </div>
            <p className="mt-0.5 text-sm text-[#5E5A50]">
              Zeitachsen-Übersicht, Fehlzeiten-Katalog mit Lohn-Wertung (EFZG / BUrlG) und Betriebssperrzeiten.
            </p>
          </div>
          <label className="inline-flex min-h-[40px] items-center gap-2 rounded-md border border-[#8A8375]/60 bg-[#F7F5F0] px-3 py-1.5 text-sm text-[#1C1B18]">
            <span className="font-medium text-[#5E5A50]">Jahr</span>
            <input
              type="number"
              min={2000}
              max={2100}
              value={jahr}
              onChange={(e) => setJahr(Number(e.target.value))}
              className="w-20 rounded border border-[#D8D2C6] bg-white px-2 py-0.5 text-sm font-semibold tabular-nums text-[#1C1B18]"
              aria-label="Jahr"
            />
          </label>
        </div>

        {error && <ErrorBanner message={error} />}

        {/* Mitarbeiter-Zeitachsen-Matrix direkt auf der Abwesenheiten-Seite */}
        <AbwesenheitsMatrix initialSpanne="2w" compactTitle />

        {/* Betriebsferien */}
        <section
          aria-labelledby="ferien-heading"
          className="space-y-3 rounded-lg border border-[#D8D2C6] bg-white p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
        >
          <div className="flex items-center gap-2">
            <CalendarOff className="h-4 w-4 text-[#C2410C]" aria-hidden="true" />
            <h2 id="ferien-heading" className="text-lg font-semibold text-[#1C1B18]">
              Betriebsferien {jahr}
            </h2>
          </div>

          {ferien.length === 0 ? (
            <p className="text-sm text-[#5E5A50]">Keine Betriebsferien für {jahr} hinterlegt.</p>
          ) : (
            <ul className="divide-y divide-[#D8D2C6] rounded-md border border-[#D8D2C6]">
              {ferien.map((f) => (
                <li key={f.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-sm">
                  <div>
                    <span className="font-semibold text-[#1C1B18]">{f.bezeichnung}</span>
                    <span className="ml-2 text-[#5E5A50] tabular-nums">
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
                      <Trash2 className="h-4 w-4" aria-hidden="true" /> Löschen
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}

          {isAdmin && (
            <form
              onSubmit={ferienAnlegen}
              className="flex flex-wrap items-end gap-3 rounded-md border border-[#D8D2C6] bg-[#F7F5F0] p-3.5"
            >
              <label className="text-xs font-medium text-[#1C1B18]">
                Von
                <input
                  type="date"
                  value={fVon}
                  onChange={(e) => setFVon(e.target.value)}
                  className="mt-1 block min-h-[40px] rounded border border-[#8A8375]/60 bg-white px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="text-xs font-medium text-[#1C1B18]">
                Bis
                <input
                  type="date"
                  value={fBis}
                  onChange={(e) => setFBis(e.target.value)}
                  className="mt-1 block min-h-[40px] rounded border border-[#8A8375]/60 bg-white px-2.5 py-1.5 text-sm"
                />
              </label>
              <label className="text-xs font-medium text-[#1C1B18]">
                Bezeichnung
                <input
                  type="text"
                  value={fName}
                  onChange={(e) => setFName(e.target.value)}
                  placeholder="z. B. Betriebsruhe Winter"
                  maxLength={200}
                  className="mt-1 block min-h-[40px] rounded border border-[#8A8375]/60 bg-white px-2.5 py-1.5 text-sm"
                />
              </label>
              <Button type="submit">
                <Plus className="h-4 w-4" aria-hidden="true" /> Betriebsferien anlegen
              </Button>
              {fFehler && <p className="w-full text-sm text-[#B91C1C]">{fFehler}</p>}
            </form>
          )}
          <p className="text-xs text-[#5E5A50]">
            Betriebsferien sperren den Betrieb vollständig: Tage zählen nicht als Arbeitstage für den Urlaubskonto-Verbrauch.
          </p>
        </section>

        {/* Abwesenheitskatalog als strukturierte Tabelle */}
        <section
          aria-labelledby="katalog-heading"
          className="space-y-3 rounded-lg border border-[#D8D2C6] bg-white p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="katalog-heading" className="text-lg font-semibold text-[#1C1B18]">
              Abwesenheitskatalog &amp; Lohn-Wertung
            </h2>
            <span className="text-xs text-[#5E5A50] tabular-nums">
              {(katalog?.katalog ?? []).length} Arten im Mandanten
            </span>
          </div>

          <div className="overflow-x-auto rounded-md border border-[#D8D2C6]">
            <table className="min-w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-[#D8D2C6] bg-[#EFEBE3] text-left text-xs font-semibold text-[#1C1B18]">
                  <th className="px-3.5 py-2.5">Kürzel &amp; Art</th>
                  <th className="px-3 py-2.5">Kategorie</th>
                  <th className="px-3 py-2.5">Lohn-Wertung</th>
                  <th className="px-3 py-2.5">Workflow</th>
                  {isAdmin && <th className="px-3.5 py-2.5 text-right">Status</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D2C6]">
                {(katalog?.katalog ?? []).map((art) => {
                  const style = fehlzeitStyleFuer(art.code);
                  return (
                    <tr
                      key={art.code}
                      className={art.aktiv ? 'bg-white hover:bg-[#F7F5F0]/70' : 'bg-[#F7F5F0] opacity-60'}
                    >
                      <td className="px-3.5 py-2.5">
                        <div className="flex items-start gap-2.5">
                          <span
                            className={`mt-0.5 inline-flex min-w-[28px] shrink-0 items-center justify-center rounded border px-1.5 py-0.5 text-[11px] font-bold leading-none ${style.badgeClass}`}
                          >
                            {style.kuerzel}
                          </span>
                          <div>
                            <div className="font-semibold text-[#1C1B18]">{art.bezeichnung}</div>
                            {art.hinweis && (
                              <p className="mt-0.5 text-xs text-[#5E5A50]">{art.hinweis}</p>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-2.5 text-xs text-[#5E5A50]">
                        {KATEGORIE_LABEL[art.kategorie] ?? art.kategorie}
                      </td>
                      <td className="px-3 py-2.5">
                        <span
                          className={
                            art.bezahlt
                              ? 'inline-flex rounded border border-[#15803D]/30 bg-[#F0FDF4] px-2 py-0.5 text-xs font-medium text-[#15803D]'
                              : 'inline-flex rounded border border-[#A16207]/30 bg-[#FEFCE8] px-2 py-0.5 text-xs font-medium text-[#A16207]'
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
                          <span className="ml-1.5 text-xs text-[#5E5A50] tabular-nums">
                            (max. {art.max_tage_jahr} T/J)
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-xs text-[#5E5A50]">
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
                            {art.aktiv ? <Ban className="h-3.5 w-3.5" /> : <RotateCcw className="h-3.5 w-3.5" />}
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
