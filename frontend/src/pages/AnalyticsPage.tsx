/**
 * AnalyticsPage — Auswertung & Lohn-Vorbereitung (Handwerk-Cockpit)
 *
 * Zwei klare Ansichten:
 * 1) Wochen- & Monatszeitkarte pro Mitarbeiter (Lohn-Vorbereitungs-Auswertung)
 * 2) Team- & Gesamtübersicht (KPI-Karten, Verlaufsdiagramm, Mitarbeitertabelle)
 *
 * Strikte Einhaltung der ROLLEN_MATRIX.md:
 * Exporte (CSV, PDF, DATEV) bleiben ausschließlich admin-only.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  BarChart3,
  Briefcase,
  CalendarDays,
  ClipboardList,
  Clock,
  HeartPulse,
  Info,
  MapPin,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorBanner,
  InfoTooltip,
  InlineAlert,
  Spinner,
} from '../components/common';
import { DOMAIN_TOOLTIPS } from '../data/helpContent';
import {
  AnalyticsToolbar,
  BalkenDiagramm,
  ComplianceBadge,
  FehlzeitenStatistikPanel,
  KpiKarte,
  LeistungsnachweisPanel,
  MitarbeiterTabelle,
  OsmRouteTimelineViewer,
  ZeitkartePanel,
  ZielgruppenPortfolioCard,
} from '../components/analytics';
import { useAuth } from '../hooks';
import { useI18n } from '../i18n';
import { fetchUebersicht, saveAnalyticsExport, getErrorMessage } from '../services';
import { toDateString } from '../utils';
import { formatSaldo, formatStunden, saldoTendenz } from '../utils/analytics';
import type {
  AnalyticsUebersicht,
  ComplianceStatus,
  ExportArt,
  KpiTone,
  ZeitraumTyp,
} from '../types';

const COMPLIANCE_KURZ: Record<ComplianceStatus, string> = {
  gruen: 'Konform',
  gelb: 'Prüfen',
  rot: 'Verstoß',
  keine_daten: 'Keine Daten',
};

const COMPLIANCE_TON: Record<ComplianceStatus, KpiTone> = {
  gruen: 'green',
  gelb: 'amber',
  rot: 'red',
  keine_daten: 'blue',
};

const SEITENGROESSE = 100;

type AuswertungTab = 'zeitkarte' | 'leistungsnachweis' | 'fehlzeiten' | 'uebersicht' | 'gps';

export const AnalyticsPage: React.FC = () => {
  const { employeeId, period } = useParams<{ employeeId?: string; period?: string }>();
  const { user, isAdmin, isKolonnenführer } = useAuth();
  const { t } = useI18n();
  const canViewTeamAnalytics =
    isAdmin ||
    ['sachbearbeiter_lohn', 'pruefer_readonly', 'disponent', 'projektleiter'].includes(
      user?.rolle ?? ''
    );
  const [tab, setTab] = useState<AuswertungTab>('zeitkarte');
  const [zeitraum, setZeitraum] = useState<ZeitraumTyp>('monat');
  const [stichtag, setStichtag] = useState(() => {
    if (period && /^\d{4}-\d{2}$/.test(period)) return `${period}-01`;
    if (period && /^\d{4}-\d{2}-\d{2}$/.test(period)) return period;
    return toDateString(new Date());
  });
  const [daten, setDaten] = useState<AnalyticsUebersicht | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<ExportArt | null>(null);

  useEffect(() => {
    if (!canViewTeamAnalytics && !isKolonnenführer) {
      setIsLoading(false);
      return;
    }
    let aktiv = true;
    setIsLoading(true);
    setError(null);
    fetchUebersicht({ zeitraum, stichtag, limit: SEITENGROESSE })
      .then((antwort) => {
        if (aktiv) setDaten(antwort);
      })
      .catch((fehler) => {
        if (aktiv) setError(getErrorMessage(fehler));
      })
      .finally(() => {
        if (aktiv) setIsLoading(false);
      });
    return () => {
      aktiv = false;
    };
  }, [zeitraum, stichtag, canViewTeamAnalytics, isKolonnenführer]);

  const handleExport = useCallback(
    async (art: ExportArt, userId?: string) => {
      setExporting(art);
      try {
        const dateiname = await saveAnalyticsExport(art, {
          zeitraum,
          stichtag,
          user_id: userId,
          limit: SEITENGROESSE,
        });
        toast.success(`Download gestartet: ${dateiname}`);
      } catch (fehler) {
        toast.error(getErrorMessage(fehler));
      } finally {
        setExporting(null);
      }
    },
    [zeitraum, stichtag]
  );

  const summe = daten?.summe;
  const auffaelligkeiten = summe
    ? summe.tages_verstoesse + summe.pausen_verstoesse + summe.ruhezeit_verstoesse
    : 0;
  const saldo = summe?.saldo_stunden ?? 0;
  const saldoTone: KpiTone =
    saldoTendenz(saldo) === 'negativ' ? 'red' : saldoTendenz(saldo) === 'positiv' ? 'green' : 'blue';
  const angezeigt = daten?.kennzahlen.length ?? 0;
  const gesamt = daten?.gesamt_mitarbeiter ?? 0;

  return (
    <MainLayout>
      <div className="space-y-5">
        {/* Seitenkopf Handwerk-Cockpit */}
        <div className="zr-schichtkante-akzent flex flex-col gap-3 rounded-lg border border-ink-border bg-surface px-4 py-4 shadow-sm sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div>
            <div className="flex items-center gap-2">
              <BarChart3 className="h-5 w-5 text-primary-600" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight text-ink">
                Auswertung &amp; Zeitkarten
              </h1>
            </div>
            <p className="mt-0.5 text-sm text-ink-muted">
              {isAdmin
                ? 'Wochen- und Monatszeitkarten zur Lohn-Vorbereitung sowie Team-Übersicht und Buchhaltungs-Exporte.'
                : 'Ihre Wochen- und Monatszeitkarte sowie Soll/Ist, Pausen, Zuschläge und Fehlzeiten im eigenen Bereich.'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div
              role="tablist"
              aria-label="Auswertungsansicht"
              className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
            >
              <button
                type="button"
                role="tab"
                aria-selected={tab === 'zeitkarte'}
                onClick={() => setTab('zeitkarte')}
                className={
                  tab === 'zeitkarte'
                    ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors duration-150'
                    : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                }
              >
                <ClipboardList className="h-4 w-4" aria-hidden="true" />
                Zeitkarte (Woche / Monat)
              </button>
              <button
                type="button"
                role="tab"
                data-testid="analytics-tab-leistungsnachweis"
                aria-selected={tab === 'leistungsnachweis'}
                onClick={() => setTab('leistungsnachweis')}
                className={
                  tab === 'leistungsnachweis'
                    ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors duration-150'
                    : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                }
              >
                <Briefcase className="h-4 w-4" aria-hidden="true" />
                Leistungsnachweis
              </button>
              <button
                type="button"
                role="tab"
                data-testid="analytics-tab-fehlzeiten"
                aria-selected={tab === 'fehlzeiten'}
                onClick={() => setTab('fehlzeiten')}
                className={
                  tab === 'fehlzeiten'
                    ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors duration-150'
                    : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                }
              >
                <HeartPulse className="h-4 w-4" aria-hidden="true" />
                Fehlzeiten
              </button>
              {(canViewTeamAnalytics || isKolonnenführer) && (
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === 'uebersicht'}
                  onClick={() => setTab('uebersicht')}
                  className={
                    tab === 'uebersicht'
                      ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors duration-150'
                      : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                  }
                >
                  <BarChart3 className="h-4 w-4" aria-hidden="true" />
                  Gesamtübersicht
                </button>
              )}
              <button
                type="button"
                role="tab"
                data-testid="analytics-tab-gps"
                aria-selected={tab === 'gps'}
                onClick={() => setTab('gps')}
                className={
                  tab === 'gps'
                    ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors duration-150'
                    : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                }
              >
                <MapPin className="h-4 w-4" aria-hidden="true" />
                {t('gps.analytics.tabLabel')}
              </button>
            </div>
            <BereichsHistorieButton bereich="auswertung" label="Historie" />
          </div>
        </div>

        {tab === 'zeitkarte' ? (
          <ZeitkartePanel
            zeitraum={zeitraum}
            onZeitraumChange={setZeitraum}
            stichtag={stichtag}
            onStichtagChange={setStichtag}
            canExport={isAdmin}
            exporting={exporting}
            onExport={(art, userId) => void handleExport(art, userId)}
            initialUserId={employeeId}
          />
        ) : tab === 'leistungsnachweis' ? (
          <LeistungsnachweisPanel canExport={canViewTeamAnalytics || isKolonnenführer} />
        ) : tab === 'fehlzeiten' ? (
          <FehlzeitenStatistikPanel canExport={canViewTeamAnalytics || isKolonnenführer} />
        ) : tab === 'gps' ? (
          <OsmRouteTimelineViewer initialUserId={employeeId} />
        ) : (
          <div className="space-y-5">
            <AnalyticsToolbar
              zeitraum={zeitraum}
              onZeitraumChange={setZeitraum}
              stichtag={stichtag}
              onStichtagChange={setStichtag}
              onExport={(art) => void handleExport(art)}
              exporting={exporting}
              canExport={isAdmin}
              disabled={isLoading || !daten}
              zeitraumInfo={daten?.zeitraum}
              mitarbeiter={gesamt}
            />

            <ErrorBanner message={error} />

            {isLoading && !daten ? (
              <Card variant="elevated">
                <CardContent>
                  <Spinner size="md" />
                </CardContent>
              </Card>
            ) : daten && summe ? (
              <>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <KpiKarte
                    title="Ist-Stunden"
                    value={formatStunden(summe.ist_stunden)}
                    hint={
                      <>
                        Urlaub {formatStunden(summe.urlaub_stunden)} · Krank{' '}
                        {formatStunden(summe.krank_stunden)}
                      </>
                    }
                    tone="blue"
                    icon={Clock}
                  />
                  <KpiKarte
                    title="Soll-Stunden"
                    value={formatStunden(summe.soll_stunden)}
                    hint={`${summe.mitarbeiter} Mitarbeiter im Zeitraum`}
                    tone="purple"
                    icon={CalendarDays}
                  />
                  <KpiKarte
                    title="Überstunden-Saldo"
                    value={formatSaldo(summe.saldo_stunden)}
                    hint={`Kumuliert: ${formatSaldo(summe.kumulativ_saldo_stunden)}`}
                    tone={saldoTone}
                    icon={TrendingUp}
                  />
                  <KpiKarte
                    title="Compliance-Status"
                    value={COMPLIANCE_KURZ[summe.compliance_status]}
                    hint={
                      <span className="flex flex-wrap items-center gap-2">
                        <ComplianceBadge status={summe.compliance_status} compact />
                        {auffaelligkeiten > 0
                          ? `${auffaelligkeiten} ArbZG-Auffälligkeit(en)`
                          : summe.compliance_status === 'gelb'
                            ? 'Sonn-/Feiertagsarbeit prüfen'
                            : 'Keine ArbZG-Auffälligkeiten'}
                      </span>
                    }
                    tone={COMPLIANCE_TON[summe.compliance_status]}
                    icon={ShieldCheck}
                  />
                </div>

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                  <Card variant="elevated" className="lg:col-span-2">
                    <CardHeader>
                      <CardTitle>Verlauf</CardTitle>
                      <p className="mt-1 text-sm text-ink-muted">
                        Ist- und Soll-Stunden je{' '}
                        {daten.zeitraum.typ === 'woche' ||
                        (daten.serie.length > 0 && daten.serie[0].von === daten.serie[0].bis)
                          ? 'Tag'
                          : 'Kalenderwoche'}
                      </p>
                    </CardHeader>
                    <CardContent>
                      <BalkenDiagramm serie={daten.serie} />
                    </CardContent>
                  </Card>

                  <Card variant="elevated">
                    <CardHeader>
                      <div className="flex items-center justify-between gap-2">
                        <CardTitle>Zuschläge &amp; Pausen</CardTitle>
                        <InfoTooltip
                          title={DOMAIN_TOOLTIPS.jarbschg.title}
                          text={DOMAIN_TOOLTIPS.jarbschg.text}
                          align="right"
                        />
                      </div>
                    </CardHeader>
                    <CardContent>
                      <dl className="space-y-2 text-sm">
                        <div className="flex justify-between gap-2">
                          <dt className="text-ink-muted">Nachtstunden</dt>
                          <dd className="font-medium tabular-nums">
                            {formatStunden(summe.nacht_stunden)}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-ink-muted">Sonntagsstunden</dt>
                          <dd className="font-medium tabular-nums">
                            {formatStunden(summe.sonntag_stunden)}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-ink-muted">Feiertagsstunden</dt>
                          <dd className="font-medium tabular-nums">
                            {formatStunden(summe.feiertag_stunden)}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="flex items-center gap-1 text-ink-muted">
                            §4 Pausenverstöße
                            <InfoTooltip
                              title={DOMAIN_TOOLTIPS.arbzgNetto.title}
                              text={DOMAIN_TOOLTIPS.arbzgNetto.text}
                              align="left"
                            />
                          </dt>
                          <dd className="font-medium tabular-nums">{summe.pausen_verstoesse}</dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-ink-muted">§3 Tageszeitverstöße</dt>
                          <dd className="font-medium tabular-nums">{summe.tages_verstoesse}</dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="flex items-center gap-1 text-ink-muted">
                            §5 Ruhezeitverstöße
                            <InfoTooltip
                              title={DOMAIN_TOOLTIPS.arbzgRuhezeit.title}
                              text={DOMAIN_TOOLTIPS.arbzgRuhezeit.text}
                              align="left"
                            />
                          </dt>
                          <dd className="font-medium tabular-nums">{summe.ruhezeit_verstoesse}</dd>
                        </div>
                      </dl>
                      <p className="mt-3 text-xs text-ink-muted">
                        Zuschlagsstunden sind netto — Pausen im Zuschlagsfenster sind abgezogen.
                      </p>
                    </CardContent>
                  </Card>
                </div>

                {daten.hinweise.length > 0 && (
                  <InlineAlert variant="info">
                    <ul className="list-inside list-disc space-y-1">
                      {daten.hinweise.map((hinweis) => (
                        <li key={hinweis}>{hinweis}</li>
                      ))}
                    </ul>
                  </InlineAlert>
                )}

                <Card variant="elevated">
                  <CardHeader>
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <CardTitle>Mitarbeiter</CardTitle>
                      <span className="text-xs tabular-nums text-ink-muted">
                        {angezeigt < gesamt
                          ? `Zeige ${angezeigt} von ${gesamt} (Export enthält alle)`
                          : `${gesamt} Mitarbeiter`}
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <MitarbeiterTabelle kennzahlen={daten.kennzahlen} />
                  </CardContent>
                </Card>

                <ZielgruppenPortfolioCard />
              </>
            ) : (
              <EmptyState
                title="Keine Auswertungsdaten verfügbar"
                description="Für den gewählten Zeitraum liegen noch keine verbuchten Arbeitszeiten vor."
                icon={Info}
              />
            )}
          </div>
        )}
      </div>
    </MainLayout>
  );
};
