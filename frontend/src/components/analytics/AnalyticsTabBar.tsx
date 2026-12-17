import React from 'react';
import {
  BarChart3,
  Briefcase,
  Building2,
  ClipboardList,
  Clock,
  Compass,
  FileSpreadsheet,
  HeartPulse,
  Lock,
  MapPin,
} from 'lucide-react';

export type AuswertungTab =
  | 'zeitkarte'
  | 'arbeitsnachweis'
  | 'leistungsnachweis'
  | 'fehlzeiten'
  | 'feldzeit'
  | 'betriebsstatistik'
  | 'dsgvo'
  | 'uebersicht'
  | 'gps'
  | 'wunschbericht';

interface AnalyticsTabBarProps {
  tab: AuswertungTab;
  onSelect: (tab: AuswertungTab) => void;
  canViewTeamAnalytics: boolean;
  isKolonnenfuehrer: boolean;
  isAdmin: boolean;
  isPruefer: boolean;
  gpsLabel: string;
}

const activeCls =
  'inline-flex min-h-[44px] items-center gap-1.5 rounded bg-primary-600 px-3 py-2 text-xs font-semibold text-primary-contrast transition-colors duration-150';
const idleCls =
  'inline-flex min-h-[44px] items-center gap-1.5 rounded bg-surface px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken';

export const AnalyticsTabBar: React.FC<AnalyticsTabBarProps> = ({
  tab,
  onSelect,
  canViewTeamAnalytics,
  isKolonnenfuehrer,
  isAdmin,
  isPruefer,
  gpsLabel,
}) => (
  <div
    role="tablist"
    aria-label="Auswertungsansicht"
    className="flex flex-wrap gap-1 rounded-md border border-ink-strong bg-surface p-1"
  >
    <button
      type="button"
      role="tab"
      data-testid="analytics-tab-zeitkarte"
      aria-selected={tab === 'zeitkarte'}
      onClick={() => onSelect('zeitkarte')}
      className={tab === 'zeitkarte' ? activeCls : idleCls}
    >
      <ClipboardList className="h-4 w-4" aria-hidden="true" />
      Zeitkarte (Woche / Monat)
    </button>
    <button
      type="button"
      role="tab"
      data-testid="analytics-tab-arbeitsnachweis"
      aria-selected={tab === 'arbeitsnachweis'}
      onClick={() => onSelect('arbeitsnachweis')}
      className={tab === 'arbeitsnachweis' ? activeCls : idleCls}
    >
      <Clock className="h-4 w-4" aria-hidden="true" />
      Arbeitsnachweis
    </button>
    <button
      type="button"
      role="tab"
      data-testid="analytics-tab-leistungsnachweis"
      aria-selected={tab === 'leistungsnachweis'}
      onClick={() => onSelect('leistungsnachweis')}
      className={tab === 'leistungsnachweis' ? activeCls : idleCls}
    >
      <Briefcase className="h-4 w-4" aria-hidden="true" />
      Leistungsnachweis
    </button>
    <button
      type="button"
      role="tab"
      data-testid="analytics-tab-fehlzeiten"
      aria-selected={tab === 'fehlzeiten'}
      onClick={() => onSelect('fehlzeiten')}
      className={tab === 'fehlzeiten' ? activeCls : idleCls}
    >
      <HeartPulse className="h-4 w-4" aria-hidden="true" />
      Fehlzeiten
    </button>
    <button
      type="button"
      role="tab"
      data-testid="analytics-tab-feldzeit"
      aria-selected={tab === 'feldzeit'}
      onClick={() => onSelect('feldzeit')}
      className={tab === 'feldzeit' ? activeCls : idleCls}
    >
      <Compass className="h-4 w-4" aria-hidden="true" />
      Feldzeit
    </button>
    {(canViewTeamAnalytics || isKolonnenfuehrer) && (
      <button
        type="button"
        role="tab"
        data-testid="analytics-tab-betriebsstatistik"
        aria-selected={tab === 'betriebsstatistik'}
        onClick={() => onSelect('betriebsstatistik')}
        className={tab === 'betriebsstatistik' ? activeCls : idleCls}
      >
        <Building2 className="h-4 w-4" aria-hidden="true" />
        Betriebsstatistik
      </button>
    )}
    {(isAdmin || isPruefer) && (
      <button
        type="button"
        role="tab"
        data-testid="analytics-tab-dsgvo"
        aria-selected={tab === 'dsgvo'}
        onClick={() => onSelect('dsgvo')}
        className={tab === 'dsgvo' ? activeCls : idleCls}
      >
        <Lock className="h-4 w-4" aria-hidden="true" />
        DSGVO-Audit
      </button>
    )}
    {(canViewTeamAnalytics || isKolonnenfuehrer) && (
      <button
        type="button"
        role="tab"
        data-testid="analytics-tab-uebersicht"
        aria-selected={tab === 'uebersicht'}
        onClick={() => onSelect('uebersicht')}
        className={tab === 'uebersicht' ? activeCls : idleCls}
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
      onClick={() => onSelect('gps')}
      className={tab === 'gps' ? activeCls : idleCls}
    >
      <MapPin className="h-4 w-4" aria-hidden="true" />
      {gpsLabel}
    </button>
    {(canViewTeamAnalytics || isAdmin) && (
      <button
        type="button"
        role="tab"
        data-testid="analytics-tab-wunschbericht"
        aria-selected={tab === 'wunschbericht'}
        onClick={() => onSelect('wunschbericht')}
        className={tab === 'wunschbericht' ? activeCls : idleCls}
      >
        <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
        Wunschbericht
      </button>
    )}
  </div>
);
