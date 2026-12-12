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
import { BereichsLeitfaden, Button, Card, CardContent, CardHeader, CardTitle, Spinner } from '../components/common';
import { useAuth, useCockpitKpi } from '../hooks';
import { displayName, ROLE_LABELS } from '../types';
import { formatDateTime } from '../utils';

interface CockpitCard {
  to: string;
  label: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
  show: (isAdmin: boolean, isKolonnenfuehrer: boolean) => boolean;
}

const cards: CockpitCard[] = [
  {
    to: '/auswertung',
    label: 'Auswertung',
    description: 'Zeiten, Überstunden und ArbZG-Warnungen prüfen',
    icon: BarChart3,
    show: () => true,
  },
  {
    to: '/schichtplan',
    label: 'Schichtplan',
    description: 'Schichtzyklen, Vorlagen, Konfliktprüfung und §3b-Zuschläge',
    icon: CalendarRange,
    show: () => true,
  },
  {
    to: '/antraege',
    label: 'Anträge',
    description: 'Urlaubs- und Antragsliste bearbeiten und genehmigen',
    icon: FileText,
    show: () => true,
  },
  {
    to: '/teams',
    label: 'Kolonnen',
    description: 'Kolonnen und Mitgliedschaften verwalten',
    icon: Users,
    show: (a, k) => a || k,
  },
  {
    to: '/einstellungen',
    label: 'Einstellungen',
    description: 'Mandant, Branche, Mail und Mindestlohn verwalten',
    icon: Settings,
    show: (a) => a,
  },
  {
    to: '/hilfe',
    label: 'Hilfe',
    description: 'Anleitungen und FAQ für Verwaltung und Zeiterfassung',
    icon: HelpCircle,
    show: () => true,
  },
];

export const CockpitPage: React.FC = () => {
  const { user, isAdmin, isKolonnenführer, canToggleOwnStamping } = useAuth();
  const { kpi, laedt, fehler, veraltet, neuLaden } = useCockpitKpi();

  const visibleCards = cards.filter((card) => card.show(isAdmin, isKolonnenführer));
  const showMeineZeit = canToggleOwnStamping && !isAdmin;

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <LayoutDashboard className="h-7 w-7 text-primary-600" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
                Verwaltungs-Cockpit
              </h1>
              {user?.rolle && (
                <span className="rounded border border-primary-200 bg-primary-50 px-2.5 py-0.5 text-xs font-medium text-primary-700">
                  {ROLE_LABELS[user.rolle]}
                </span>
              )}
            </div>
            <p className="mt-1 text-sm text-ink-muted sm:text-base">
              {isAdmin
                ? `Willkommen, ${user ? displayName(user) : 'Verwaltung'} — Betrieb steuern, Mitarbeiter & Aufträge verwalten und Auswertungen prüfen.`
                : `Willkommen, ${user ? displayName(user) : 'Verwaltung'} — Betrieb steuern und Arbeitszeiten im Blick behalten.`}
            </p>
          </div>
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
                  <CardTitle className="mb-0">Betriebs-Kennzahlen</CardTitle>
                  <div className="flex items-center gap-3">
                    {kpi && (
                      <span className="text-xs tabular-nums text-ink-muted">
                        Stand: {formatDateTime(kpi.stand)}
                      </span>
                    )}
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        void neuLaden();
                      }}
                      aria-label="Kennzahlen aktualisieren"
                    >
                      <RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />
                      Aktualisieren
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
            <section aria-label="Schnellzugriff">
              <h2 className="mb-3 text-base font-semibold text-ink">Arbeitsbereiche</h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {visibleCards.map(({ icon: Icon, label, description, to }) => (
                  <Link
                    key={to}
                    to={to}
                    className="group flex items-start gap-3 rounded-lg border border-ink-border bg-surface p-4 transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50/40"
                  >
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-surface-sunken text-primary-700 transition-colors duration-150 group-hover:bg-primary-600 group-hover:text-white">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <h3 className="font-semibold text-ink">{label}</h3>
                      <p className="mt-0.5 text-sm text-ink-muted">{description}</p>
                    </div>
                  </Link>
                ))}
              </div>
            </section>

            <BereichsLeitfaden
              kurzbeschreibung={
                isAdmin
                  ? 'Ihr Leitstand zeigt den Live-Status des Betriebs für Verwaltung, Auswertung und Monatsabschluss — ohne Stempel-Funktion im Admin-Konto.'
                  : 'Ihr Leitstand zeigt den Live-Status des Betriebs und die wichtigsten Kennzahlen auf einen Blick.'
              }
              schritte={
                isAdmin
                  ? [
                      'Verwalten Sie Mitarbeiter, Aufträge, Schichtpläne und Buchhaltungs-Exporte (CSV/PDF/DATEV) zentral im Admin-Portal.',
                      'Offene Anträge, Korrekturen oder Audit-Signale öffnen Sie per Klick direkt aus den Kennzahlen.',
                      'Für eigene Arbeitszeiten wird ein eigenständiges Mitarbeiter-Konto genutzt (strikte Rollentrennung).',
                    ]
                  : [
                      'Offene Anträge, Korrekturen oder Audit-Signale öffnen Sie per Klick direkt aus den Kennzahlen.',
                      'Über die Arbeitsbereiche wechseln Sie direkt in Auswertung, Schichtplan oder Anträge.',
                    ]
              }
            />
          </div>
        </div>
      </div>
    </MainLayout>
  );
};
