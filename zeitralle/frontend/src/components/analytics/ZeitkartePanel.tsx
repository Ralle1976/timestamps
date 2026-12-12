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
import { fetchZeitkarte, getErrorMessage, saveZeitkartePdf } from '../../services';
import { formatSaldo, formatStunden } from '../../utils/analytics';
import { fehlzeitStyleFuer } from '../../utils/fehlzeiten';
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
      cls: 'bg-[#1C1B18] text-white border-[#1C1B18]',
    };
  }
  if (tag.status_typ === 'feiertag') {
    return {
      label: 'FT',
      cls: 'bg-[#FEFCE8] text-[#A16207] border-[#A16207]/40',
    };
  }
  if (tag.status_typ === 'frei') {
    return {
      label: '—',
      cls: 'bg-[#EFEBE3] text-[#5E5A50] border-[#D8D2C6]',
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
}) => {
  const [selectedUserId, setSelectedUserId] = useState<string>(initialUserId ?? '');
  const [modus, setModus] = useState<'bewertet' | 'rohstempel'>('bewertet');
  const [pdfBusy, setPdfBusy] = useState(false);
  const [expandedDiffDay, setExpandedDiffDay] = useState<string | null>(null);
  const [daten, setDaten] = useState<ZeitkarteDaten | null>(null);
  const [laden, setLaden] = useState(true);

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

  const load = useCallback(async () => {
    setLaden(true);
    setFehler(null);
    try {
      const res = await fetchZeitkarte({
        zeitraum,
        stichtag,
        user_id: selectedUserId || undefined,
      });
      setDaten(res);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaden(false);
    }
  }, [zeitraum, stichtag, selectedUserId]);

  useEffect(() => {
    void load();
  }, [load]);

  const sum = daten?.zusammenfassung;
  const aktiveUserId = daten?.mitarbeiter.user_id;
  const kannMitarbeiterWaehlen = (daten?.auswaehlbare_mitarbeiter.length ?? 0) > 1;

  return (
    <div className="space-y-5">
      {/* Steuerleiste der Zeitkarte */}
      <div className="rounded-lg border border-[#D8D2C6] bg-white p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Umschalter Wochenzeitkarte / Monatszeitkarte + Navigation */}
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Zeitkarten-Ansicht"
              className="inline-flex overflow-hidden rounded-md border border-[#8A8375]/60 bg-white"
            >
              {(['woche', 'monat'] as ZeitraumTyp[]).map((typ) => (
                <button
                  key={typ}
                  type="button"
                  onClick={() => onZeitraumChange(typ)}
                  aria-pressed={zeitraum === typ}
                  className={
                    zeitraum === typ
                      ? 'min-h-[38px] bg-[#C2410C] px-3 py-1.5 text-xs font-semibold text-white transition-colors duration-150'
                      : 'min-h-[38px] bg-white px-3 py-1.5 text-xs font-medium text-[#1C1B18] transition-colors duration-150 hover:bg-[#EFEBE3]'
                  }
                >
                  {typ === 'woche' ? 'Wochenzeitkarte' : 'Monatszeitkarte'}
                </button>
              ))}
            </div>

            <div className="inline-flex items-center gap-1 rounded-md border border-[#8A8375]/60 bg-white p-0.5">
              <button
                type="button"
                aria-label="Vorheriger Zeitraum"
                onClick={() => onStichtagChange(shiftStichtag(stichtag, zeitraum, -1))}
                className="flex min-h-[34px] min-w-[34px] items-center justify-center rounded text-[#1C1B18] hover:bg-[#EFEBE3]"
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => onStichtagChange(toIso(new Date()))}
                className="min-h-[34px] rounded px-2.5 text-xs font-semibold text-[#1C1B18] hover:bg-[#EFEBE3]"
              >
                Heute
              </button>
              <button
                type="button"
                aria-label="Nächster Zeitraum"
                onClick={() => onStichtagChange(shiftStichtag(stichtag, zeitraum, 1))}
                className="flex min-h-[34px] min-w-[34px] items-center justify-center rounded text-[#1C1B18] hover:bg-[#EFEBE3]"
              >
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            {daten && (
              <span className="inline-flex items-center gap-1.5 rounded bg-[#EFEBE3] px-2.5 py-1.5 text-xs font-semibold text-[#1C1B18] tabular-nums">
                <Calendar className="h-3.5 w-3.5 text-[#C2410C]" aria-hidden="true" />
                {daten.zeitraum.label} ({daten.zeitraum.von} – {daten.zeitraum.bis})
              </span>
            )}

            {/* 1-Klick-Umschalter Rohstempel (GoBD) <-> Bewertet (Lohnvorbereitung) */}
            <div
              role="group"
              aria-label="Ansichtsmodus Zeitkarte"
              data-testid="d4-mode-switch"
              className="inline-flex overflow-hidden rounded-md border border-[#8A8375]/60 bg-white"
            >
              <button
                type="button"
                onClick={() => setModus('bewertet')}
                aria-pressed={modus === 'bewertet'}
                className={
                  modus === 'bewertet'
                    ? 'min-h-[38px] bg-[#1C1B18] px-3 py-1.5 text-xs font-semibold text-white transition-colors duration-150'
                    : 'min-h-[38px] bg-white px-3 py-1.5 text-xs font-medium text-[#1C1B18] transition-colors duration-150 hover:bg-[#EFEBE3]'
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
                    ? 'min-h-[38px] bg-[#1E3A8A] px-3 py-1.5 text-xs font-semibold text-white transition-colors duration-150'
                    : 'min-h-[38px] bg-white px-3 py-1.5 text-xs font-medium text-[#1C1B18] transition-colors duration-150 hover:bg-[#EFF6FF]'
                }
              >
                Rohstempel (GoBD)
              </button>
            </div>
          </div>

          {/* Mitarbeiter-Auswahl + Zeitkarte PDF + Admin-Only-Exporte */}
          <div className="flex flex-wrap items-center gap-2">
            {kannMitarbeiterWaehlen && (
              <label className="inline-flex items-center gap-1.5 text-xs font-medium text-[#5E5A50]">
                <User className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Mitarbeiter:</span>
                <select
                  aria-label="Mitarbeiter für Zeitkarte wählen"
                  value={aktiveUserId ?? selectedUserId}
                  onChange={(e) => setSelectedUserId(e.target.value)}
                  className="min-h-[38px] rounded border border-[#8A8375]/60 bg-white px-2.5 py-1 text-xs font-semibold text-[#1C1B18]"
                >
                  {(daten?.auswaehlbare_mitarbeiter ?? []).map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.name}
                      {m.personalnummer ? ` (#${m.personalnummer})` : ''}
                    </option>
                  ))}
                </select>
              </label>
            )}

            <button
              type="button"
              disabled={pdfBusy || !aktiveUserId}
              onClick={() => void handleZeitkartePdf()}
              data-testid="zeitkarte-pdf-btn"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-[#1E3A8A]/40 bg-[#EFF6FF] px-2.5 py-1 text-xs font-semibold text-[#1E3A8A] hover:bg-[#DBEAFE] disabled:opacity-40"
            >
              <Printer className="h-3.5 w-3.5" aria-hidden="true" />
              {pdfBusy ? 'PDF…' : 'Zeitkarte PDF'}
            </button>

            {canExport && (
              <div className="inline-flex flex-wrap items-center gap-1.5" data-testid="zeitkarte-admin-exports">
                <button
                  type="button"
                  disabled={exporting !== null || !aktiveUserId}
                  onClick={() => onExport('csv', aktiveUserId)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-[#8A8375] bg-white px-2.5 py-1 text-xs font-semibold text-[#1C1B18] hover:bg-[#EFEBE3] disabled:opacity-40"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5 text-[#15803D]" aria-hidden="true" />
                  {exporting === 'csv' ? 'Export…' : 'CSV'}
                </button>
                <button
                  type="button"
                  disabled={exporting !== null || !aktiveUserId}
                  onClick={() => onExport('pdf', aktiveUserId)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-[#8A8375] bg-white px-2.5 py-1 text-xs font-semibold text-[#1C1B18] hover:bg-[#EFEBE3] disabled:opacity-40"
                >
                  <FileText className="h-3.5 w-3.5 text-[#B91C1C]" aria-hidden="true" />
                  {exporting === 'pdf' ? 'Export…' : 'PDF'}
                </button>
                <button
                  type="button"
                  disabled={exporting !== null || !aktiveUserId}
                  onClick={() => onExport('datev', aktiveUserId)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded bg-[#1C1B18] px-3 py-1 text-xs font-semibold text-white hover:bg-[#3A3832] disabled:opacity-40"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  {exporting === 'datev' ? 'Export…' : 'DATEV'}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {fehler && <ErrorBanner message={fehler} />}

      {modus === 'rohstempel' && (
        <div
          data-testid="d4-raw-gobd-banner"
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#1E3A8A] bg-[#EFF6FF] px-4 py-3 text-xs text-[#1E3A8A]"
        >
          <div className="flex items-center gap-2 font-semibold">
            <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Rohstempel-Ansicht (Unveränderliches GoBD-Original)</span>
          </div>
          <span className="text-[#1E40AF]">
            Zeigt exakte Terminal-/App-Stempelzeiten mit SHA-256-Nachweis ohne Rundung oder Karenz.
          </span>
        </div>
      )}

      {laden && !daten ? (
        <div className="rounded-lg border border-[#D8D2C6] bg-white py-12">
          <Spinner size="md" />
        </div>
      ) : daten && sum ? (
        <>
          {/* Bedingte Konten-Kacheln (nur angezeigt wenn aktiv oder Bewegung != 0) */}
          {(daten.konten?.length ?? 0) > 0 && (
            <section
              aria-label="Aktive Zeit- und Lohnkonten"
              data-testid="d4-conditional-accounts"
              className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6"
            >
              {(daten.konten ?? []).map((k) => {
                const badgeCls =
                  k.ampel === 'rot'
                    ? 'border-[#B91C1C]/40 bg-[#FEF2F2]'
                    : k.ampel === 'gelb'
                      ? 'border-[#D97706]/40 bg-[#FFFBEB]'
                      : 'border-[#D8D2C6] bg-white';
                return (
                  <div key={k.key} className={`rounded-lg border px-3 py-2.5 shadow-sm ${badgeCls}`}>
                    <p className="text-[11px] font-medium text-[#5E5A50]">{k.label}</p>
                    <p className="mt-0.5 text-sm font-bold tabular-nums text-[#1C1B18]">{k.wert}</p>
                    {k.untertitel && (
                      <p className="mt-0.5 text-[11px] text-[#5E5A50] leading-tight">{k.untertitel}</p>
                    )}
                  </div>
                );
              })}
            </section>
          )}

          {/* Nachberechnungs-Deltas aus bereits festgeschriebenen Vormonaten */}
          {(daten.retro_deltas?.length ?? 0) > 0 && (
            <div
              data-testid="d4-retro-deltas"
              className="rounded-lg border border-[#D97706]/40 bg-[#FFFBEB] px-4 py-3 text-xs text-[#92400E]"
            >
              <p className="font-semibold">
                Nachberechnungen aus abgeschlossenen Vormonaten ({daten.retro_deltas?.length}):
              </p>
              <ul className="mt-1 space-y-0.5">
                {(daten.retro_deltas ?? []).map((r) => (
                  <li key={r.id}>
                    Periode {r.ursprung_periode} · {formatDatumKurz(r.datum)} ·{' '}
                    <strong>
                      {r.stunden_delta > 0 ? `+${r.stunden_delta.toFixed(2)}` : r.stunden_delta.toFixed(2)} h
                    </strong>{' '}
                    ({r.lohnart}) — {r.grund}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {/* Kompakte Lohn-Vorbereitungs-Summenkarte (asymmetrischer 2-Block-Split) */}
          <section
            aria-labelledby="zeitkarte-summe-heading"
            className="rounded-lg border border-[#D8D2C6] border-l-[3px] border-l-[#C2410C] bg-white shadow-[0_1px_2px_rgba(0,0,0,0.05)]"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D2C6] bg-[#EFEBE3]/50 px-4 py-3 sm:px-5">
              <div className="flex flex-wrap items-center gap-2">
                <ClipboardList className="h-4 w-4 text-[#C2410C]" aria-hidden="true" />
                <h2 id="zeitkarte-summe-heading" className="text-base font-semibold text-[#1C1B18]">
                  {daten.mitarbeiter.name}
                </h2>
                {daten.mitarbeiter.personalnummer && (
                  <span className="rounded border border-[#D8D2C6] bg-white px-2 py-0.5 text-xs font-medium text-[#5E5A50] tabular-nums">
                    PNr {daten.mitarbeiter.personalnummer}
                  </span>
                )}
                {daten.mitarbeiter.kolonne_name && (
                  <span className="text-xs text-[#5E5A50]">· {daten.mitarbeiter.kolonne_name}</span>
                )}
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs text-[#5E5A50] tabular-nums">
                  {sum.arbeitstage_anzahl} Arbeitstage
                </span>
                <ComplianceBadge status={sum.compliance_status} compact />
              </div>
            </div>

            <div className="grid grid-cols-1 divide-y divide-[#D8D2C6] lg:grid-cols-12 lg:divide-x lg:divide-y-0">
              {/* Block 1: Arbeitszeit, Saldo, Pausen & Zuschlaege */}
              <div className="p-4 sm:p-5 lg:col-span-6">
                <h3 className="text-xs font-semibold text-[#5E5A50]">
                  Arbeitszeit, Pausen &amp; Zuschläge ({daten.zeitraum.label})
                </h3>
                <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
                  <div className="rounded border border-[#D8D2C6] bg-[#F7F5F0]/60 px-3 py-2.5">
                    <p className="text-xs text-[#5E5A50]">Soll-Stunden</p>
                    <p className="mt-0.5 text-lg font-semibold tabular-nums text-[#1C1B18]">
                      {formatStunden(sum.soll_stunden)}
                    </p>
                  </div>
                  <div className="rounded border border-[#D8D2C6] bg-[#F7F5F0]/60 px-3 py-2.5">
                    <p className="text-xs text-[#5E5A50]">Ist-Stunden</p>
                    <p className="mt-0.5 text-lg font-semibold tabular-nums text-[#1C1B18]">
                      {formatStunden(sum.ist_stunden)}
                    </p>
                  </div>
                  <div className="rounded border border-[#C2410C]/30 bg-[#FDF0E7]/50 px-3 py-2.5">
                    <p className="text-xs text-[#5E5A50]">Saldo / Überstunden</p>
                    <p
                      className={`mt-0.5 text-lg font-semibold tabular-nums ${
                        sum.saldo_stunden < 0
                          ? 'text-[#B91C1C]'
                          : sum.saldo_stunden > 0
                            ? 'text-[#15803D]'
                            : 'text-[#1C1B18]'
                      }`}
                    >
                      {formatSaldo(sum.saldo_stunden)}
                    </p>
                    <p className="text-[11px] text-[#5E5A50] tabular-nums">
                      Kumuliert: {formatSaldo(sum.kumulativ_saldo_stunden)}
                    </p>
                  </div>
                </div>

                <dl className="mt-3.5 grid grid-cols-2 gap-x-4 gap-y-2 border-t border-[#D8D2C6] pt-3 text-xs sm:grid-cols-4">
                  <div>
                    <dt className="text-[#5E5A50]">Pausen</dt>
                    <dd className="font-semibold tabular-nums text-[#1C1B18]">
                      {formatStunden(sum.pausen_stunden)} ({sum.pausen_minuten} Min)
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#5E5A50]">Nachtzuschlag</dt>
                    <dd className="font-semibold tabular-nums text-[#1C1B18]">
                      {formatStunden(sum.nacht_stunden)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#5E5A50]">Sonntagszuschlag</dt>
                    <dd className="font-semibold tabular-nums text-[#1C1B18]">
                      {formatStunden(sum.sonntag_stunden)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#5E5A50]">Feiertagszuschlag</dt>
                    <dd className="font-semibold tabular-nums text-[#1C1B18]">
                      {formatStunden(sum.feiertag_stunden)}
                    </dd>
                  </div>
                </dl>
              </div>

              {/* Block 2: Fehlzeiten fuer Lohnbuero (alle 5 Kategorien) */}
              <div className="p-4 sm:p-5 lg:col-span-6">
                <h3 className="text-xs font-semibold text-[#5E5A50]">
                  Fehlzeiten &amp; Lohn-Wertung (Übergabe Lohnbüro)
                </h3>
                <dl className="mt-3 divide-y divide-[#D8D2C6] rounded-md border border-[#D8D2C6] text-xs">
                  <FehlzeitSummenZeile
                    kuerzel="U"
                    gruppe="urlaub"
                    label="Urlaub (bezahlt, Urlaubskonto)"
                    tage={sum.urlaub_tage}
                    stunden={sum.urlaub_stunden}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="K"
                    gruppe="krank_lfz"
                    label="Krank mit LFZ (≤ 6 W., §3 EFZG)"
                    tage={sum.krank_mit_lfz_tage}
                    stunden={sum.krank_mit_lfz_stunden}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="K0"
                    gruppe="krank_ohne_lfz"
                    label="Krank ohne LFZ (> 6 W. / Krankengeld)"
                    tage={sum.krank_ohne_lfz_tage}
                    stunden={sum.krank_ohne_lfz_stunden}
                    highlight={sum.krank_ohne_lfz_tage > 0}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="ÜA"
                    gruppe="ueberstundenabbau"
                    label="Überstundenabbau (Freizeitausgleich)"
                    tage={sum.ueberstundenabbau_tage}
                    stunden={sum.ueberstundenabbau_stunden}
                  />
                  <FehlzeitSummenZeile
                    kuerzel="SF"
                    gruppe="sonstige_fehlzeit"
                    label="Sonstige Fehlzeiten (Sonderurlaub / unbezahlt)"
                    tage={sum.sonstige_fehlzeit_tage}
                    stunden={sum.sonstige_fehlzeit_stunden}
                  />
                </dl>
              </div>
            </div>

            <div className="flex items-center gap-2 border-t border-[#D8D2C6] bg-[#F7F5F0] px-4 py-2 text-xs text-[#5E5A50] sm:px-5">
              <Info className="h-3.5 w-3.5 shrink-0 text-[#C2410C]" aria-hidden="true" />
              <span>{sum.lohnbuero_hinweis}</span>
            </div>
          </section>

          {/* Tageszeilen — Desktop-Tabelle + Mobile-Karten */}
          <section
            aria-labelledby="zeitkarte-tage-heading"
            className="rounded-lg border border-[#D8D2C6] bg-white shadow-[0_1px_2px_rgba(0,0,0,0.04)]"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8D2C6] bg-[#EFEBE3]/50 px-4 py-3 sm:px-5">
              <h2 id="zeitkarte-tage-heading" className="text-base font-semibold text-[#1C1B18]">
                Tagesnachweis ({daten.zeitraum.label})
              </h2>
              <span className="text-xs text-[#5E5A50] tabular-nums">
                {daten.tage.length} Kalendertage
              </span>
            </div>

            {/* Desktop Tabelle */}
            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#D8D2C6] bg-[#EFEBE3] text-left font-semibold text-[#1C1B18]">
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
                <tbody className="divide-y divide-[#D8D2C6]">
                  {daten.tage.map((tag) => {
                    const badge = statusBadgeStyle(tag);
                    const zuschlagSum = tag.nacht_stunden + tag.sonntag_stunden + tag.feiertag_stunden;
                    const istRoh = modus === 'rohstempel';
                    const zeigeKommen = istRoh ? (tag.roh_kommen ?? tag.kommen) : tag.kommen;
                    const zeigeGehen = istRoh ? (tag.roh_gehen ?? tag.gehen) : tag.gehen;
                    const zeigePause = istRoh ? (tag.roh_pause_minuten ?? tag.pause_minuten) : tag.pause_minuten;
                    const zeigeIst = istRoh ? (tag.roh_stunden ?? tag.ist_stunden) : tag.ist_stunden;
                    const auftrRoh = tag.auftrag_roh_stunden ?? 0;
                    const diffOpen = expandedDiffDay === tag.datum;
                    return (
                      <tr
                        key={tag.datum}
                        className={
                          tag.ist_wochenende
                            ? 'bg-[#F7F5F0]/80 text-[#5E5A50]'
                            : tag.hinweise.length > 0
                              ? 'bg-[#FEF2F2]/40'
                              : istRoh
                                ? 'bg-[#EFF6FF]/35 hover:bg-[#EFF6FF]/60'
                                : 'bg-white hover:bg-[#F7F5F0]/60'
                        }
                      >
                        <td className="whitespace-nowrap px-3.5 py-2.5 font-medium tabular-nums text-[#1C1B18]">
                          <span className="inline-block w-7 text-[#5E5A50]">{tag.wochentag}</span>
                          {formatDatumKurz(tag.datum)}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5">
                          <span className="inline-flex items-center gap-1.5">
                            <span
                              className={`inline-flex min-w-[26px] items-center justify-center rounded border px-1.5 py-0.5 text-[10px] font-bold leading-none ${badge.cls}`}
                            >
                              {badge.label}
                            </span>
                            <span className="font-medium text-[#1C1B18]">{tag.status_label}</span>
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 tabular-nums text-[#1C1B18]">
                          {zeigeKommen || zeigeGehen
                            ? `${zeigeKommen ?? '—'} – ${zeigeGehen ?? '—'}`
                            : '—'}
                          {!istRoh && tag.modifiziert && (
                            <button
                              type="button"
                              onClick={() => setExpandedDiffDay(diffOpen ? null : tag.datum)}
                              title="Unterschied zum Rohstempel anzeigen"
                              className="ms-1.5 inline-flex items-center rounded bg-[#FFFBEB] px-1.5 py-0.5 text-[10px] font-bold text-[#B45309] border border-[#F59E0B]/40 hover:bg-[#FEF3C7]"
                            >
                              * Geändert
                            </button>
                          )}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-[#5E5A50]">
                          {zeigePause > 0 ? `${zeigePause} Min` : '—'}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-[#1C1B18]">
                          {tag.soll_stunden > 0 ? formatStunden(tag.soll_stunden) : '—'}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right font-semibold tabular-nums text-[#1C1B18]">
                          {zeigeIst > 0 ? formatStunden(zeigeIst) : '—'}
                        </td>
                        <td
                          className={`whitespace-nowrap px-2.5 py-2.5 text-right font-semibold tabular-nums ${
                            tag.saldo_stunden < 0
                              ? 'text-[#B91C1C]'
                              : tag.saldo_stunden > 0
                                ? 'text-[#15803D]'
                                : 'text-[#5E5A50]'
                          }`}
                        >
                          {tag.soll_stunden > 0 || zeigeIst > 0
                            ? formatSaldo(tag.saldo_stunden)
                            : '—'}
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-[#1C1B18]">
                          <div className="inline-flex items-center justify-end gap-1">
                            <span>{auftrRoh > 0 ? formatStunden(auftrRoh) : '—'}</span>
                            {tag.auto_pause_konflikt_offen && (
                              <Link
                                to="/inbox"
                                title="Offener Auto-Pausen-Konflikt in D1 prüfen"
                                className="inline-flex items-center rounded bg-[#FEF2F2] px-1 py-0.5 text-[10px] font-bold text-[#B91C1C] border border-[#FCA5A5] hover:bg-[#FEE2E2]"
                              >
                                [!]
                              </Link>
                            )}
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-2.5 py-2.5 text-right tabular-nums text-[#1C1B18]">
                          {zuschlagSum > 0 ? formatStunden(zuschlagSum) : '—'}
                        </td>
                        <td className="px-3.5 py-2.5 text-[#5E5A50]">
                          <span>{tag.lohn_wertung}</span>
                          {istRoh && tag.roh_hash_prefix && (
                            <span className="ms-2 inline-flex rounded bg-[#DBEAFE] px-1.5 py-0.5 text-[10px] font-mono text-[#1E3A8A]">
                              #{tag.roh_hash_prefix}
                            </span>
                          )}
                          {diffOpen && (tag.bewertung_aenderungen?.length ?? 0) > 0 && (
                            <div className="mt-1 rounded border border-[#F59E0B]/40 bg-[#FFFBEB] px-2 py-1 text-[11px] text-[#92400E]">
                              Roh → Bewertet: {tag.bewertung_aenderungen?.join(' · ')}
                            </div>
                          )}
                          {(tag.notizen_intern?.length ?? 0) > 0 && (
                            <div className="mt-1 flex flex-wrap items-center gap-1 text-[11px]">
                              <span className="rounded bg-[#EFEBE3] px-1.5 py-0.5 text-[10px] font-semibold text-[#5E5A50]">
                                Intern
                              </span>
                              <span className="text-[#1C1B18]">{tag.notizen_intern?.join(' · ')}</span>
                            </div>
                          )}
                          {(tag.notizen_kunde?.length ?? 0) > 0 && (
                            <div className="mt-1 flex flex-wrap items-center gap-1 text-[11px]">
                              <span className="rounded bg-[#DBEAFE] px-1.5 py-0.5 text-[10px] font-semibold text-[#1E40AF]">
                                Kundenrelevant
                              </span>
                              <span className="text-[#1E3A8A]">{tag.notizen_kunde?.join(' · ')}</span>
                            </div>
                          )}
                          {tag.hinweise.length > 0 && (
                            <div className="mt-1 flex items-start gap-1 text-[11px] font-medium text-[#B91C1C]">
                              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                              <span>{tag.hinweise.join(' · ')}</span>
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
            <div className="divide-y divide-[#D8D2C6] md:hidden">
              {daten.tage.map((tag) => {
                const badge = statusBadgeStyle(tag);
                const zuschlagSum = tag.nacht_stunden + tag.sonntag_stunden + tag.feiertag_stunden;
                const istRoh = modus === 'rohstempel';
                const zeigeKommen = istRoh ? (tag.roh_kommen ?? tag.kommen) : tag.kommen;
                const zeigeGehen = istRoh ? (tag.roh_gehen ?? tag.gehen) : tag.gehen;
                const zeigePause = istRoh ? (tag.roh_pause_minuten ?? tag.pause_minuten) : tag.pause_minuten;
                const zeigeIst = istRoh ? (tag.roh_stunden ?? tag.ist_stunden) : tag.ist_stunden;
                const auftrRoh = tag.auftrag_roh_stunden ?? 0;
                return (
                  <div
                    key={tag.datum}
                    className={`px-4 py-3 ${
                      tag.ist_wochenende ? 'bg-[#F7F5F0]/80' : istRoh ? 'bg-[#EFF6FF]/40' : 'bg-white'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-xs font-semibold tabular-nums text-[#1C1B18]">
                          {tag.wochentag} {formatDatumKurz(tag.datum)}
                        </span>
                        <span
                          className={`inline-flex min-w-[26px] items-center justify-center rounded border px-1.5 py-0.5 text-[10px] font-bold leading-none ${badge.cls}`}
                        >
                          {badge.label}
                        </span>
                        <span className="text-xs font-medium text-[#1C1B18]">{tag.status_label}</span>
                        {!istRoh && tag.modifiziert && (
                          <span className="rounded bg-[#FFFBEB] px-1 py-0.5 text-[10px] font-bold text-[#B45309]">
                            *
                          </span>
                        )}
                      </div>
                      <span
                        className={`text-xs font-semibold tabular-nums ${
                          tag.saldo_stunden < 0
                            ? 'text-[#B91C1C]'
                            : tag.saldo_stunden > 0
                              ? 'text-[#15803D]'
                              : 'text-[#5E5A50]'
                        }`}
                      >
                        {tag.soll_stunden > 0 || zeigeIst > 0
                          ? formatSaldo(tag.saldo_stunden)
                          : '—'}
                      </span>
                    </div>

                    <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-[#5E5A50] tabular-nums">
                      {(zeigeKommen || zeigeGehen) && (
                        <span>
                          {istRoh ? 'Roh' : 'Zeit'}:{' '}
                          <strong className="text-[#1C1B18]">{zeigeKommen ?? '—'}–{zeigeGehen ?? '—'}</strong>
                        </span>
                      )}
                      {zeigePause > 0 && <span>Pause: {zeigePause} Min</span>}
                      {tag.soll_stunden > 0 && <span>Soll: {formatStunden(tag.soll_stunden)}</span>}
                      {zeigeIst > 0 && (
                        <span>
                          Ist: <strong className="text-[#1C1B18]">{formatStunden(zeigeIst)}</strong>
                        </span>
                      )}
                      {auftrRoh > 0 && (
                        <span>
                          Auftr. Roh: <strong className="text-[#1C1B18]">{formatStunden(auftrRoh)}</strong>
                          {tag.auto_pause_konflikt_offen && (
                            <Link to="/inbox" className="ms-1 font-bold text-[#B91C1C]">
                              [!]
                            </Link>
                          )}
                        </span>
                      )}
                      {zuschlagSum > 0 && <span>Zuschlag: {formatStunden(zuschlagSum)}</span>}
                    </div>

                    <p className="mt-1 text-[11px] text-[#5E5A50]">
                      {tag.lohn_wertung}
                      {istRoh && tag.roh_hash_prefix ? ` · #${tag.roh_hash_prefix}` : ''}
                    </p>
                    {(tag.notizen_intern?.length ?? 0) > 0 && (
                      <p className="mt-1 text-[11px] text-[#1C1B18]">
                        <span className="me-1 rounded bg-[#EFEBE3] px-1 py-0.5 text-[10px] font-semibold text-[#5E5A50]">
                          Intern
                        </span>
                        {tag.notizen_intern?.join(' · ')}
                      </p>
                    )}
                    {(tag.notizen_kunde?.length ?? 0) > 0 && (
                      <p className="mt-1 text-[11px] text-[#1E3A8A]">
                        <span className="me-1 rounded bg-[#DBEAFE] px-1 py-0.5 text-[10px] font-semibold text-[#1E40AF]">
                          Kundenrelevant
                        </span>
                        {tag.notizen_kunde?.join(' · ')}
                      </p>
                    )}

                    {tag.hinweise.length > 0 && (
                      <div className="mt-1.5 flex items-start gap-1 text-[11px] font-medium text-[#B91C1C]">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>{tag.hinweise.join(' · ')}</span>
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
        highlight ? 'bg-[#FEF2F2]/70' : 'bg-white'
      }`}
    >
      <dt className="flex min-w-0 items-center gap-2">
        <span
          className={`inline-flex min-w-[26px] shrink-0 items-center justify-center rounded border px-1.5 py-0.5 text-[10px] font-bold leading-none ${style.badgeClass}`}
        >
          {kuerzel}
        </span>
        <span className="truncate font-medium text-[#1C1B18]">{label}</span>
      </dt>
      <dd className="shrink-0 font-semibold tabular-nums text-[#1C1B18]">
        {tage} {tage === 1 ? 'Tag' : 'Tage'}{' '}
        <span className="font-normal text-[#5E5A50]">({formatStunden(stunden)})</span>
      </dd>
    </div>
  );
}
