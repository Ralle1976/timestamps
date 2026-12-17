/**
 * CockpitPage — Verwaltungs-Cockpit mit Live-Kennzahlen + integriertem
 * Selbst-Stempeln („Meine Zeit“, D-R1 / DESIGN.md v2 2:1-Split).
 *
 * Verwaltungsrollen (Admin, Projektleiter, Sachbearbeiter Lohn) verwalten
 * den Betrieb und stempeln ihre eigene Zeit direkt im selben Workspace —
 * ohne Zweit-Konto oder Kiosk-Wechsel.
 */

import React from 'react';
import { Link } from 'react-router-dom';
import {
  LayoutDashboard,
  BarChart3,
  CalendarRange,
  FileText,
  Users,
  Settings,
  HelpCircle,
  RefreshCw,
} from 'lucide-react';
import { MainLayout } from '../layouts';
import { CockpitKpiBlock, MeineZeitPanel } from '../components/cockpit';
import { VrHeadsetIcon } from '../components/planungstafel/ResourceIcons';
import { BereichsLeitfaden, Button, Card, CardContent, CardHeader, CardTitle, Spinner } from '../components/common';
import { useAuth, useCockpitKpi, useModuleFlags } from '../hooks';
import { useI18n } from '../i18n';
import { displayName, ROLE_LABELS, type ModuleFlag } from '../types';
import { formatDateTime } from '../utils';

interface CockpitCard {
  to: string;
  key?: 'auswertung' | 'schichtplan' | 'antraege' | 'teams' | 'einstellungen' | 'hilfe';
  flag?: ModuleFlag;
  labelFallback?: string;
  descFallback?: string;
  icon: React.ComponentType<{ className?: string }>;
  show: (isAdmin: boolean, isPlanner: boolean) => boolean;
}

const cards: CockpitCard[] = [
  {
    to: '/auswertung',
    key: 'auswertung',
    icon: BarChart3,
    show: () => true,
  },
  {
    to: '/mitarbeiter',
    labelFallback: 'Mitarbeiter & Rollen',
    descFallback: 'Konten, Kolonnenführer-Rechte und Zuweisungen verwalten',
    icon: Users,
    show: (a) => a,
  },
  {
    to: '/planer',
    labelFallback: 'Einsatz- & Ressourcenplaner',
    descFallback: 'Kalenderbasierte Tagesplanung für Mitarbeiter & Kolonnen',
    icon: CalendarRange,
    show: (a, p) => a || p,
  },
  {
    to: '/zeitmodelle',
    labelFallback: 'Zeitmodelle & Regeln',
    descFallback: 'Sollzeiten, Rundung und Rechen-Simulator verwalten',
    icon: LayoutDashboard,
    show: (a) => a,
  },
  {
    to: '/schichtplan',
    key: 'schichtplan',
    flag: 'schichtplan',
    icon: CalendarRange,
    show: () => true,
  },
  {
    to: '/antraege',
    key: 'antraege',
    icon: FileText,
    show: () => true,
  },
  {
    to: '/teams',
    key: 'teams',
    flag: 'kolonnen',
    icon: Users,
    show: (a, p) => a || p,
  },
  {
    to: '/einstellungen',
    key: 'einstellungen',
    icon: Settings,
    show: (a) => a,
  },
  {
    to: '/hilfe',
    key: 'hilfe',
    icon: HelpCircle,
    show: () => true,
  },
];

function formatStandTime(stand: string | null | undefined): string {
  if (!stand) return '—';
  return formatDateTime(stand, 'dd.MM.yyyy HH:mm', '—');
}

export const CockpitPage: React.FC = () => {
  const { user, isAdmin, isKolonnenführer, canToggleOwnStamping } = useAuth();
  const { istAktiv } = useModuleFlags();
  const { kpi, laedt, fehler, veraltet, neuLaden } = useCockpitKpi();
  const { t } = useI18n();

  const isPlanner =
    isAdmin ||
    isKolonnenführer ||
    user?.rolle === 'disponent' ||
    user?.rolle === 'projektleiter';
  const visibleCards = cards.filter(
    (card) => card.show(isAdmin, isPlanner) && (!card.flag || istAktiv(card.flag))
  );
  const showMeineZeit = canToggleOwnStamping && !isAdmin;
  const userName = user ? displayName(user) : t('cockpit.managementFallback');
  const roleLabel = user?.rolle
    ? t(`roles.${user.rolle}`) !== `roles.${user.rolle}`
      ? t(`roles.${user.rolle}`)
      : ROLE_LABELS[user.rolle]
    : '';

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <LayoutDashboard className="h-7 w-7 text-primary-ink" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
                {t('cockpit.title')}
              </h1>
              {user?.rolle && (
                <span className="rounded border border-primary-200 bg-primary-50 px-2.5 py-0.5 text-xs font-medium text-primary-ink">
                  {roleLabel}
                </span>
              )}
            </div>
            <p className="mt-1 text-sm text-ink-muted sm:text-base">
              {isAdmin
                ? t('cockpit.welcomeAdmin', { name: userName })
                : t('cockpit.welcomeStaff', { name: userName })}
            </p>
          </div>
          {isAdmin && (
            <Link
              to="/cockpit/vr"
              data-testid="open-vr-schaltzentrale-btn"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-md border border-primary-600/40 bg-primary-50/70 px-3.5 py-2 text-xs font-semibold text-primary-ink transition-colors hover:bg-primary-100"
            >
              <VrHeadsetIcon className="h-4 w-4 shrink-0" />
              <span>VR / AR Schaltzentrale (WebXR) öffnen</span>
            </Link>
          )}
        </div>

        {/* Strikte Trennung: Admin sieht reine Verwaltungsansicht ohne Stempelpanel */}
        <div className={showMeineZeit ? 'grid grid-cols-1 gap-6 lg:grid-cols-12' : 'space-y-6'}>
          {showMeineZeit && (
            <div className="order-1 lg:order-2 lg:col-span-4">
              <MeineZeitPanel />
            </div>
          )}

          {/* Hauptbereich: Live-Kennzahlen + Sprungziele */}
          <div className={showMeineZeit ? 'order-2 space-y-6 lg:order-1 lg:col-span-8' : 'space-y-6'}>
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <CardTitle className="mb-0">{t('cockpit.kpiTitle')}</CardTitle>
                  <div className="flex items-center gap-3">
                    {kpi && (
                      <span className="text-xs tabular-nums text-ink-muted">
                        {t('cockpit.stand', { time: formatStandTime(kpi.stand) })}
                      </span>
                    )}
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        void neuLaden();
                      }}
                      aria-label={t('cockpit.refreshAria')}
                    >
                      <RefreshCw className="me-1.5 h-4 w-4 shrink-0" aria-hidden="true" />
                      {t('common.refresh')}
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {laedt && !kpi ? (
                  <Spinner size="md" />
                ) : (
                  <CockpitKpiBlock kpi={kpi} fehler={fehler} veraltet={veraltet} />
                )}
              </CardContent>
            </Card>

            {/* Sprungziele */}
            <section aria-label={t('cockpit.quickAccessAria')}>
              <h2 className="mb-3 text-base font-semibold text-ink">{t('cockpit.workspacesTitle')}</h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {visibleCards.map(({ icon: Icon, key, labelFallback, descFallback, to }) => (
                  <Link
                    key={to}
                    to={to}
                    className="group flex items-start gap-3 rounded-lg border border-ink-border bg-surface p-4 transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50/40"
                  >
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-surface-sunken text-primary-ink transition-colors duration-150 group-hover:bg-primary-600 group-hover:text-primary-contrast">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <h3 className="font-semibold text-ink">
                        {key ? t(`cockpit.cards.${key}.label`) : labelFallback}
                      </h3>
                      <p className="mt-0.5 text-sm text-ink-muted">
                        {key ? t(`cockpit.cards.${key}.description`) : descFallback}
                      </p>
                    </div>
                  </Link>
                ))}
              </div>
            </section>

            <BereichsLeitfaden
              kurzbeschreibung={
                isAdmin ? t('cockpit.guide.summaryAdmin') : t('cockpit.guide.summaryStaff')
              }
              schritte={
                isAdmin
                  ? [
                      t('cockpit.guide.stepAdmin1'),
                      t('cockpit.guide.stepAdmin2'),
                      t('cockpit.guide.stepAdmin3'),
                    ]
                  : [t('cockpit.guide.stepStaff1'), t('cockpit.guide.stepStaff2')]
              }
            />
          </div>
        </div>
      </div>
    </MainLayout>
  );
};
