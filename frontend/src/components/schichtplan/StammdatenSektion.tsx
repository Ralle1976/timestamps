/**
 * StammdatenSektion — Schicht-Definitionen, 1-Klick-Vorlagen, Live-Validierung
 * & 14-Tage-Vorschau (POST /schichtplan/zyklen/validieren) sowie Gruppenanlage.
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import type { AxiosError } from 'axios';
import { AlertTriangle, CheckCircle2, Eye, Plus, Sparkles } from 'lucide-react';
import {
  createGruppe,
  createZyklus,
  validiereZyklus,
  type SchichtDefinition,
  type SchichtGruppe,
  type SchichtZyklus,
  type ZyklusValidierenResponse,
} from '../../services/schichtplanService';
import { Button } from '../common';
import { cn } from '../../utils';

const SCHICHTART_LABEL: Record<string, string> = {
  frueh: 'Früh',
  spaet: 'Spät',
  nacht: 'Nacht',
  wochenende: 'Wochenende',
};

interface SchichtVorlage {
  id: string;
  name: string;
  muster: string;
  kurztext: string;
}

const SCHICHT_VORLAGEN: SchichtVorlage[] = [
  {
    id: 'vollkonti',
    name: 'Vollkonti 2-2-2-4',
    muster: '2F-2S-2N-4FREI',
    kurztext: '10-Tage-Zyklus, 4 Gruppen (A–D)',
  },
  {
    id: 'dreischicht',
    name: '3-Schicht Wochenwechsel',
    muster: '5F-2FREI-5S-2FREI-5N-2FREI',
    kurztext: '21-Tage-Zyklus, Mo–Fr je Schichtart',
  },
  {
    id: 'zweischicht',
    name: '2-Schicht Früh/Spät',
    muster: '5F-2FREI-5S-2FREI',
    kurztext: '14-Tage-Zyklus ohne Nachtschicht',
  },
  {
    id: 'dauernacht',
    name: 'Dauernacht 4/3',
    muster: '4N-3FREI',
    kurztext: '7-Tage-Zyklus mit 3 Ruhetagen',
  },
];

interface Props {
  definitionen: SchichtDefinition[];
  zyklen: SchichtZyklus[];
  gruppen: SchichtGruppe[];
  kolonnen?: { id: string; name: string }[];
  isAdmin: boolean;
  onStammdatenChanged: () => void;
}

export const StammdatenSektion: React.FC<Props> = ({
  definitionen,
  zyklen,
  gruppen,
  kolonnen = [],
  isAdmin,
  onStammdatenChanged,
}) => {
  const [muster, setMuster] = useState('2F-2S-2N-4FREI');
  const [zyklusName, setZyklusName] = useState('Vollkonti 2-2-2-4');
  const [startdatum, setStartdatum] = useState('2026-12-01');
  const [gruppenName, setGruppenName] = useState('A');
  const [gruppenOffset, setGruppenOffset] = useState(0);
  const [zyklusFuerGruppe, setZyklusFuerGruppe] = useState('');
  const [kolonneFuerGruppe, setKolonneFuerGruppe] = useState('');
  const [kolonneAuswahlBeruehrt, setKolonneAuswahlBeruehrt] = useState(false);
  const [fehler, setFehler] = useState('');
  const [erfolg, setErfolg] = useState('');
  const [prueft, setPrueft] = useState(false);
  const [vorschau, setVorschau] = useState<ZyklusValidierenResponse | null>(null);

  async function pruefeMuster(zielMuster = muster, zielStart = startdatum) {
    setFehler('');
    setErfolg('');
    setPrueft(true);
    try {
      const res = await validiereZyklus({
        muster: zielMuster,
        zyklus_startdatum: zielStart,
        gruppen_offset: 0,
        vorschau_tage: 14,
      });
      setVorschau(res);
    } catch (err) {
      const axiosErr = err as AxiosError<{ detail?: string }>;
      setFehler(axiosErr.response?.data?.detail ?? 'Musterprüfung fehlgeschlagen.');
    } finally {
      setPrueft(false);
    }
  }

  function vorlageAnwenden(v: SchichtVorlage) {
    setZyklusName(v.name);
    setMuster(v.muster);
    setVorschau(null);
    void pruefeMuster(v.muster, startdatum);
  }

  async function anlegenZyklus() {
    setFehler('');
    setErfolg('');
    try {
      await createZyklus({ name: zyklusName, muster, zyklus_startdatum: startdatum });
      setErfolg(`Zyklus „${zyklusName}“ (${muster}) angelegt.`);
      setVorschau(null);
      onStammdatenChanged();
    } catch (err) {
      const axiosErr = err as AxiosError<{ detail?: string }>;
      setFehler(axiosErr.response?.data?.detail ?? 'Zyklus konnte nicht angelegt werden.');
    }
  }

  const effectiveKolonneId = kolonneAuswahlBeruehrt
    ? kolonneFuerGruppe
    : kolonneFuerGruppe || kolonnen[0]?.id || '';

  async function anlegenGruppe() {
    setFehler('');
    setErfolg('');
    const effectiveZyklus = zyklusFuerGruppe || zyklen[0]?.id || '';
    if (!effectiveZyklus) {
      setFehler('Bitte zuerst einen Schichtzyklus anlegen.');
      return;
    }
    try {
      await createGruppe({
        name: gruppenName,
        zyklus_id: effectiveZyklus,
        gruppen_offset: gruppenOffset,
        kolonne_id: effectiveKolonneId || null,
      });
      setErfolg(`Schichtgruppe „${gruppenName}“ angelegt.`);
      onStammdatenChanged();
    } catch (err) {
      const axiosErr = err as AxiosError<{ detail?: string }>;
      setFehler(axiosErr.response?.data?.detail ?? 'Gruppe konnte nicht angelegt werden.');
    }
  }

  return (
    <div className="space-y-6">
      <section aria-label="Schicht-Definitionen">
        <h2 className="mb-2 text-lg font-semibold text-ink">Schicht-Definitionen</h2>
        {definitionen.length === 0 ? (
          <p className="rounded-lg border border-ink-border bg-surface p-4 text-sm text-ink-muted">
            Noch keine Schichten definiert (F/S/N/WE) — Backend-Seed oder Admin-Anlage nötig.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-ink-border bg-surface">
            <table className="min-w-full text-sm">
              <thead className="border-b border-ink-border bg-surface-sunken">
                <tr>
                  <th className="px-3 py-2.5 text-left font-semibold text-ink">Code</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-ink">Name</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-ink">Art</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-ink">Zeit</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-ink">Kurzpausen</th>
                  <th className="px-3 py-2.5 text-right font-semibold text-ink">Mindestbesetzung</th>
                </tr>
              </thead>
              <tbody>
                {definitionen.map((d) => (
                  <tr key={d.id} className="border-t border-ink-border">
                    <td className="px-3 py-2 font-semibold text-ink">{d.code}</td>
                    <td className="px-3 py-2 text-ink">{d.name}</td>
                    <td className="px-3 py-2 text-ink-muted">{SCHICHTART_LABEL[d.schichtart]}</td>
                    <td className="px-3 py-2 tabular-nums text-ink">
                      {d.start_zeit.slice(0, 5)}–{d.ende_zeit.slice(0, 5)}
                    </td>
                    <td className="px-3 py-2 tabular-nums text-ink-muted">
                      {d.kurzpausen_bezahlt_min} bez. / {d.kurzpausen_unbezahlt_min} unbez. Min
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums text-ink">
                      {d.mindestbesetzung}
                      {d.pflicht_qualifikation ? ` (${d.pflicht_qualifikation})` : ''}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {isAdmin && (
        <section aria-label="Zyklus und Gruppen" className="space-y-4">
          <h2 className="text-lg font-semibold text-ink">Zyklen &amp; Gruppen verwalten</h2>

          {fehler && (
            <div
              role="alert"
              className="rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600"
            >
              {fehler}
            </div>
          )}
          {erfolg && (
            <div
              role="status"
              className="rounded-lg border border-success-600/30 bg-success-50 px-4 py-3 text-sm text-success-600"
            >
              {erfolg}
            </div>
          )}

          <div className="space-y-4 rounded-lg border border-ink-border bg-surface p-4">
            <div>
              <h3 className="text-base font-semibold text-ink">Zyklus anlegen</h3>
              <p className="mt-0.5 text-xs text-ink-muted">
                Wählen Sie eine bewährte Vorlage oder geben Sie ein eigenes Muster ein (Tokens: F,
                S, N, WE, FREI) und prüfen Sie es vor dem Speichern.
              </p>
            </div>

            {/* 1-Klick Schicht-Vorlagen */}
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {SCHICHT_VORLAGEN.map((v) => {
                const aktiv = muster === v.muster;
                return (
                  <button
                    key={v.id}
                    type="button"
                    onClick={() => vorlageAnwenden(v)}
                    className={cn(
                      'flex min-h-[44px] flex-col rounded-md border p-3 text-left transition-colors duration-150',
                      aktiv
                        ? 'border-primary-600 bg-primary-50 text-ink'
                        : 'border-ink-border bg-surface-canvas text-ink hover:border-ink-strong'
                    )}
                  >
                    <span className="text-xs font-semibold">{v.name}</span>
                    <span className="mt-0.5 font-mono text-xs text-primary-700">{v.muster}</span>
                    <span className="mt-1 text-[11px] text-ink-muted">{v.kurztext}</span>
                  </button>
                );
              })}
            </div>

            <div className="grid items-end gap-3 sm:grid-cols-3">
              <label className="text-sm">
                <span className="mb-1 block font-medium text-ink">Zyklusname</span>
                <input
                  value={zyklusName}
                  onChange={(e) => setZyklusName(e.target.value)}
                  className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                />
              </label>
              <label className="text-sm">
                <span className="mb-1 block font-medium text-ink">Muster (z. B. 2F-2S-2N-4FREI)</span>
                <input
                  value={muster}
                  onChange={(e) => {
                    setMuster(e.target.value);
                    setVorschau(null);
                  }}
                  placeholder="2F-2S-2N-4FREI"
                  className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 font-mono text-sm text-ink"
                />
              </label>
              <label className="text-sm">
                <span className="mb-1 block font-medium text-ink">Startdatum</span>
                <input
                  type="date"
                  value={startdatum}
                  onChange={(e) => setStartdatum(e.target.value)}
                  className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
                />
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                isLoading={prueft}
                onClick={() => void pruefeMuster()}
              >
                <Eye className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Muster prüfen &amp; 14-Tage-Vorschau
              </Button>
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={() => void anlegenZyklus()}
              >
                <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Zyklus anlegen
              </Button>
            </div>

            {/* Strukturierte Vorschau & Befunde */}
            {vorschau && (
              <div
                className={cn(
                  'rounded-md border p-3.5 text-sm',
                  vorschau.status === 'fehler'
                    ? 'zr-schichtkante-blockiert border-danger-600/30 bg-danger-50'
                    : vorschau.status === 'warnung'
                      ? 'zr-schichtkante-pause border-warning-600/30 bg-warning-50'
                      : 'zr-schichtkante-laeuft border-success-600/30 bg-success-50'
                )}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-ink">
                    {vorschau.status === 'ok' ? (
                      <CheckCircle2 className="h-4 w-4 text-success-600" aria-hidden="true" />
                    ) : (
                      <AlertTriangle className="h-4 w-4 text-warning-600" aria-hidden="true" />
                    )}
                    {vorschau.status === 'ok'
                      ? `Muster gültig (${vorschau.laenge} Tage Zykluslänge)`
                      : vorschau.status === 'warnung'
                        ? `Muster gültig mit Hinweisen (${vorschau.laenge} Tage)`
                        : 'Muster enthält Fehler — bitte korrigieren'}
                  </span>
                  {vorschau.normalisiert && (
                    <span className="font-mono text-xs text-ink-muted">{vorschau.normalisiert}</span>
                  )}
                </div>

                {vorschau.befunde.length > 0 && (
                  <ul className="mt-2 space-y-1 text-xs text-ink">
                    {vorschau.befunde.map((b, i) => (
                      <li key={`${b.code}-${i}`} className="flex items-start gap-1.5">
                        <span className="font-semibold">[{b.code}]</span>
                        <span>{b.hinweis}</span>
                      </li>
                    ))}
                  </ul>
                )}

                {vorschau.vorschau.length > 0 && (
                  <div className="mt-3">
                    <div className="mb-1.5 text-xs font-medium text-ink-muted">
                      14-Tage-Vorschau ab {startdatum}:
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {vorschau.vorschau.map((t) => (
                        <div
                          key={t.datum}
                          className="rounded border border-ink-border bg-surface px-2 py-1 text-center text-xs"
                        >
                          <div className="text-[11px] text-ink-muted">
                            {t.wochentag} {t.datum.slice(8, 10)}.{t.datum.slice(5, 7)}.
                          </div>
                          <div className="font-semibold text-ink">{t.code}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {zyklen.length > 0 && (
            <div className="rounded-lg border border-ink-border bg-surface p-4">
              <h3 className="mb-3 text-base font-semibold text-ink">Schichtgruppe anlegen</h3>
              <div className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <label className="text-sm">
                  <span className="mb-1 block font-medium text-ink">Gruppenname</span>
                  <input
                    value={gruppenName}
                    onChange={(e) => setGruppenName(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                  />
                </label>
                <label className="text-sm">
                  <span className="mb-1 block font-medium text-ink">Zyklus</span>
                  <select
                    value={zyklusFuerGruppe || zyklen[0]?.id || ''}
                    onChange={(e) => setZyklusFuerGruppe(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                  >
                    <option value="" disabled>
                      Bitte wählen…
                    </option>
                    {zyklen.map((z) => (
                      <option key={z.id} value={z.id}>
                        {z.name} ({z.muster})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm">
                  <span className="mb-1 block font-medium text-ink">Kolonne</span>
                  <select
                    aria-label="Kolonne"
                    data-testid="schichtgruppe-kolonne-select"
                    value={effectiveKolonneId}
                    onChange={(e) => {
                      setKolonneAuswahlBeruehrt(true);
                      setKolonneFuerGruppe(e.target.value);
                    }}
                    className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                  >
                    <option value="">Keine Kolonne (nur Platzhalter)</option>
                    {kolonnen.map((k) => (
                      <option key={k.id} value={k.id}>
                        {k.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm">
                  <span className="mb-1 block font-medium text-ink">Tages-Offset</span>
                  <input
                    type="number"
                    min={0}
                    value={gruppenOffset}
                    onChange={(e) => setGruppenOffset(Number(e.target.value))}
                    className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
                  />
                </label>
                <Button type="button" variant="primary" size="sm" onClick={() => void anlegenGruppe()}>
                  <Sparkles className="mr-1.5 h-4 w-4 hidden" aria-hidden="true" />
                  Gruppe anlegen
                </Button>
              </div>
              {!effectiveKolonneId && (
                <p className="mt-2 text-xs text-warning-600">
                  Hinweis: Ohne ausgewählte Kolonne wirkt der Schichtzyklus auf keinen Mitarbeiter.{' '}
                  <Link to="/teams" className="font-semibold text-primary-700 underline">
                    Kolonnen unter Teams verwalten
                  </Link>
                </p>
              )}
            </div>
          )}
        </section>
      )}

      <section aria-label="Gruppen">
        <h2 className="mb-2 text-lg font-semibold text-ink">Aktive Schichtgruppen</h2>
        {gruppen.length === 0 ? (
          <p className="rounded-lg border border-ink-border bg-surface p-4 text-sm text-ink-muted">
            Noch keine Gruppen angelegt.
          </p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {gruppen.map((g) => {
              const zyklus = zyklen.find((z) => z.id === g.zyklus_id);
              const kolonneName = kolonnen.find((k) => k.id === g.kolonne_id)?.name;
              return (
                <li
                  key={g.id}
                  className="rounded-md border border-ink-border bg-surface px-3 py-2 text-sm"
                >
                  <span className="font-semibold text-ink">Gruppe {g.name}</span>
                  <span className="ml-2 font-mono text-xs text-ink-muted">
                    {zyklus?.muster ?? '?'} · Offset +{g.gruppen_offset}
                  </span>
                  <span
                    className={cn(
                      'ml-2 rounded border px-1.5 py-0.5 text-xs font-medium',
                      g.kolonne_id
                        ? 'border-ink-border bg-surface-sunken text-ink'
                        : 'border-warning-600/40 bg-warning-50 text-warning-600',
                    )}
                  >
                    {kolonneName ? `Kolonne: ${kolonneName}` : g.kolonne_id ? 'Kolonne verknüpft' : 'Ohne Kolonne'}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
};
