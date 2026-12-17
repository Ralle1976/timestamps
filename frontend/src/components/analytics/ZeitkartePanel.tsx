/**
 * ZeitkartePanel — Wochenzeitkarte & Monatszeitkarte (Lohn-Vorbereitung)
 *
 * - Umschalter Woche / Monat + Zurueck / Heute / Vor
 * - Mitarbeiter-Auswahl fuer Admin & Kolonnenfuehrer; Mitarbeiter sieht nur eigene Karte
 * - Strukturierte Lohn-Vorbereitungs-Summenkarte (Soll, Ist, Saldo, Pausen, Zuschlaege,
 *   Urlaub, Krank mit LFZ, Krank ohne LFZ > 6 W., Ueberstundenabbau, Sonstige Fehlzeiten)
 * - Tageszeilen-Tabelle (Desktop) & kompakte Tageskarten (Mobile, 0px Overflow)
 * - Exporte (CSV/PDF/DATEV) strikt nur fuer Admin (ROLLEN_MATRIX.md)
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import {
  AlertTriangle,
  Calendar,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Download,
  FileSpreadsheet,
  FileText,
  Info,
  Printer,
  ShieldCheck,
  User,
} from 'lucide-react';
import { ErrorBanner, Spinner } from '../common';
import { ComplianceBadge } from './ComplianceBadge';
import { TimezoneBadge } from '../time/TimezoneBadge';
import { fetchZeitkarte, getErrorMessage, saveZeitkartePdf } from '../../services';
import { formatSaldo, formatStunden } from '../../utils/analytics';
import { fehlzeitStyleFuer } from '../../utils/fehlzeiten';
import { safeArray, safeNumber, useGuardedRequest } from './analyticsPanelGuards';
import type { ExportArt, ZeitkarteDaten, ZeitkarteTag, ZeitraumTyp } from '../../types';

interface Props {
  zeitraum: ZeitraumTyp;
  onZeitraumChange: (z: ZeitraumTyp) => void;
  stichtag: string;
  onStichtagChange: (s: string) => void;
  canExport: boolean;
  exporting: ExportArt | null;
  onExport: (art: ExportArt, userId?: string) => void;
  initialUserId?: string;
  initialDaten?: ZeitkarteDaten | null;
}

function parseIso(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d);
}

function toIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function shiftStichtag(stichtag: string, zeitraum: ZeitraumTyp, dir: -1 | 1): string {
  const d = parseIso(stichtag);
  if (zeitraum === 'woche') {
    return toIso(new Date(d.getFullYear(), d.getMonth(), d.getDate() + dir * 7));
  }
  return toIso(new Date(d.getFullYear(), d.getMonth() + dir, 1));
}

function formatDatumKurz(iso: string): string {
  const [, m, d] = iso.split('-');
  return `${d}.${m}.`;
}

function statusBadgeStyle(tag: ZeitkarteTag): { label: string; cls: string } {
  if (tag.status_typ === 'arbeit') {
    return {
      label: 'A',
      cls: 'bg-ink text-surface border-ink',
    };
  }
  if (tag.status_typ === 'feiertag') {
    return {
      label: 'FT',
      cls: 'bg-warning-50 text-warning-600 border-warning-600/40',
    };
  }
  if (tag.status_typ === 'frei') {
    return {
      label: '—',
      cls: 'bg-surface-sunken text-ink-muted border-ink-border',
    };
  }
  const style = fehlzeitStyleFuer(tag.status_typ);
  return { label: tag.status_kuerzel, cls: style.badgeClass };
}

export const ZeitkartePanel: React.FC<Props> = ({
  zeitraum,
  onZeitraumChange,
  stichtag,
  onStichtagChange,
  canExport,
  exporting,
  onExport,
  initialUserId,
  initialDaten,
}) => {
  const [selectedUserId, setSelectedUserId] = useState<string>(initialUserId ?? '');
  const [modus, setModus] = useState<'bewertet' | 'rohstempel'>('bewertet');
  const [pdfBusy, setPdfBusy] = useState(false);
  const [expandedDiffDay, setExpandedDiffDay] = useState<string | null>(null);
  const [daten, setDaten] = useState<ZeitkarteDaten | null>(initialDaten ?? null);
  const [laden, setLaden] = useState(initialDaten === undefined);

  useEffect(() => {
    if (initialUserId) {
      setSelectedUserId(initialUserId);
    }
  }, [initialUserId]);

  const handleZeitkartePdf = async () => {
    setPdfBusy(true);
    try {
      const dateiname = await saveZeitkartePdf({
        zeitraum,
        stichtag,
        user_id: selectedUserId || daten?.mitarbeiter.user_id,
        modus,
      });
      toast.success(`Zeitkarte PDF gespeichert: ${dateiname}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setPdfBusy(false);
    }
  };
  const [fehler, setFehler] = useState<string | null>(null);
  const runGuarded = useGuardedRequest();

  const load = useCallback(
    () =>
      runGuarded(
        (signal) =>
          fetchZeitkarte(
            {
              zeitraum,
              stichtag,
              user_id: selectedUserId || undefined,
            },
            { signal },
          ),
        {
          onStart: () => {
            setLaden(true);
            setFehler(null);
          },
          onSuccess: (res) => setDaten(res && typeof res === 'object' ? res : null),
          onError: (err) => setFehler(getErrorMessage(err)),
          onFinally: () => setLaden(false),
        },
      ),
    [runGuarded, zeitraum, stichtag, selectedUserId],
  );

  useEffect(() => {
    void load();
  }, [load]);

  const sum = daten?.zusammenfassung;
  const zeitkarteMitarbeiter = daten?.mitarbeiter;
  const aktiveUserId = zeitkarteMitarbeiter?.user_id;
  const auswaehlbareMitarbeiter = safeArray(daten?.auswaehlbare_mitarbeiter);
  const tage = safeArray(daten?.tage);
  const konten = safeArray(daten?.konten);
  const retroDeltas = safeArray(daten?.retro_deltas);
  const kannMitarbeiterWaehlen = auswaehlbareMitarbeiter.length > 1;

  return (
    <div className="space-y-5">
      {/* Steuerleiste der Zeitkarte */}
      <div className="rounded-lg border border-ink-border bg-surface p-4 shadow-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Umschalter Wochenzeitkarte / Monatszeitkarte + Navigation */}
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Zeitkarten-Ansicht"
              className="inline-flex overflow-hidden rounded-md border border-ink-strong/60 bg-surface"
            >
              {(['woche', 'monat'] as ZeitraumTyp[]).map((typ) => (
                <button
                  key={typ}
                  type="button"
                  onClick={() => onZeitraumChange(typ)}
                  aria-pressed={zeitraum === typ}
                  className={
                    zeitraum === typ
                      ? 'min-h-[38px] bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast transition-colors duration-150'
                      : 'min-h-[38px] bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                  }
                >
                  {typ === 'woche' ? 'Wochenzeitkarte' : 'Monatszeitkarte'}
                </button>
              ))}
            </div>

            <div className="inline-flex items-center gap-1 rounded-md border border-ink-strong/60 bg-surface p-0.5">
              <button
                type="button"
                aria-label="Vorheriger Zeitraum"
                onClick={() => onStichtagChange(shiftStichtag(stichtag, zeitraum, -1))}
                className="flex min-h-[34px] min-w-[34px] items-center justify-center rounded text-ink hover:bg-surface-sunken"
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => onStichtagChange(toIso(new Date()))}
                className="min-h-[34px] rounded px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
              >
                Heute
              </button>
              <button
                type="button"
                aria-label="Nächster Zeitraum"
                onClick={() => onStichtagChange(shiftStichtag(stichtag, zeitraum, 1))}
                className="flex min-h-[34px] min-w-[34px] items-center justify-center rounded text-ink hover:bg-surface-sunken"
              >
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            {daten?.zeitraum && (
              <span className="inline-flex items-center gap-1.5 rounded bg-surface-sunken px-2.5 py-1.5 text-xs font-semibold text-ink tabular-nums">
                <Calendar className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                {daten.zeitraum.label} ({daten.zeitraum.von} – {daten.zeitraum.bis})
              </span>
            )}

            {/* 1-Klick-Umschalter Rohstempel (GoBD) <-> Bewertet (Lohnvorbereitung) */}
            <div
              role="group"
              aria-label="Ansichtsmodus Zeitkarte"
              data-testid="d4-mode-switch"
              className="inline-flex overflow-hidden rounded-md border border-ink-strong/60 bg-surface"
            >
              <button
                type="button"
                onClick={() => setModus('bewertet')}
                aria-pressed={modus === 'bewertet'}
                className={
                  modus === 'bewertet'
                    ? 'min-h-[38px] bg-ink px-3 py-1.5 text-xs font-semibold text-surface transition-colors duration-150'
                    : 'min-h-[38px] bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                }
              >
                Bewertet
              </button>
              <button
                type="button"
                onClick={() => setModus('rohstempel')}
                aria-pressed={modus === 'rohstempel'}
                className={
                  modus === 'rohstempel'
                    ? 'min-h-[38px] bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast transition-colors duration-150'
                    : 'min-h-[38px] bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-primary-50'
                }
              >
                Rohstempel (GoBD)
              </button>
            </div>
          </div>

          {/* Mitarbeiter-Auswahl + Zeitkarte PDF + Admin-Only-Exporte */}
          <div className="flex flex-wrap items-center gap-2">
            {kannMitarbeiterWaehlen && (
              <label className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-muted">
                <User className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Mitarbeiter:</span>
                <select
                  aria-label="Mitarbeiter für Zeitkarte wählen"
                  value={aktiveUserId ?? selectedUserId}
                  onChange={(e) => setSelectedUserId(e.target.value)}
                  className="min-h-[38px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1 text-xs font-semibold text-ink"
                >
                  {auswaehlbareMitarbeiter.map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.name}
                      {m.personalnummer ? ` (#${m.personalnummer})` : ''}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {canExport && (
              <>
                <button
                  type="button"
                  disabled={pdfBusy || !aktiveUserId}
                  onClick={() => void handleZeitkartePdf()}
                  data-testid="zeitkarte-pdf-btn"
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-primary-300 bg-primary-50 px-2.5 py-1 text-xs font-semibold text-primary-ink hover:bg-primary-100 disabled:opacity-40"
                >
                  <Printer className="h-3.5 w-3.5" aria-hidden="true" />
                  {pdfBusy ? 'PDF…' : 'Zeitkarte PDF'}
                </button>

                <div className="inline-flex flex-wrap items-center gap-1.5" data-testid="zeitkarte-admin-exports">
                <button
                  type="button"
                  disabled={exporting !== null || !aktiveUserId}
                  onClick={() => onExport('csv', aktiveUserId)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-ink-strong bg-surface px-2.5 py-1 text-xs font-semibold text-ink hover:bg-surface-sunken disabled:opacity-40"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5 text-success-600" aria-hidden="true" />
                  {exporting === 'csv' ? 'Export…' : 'CSV'}
                </button>
                <button
                  type="button"
                  disabled={exporting !== null || !aktiveUserId}
                  onClick={() => onExport('pdf', aktiveUserId)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-ink-strong bg-surface px-2.5 py-1 text-xs font-semibold text-ink hover:bg-surface-sunken disabled:opacity-40"
                >
                  <FileText className="h-3.5 w-3.5 text-danger-600" aria-hidden="true" />
                  {exporting === 'pdf' ? 'Export…' : 'PDF'}
                </button>
                <button
                  type="button"
                  disabled={exporting !== null || !aktiveUserId}
                  onClick={() => onExport('datev', aktiveUserId)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded bg-ink px-3 py-1 text-xs font-semibold text-surface hover:opacity-90 disabled:opacity-40"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  {exporting === 'datev' ? 'Export…' : 'DATEV'}
                </button>
              </div>
              </>
            )}
          </div>
        </div>
      </div>

      {fehler && <ErrorBanner message={fehler} />}

      {modus === 'rohstempel' && (
        <div
          data-testid="d4-raw-gobd-banner"
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-primary-300 bg-primary-50 px-4 py-3 text-xs text-primary-ink"
        >
          <div className="flex items-center gap-2 font-semibold">
            <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Rohstempel-Ansicht (Unveränderliches GoBD-Original)</span>
          </div>
          <span className="text-primary-ink">
            Zeigt exakte Terminal-/App-Stempelzeiten mit SHA-256-Nachweis ohne Rundung oder Karenz.
          </span>
        </div>
      )}

      {laden && !daten ? (
        <div className="rounded-lg border border-ink-border bg-surface py-12">
          <Spinner size="md" />
        </div>
      ) : daten && sum ? (
        <>
          {/* Bedingte Konten-Kacheln (nur angezeigt wenn aktiv oder Bewegung != 0) */}
          {konten.length > 0 && (
            <section
              aria-label="Aktive Zeit- und Lohnkonten"
              data-testid="d4-conditional-accounts"
              className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6"
            >
              {konten.map((k) => {
                const badgeCls =
                  k.ampel === 'rot'
                    ? 'border-danger-600/40 bg-danger-50'
                    : k.ampel === 'gelb'
                      ? 'border-warning-600/40 bg-warning-50'
                      : 'border-ink-border bg-surface';
                return (
                  <div key={k.key} className={`rounded-lg border px-3 py-2.5 shadow-sm ${badgeCls}`}>
                    <p className="text-[11px] font-medium text-ink-muted">{k.label}</p>
                    <p className="mt-0.5 text-sm font-bold tabular-nums text-ink">{k.wert}</p>
                    {k.untertitel && (
                      <p className="mt-0.5 text-[11px] leading-tight text-ink-muted">{k.untertitel}</p>
                    )}
                  </div>
                );
              })}
            </section>
          )}

          {/* Nachberechnungs-Deltas aus bereits festgeschriebenen Vormonaten */}
          {retroDeltas.length > 0 && (
            <div
              data-testid="d4-retro-deltas"
              className="rounded-lg border border-warning-600/40 bg-warning-50 px-4 py-3 text-xs text-warning-600"
            >
              <p className="font-semibold">
                Nachberechnungen aus abgeschlossenen Vormonaten ({retroDeltas.length}):
              </p>
              <ul className="mt-1 space-y-0.5 text-ink">
                {retroDeltas.map((r) => {
                  const delta = safeNumber(r.stunden_delta);
                  return (
                    <li key={r.id}>
                      Periode {r.ursprung_periode} · {formatDatumKurz(r.datum)} ·{' '}
                      <strong>
                        {delta > 0 ? `+${delta.toFixed(2)}` : delta.toFixed(2)} h
                      </strong>{' '}
                      ({r.lohnart}) — {r.grund}
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
          {/* Kompakte Lohn-Vorbereitungs-Summenkarte (asymmetrischer 2-Block-Split) */}
          <section
            aria-labelledby="zeitkarte-summe-heading"
            className="rounded-lg border border-ink-border border-l-[3px] border-l-primary-600 bg-surface shadow-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink-border bg-surface-sunken/50 px-4 py-3 sm:px-5">
              <div className="flex flex-wrap items-center gap-2">
                <ClipboardList className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                <h2 id="zeitkarte-summe-heading" className="text-base font-semibold text-ink">
                  {zeitkarteMitarbeiter?.name ?? '–'}
                </h2>
                {zeitkarteMitarbeiter?.personalnummer && (
                  <span className="rounded border border-ink-border bg-surface px-2 py-0.5 text-xs font-medium text-ink-muted tabular-nums">
                    PNr {zeitkarteMitarbeiter.personalnummer}
                  </span>
                )}
                {zeitkarteMitarbeiter?.kolonne_name && (
                  <span className="text-xs text-ink-muted">· {zeitkarteMitarbeiter.kolonne_name}</span>
                )}
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs text-ink-muted tabular-nums">
                  {safeNumber(sum.arbeitstage_anzahl)} Arbeitstage
                </span>
                <ComplianceBadge status={sum.compliance_status ?? 'keine_daten'} compact />
              </div>
            </div>

            <div className="grid grid-cols-1 divide-y divide-ink-border lg:grid-cols-12 lg:divide-x lg:divide-y-0">
              {/* Block 1: Arbeitszeit, Saldo, Pausen & Zuschlaege */}
              <div className="p-4 sm:p-5 lg:col-span-6">
                <h3 className="text-xs font-semibold text-ink-muted">
                  Arbeitszeit, Pausen &amp; Zuschläge ({daten.zeitraum?.label ?? '–'})
                </h3>
                <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
                  <div className="rounded border border-ink-border bg-surface-canvas/60 px-3 py-2.5">
                    <p className="text-xs text-ink-muted">Soll-Stunden</p>
                    <p className="mt-0.5 text-lg font-semibold tabular-nums text-ink">
                      {formatStunden(safeNumber(sum.soll_stunden))}
                    </p>
                  </div>
                  <div className="rounded border border-ink-border bg-surface-canvas/60 px-3 py-2.5">
                    <p className="text-xs text-ink-muted">Ist-Stunden</p>
                    <p className="mt-0.5 text-lg font-semibold tabular-nums text-ink">
                      {formatStunden(safeNumber(sum.ist_stunden))}
                    </p>
                  </div>
                  <div className="rounded border border-primary-600/30 bg-primary-50/50 px-3 py-2.5">
                    <p className="text-xs text-ink-muted">Saldo / Überstunden</p>
                    <p
                      className={`mt-0.5 text-lg font-semibold tabular-nums ${
                        safeNumber(sum.saldo_stunden) < 0
                          ? 'text-danger-600'
                          : safeNumber(sum.saldo_stunden) > 0
                            ? 'text-success-600'
                            : 'text-ink'
                      }`}
                    >
                      {formatSaldo(safeNumber(sum.saldo_stunden))}
                    </p>
                    <p className="text-[11px] text-ink-muted tabular-nums">
                      Kumuliert: {formatSaldo(safeNumber(sum.kumulativ_saldo_stunden))}
                    </p>
                  </div>
                </div>

                <dl className="mt-3.5 grid grid-cols-2 gap-x-4 gap-y-2 border-t border-ink-border pt-3 text-xs sm:grid-cols-4">
                  <div>
                    <dt className="text-ink-muted">Pausen</dt>
                    <dd className="font-semibold tabular-nums text-ink">
                      {formatStunden(safeNumber(sum.pausen_stunden))} ({safeNumber(sum.pausen_minuten)} Min)
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Nachtzuschlag</dt>
                    <dd className="font-semibold tabular-nums text-ink">
                      {formatStunden(safeNumber(sum.nacht_stunden))}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Sonntagszuschlag</dt>
                    <dd className="font-semibold tabular-nums text-ink">
                      {formatStunden(safeNumber(sum.sonntag_stunden))}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Feiertagszuschlag</dt>
                    <dd className="font-semibold tabular-nums text-ink">
                      {formatStunden(safeNumber(sum.feiertag_stunden))}
                    </dd>
                  </div>
                </dl>
              </div>

              {/* Block 2: Fehlzeiten fuer Lohnbuero (alle 5 Kategorien) */}
              <div className="p-4 sm:p-5 lg:col-span-6">
                <h3 className="text-xs font-semibold text-ink-muted">
                  Fehlzeiten &amp; Lohn-Wertung (Übergabe Lohnbüro)
                </h3>
                <dl className="mt-3 divide-y divide-ink-border rounded-md border border-ink-border text-xs">
                  <FehlzeitSummenZeile
                    kuerzel="U"
                    gruppe="urlaub"
                    label="Urlaub (bezahlt, Urlaubskonto)"
                    tage={safeNumber(sum.urlaub_tage)}
                    stunden={safeNumber(sum.urlaub_stunden)}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="K"
                    gruppe="krank_lfz"
                    label="Krank mit LFZ (≤ 6 W., §3 EFZG)"
                    tage={safeNumber(sum.krank_mit_lfz_tage)}
                    stunden={safeNumber(sum.krank_mit_lfz_stunden)}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="K0"
                    gruppe="krank_ohne_lfz"
                    label="Krank ohne LFZ (> 6 W. / Krankengeld)"
                    tage={safeNumber(sum.krank_ohne_lfz_tage)}
                    stunden={safeNumber(sum.krank_ohne_lfz_stunden)}
                    highlight={safeNumber(sum.krank_ohne_lfz_tage) > 0}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="ÜA"
                    gruppe="ueberstundenabbau"
                    label="Überstundenabbau (Freizeitausgleich)"
                    tage={safeNumber(sum.ueberstundenabbau_tage)}
                    stunden={safeNumber(sum.ueberstundenabbau_stunden)}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="SF"
                    gruppe="sonstige_fehlzeit"
                    label="Sonstige Fehlzeiten (Sonderurlaub / unbezahlt)"
                    tage={safeNumber(sum.sonstige_fehlzeit_tage)}
                    stunden={safeNumber(sum.sonstige_fehlzeit_stunden)}
                  />
                </dl>
              </div>
            </div>

            <div className="flex items-center gap-2 border-t border-ink-border bg-surface-canvas px-4 py-2 text-xs text-ink-muted sm:px-5">
              <Info className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
              <span>{sum.lohnbuero_hinweis ?? '–'}</span>
            </div>
          </section>

          {/* Tageszeilen — Desktop-Tabelle + Mobile-Karten */}
          <section
            aria-labelledby="zeitkarte-tage-heading"
            className="rounded-lg border border-ink-border bg-surface shadow-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink-border bg-surface-sunken/50 px-4 py-3 sm:px-5">
              <h2 id="zeitkarte-tage-heading" className="text-base font-semibold text-ink">
                Tagesnachweis ({daten.zeitraum?.label ?? '–'})
              </h2>
              <span className="text-xs text-ink-muted tabular-nums">
                {tage.length} Kalendertage
              </span>
            </div>

            {/* Desktop Tabelle */}
            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full border-collapse text-xs">
                <thead>
                  <tr className="border-b border-ink-border bg-surface-sunken text-left font-semibold text-ink">
                    <th className="px-3.5 py-2.5">Datum</th>
                    <th className="px-2.5 py-2.5">Status</th>
                    <th className="px-2.5 py-2.5">
                      {modus === 'rohstempel' ? 'Roh: Kommen – Gehen' : 'Kommen – Gehen'}
                    </th>
                    <th className="px-2.5 py-2.5 text-right">Pause</th>
                    <th className="px-2.5 py-2.5 text-right">Soll</th>
                    <th className="px-2.5 py-2.5 text-right">
                      {modus === 'rohstempel' ? 'Roh-Ist' : 'Ist (Lohn)'}
                    </th>
                    <th className="px-2.5 py-2.5 text-right">Saldo</th>
                    <th className="px-2.5 py-2.5 text-right">Auftr. (Roh)</th>
                    <th className="px-2.5 py-2.5 text-right">Zuschläge</th>
                    <th className="px-3.5 py-2.5">Lohn-Wertung &amp; Notizen</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-border">
                  {tage.map((tag) => {
                    const badge = statusBadgeStyle(tag);
                    const zuschlagSum =
                      safeNumber(tag.nacht_stunden) +
                      safeNumber(tag.sonntag_stunden) +
                      safeNumber(tag.feiertag_stunden);
                    const istRoh = modus === 'rohstempel';
                    const zeigeKommen = istRoh ? (tag.roh_kommen ?? tag.kommen) : tag.kommen;
                    const zeigeGehen = istRoh ? (tag.roh_gehen ?? tag.gehen) : tag.gehen;
                    const zeigePause = safeNumber(istRoh ? (tag.roh_pause_minuten ?? tag.pause_minuten) : tag.pause_minuten);
                    const zeigeIst = safeNumber(istRoh ? (tag.roh_stunden ?? tag.ist_stunden) : tag.ist_stunden);
                    const tagSoll = safeNumber(tag.soll_stunden);
                    const tagSaldo = safeNumber(tag.saldo_stunden);
                    const tagHinweise = safeArray(tag.hinweise);
                    const auftrRoh = safeNumber(tag.auftrag_roh_stunden);
                    const diffOpen = expandedDiffDay === tag.datum;
                    return (
                      <tr
                        key={tag.datum}
                        className={
                          tag.ist_wochenende
                            ? 'bg-surface-canvas/80 text-ink-muted'
                            : tagHinweise.length > 0
                              ? 'bg-danger-50/40'
                              : istRoh
                                ? 'bg-primary-50/60 hover:bg-primary-100/50'
                                : 'bg-surface hover:bg-surface-canvas/60'
                        }
                      >
                        <td className="whitespace-nowrap px-3.5 py-2.5 font-medium tabular-nums text-ink">
                          <span className="inline-block w-7 text-ink-muted">{tag.wochentag}</span>
                          {formatDatumKurz(tag.datum)}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5">
                          <span className="inline-flex items-center gap-1.5">
                            <span
                              className={`inline-flex min-w-[26px] items-center justify-center rounded border px-1.5 py-0.5 text-[10px] font-bold leading-none ${badge.cls}`}
                            >
                              {badge.label}
                            </span>
                            <span className="font-medium text-ink">{tag.status_label}</span>
                          </span>
                        </td>
                        <td className="px-2.5 py-2.5 tabular-nums text-ink">
                          <div className="flex flex-wrap items-center gap-1.5 whitespace-nowrap">
                            <span>
                              {zeigeKommen || zeigeGehen
                                ? `${zeigeKommen ?? '—'} – ${zeigeGehen ?? '—'}`
                                : '—'}
                            </span>
                            {!istRoh && tag.modifiziert && (
                              <button
                                type="button"
                                onClick={() => setExpandedDiffDay(diffOpen ? null : tag.datum)}
                                title="Unterschied zum Rohstempel anzeigen"
                                className="inline-flex items-center rounded border border-warning-600/40 bg-warning-50 px-1.5 py-0.5 text-[10px] font-bold text-warning-600 hover:opacity-85"
                              >
                                * Geändert
                              </button>
                            )}
                          </div>
                          {safeArray(tag.event_timezones)
                            .filter((tz) => tz && tz !== 'Europe/Berlin')
                            .map((tz) => (
                              <div key={tz} className="mt-1">
                                <TimezoneBadge
                                  timezone={tz}
                                  localTimeStr={tag.ortszeit_kommen}
                                  berlinTimeStr={tag.roh_kommen ?? tag.kommen}
                                  compact
                                />
                              </div>
                            ))}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-ink-muted">
                          {zeigePause > 0 ? `${zeigePause} Min` : '—'}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-ink">
                          {tagSoll > 0 ? formatStunden(tagSoll) : '—'}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right font-semibold tabular-nums text-ink">
                          {zeigeIst > 0 ? formatStunden(zeigeIst) : '—'}
                        </td>
                        <td
                          className={`whitespace-nowrap px-2.5 py-2.5 text-right font-semibold tabular-nums ${
                            tagSaldo < 0
                              ? 'text-danger-600'
                              : tagSaldo > 0
                                ? 'text-success-600'
                                : 'text-ink-muted'
                          }`}
                        >
                          {tagSoll > 0 || zeigeIst > 0
                            ? formatSaldo(tagSaldo)
                            : '—'}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-ink">
                          <div className="inline-flex items-center justify-end gap-1">
                            <span>{auftrRoh > 0 ? formatStunden(auftrRoh) : '—'}</span>
                            {tag.auto_pause_konflikt_offen && (
                              <Link
                                to="/inbox"
                                title="Offener Auto-Pausen-Konflikt in D1 prüfen"
                                className="inline-flex items-center rounded border border-danger-600/40 bg-danger-50 px-1 py-0.5 text-[10px] font-bold text-danger-600 hover:opacity-85"
                              >
                                [!]
                              </Link>
                            )}
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-ink">
                          {zuschlagSum > 0 ? formatStunden(zuschlagSum) : '—'}
                        </td>
                        <td className="px-3.5 py-2.5 text-ink-muted">
                          <span>{tag.lohn_wertung}</span>
                          {istRoh && tag.roh_hash_prefix && (
                            <span className="ms-2 inline-flex rounded bg-primary-100 px-1.5 py-0.5 font-mono text-[10px] text-primary-ink">
                              #{tag.roh_hash_prefix}
                            </span>
                          )}
                          {diffOpen && safeArray(tag.bewertung_aenderungen).length > 0 && (
                            <div className="mt-1 rounded border border-warning-600/40 bg-warning-50 px-2 py-1 text-[11px] text-warning-600">
                              Roh → Bewertet: {safeArray(tag.bewertung_aenderungen).join(' · ')}
                            </div>
                          )}
                          {safeArray(tag.notizen_intern).length > 0 && (
                            <div className="mt-1 flex flex-wrap items-center gap-1 text-[11px]">
                              <span className="rounded bg-surface-sunken px-1.5 py-0.5 text-[10px] font-semibold text-ink-muted">
                                Intern
                              </span>
                              <span className="text-ink">{safeArray(tag.notizen_intern).join(' · ')}</span>
                            </div>
                          )}
                          {safeArray(tag.notizen_kunde).length > 0 && (
                            <div className="mt-1 flex flex-wrap items-center gap-1 text-[11px]">
                              <span className="rounded bg-primary-100 px-1.5 py-0.5 text-[10px] font-semibold text-primary-ink">
                                Kundenrelevant
                              </span>
                              <span className="text-primary-ink">
                                {safeArray(tag.notizen_kunde).join(' · ')}
                              </span>
                            </div>
                          )}
                          {tagHinweise.length > 0 && (
                            <div className="mt-1 flex items-start gap-1 text-[11px] font-medium text-danger-600">
                              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                              <span>{tagHinweise.join(' · ')}</span>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Mobile Tageskarten (0px Horizontal-Overflow) */}
            <div className="divide-y divide-ink-border md:hidden">
              {tage.map((tag) => {
                const badge = statusBadgeStyle(tag);
                const zuschlagSum =
                  safeNumber(tag.nacht_stunden) +
                  safeNumber(tag.sonntag_stunden) +
                  safeNumber(tag.feiertag_stunden);
                const istRoh = modus === 'rohstempel';
                const zeigeKommen = istRoh ? (tag.roh_kommen ?? tag.kommen) : tag.kommen;
                const zeigeGehen = istRoh ? (tag.roh_gehen ?? tag.gehen) : tag.gehen;
                const zeigePause = safeNumber(istRoh ? (tag.roh_pause_minuten ?? tag.pause_minuten) : tag.pause_minuten);
                const zeigeIst = safeNumber(istRoh ? (tag.roh_stunden ?? tag.ist_stunden) : tag.ist_stunden);
                const tagSoll = safeNumber(tag.soll_stunden);
                const tagSaldo = safeNumber(tag.saldo_stunden);
                const tagHinweise = safeArray(tag.hinweise);
                const auftrRoh = safeNumber(tag.auftrag_roh_stunden);
                return (
                  <div
                    key={tag.datum}
                    className={`px-4 py-3 ${
                      tag.ist_wochenende ? 'bg-surface-canvas/80' : istRoh ? 'bg-primary-50/60' : 'bg-surface'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-xs font-semibold tabular-nums text-ink">
                          {tag.wochentag} {formatDatumKurz(tag.datum)}
                        </span>
                        <span
                          className={`inline-flex min-w-[26px] items-center justify-center rounded border px-1.5 py-0.5 text-[10px] font-bold leading-none ${badge.cls}`}
                        >
                          {badge.label}
                        </span>
                        <span className="text-xs font-medium text-ink">{tag.status_label}</span>
                        {!istRoh && tag.modifiziert && (
                          <span className="rounded bg-warning-50 px-1 py-0.5 text-[10px] font-bold text-warning-600">
                            *
                          </span>
                        )}
                      </div>
                      <span
                        className={`text-xs font-semibold tabular-nums ${
                          tagSaldo < 0
                            ? 'text-danger-600'
                            : tagSaldo > 0
                              ? 'text-success-600'
                              : 'text-ink-muted'
                        }`}
                      >
                        {tagSoll > 0 || zeigeIst > 0
                          ? formatSaldo(tagSaldo)
                          : '—'}
                      </span>
                    </div>

                    <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-ink-muted tabular-nums">
                      {(zeigeKommen || zeigeGehen) && (
                        <span>
                          {istRoh ? 'Roh' : 'Zeit'}:{' '}
                          <strong className="text-ink">{zeigeKommen ?? '—'}–{zeigeGehen ?? '—'}</strong>
                        </span>
                      )}
                      {safeArray(tag.event_timezones)
                        .filter((tz) => tz && tz !== 'Europe/Berlin')
                        .map((tz) => (
                          <TimezoneBadge
                            key={tz}
                            timezone={tz}
                            localTimeStr={tag.ortszeit_kommen}
                            berlinTimeStr={tag.roh_kommen ?? tag.kommen}
                            compact
                          />
                        ))}
                      {zeigePause > 0 && <span>Pause: {zeigePause} Min</span>}
                      {tagSoll > 0 && <span>Soll: {formatStunden(tagSoll)}</span>}
                      {zeigeIst > 0 && (
                        <span>
                          Ist: <strong className="text-ink">{formatStunden(zeigeIst)}</strong>
                        </span>
                      )}
                      {auftrRoh > 0 && (
                        <span>
                          Auftr. Roh: <strong className="text-ink">{formatStunden(auftrRoh)}</strong>
                          {tag.auto_pause_konflikt_offen && (
                            <Link to="/inbox" className="ms-1 font-bold text-danger-600">
                              [!]
                            </Link>
                          )}
                        </span>
                      )}
                      {zuschlagSum > 0 && <span>Zuschlag: {formatStunden(zuschlagSum)}</span>}
                    </div>

                    <p className="mt-1 text-[11px] text-ink-muted">
                      {tag.lohn_wertung}
                      {istRoh && tag.roh_hash_prefix ? ` · #${tag.roh_hash_prefix}` : ''}
                    </p>
                    {safeArray(tag.notizen_intern).length > 0 && (
                      <p className="mt-1 text-[11px] text-ink">
                        <span className="me-1 rounded bg-surface-sunken px-1 py-0.5 text-[10px] font-semibold text-ink-muted">
                          Intern
                        </span>
                        {safeArray(tag.notizen_intern).join(' · ')}
                      </p>
                    )}
                    {safeArray(tag.notizen_kunde).length > 0 && (
                      <p className="mt-1 text-[11px] text-primary-ink">
                        <span className="me-1 rounded bg-primary-100 px-1 py-0.5 text-[10px] font-semibold text-primary-ink">
                          Kundenrelevant
                        </span>
                        {safeArray(tag.notizen_kunde).join(' · ')}
                      </p>
                    )}

                    {tagHinweise.length > 0 && (
                      <div className="mt-1.5 flex items-start gap-1 text-[11px] font-medium text-danger-600">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>{tagHinweise.join(' · ')}</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
};

function FehlzeitSummenZeile({
  kuerzel,
  gruppe,
  label,
  tage,
  stunden,
  highlight = false,
}: {
  kuerzel: string;
  gruppe: string;
  label: string;
  tage: number;
  stunden: number;
  highlight?: boolean;
}) {
  const style = fehlzeitStyleFuer(gruppe);
  return (
    <div
      className={`flex items-center justify-between gap-2 px-3 py-2 ${
        highlight ? 'bg-danger-50/70' : 'bg-surface'
      }`}
    >
      <dt className="flex min-w-0 items-center gap-2">
        <span
          className={`inline-flex min-w-[26px] shrink-0 items-center justify-center rounded border px-1.5 py-0.5 text-[10px] font-bold leading-none ${style.badgeClass}`}
        >
          {kuerzel}
        </span>
        <span className="truncate font-medium text-ink">{label}</span>
      </dt>
      <dd className="shrink-0 font-semibold tabular-nums text-ink">
        {tage} {tage === 1 ? 'Tag' : 'Tage'}{' '}
        <span className="font-normal text-ink-muted">({formatStunden(stunden)})</span>
      </dd>
    </div>
  );
}
