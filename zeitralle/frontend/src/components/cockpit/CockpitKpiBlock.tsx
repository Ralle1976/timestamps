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
import { formatDateTime, formatStunden } from '../../utils';
import type { CockpitKpi, KpiTone } from '../../types';

interface Kachel {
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

function kacheln(kpi: CockpitKpi): Kachel[] {
  return [
    {
      kennzahl: 'mitarbeiter',
      titel: 'Mitarbeiter gesamt',
      wert: zahl(kpi.mitarbeiter.gesamt),
      hinweis: `aktiv ${zahl(kpi.mitarbeiter.aktiv)} · heute im Dienst ${zahl(kpi.mitarbeiter.heute_im_dienst)}`,
      icon: Users,
      ton: 'blue',
    },
    {
      kennzahl: 'mitarbeiter',
      titel: 'Heute im Dienst',
      wert: zahl(kpi.mitarbeiter.heute_im_dienst),
      hinweis: `heute offen ${zahl(kpi.mitarbeiter.heute_offen)}`,
      icon: UserCheck,
      ton: 'green',
    },
    {
      kennzahl: 'heute',
      titel: 'Heute gekommen',
      wert: zahl(kpi.heute.gekommen),
      hinweis: `heute gegangen ${zahl(kpi.heute.gegangen)}`,
      icon: LogIn,
      ton: 'blue',
    },
    {
      kennzahl: 'heute',
      titel: 'Heute gegangen',
      wert: zahl(kpi.heute.gegangen),
      hinweis: `offene Schichten ${zahl(kpi.heute.offene_schichten)}`,
      icon: LogOut,
      ton: 'blue',
    },
    {
      kennzahl: 'heute',
      titel: 'Offene Schichten',
      wert: zahl(kpi.heute.offene_schichten),
      hinweis: 'Schichten ohne Gehen',
      icon: Clock,
      ton: 'amber',
    },
    {
      kennzahl: 'antraege',
      titel: 'Offene Anträge',
      wert: zahl(kpi.antraege.offen),
      hinweis: `krank ${zahl(kpi.antraege.krank)}`,
      icon: FileText,
      ton: 'amber',
    },
    {
      kennzahl: 'korrekturen',
      titel: 'Offene Korrekturen',
      wert: zahl(kpi.korrekturen.offen),
      hinweis: `Rückfrage ${zahl(kpi.korrekturen.rueckfrage)}`,
      icon: ClipboardCheck,
      ton: 'amber',
    },
    {
      kennzahl: 'monatsabschluss',
      titel: 'Monatsabschluss',
      wert: kpi.monatsabschluss.stufe,
      hinweis: `Stufe ${zahl(kpi.monatsabschluss.stufe_nummer)} · ${zahl(kpi.monatsabschluss.abgeschlossen)}/${zahl(kpi.monatsabschluss.gesamt)} abgeschlossen`,
      icon: FileCheck,
      ton: 'blue',
    },
    {
      kennzahl: 'audit',
      titel: 'Audit-Integrität',
      wert: `${zahl(kpi.audit.integritaet_prozent)} %`,
      hinweis: `${zahl(kpi.audit.eintraege)} Einträge geprüft`,
      icon: ShieldCheck,
      ton: kpi.audit.integritaet_prozent >= 100 ? 'green' : 'amber',
    },
    {
      kennzahl: 'ueberstunden',
      titel: 'Überstunden',
      wert: formatStunden(kpi.ueberstunden_stunden),
      hinweis: 'im laufenden Monat',
      icon: TrendingUp,
      ton: kpi.ueberstunden_stunden > 0 ? 'amber' : 'blue',
    },
    {
      kennzahl: 'urlaub',
      titel: 'Resturlaub',
      wert: `${zahl(kpi.urlaub.resturlaub_tage)} Tage`,
      hinweis: `offene Anträge ${zahl(kpi.urlaub.offene_antraege_tage)} Tage`,
      icon: Palmtree,
      ton: 'blue',
    },
    {
      kennzahl: 'export',
      titel: 'Export',
      wert: kpi.export.gesperrt ? 'Gesperrt' : 'Frei',
      hinweis: kpi.export.letzter_lauf
        ? `letzter Lauf ${formatDateTime(kpi.export.letzter_lauf)}`
        : 'noch kein Lauf',
      icon: kpi.export.gesperrt ? Lock : Unlock,
      ton: kpi.export.gesperrt ? 'red' : 'green',
    },
    {
      kennzahl: 'hinweise',
      titel: 'Offene Hinweise',
      wert: zahl(kpi.hinweise.offen),
      hinweis: 'Hinweise aus den Modulen',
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
  if (!kpi) {
    return <ErrorBanner message={fehler ?? 'Keine Kennzahlen verfügbar.'} />;
  }

  const nichtBerechenbar = kpi.fehler ?? [];

  return (
    <div className="space-y-3">
      <ErrorBanner message={fehler} />

      {veraltet && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" role="status">
          Der letzte Abruf ist fehlgeschlagen. Die Werte stammen vom Stand{' '}
          {formatDateTime(kpi.stand)} und sind veraltet.
        </p>
      )}

      {nichtBerechenbar.length > 0 && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
          Nicht berechenbare Kennzahlen: {nichtBerechenbar.join(', ')}
        </p>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kacheln(kpi).map((kachel) => {
          const ohneWert = nichtBerechenbar.includes(kachel.kennzahl);
          const Icon = kachel.icon;
          return (
            <KpiKarte
              key={kachel.titel}
              title={kachel.titel}
              value={ohneWert ? '—' : kachel.wert}
              hint={ohneWert ? 'nicht berechenbar' : kachel.hinweis}
              tone={ohneWert ? 'purple' : kachel.ton}
              icon={Icon}
            />
          );
        })}
      </div>
    </div>
  );
};
