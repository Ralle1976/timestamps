/**
 * CockpitKpiBlock — Live-Kennzahlen des Verwaltungs-Cockpits.
 *
 * Je Kennzahl eine KpiKarte. Werte, die der Server nicht berechnen konnte
 * (KPI.fehler), erscheinen als "—" statt als 0: ein unbekannter Wert ist
 * keine Null. Der Abruf-Fehler bleibt sichtbar, waehrend der letzte gueltige
 * Stand als veraltet markiert weiter angezeigt wird.
 */

import React from 'react';
import {
  Bell,
  ClipboardCheck,
  Clock,
  FileCheck,
  FileText,
  Lock,
  LogIn,
  LogOut,
  Palmtree,
  ShieldCheck,
  TrendingUp,
  Unlock,
  UserCheck,
  Users,
} from 'lucide-react';
import { KpiKarte } from '../analytics';
import { ErrorBanner } from '../common';
import { useI18n } from '../../i18n';
import { formatDateTime } from '../../utils';
import type { CockpitKpi, KpiTone } from '../../types';
import { istVollstaendig } from './cockpitKpiGuard';

interface Kachel {
  id: string;
  /** Name der Kennzahl-Gruppe laut KPI.fehler. */
  kennzahl: string;
  titel: string;
  wert: string;
  hinweis: string;
  icon: React.ComponentType<{ className?: string }>;
  ton: KpiTone;
}

/** Zahl mit deutschem Dezimalkomma (ohne Locale-Abhaengigkeit). */
function zahl(wert: number): string {
  if (!Number.isFinite(wert)) return '—';
  return Number.isInteger(wert) ? String(wert) : wert.toFixed(2).replace('.', ',');
}

function formatStundenWert(wert: number): string {
  const gerundet = Math.round((Number.isFinite(wert) ? wert : 0) * 100) / 100;
  return gerundet.toFixed(2).replace('.', ',');
}

type TranslateFn = (key: string, vars?: Record<string, string | number>) => string;

function kacheln(kpi: CockpitKpi, t: TranslateFn): Kachel[] {
  const stageKey = kpi.monatsabschluss.stufe.toLowerCase();
  const stagePath = `cockpit.kpi.monthCloseStages.${stageKey}`;
  const stageTranslated = t(stagePath);
  const stageLabel = stageTranslated !== stagePath ? stageTranslated : kpi.monatsabschluss.stufe;

  return [
    {
      id: 'employeesTotal',
      kennzahl: 'mitarbeiter',
      titel: t('cockpit.kpi.employeesTotal'),
      wert: zahl(kpi.mitarbeiter.gesamt),
      hinweis: t('cockpit.kpi.employeesHint', {
        active: zahl(kpi.mitarbeiter.aktiv),
        onDuty: zahl(kpi.mitarbeiter.heute_im_dienst),
      }),
      icon: Users,
      ton: 'blue',
    },
    {
      id: 'onDutyToday',
      kennzahl: 'mitarbeiter',
      titel: t('cockpit.kpi.onDutyToday'),
      wert: zahl(kpi.mitarbeiter.heute_im_dienst),
      hinweis: t('cockpit.kpi.onDutyHint', { open: zahl(kpi.mitarbeiter.heute_offen) }),
      icon: UserCheck,
      ton: 'green',
    },
    {
      id: 'clockedInToday',
      kennzahl: 'heute',
      titel: t('cockpit.kpi.clockedInToday'),
      wert: zahl(kpi.heute.gekommen),
      hinweis: t('cockpit.kpi.clockedInHint', { out: zahl(kpi.heute.gegangen) }),
      icon: LogIn,
      ton: 'blue',
    },
    {
      id: 'clockedOutToday',
      kennzahl: 'heute',
      titel: t('cockpit.kpi.clockedOutToday'),
      wert: zahl(kpi.heute.gegangen),
      hinweis: t('cockpit.kpi.clockedOutHint', {
        openShifts: zahl(kpi.heute.offene_schichten),
      }),
      icon: LogOut,
      ton: 'blue',
    },
    {
      id: 'openShifts',
      kennzahl: 'heute',
      titel: t('cockpit.kpi.openShifts'),
      wert: zahl(kpi.heute.offene_schichten),
      hinweis: t('cockpit.kpi.openShiftsHint'),
      icon: Clock,
      ton: 'amber',
    },
    {
      id: 'openRequests',
      kennzahl: 'antraege',
      titel: t('cockpit.kpi.openRequests'),
      wert: zahl(kpi.antraege.offen),
      hinweis: t('cockpit.kpi.openRequestsHint', { sick: zahl(kpi.antraege.krank) }),
      icon: FileText,
      ton: 'amber',
    },
    {
      id: 'openCorrections',
      kennzahl: 'korrekturen',
      titel: t('cockpit.kpi.openCorrections'),
      wert: zahl(kpi.korrekturen.offen),
      hinweis: t('cockpit.kpi.openCorrectionsHint', {
        inquiry: zahl(kpi.korrekturen.rueckfrage),
      }),
      icon: ClipboardCheck,
      ton: 'amber',
    },
    {
      id: 'monthClose',
      kennzahl: 'monatsabschluss',
      titel: t('cockpit.kpi.monthClose'),
      wert: stageLabel,
      hinweis: t('cockpit.kpi.monthCloseHint', {
        stage: zahl(kpi.monatsabschluss.stufe_nummer),
        done: zahl(kpi.monatsabschluss.abgeschlossen),
        total: zahl(kpi.monatsabschluss.gesamt),
      }),
      icon: FileCheck,
      ton: 'blue',
    },
    {
      id: 'auditIntegrity',
      kennzahl: 'audit',
      titel: t('cockpit.kpi.auditIntegrity'),
      wert: `${zahl(kpi.audit.integritaet_prozent)} %`,
      hinweis: t('cockpit.kpi.auditHint', { count: zahl(kpi.audit.eintraege) }),
      icon: ShieldCheck,
      ton: kpi.audit.integritaet_prozent >= 100 ? 'green' : 'amber',
    },
    {
      id: 'overtime',
      kennzahl: 'ueberstunden',
      titel: t('cockpit.kpi.overtime'),
      wert: t('cockpit.kpi.hoursValue', { value: formatStundenWert(kpi.ueberstunden_stunden) }),
      hinweis: t('cockpit.kpi.overtimeHint'),
      icon: TrendingUp,
      ton: kpi.ueberstunden_stunden > 0 ? 'amber' : 'blue',
    },
    {
      id: 'remainingLeave',
      kennzahl: 'urlaub',
      titel: t('cockpit.kpi.remainingLeave'),
      wert: t('cockpit.kpi.daysValue', { count: zahl(kpi.urlaub.resturlaub_tage) }),
      hinweis: t('cockpit.kpi.remainingLeaveHint', {
        days: zahl(kpi.urlaub.offene_antraege_tage),
      }),
      icon: Palmtree,
      ton: 'blue',
    },
    {
      id: 'export',
      kennzahl: 'export',
      titel: t('cockpit.kpi.export'),
      wert: kpi.export.gesperrt ? t('cockpit.kpi.exportLocked') : t('cockpit.kpi.exportFree'),
      hinweis: kpi.export.letzter_lauf
        ? t('cockpit.kpi.exportLastRun', { time: formatDateTime(kpi.export.letzter_lauf) })
        : t('cockpit.kpi.exportNoRun'),
      icon: kpi.export.gesperrt ? Lock : Unlock,
      ton: kpi.export.gesperrt ? 'red' : 'green',
    },
    {
      id: 'openNotices',
      kennzahl: 'hinweise',
      titel: t('cockpit.kpi.openNotices'),
      wert: zahl(kpi.hinweise.offen),
      hinweis: t('cockpit.kpi.openNoticesHint'),
      icon: Bell,
      ton: 'amber',
    },
  ];
}

interface CockpitKpiBlockProps {
  kpi: CockpitKpi | null;
  /** Fehlermeldung des letzten Abrufs (null = alles ok). */
  fehler?: string | null;
  /** true, wenn der angezeigte Stand aelter als der letzte Abruf ist. */
  veraltet?: boolean;
}

export const CockpitKpiBlock: React.FC<CockpitKpiBlockProps> = ({
  kpi,
  fehler = null,
  veraltet = false,
}) => {
  const { t } = useI18n();

  if (!istVollstaendig(kpi)) {
    return <ErrorBanner message={fehler ?? t('cockpit.kpi.unavailable')} />;
  }

  const nichtBerechenbar = kpi.fehler;

  return (
    <div className="space-y-3">
      <ErrorBanner message={fehler} />

      {veraltet && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" role="status">
          {t('cockpit.kpi.staleNotice', { time: formatDateTime(kpi.stand) })}
        </p>
      )}

      {nichtBerechenbar.length > 0 && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
          {t('cockpit.kpi.uncomputable', { list: nichtBerechenbar.join(', ') })}
        </p>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kacheln(kpi, t).map((kachel) => {
          const ohneWert = nichtBerechenbar.includes(kachel.kennzahl);
          const Icon = kachel.icon;
          return (
            <KpiKarte
              key={kachel.id}
              title={kachel.titel}
              value={ohneWert ? '—' : kachel.wert}
              hint={ohneWert ? t('cockpit.kpi.notComputableShort') : kachel.hinweis}
              tone={ohneWert ? 'purple' : kachel.ton}
              icon={Icon}
            />
          );
        })}
      </div>
    </div>
  );
};
