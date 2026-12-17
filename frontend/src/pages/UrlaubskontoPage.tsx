/**
 * UrlaubskontoPage (MS 12 — Redesign Handwerk-Cockpit)
 * - Eigener Urlaubskonto-Stand (Anspruch anteilig, Übertrag mit Verfall, Verbrauch, Rest)
 * - Horizontale Mitarbeiter-Zeitachsen-Matrix (1W / 2W / 4W / Monat) inkl. Kollisionen & 5 Fehlzeit-Typen
 * - Admin: Konten aller Mitarbeiter mit Klarnamen + Personalnummer (kein UUID-Kürzel)
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarDays, Plus, Search, Wallet } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, ErrorBanner } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { AbwesenheitsMatrix } from '../components/urlaub/AbwesenheitsMatrix';
import { UrlaubBewegungenSection } from '../components/urlaub/UrlaubBewegungenSection';
import { useAuth } from '../hooks';
import { getErrorMessage, getErrorStatus } from '../services';
import { fetchMeinKontoOrError } from './urlaubskontoUtils';
import { getMitarbeiterOptionen } from '../services/kalenderService';
import {
  getMeinKonto,
  getKollisionen,
  getKonten,
  createKonto,
  type KontoMitStand,
  type Kollision,
} from '../services/urlaubskontoService';

const STAND_KARTEN: { key: keyof KontoMitStand['stand']; label: string; einheit: string; accent?: boolean }[] = [
  { key: 'jahresanspruch_tage', label: 'Jahresanspruch', einheit: 'Tage' },
  { key: 'anspruch_anteilig_tage', label: 'Anspruch anteilig', einheit: 'Tage' },
  { key: 'uebertrag_tage', label: 'Übertrag Vorjahr', einheit: 'Tage' },
  { key: 'bewegungen_tage', label: 'Korrekturen (+/-)', einheit: 'Tage' },
  { key: 'verbraucht_tage', label: 'Verbraucht', einheit: 'Tage' },
  { key: 'verbleibend_tage', label: 'Verbleibend', einheit: 'Tage', accent: true },
];

function parseSafeNum(val: unknown): number {
  if (val === null || val === undefined || val === '' || typeof val === 'boolean') return 0;
  const num = Number(val);
  return Number.isFinite(num) ? num : 0;
}

function fmtDeTage(val: unknown, signed = false): string {
  const num = parseSafeNum(val);
  const abs = Math.abs(num).toFixed(1).replace('.', ',');
  if (signed) return `${num >= 0 ? '+' : '-'}${abs} Tage`;
  return `${num < 0 ? '-' : ''}${abs} Tage`;
}

function fmtDateDE(iso?: string | null): string {
  if (!iso) return '—';
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : iso;
}

export const UrlaubskontoPage: React.FC = () => {
  const { user, isAdmin } = useAuth();
  const canManageKonten = isAdmin || user?.rolle === 'sachbearbeiter_lohn';
  const [jahr, setJahr] = useState(() => new Date().getFullYear());
  const [mein, setMein] = useState<KontoMitStand | null>(null);
  const [meinLoading, setMeinLoading] = useState(true);
  const [meinFehler, setMeinFehler] = useState('');
  const [konten, setKonten] = useState<KontoMitStand[]>([]);
  const [kontenFehler, setKontenFehler] = useState('');
  const [mitarbeiter, setMitarbeiter] = useState<{ id: string; name: string }[]>([]);
  const [kollisionen, setKollisionen] = useState<Kollision[] | null>(null);
  const [kVon, setKVon] = useState('');
  const [kBis, setKBis] = useState('');
  const [error, setError] = useState('');

  // Admin-Anlage-Form
  const [nUser, setNUser] = useState('');
  const [nAnspruch, setNAnspruch] = useState('30');
  const [nUebertrag, setNUebertrag] = useState('0');
  const [nFehler, setNFehler] = useState('');

  const laden = useCallback(async () => {
    setError('');
    setMeinFehler('');
    setKontenFehler('');
    setMeinLoading(true);
    const jobs: Promise<void>[] = [
      fetchMeinKontoOrError(jahr, getMeinKonto)
        .then(({ konto, fehler }) => {
          setMein(konto);
          setMeinFehler(fehler);
        })
        .finally(() => {
          setMeinLoading(false);
        }),
    ];
    if (canManageKonten) {
      jobs.push(
        getKonten(jahr)
          .then(setKonten)
          .catch((err) => {
            setKonten([]);
            setKontenFehler(getErrorMessage(err));
          }),
      );
      jobs.push(
        getMitarbeiterOptionen()
          .then(setMitarbeiter)
          .catch((err) => {
            setMitarbeiter([]);
            if (getErrorStatus(err) !== 403 && getErrorStatus(err) !== 404) {
              setKontenFehler((prev) => prev || getErrorMessage(err));
            }
          }),
      );
    }
    await Promise.all(jobs);
  }, [jahr, canManageKonten]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const kollisionenPruefen = useCallback(async () => {
    setError('');
    if (!kVon || !kBis) {
      setError('Bitte Zeitraum für die individuelle Kollisionsprüfung angeben.');
      return;
    }
    try {
      setKollisionen(await getKollisionen(kVon, kBis));
    } catch (e) {
      setError(getErrorMessage(e));
    }
  }, [kVon, kBis]);

  const kontoAnlegen = useCallback(
    async (ev: React.FormEvent) => {
      ev.preventDefault();
      setNFehler('');
      if (!nUser) {
        setNFehler('Bitte Mitarbeiter wählen.');
        return;
      }
      try {
        const neu = await createKonto({
          user_id: nUser,
          jahr,
          jahresanspruch_tage: Number(nAnspruch),
          uebertrag_tage: Number(nUebertrag || '0'),
        });
        setKonten((prev) => [...prev, neu]);
        setNUser('');
        setNFehler('');
      } catch (e) {
        setNFehler(getErrorMessage(e));
      }
    },
    [nUser, jahr, nAnspruch, nUebertrag]
  );

  const nameLookup = React.useMemo(() => {
    const map = new Map<string, string>();
    for (const m of mitarbeiter) map.set(m.id, m.name);
    return map;
  }, [mitarbeiter]);

  return (
    <MainLayout>
      <div className="space-y-6">
        {/* Seitenkopf mit 3px Schichtkante */}
        <div className="flex flex-col gap-3 rounded-lg border border-ink-border border-l-[3px] border-l-primary-600 bg-surface px-4 py-4 shadow-[0_1px_2px_rgba(0,0,0,0.05)] sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div>
            <div className="flex items-center gap-2">
              <Wallet className="h-5 w-5 text-primary-ink" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight text-ink">
                Urlaubskonto &amp; Abwesenheitsplaner
              </h1>
            </div>
            <p className="mt-0.5 text-sm text-ink-muted">
              Urlaubsanspruch, Team-Zeitachse mit Kollisionswarnung und Fehlzeiten-Lohnwertung auf einen Blick.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/antraege"
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md bg-primary-600 px-3.5 py-2 text-sm font-semibold text-primary-contrast transition-colors duration-150 hover:bg-primary-700"
            >
              <CalendarDays className="h-4 w-4" aria-hidden="true" />
              Antrag / Krankmeldung
            </Link>
            <label className="inline-flex min-h-[40px] items-center gap-2 rounded-md border border-ink-strong/60 bg-surface-canvas px-3 py-1.5 text-sm text-ink">
              <span className="font-medium text-ink-muted">Jahr</span>
              <input
                type="number"
                min={2000}
                max={2100}
                value={jahr}
                onChange={(e) => setJahr(Number(e.target.value))}
                className="w-20 rounded border border-ink-border bg-surface px-2 py-0.5 text-sm font-semibold tabular-nums text-ink"
                aria-label="Jahr"
              />
            </label>
            <ScenarioPickerLauncher variant="compact" initialCategory="zeiterfassung" buttonLabel="Assistent" />
          </div>
        </div>

        {error && <ErrorBanner message={error} />}

        {/* Eigener Urlaubsstand */}
        {mein ? (
          <section aria-labelledby="stand-heading" className="space-y-2.5">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="stand-heading" className="text-lg font-semibold text-ink">
                Mein Urlaubsstand {mein.stand.jahr}
              </h2>
              <p className="text-xs text-ink-muted">
                {mein.stand.uebertrag_verfallen
                  ? 'Übertrag Vorjahr verfallen am '
                  : 'Übertrag Vorjahr gültig bis '}
                <strong className="font-semibold text-ink tabular-nums">
                  {mein.stand.verfallen_am}
                </strong>{' '}
                (§7 BUrlG)
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
              {STAND_KARTEN.map(({ key, label, einheit, accent }) => (
                <div
                  key={key}
                  className={[
                    'rounded-lg border bg-surface px-4 py-3.5 shadow-[0_1px_2px_rgba(0,0,0,0.04)]',
                    accent
                      ? 'border-primary-600/40 border-l-[3px] border-l-primary-600 bg-primary-50/40'
                      : 'border-ink-border',
                  ].join(' ')}
                >
                  <p className="text-xs font-medium text-ink-muted">{label}</p>
                  <p className="mt-1 flex items-baseline gap-1.5 text-2xl font-semibold tabular-nums text-ink">
                    <span>{parseSafeNum(mein.stand[key]).toFixed(1)}</span>
                    <span className="text-xs font-normal text-ink-muted">{einheit}</span>
                  </p>
                </div>
              ))}
            </div>
          </section>
        ) : meinFehler ? (
          <ErrorBanner message={`Urlaubskonto konnte nicht geladen werden: ${meinFehler}`} />
        ) : !meinLoading ? (
          <div className="rounded-lg border border-ink-border bg-surface px-4 py-3 text-sm text-ink-muted">
            Für {jahr} ist für Ihr Konto noch kein individuelles Urlaubskonto angelegt.
          </div>
        ) : null}

        {/* Zentrale horizontale Mitarbeiter-Zeitachsen-Matrix */}
        <AbwesenheitsMatrix initialSpanne="2w" />

        {/* Individuelle Zeitraum-Kollisionsprüfung (Zusatz-Schnellcheck für eigenen Antrag) */}
        <section
          aria-labelledby="kollision-heading"
          className="rounded-lg border border-ink-border bg-surface p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
        >
          <h2 id="kollision-heading" className="text-base font-semibold text-ink">
            Wunschzeitraum gegen eigene Kolonne &amp; Vertreter prüfen
          </h2>
          <p className="mt-0.5 text-xs text-ink-muted">
            Prüft vor dem Einreichen eines Urlaubsantrags, ob Kolonnenkollegen oder Ihr Vertreter abwesend sind.
          </p>
          <div className="mt-3 flex flex-wrap items-end gap-3">
            <label className="text-xs font-medium text-ink">
              Von
              <input
                type="date"
                value={kVon}
                onChange={(e) => setKVon(e.target.value)}
                className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink">
              Bis
              <input
                type="date"
                value={kBis}
                onChange={(e) => setKBis(e.target.value)}
                className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm text-ink"
              />
            </label>
            <Button onClick={kollisionenPruefen}>
              <Search className="h-4 w-4" aria-hidden="true" /> Zeitraum prüfen
            </Button>
          </div>
          {kollisionen !== null &&
            (kollisionen.length === 0 ? (
              <p className="mt-3 text-sm font-medium text-success-600">
                Keine Kollisionen im gewählten Zeitraum.
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-ink-border rounded-md border border-danger-600/30 bg-danger-50/50">
                {kollisionen.map((k) => (
                  <li key={`${k.user_id}-${k.von_datum}`} className="flex flex-wrap items-center gap-2 px-3.5 py-2 text-sm">
                    <span className="font-semibold text-ink">{k.name}</span>
                    <span className="text-ink-muted tabular-nums">
                      {k.typ}: {k.von_datum} – {k.bis_datum}
                    </span>
                    {k.ist_vertreter && (
                      <span className="rounded border border-danger-600/40 bg-danger-50 px-2 py-0.5 text-xs font-semibold text-danger-600">
                        Ihr Vertreter
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            ))}
        </section>

        {/* Admin / Sachbearbeitung Lohn: Konten aller Mitarbeiter */}
        {canManageKonten && (
          <section
            aria-labelledby="konten-heading"
            className="space-y-3 rounded-lg border border-ink-border bg-surface p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
          >
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="konten-heading" className="text-lg font-semibold text-ink">
                Urlaubskonten aller Mitarbeiter ({jahr})
              </h2>
              <span className="text-xs text-ink-muted tabular-nums">{konten.length} Konten</span>
            </div>

            {kontenFehler && (
              <ErrorBanner message={`Urlaubskonten konnten nicht geladen werden: ${kontenFehler}`} />
            )}

            <div className="overflow-x-auto rounded-md border border-ink-border">
              <table className="min-w-full border-collapse text-sm">
                <thead>
                  <tr className="border-b border-ink-border bg-surface-sunken text-left text-xs font-semibold text-ink">
                    <th className="px-3.5 py-2.5">Mitarbeiter</th>
                    <th className="px-3 py-2.5 text-right">Anspruch</th>
                    <th className="px-3 py-2.5 text-right">Anteilig</th>
                    <th className="px-3 py-2.5 text-right">Übertrag</th>
                    <th className="px-3 py-2.5 text-right">Korrekturen</th>
                    <th className="px-3 py-2.5 text-right">Verbraucht</th>
                    <th className="px-3 py-2.5 text-right">Verbleibend</th>
                    <th className="px-3.5 py-2.5 text-right">Verfall</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-border">
                  {konten.map((zeile) => {
                    const displayName =
                      zeile.konto.mitarbeiter_name ||
                      nameLookup.get(zeile.konto.user_id) ||
                      zeile.konto.user_id.slice(0, 8);
                    const bewTage = parseSafeNum(zeile.stand.bewegungen_tage);
                    return (
                      <tr key={zeile.konto.id} className="hover:bg-surface-canvas">
                        <td className="px-3.5 py-2.5">
                          <span className="font-medium text-ink">{displayName}</span>
                          {zeile.konto.personalnummer && (
                            <span className="ml-2 text-xs text-ink-muted tabular-nums">
                              #{zeile.konto.personalnummer}
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">
                          {fmtDeTage(zeile.stand.jahresanspruch_tage)}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">
                          {fmtDeTage(zeile.stand.anspruch_anteilig_tage)}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">
                          {fmtDeTage(zeile.stand.uebertrag_tage)}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">
                          {bewTage === 0 ? '0,0 Tage' : fmtDeTage(bewTage, true)}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">
                          {fmtDeTage(zeile.stand.verbraucht_tage)}
                        </td>
                        <td className="px-3 py-2.5 text-right font-semibold tabular-nums text-success-600">
                          {fmtDeTage(zeile.stand.verbleibend_tage)}
                        </td>
                        <td className="px-3.5 py-2.5 text-right text-xs text-ink-muted tabular-nums">
                          {fmtDateDE(zeile.stand.verfallen_am)}
                        </td>
                      </tr>
                    );
                  })}
                  {konten.length === 0 && !kontenFehler && (
                    <tr>
                      <td colSpan={8} className="px-4 py-4 text-center text-ink-muted">
                        Noch keine Urlaubskonten für {jahr} angelegt.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <form
              onSubmit={kontoAnlegen}
              className="flex flex-wrap items-end gap-3 rounded-md border border-ink-border bg-surface-canvas p-3.5"
            >
              <label className="text-xs font-medium text-ink">
                Mitarbeiter
                <select
                  value={nUser}
                  onChange={(e) => setNUser(e.target.value)}
                  className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm text-ink"
                >
                  <option value="">— wählen —</option>
                  {mitarbeiter.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs font-medium text-ink">
                Jahresanspruch (Tage)
                <input
                  type="number"
                  min={0}
                  max={365}
                  step={0.5}
                  value={nAnspruch}
                  onChange={(e) => setNAnspruch(e.target.value)}
                  className="mt-1 block min-h-[40px] w-28 rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm tabular-nums text-ink"
                />
              </label>
              <label className="text-xs font-medium text-ink">
                Übertrag (Tage)
                <input
                  type="number"
                  min={0}
                  max={365}
                  step={0.5}
                  value={nUebertrag}
                  onChange={(e) => setNUebertrag(e.target.value)}
                  className="mt-1 block min-h-[40px] w-28 rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm tabular-nums text-ink"
                />
              </label>
              <Button type="submit">
                <Plus className="h-4 w-4" aria-hidden="true" /> Konto anlegen
              </Button>
              {nFehler && <p className="w-full text-sm text-danger-600">{nFehler}</p>}
            </form>

            <UrlaubBewegungenSection
              jahr={jahr}
              mitarbeiter={mitarbeiter}
              canBook={isAdmin || user?.rolle === 'sachbearbeiter_lohn'}
            />
          </section>
        )}
      </div>
    </MainLayout>
  );
};
