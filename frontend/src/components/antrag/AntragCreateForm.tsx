/**
 * AntragCreateForm Component
 * Formular für Urlaubsantrag (Genehmigungs-Workflow) und Krankmeldung
 * (Anzeige nach §5 EFZG — Status wird direkt 'angezeigt' gesetzt) mit
 * Live-Feiertags- & Zeitmodell-Vorschau (GET /api/v1/antraege/vorschau-tage).
 */

import React, { useEffect, useState } from 'react';
import { CalendarDays, Info } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, Button, InlineAlert, Spinner } from '../common';
import { useAntrag } from '../../hooks';
import { useI18n } from '../../i18n';
import { getAntragVorschauTage } from '../../services';
import { formatDate } from '../../utils';
import toast from 'react-hot-toast';
import type { ApplicationType, VorschauTageResponse } from '../../types';

type FormTyp = 'urlaub' | 'krank' | 'krank_ohne_lfz' | 'fza' | 'sonderurlaub' | 'unbezahlt';

const TYPE_OPTIONS: { value: FormTyp; label: string; lohnHinweis: string }[] = [
  { value: 'urlaub', label: 'Urlaub (U)', lohnHinweis: 'Bezahlt · mindert Urlaubskonto' },
  { value: 'krank', label: 'Krank mit LFZ ≤ 6 W. (K)', lohnHinweis: 'Anzeige (§5 EFZG) · Lohnfortzahlung AG' },
  { value: 'krank_ohne_lfz', label: 'Krank ohne LFZ > 6 W. / Krankengeld (K0)', lohnHinweis: 'Anzeige · unbezahlt AG / Krankengeld (§44 SGB V)' },
  { value: 'fza', label: 'Überstundenabbau / Freizeitausgleich (ÜA)', lohnHinweis: 'Mindert Überstundenkonto' },
  { value: 'sonderurlaub', label: 'Sonstige Fehlzeit: Sonderurlaub (SF)', lohnHinweis: 'Bezahlt nach §616 BGB' },
  { value: 'unbezahlt', label: 'Sonstige Fehlzeit: Unbezahlte Freistellung (SF)', lohnHinweis: 'Unbezahlt' },
];

const WEEKDAY_SHORT = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

function countWeekendDays(von: string, bis: string): number {
  if (!von || !bis || bis < von) return 0;
  let count = 0;
  const cur = new Date(`${von}T12:00:00Z`);
  const end = new Date(`${bis}T12:00:00Z`);
  while (cur <= end && count < 400) {
    const day = cur.getUTCDay();
    if (day === 0 || day === 6) count += 1;
    cur.setUTCDate(cur.getUTCDate() + 1);
  }
  return count;
}

const REGION_OPTIONS: Array<{ value: string; label: string }> = [
  { value: '', label: 'Mandanten-Standard' },
  { value: 'de-bw', label: 'Baden-Württemberg (DE-BW)' },
  { value: 'de-by', label: 'Bayern (DE-BY)' },
  { value: 'de-be', label: 'Berlin (DE-BE)' },
  { value: 'de-bb', label: 'Brandenburg (DE-BB)' },
  { value: 'de-hb', label: 'Bremen (DE-HB)' },
  { value: 'de-hh', label: 'Hamburg (DE-HH)' },
  { value: 'de-he', label: 'Hessen (DE-HE)' },
  { value: 'de-mv', label: 'Mecklenburg-Vorpommern (DE-MV)' },
  { value: 'de-ni', label: 'Niedersachsen (DE-NI)' },
  { value: 'de-nw', label: 'Nordrhein-Westfalen (DE-NW)' },
  { value: 'de-rp', label: 'Rheinland-Pfalz (DE-RP)' },
  { value: 'de-sl', label: 'Saarland (DE-SL)' },
  { value: 'de-sn', label: 'Sachsen (DE-SN)' },
  { value: 'de-st', label: 'Sachsen-Anhalt (DE-ST)' },
  { value: 'de-sh', label: 'Schleswig-Holstein (DE-SH)' },
  { value: 'de-th', label: 'Thüringen (DE-TH)' },
  { value: 'at', label: 'Österreich (AT)' },
  { value: 'ch', label: 'Schweiz (CH)' },
];

export const AntragCreateForm: React.FC = () => {
  const { create, isSubmitting } = useAntrag();
  const { t } = useI18n();
  const [typ, setTyp] = useState<FormTyp>('urlaub');
  const [vonDatum, setVonDatum] = useState('');
  const [bisDatum, setBisDatum] = useState('');
  const [region, setRegion] = useState('');
  const [grund, setGrund] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);

  const [vorschau, setVorschau] = useState<VorschauTageResponse | null>(null);
  const [vorschauLoading, setVorschauLoading] = useState(false);
  const [vorschauError, setVorschauError] = useState<string | null>(null);

  const isKrank = typ === 'krank' || typ === 'krank_ohne_lfz';
  const gewaehlterTyp = TYPE_OPTIONS.find((o) => o.value === typ);

  useEffect(() => {
    if (!vonDatum || !bisDatum || bisDatum < vonDatum) {
      setVorschau(null);
      setVorschauError(null);
      setVorschauLoading(false);
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setVorschauLoading(true);
      setVorschauError(null);
      getAntragVorschauTage(
        {
          von_datum: vonDatum,
          bis_datum: bisDatum,
          typ: typ as ApplicationType,
          region: region || undefined,
        },
        controller.signal
      )
        .then((res) => {
          if (!controller.signal.aborted) {
            setVorschau(res);
          }
        })
        .catch((err) => {
          if (controller.signal.aborted) return;
          const aborted =
            typeof err === 'object' &&
            err !== null &&
            ((err as { name?: string }).name === 'CanceledError' ||
              (err as { code?: string }).code === 'ERR_CANCELED');
          if (!aborted) {
            setVorschau(null);
            setVorschauError(t('antraege.preview.error'));
          }
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setVorschauLoading(false);
          }
        });
    }, 200);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [vonDatum, bisDatum, typ, region, t]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!vonDatum || !bisDatum) {
      setValidationError('Bitte von- und bis-Datum angeben.');
      return;
    }
    if (bisDatum < vonDatum) {
      setValidationError('Das bis-Datum darf nicht vor dem von-Datum liegen.');
      return;
    }

    try {
      await create({
        typ: typ as ApplicationType,
        von_datum: vonDatum,
        bis_datum: bisDatum,
        grund: grund.trim() || undefined,
      });
      toast.success(
        isKrank ? 'Krankmeldung wurde angezeigt' : 'Antrag wurde eingereicht'
      );
      setVonDatum('');
      setBisDatum('');
      setGrund('');
      setVorschau(null);
    } catch {
      toast.error('Anlegen fehlgeschlagen — Details siehe Fehlermeldung');
    }
  };

  const arbeitstage = vorschau ? (vorschau.arbeitstage ?? vorschau.arbeitstage_netto ?? 0) : 0;
  const kalendertage = vorschau ? (vorschau.kalendertage ?? vorschau.kalender_tage ?? 0) : 0;
  const feiertageListe = vorschau?.feiertage_im_zeitraum ?? [];
  const feiertageAnzahl = vorschau
    ? (vorschau.feiertage_anzahl ?? feiertageListe.length)
    : 0;
  const abzugTage = vorschau
    ? (vorschau.abzug_tage ?? (typ === 'urlaub' ? arbeitstage : 0))
    : 0;
  const wochenendenAnzahl = vorschau
    ? (vorschau.wochenenden_anzahl ?? countWeekendDays(vonDatum, bisDatum))
    : 0;
  const wochenTageCount =
    vorschau?.wochen_arbeitstage == null
      ? null
      : Array.isArray(vorschau.wochen_arbeitstage)
        ? vorschau.wochen_arbeitstage.length
        : vorschau.wochen_arbeitstage;
  const wochenTageKurz =
    Array.isArray(vorschau?.wochen_arbeitstage) && vorschau.wochen_arbeitstage.length > 0
      ? vorschau.wochen_arbeitstage
          .map((d) => WEEKDAY_SHORT[d])
          .filter(Boolean)
          .join('/')
      : null;

  return (
    <Card variant="elevated">
      <CardHeader>
        <CardTitle>Neuer Antrag / neue Krankmeldung</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Typ + Feiertagsregion */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="antrag-typ" className="mb-1 block text-sm font-medium text-ink">
                Art
              </label>
              <select
                id="antrag-typ"
                value={typ}
                onChange={(e) => setTyp(e.target.value as FormTyp)}
                className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
              >
                {TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              {gewaehlterTyp && (
                <p className="mt-1 text-xs text-ink-muted">
                  Lohn-Wertung: <strong>{gewaehlterTyp.lohnHinweis}</strong>
                </p>
              )}
            </div>

            <div>
              <label htmlFor="antrag-region" className="mb-1 block text-sm font-medium text-ink">
                {t('antraege.preview.regionLabel')}
              </label>
              <select
                id="antrag-region"
                data-testid="antrag-region-select"
                value={region}
                onChange={(e) => setRegion(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
              >
                {REGION_OPTIONS.map((opt) => (
                  <option key={opt.value || 'default'} value={opt.value}>
                    {opt.value === '' ? t('antraege.preview.regionDefault') : opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {isKrank && (
            <InlineAlert variant="danger">
              Die Krankmeldung ist eine <strong>Anzeige</strong> nach §5 EFZG — sie wird
              nicht genehmigt oder abgelehnt, sondern erhält direkt den Status „angezeigt“.
              {typ === 'krank_ohne_lfz' && (
                <> Zeiten über 6 Wochen werden separat als <strong>Krank ohne LFZ (Krankengeld)</strong> ausgewertet.</>
              )}
            </InlineAlert>
          )}

          {/* Zeitraum */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="antrag-von" className="mb-1 block text-sm font-medium text-ink">
                Von
              </label>
              <input
                id="antrag-von"
                type="date"
                value={vonDatum}
                max={bisDatum || undefined}
                onChange={(e) => setVonDatum(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
              />
            </div>
            <div>
              <label htmlFor="antrag-bis" className="mb-1 block text-sm font-medium text-ink">
                Bis
              </label>
              <input
                id="antrag-bis"
                type="date"
                value={bisDatum}
                min={vonDatum || undefined}
                onChange={(e) => setBisDatum(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
              />
            </div>
          </div>

          {/* Live Feiertags- & Zeitmodell-Vorschau */}
          {vorschauLoading && (
            <div
              data-testid="antrag-vorschau-loading"
              className="flex items-center gap-2 rounded-lg border border-ink-border bg-surface-canvas px-3 py-2.5 text-xs text-ink-muted"
            >
              <Spinner size="sm" />
              <span>{t('antraege.preview.loading')}</span>
            </div>
          )}

          {vorschauError && (
            <InlineAlert variant="warning">{vorschauError}</InlineAlert>
          )}

          {vorschau && !vorschauLoading && (
            <div
              data-testid="antrag-vorschau-tage"
              className="zr-schichtkante-akzent rounded-lg border border-ink-border bg-surface-canvas p-3.5 text-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 font-semibold text-ink">
                  <CalendarDays className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                  <span>{t('antraege.preview.title')}</span>
                </span>
                {(vorschau.zeitmodell_name || wochenTageCount != null) && (
                  <span className="rounded border border-ink-border bg-surface px-2 py-0.5 text-xs font-medium text-ink-muted">
                    {vorschau.zeitmodell_name ?? t('antraege.preview.timeModel')}
                    {wochenTageKurz && ` · ${wochenTageKurz}`}
                    {wochenTageCount != null &&
                      ` · ${t('antraege.preview.daysPerWeek', { count: wochenTageCount })}`}
                  </span>
                )}
              </div>

              <dl className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-5">
                <div className="rounded border border-ink-border bg-surface p-2">
                  <dt className="text-ink-muted">{t('antraege.preview.workdays')}</dt>
                  <dd className="mt-0.5 text-base font-semibold tabular-nums text-ink">
                    {arbeitstage}
                  </dd>
                </div>
                <div className="rounded border border-ink-border bg-surface p-2">
                  <dt className="text-ink-muted">{t('antraege.preview.calendarDays')}</dt>
                  <dd className="mt-0.5 text-base font-semibold tabular-nums text-ink">
                    {kalendertage}
                  </dd>
                </div>
                <div className="rounded border border-ink-border bg-surface p-2">
                  <dt className="text-ink-muted">{t('antraege.preview.holidays')}</dt>
                  <dd className="mt-0.5 text-base font-semibold tabular-nums text-ink">
                    {feiertageAnzahl}
                  </dd>
                </div>
                <div className="rounded border border-ink-border bg-surface p-2">
                  <dt className="text-ink-muted">{t('antraege.preview.weekends')}</dt>
                  <dd className="mt-0.5 text-base font-semibold tabular-nums text-ink">
                    {wochenendenAnzahl}
                  </dd>
                </div>
                <div className="rounded border border-primary-600/30 bg-primary-50 p-2">
                  <dt className="text-primary-ink">{t('antraege.preview.deductedDays')}</dt>
                  <dd className="mt-0.5 text-base font-semibold tabular-nums text-primary-ink">
                    {abzugTage}
                  </dd>
                </div>
              </dl>

              {typ !== 'urlaub' && (
                <p className="mt-2 flex items-center gap-1.5 text-xs text-ink-muted">
                  <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{t('antraege.preview.noDeductionForType')}</span>
                </p>
              )}

              {feiertageListe.length > 0 && (
                <div className="mt-2.5 border-t border-ink-border pt-2">
                  <p className="text-xs font-medium text-ink-muted">
                    {t('antraege.preview.holidayListTitle')}:
                  </p>
                  <ul className="mt-1 flex flex-wrap gap-1.5 text-xs">
                    {feiertageListe.map((ft) => (
                      <li
                        key={`${ft.datum}-${ft.bezeichnung}`}
                        className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface px-2 py-0.5 tabular-nums text-ink"
                      >
                        <span className="font-medium">{formatDate(ft.datum)}</span>
                        <span className="text-ink-muted">· {ft.bezeichnung}</span>
                        {ft.halber_tag && (
                          <span className="text-primary-ink">({t('antraege.preview.halfDay')})</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* Grund */}
          <div>
            <label htmlFor="antrag-grund" className="mb-1 block text-sm font-medium text-ink">
              Grund {isKrank ? '(z. B. Art der Erkrankung, optional)' : '(optional)'}
            </label>
            <textarea
              id="antrag-grund"
              value={grund}
              onChange={(e) => setGrund(e.target.value)}
              maxLength={1000}
              rows={3}
              className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
            />
          </div>

          {validationError && (
            <InlineAlert variant="danger">{validationError}</InlineAlert>
          )}

          <Button type="submit" isLoading={isSubmitting} disabled={isSubmitting}>
            {isKrank ? 'Krankmeldung anzeigen' : 'Antrag einreichen'}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
};
