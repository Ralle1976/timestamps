/**
 * UrlaubskontoPage (MS 12 — Redesign Handwerk-Cockpit)
 * - Eigener Urlaubskonto-Stand (Anspruch anteilig, Übertrag mit Verfall, Verbrauch, Rest)
 * - Horizontale Mitarbeiter-Zeitachsen-Matrix (1W / 2W / 4W / Monat) inkl. Kollisionen & 5 Fehlzeit-Typen
 * - Admin: Konten aller Mitarbeiter mit Klarnamen + Personalnummer (kein UUID-Kürzel)
 */

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarDays, Search, Wallet } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, ErrorBanner } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { AbwesenheitsMatrix } from '../components/urlaub/AbwesenheitsMatrix';
import { UrlaubBewegungenSection } from '../components/urlaub/UrlaubBewegungenSection';
import { UrlaubskontenAdminSection } from '../components/urlaub/UrlaubskontenAdminSection';
import { useAuth, useJahrFeld } from '../hooks';
import { getErrorMessage, getErrorStatus } from '../services';
import { formatDate } from '../utils';
import { fehlzeitStyleFuer } from '../utils/fehlzeiten';
import { formatNumberDe } from '../utils/numberFormat';
import { fetchMeinKontoOrError, parseSafeNum, verbleibendTon } from './urlaubskontoUtils';
import { getMitarbeiterOptionen } from '../services/kalenderService';
import {
  getMeinKonto,
  getKollisionen,
  getKontenSeite,
  type KontoMitStand,
  type Kollision,
} from '../services/urlaubskontoService';
import { pruefeZeitraum } from '../utils/zeitraum';

const STAND_KARTEN: { key: keyof KontoMitStand['stand']; label: string; einheit: string; accent?: boolean }[] = [
  { key: 'jahresanspruch_tage', label: 'Jahresanspruch', einheit: 'Tage' },
  { key: 'anspruch_anteilig_tage', label: 'Anspruch anteilig', einheit: 'Tage' },
  { key: 'uebertrag_tage', label: 'Übertrag Vorjahr', einheit: 'Tage' },
  { key: 'bewegungen_tage', label: 'Korrekturen (+/-)', einheit: 'Tage' },
  { key: 'verbraucht_tage', label: 'Verbraucht', einheit: 'Tage' },
  { key: 'verbleibend_tage', label: 'Verbleibend', einheit: 'Tage', accent: true },
];

export const UrlaubskontoPage: React.FC = () => {
  const { user, isAdmin } = useAuth();
  const canManageKonten = isAdmin;
  const canViewBewegungen =
    isAdmin || user?.rolle === 'sachbearbeiter_lohn' || user?.rolle === 'pruefer_readonly';
  const canBookBewegungen = isAdmin || user?.rolle === 'sachbearbeiter_lohn';
  const { jahr, jahrText, onJahrChange, onJahrBlur } = useJahrFeld();
  const [mein, setMein] = useState<KontoMitStand | null>(null);
  const [meinLoading, setMeinLoading] = useState(true);
  const [meinFehler, setMeinFehler] = useState('');
  const [konten, setKonten] = useState<KontoMitStand[]>([]);
  const [kontenFehler, setKontenFehler] = useState('');
  const [mitarbeiter, setMitarbeiter] = useState<{ id: string; name: string }[]>([]);
  const [pruefung, setPruefung] = useState<{
    von: string;
    bis: string;
    kollisionen: Kollision[];
    fehler: string;
  } | null>(null);
  const [versucht, setVersucht] = useState(false);
  const [kVon, setKVon] = useState('');
  const [kBis, setKBis] = useState('');
  // Nur die zuletzt gestartete Prüfung darf setzen (#120).
  const pruefFolge = useRef(0);

  // Die Admin-Liste blättert beim Server (#124): Suche, Seite und Seitengröße gehören zur Anfrage.
  const [kontenTotal, setKontenTotal] = useState(0);
  const [kontenGeladenJahr, setKontenGeladenJahr] = useState<number | null>(null);
  const [kontenSuche, setKontenSuche] = useState('');
  const [kontenSucheAktiv, setKontenSucheAktiv] = useState('');
  const [kontenPage, setKontenPage] = useState(0);
  const [kontenPageSize, setKontenPageSize] = useState(20);
  const [kontenSeitenJahr, setKontenSeitenJahr] = useState(jahr);
  // Ein anderes Jahr beginnt auf der ersten Seite. Der Wechsel geschieht noch im Render,
  // damit kein Request mit der Seite des alten Jahres losläuft.
  if (kontenSeitenJahr !== jahr) {
    setKontenSeitenJahr(jahr);
    setKontenPage(0);
  }
  // Suche und Blättern feuern schnell nacheinander: nur die letzte Anfrage darf setzen.
  const kontenFolge = useRef(0);

  const laden = useCallback(async () => {
    if (!Number.isInteger(jahr) || jahr < 2000 || jahr > 2100) {
      return;
    }
    setMeinFehler('');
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
    if (canManageKonten || canViewBewegungen) {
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
  }, [jahr, canManageKonten, canViewBewegungen]);

  useEffect(() => {
    void laden();
  }, [laden]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      const next = kontenSuche.trim();
      setKontenSucheAktiv((prev) => {
        if (prev !== next) setKontenPage(0);
        return next;
      });
    }, 250);
    return () => window.clearTimeout(t);
  }, [kontenSuche]);

  const kontenLaden = useCallback(async () => {
    if (!canManageKonten) return;
    const folge = ++kontenFolge.current;
    setKontenFehler('');
    setKontenGeladenJahr(null);
    try {
      const res = await getKontenSeite({
        jahr,
        q: kontenSucheAktiv || undefined,
        limit: kontenPageSize,
        offset: kontenPage * kontenPageSize,
      });
      if (folge !== kontenFolge.current) return;
      setKonten(res.items);
      setKontenTotal(res.total);
      setKontenGeladenJahr(jahr);
    } catch (err) {
      if (folge !== kontenFolge.current) return;
      setKonten([]);
      setKontenTotal(0);
      setKontenGeladenJahr(null);
      setKontenFehler(getErrorMessage(err));
    }
  }, [canManageKonten, jahr, kontenSucheAktiv, kontenPageSize, kontenPage]);

  useEffect(() => {
    void kontenLaden();
  }, [kontenLaden]);

  const kollisionenPruefen = useCallback(async () => {
    setVersucht(true);
    if (pruefeZeitraum(kVon, kBis)) return; // der Hinweis steht im Kasten
    const folge = ++pruefFolge.current;
    try {
      const kollisionen = await getKollisionen(kVon, kBis);
      if (folge === pruefFolge.current) {
        setPruefung({ von: kVon, bis: kBis, kollisionen, fehler: '' });
      }
    } catch (e) {
      if (folge === pruefFolge.current) {
        setPruefung({ von: kVon, bis: kBis, kollisionen: [], fehler: getErrorMessage(e) });
      }
    }
  }, [kVon, kBis]);

  // Ein umgekehrter Zeitraum steht schon vor dem Prüfen als Hinweis im Kasten; Ergebnis
  // und Fehler gelten nur für den Zeitraum, für den sie geholt wurden (#120).
  const zeitraumFehler = pruefeZeitraum(kVon, kBis);
  const hinweis =
    zeitraumFehler && (versucht || (kVon !== '' && kBis !== '')) ? zeitraumFehler : '';
  const geprueft =
    pruefung && pruefung.von === kVon && pruefung.bis === kBis ? pruefung : null;
  const meldung = hinweis || geprueft?.fehler || '';
  const kollisionen = geprueft && !geprueft.fehler ? geprueft.kollisionen : null;

  // Anlage und Bearbeitung ändern auch Sortierung, Filter und Seitenzahl: Die Liste kommt
  // darum vom Server neu (#124); übernommen wird nur das gespeicherte Konto für den eigenen Stand.
  // Die Antwort kommt auch an, wenn inzwischen Jahr, Suche oder Seite gewechselt wurden: Sie gilt
  // nur für das Jahr, das noch gewählt ist (#223), und nachgeladen wird mit den aktuellen Werten.
  const aktuell = useRef({ jahr, laden, kontenLaden });
  aktuell.current = { jahr, laden, kontenLaden };

  // Die Matrix liest ihre Resturlaubstage selbst: Jeder Schreibvorgang muss sie zum Neulesen bringen (#221).
  const [kontenVersion, setKontenVersion] = useState(0);

  const handleKontenChanged = useCallback(
    (geaendert: KontoMitStand) => {
      // Die Matrix liest nach jedem Speichern neu, auch nach dem eines anderen Jahres (#221); Liste und
      // eigener Stand gelten nur für das Jahr, das noch gewählt ist (#223).
      setKontenVersion((v) => v + 1);
      if (aktuell.current.jahr !== geaendert.konto.jahr) return;
      void aktuell.current.kontenLaden();
      if (user?.id && geaendert.konto.user_id === user.id) {
        setMein(geaendert);
        setMeinFehler('');
      }
    },
    [user?.id],
  );

  const ledgerKontoUserIds =
    canManageKonten &&
    kontenGeladenJahr === jahr &&
    !kontenFehler &&
    !kontenSucheAktiv &&
    kontenTotal <= konten.length
      ? new Set(konten.map((k) => k.konto.user_id))
      : undefined;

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
                  {formatDate(mein.stand.verfallen_am)}
                </strong>{' '}
                (§7 BUrlG)
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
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
                    <span className={accent ? verbleibendTon(mein.stand[key]) : undefined}>
                      {formatNumberDe(parseSafeNum(mein.stand[key]))}
                    </span>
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
        <AbwesenheitsMatrix initialSpanne="2w" reloadKey={kontenVersion} />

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
                aria-invalid={hinweis !== ''}
                className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink">
              Bis
              <input
                type="date"
                value={kBis}
                onChange={(e) => setKBis(e.target.value)}
                aria-invalid={hinweis !== ''}
                className="mt-1 block min-h-[40px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm text-ink"
              />
            </label>
            <Button onClick={kollisionenPruefen}>
              <Search className="me-1.5 h-4 w-4" aria-hidden="true" /> Zeitraum prüfen
            </Button>
          </div>
          {meldung && <ErrorBanner message={meldung} className="mt-3" />}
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
                      {fehlzeitStyleFuer(k.typ).label}: {formatDate(k.von_datum)} –{' '}
                      {formatDate(k.bis_datum)}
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

        {/* Admin: Konten aller Mitarbeiter (Anlage & Bearbeitung) */}
        {canManageKonten && (
          <UrlaubskontenAdminSection
            jahr={jahr}
            konten={konten}
            kontenFehler={kontenFehler}
            mitarbeiter={mitarbeiter}
            onKontenChanged={handleKontenChanged}
            liste={{
              total: kontenTotal,
              page: kontenPage,
              pageSize: kontenPageSize,
              suche: kontenSuche,
              sucheAktiv: kontenSucheAktiv,
              onSucheChange: setKontenSuche,
              onPageChange: setKontenPage,
              onPageSizeChange: (groesse) => {
                setKontenPageSize(groesse);
                setKontenPage(0);
              },
            }}
          />
        )}

        {/* Admin / Sachbearbeitung Lohn / Prüfer: GoBD-Bewegungsledger */}
        {canViewBewegungen && (
          <UrlaubBewegungenSection
            jahr={jahr}
            mitarbeiter={mitarbeiter}
            canBook={canBookBewegungen}
            kontoUserIds={ledgerKontoUserIds}
            onChanged={(jahrDerBuchung) => {
              // Gebucht ist gebucht, egal wer im Ledger inzwischen gewählt ist: Die Matrix zeigt alle
              // Mitarbeiter und liest neu (#221).
              setKontenVersion((v) => v + 1);
              // Liste und eigener Stand betreffen nur das Jahr, das noch gewählt ist (#223).
              if (aktuell.current.jahr !== jahrDerBuchung) return;
              void aktuell.current.laden();
              void aktuell.current.kontenLaden();
            }}
          />
        )}
      </div>
    </MainLayout>
  );
};
