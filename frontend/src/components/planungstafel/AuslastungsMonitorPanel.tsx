/**
 * AuslastungsMonitorPanel (Wave 8A)
 * Grafischer Ressourcenauslastungsmonitor ueber Mitarbeiter UND Maschinen/Fahrzeuge:
 * - Feinjustierung der Tages-Sollstunden (6h..10h)
 * - Statusfilter (Alle / Frei <75% / Optimal 75-100% / Ueberlast >100%) + Suche
 * - Farbfehl-sichere WCAG-Statusbadges (Symbol + Text + Balken)
 */
import React, { useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle2, Clock, Search, Sliders } from 'lucide-react';
import type { BoardResponse, EinsatzOut } from '../../services/planungstafelService';
import { ZOOM_TAGE, type Zoom } from './boardStyles';
import { tageZwischen } from './workbench/kalenderRaster';
import {
  MachineIcon,
  VehicleIcon,
  WorkerIcon,
} from './ResourceIcons';
import { isVehicleResource } from './resourceIconUtils';
import { cn } from '../../utils';

interface Props {
  board: BoardResponse;
  startDatum: string;
  zoom: Zoom;
}

type LoadStatus = 'frei' | 'optimal' | 'ueberlast';
type StatusFilter = 'alle' | LoadStatus;

interface ResourceLoadRow {
  id: string;
  kind: 'mitarbeiter' | 'maschine' | 'fahrzeug';
  name: string;
  sublabel: string;
  plannedHours: number;
  targetHours: number;
  utilizationPct: number;
  status: LoadStatus;
  conflicts: number;
  dailyHours: number[];
}

function addDaysIso(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function isWeekend(iso: string): boolean {
  const day = new Date(`${iso}T00:00:00Z`).getUTCDay();
  return day === 0 || day === 6;
}

function dauerStunden(e: EinsatzOut): number {
  if (e.start_zeit && e.end_zeit) {
    const [sh, sm] = e.start_zeit.split(':').map(Number);
    const [eh, em] = e.end_zeit.split(':').map(Number);
    const diff = eh + em / 60 - (sh + sm / 60);
    return diff > 0 ? Math.round(diff * 10) / 10 : 8;
  }
  return 8;
}

function statusForPct(pct: number): LoadStatus {
  if (pct > 100) return 'ueberlast';
  if (pct >= 75) return 'optimal';
  return 'frei';
}

const STATUS_BADGE: Record<LoadStatus, { label: string; symbol: string; cls: string; bar: string }> = {
  frei: {
    label: 'Freie Kapazität',
    symbol: '○',
    cls: 'border-sky-700/30 bg-sky-50 text-sky-900',
    bar: 'bg-sky-600',
  },
  optimal: {
    label: 'Optimal ausgelastet',
    symbol: '✓',
    cls: 'border-emerald-700/30 bg-emerald-50 text-emerald-900',
    bar: 'bg-emerald-600',
  },
  ueberlast: {
    label: 'Überlast',
    symbol: '▲',
    cls: 'border-rose-700/30 bg-rose-50 text-rose-900',
    bar: 'bg-rose-600',
  },
};

export const AuslastungsMonitorPanel: React.FC<Props> = ({ board, startDatum, zoom }) => {
  const [dailySoll, setDailySoll] = useState<number>(8);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('alle');
  const [search, setSearch] = useState('');

  const { rows, kpis } = useMemo(() => {
    // Ein Monat hat 28–31 Tage: Arbeitstage nicht über das geladene Board hinaus zählen.
    const totalDays = Math.max(1, Math.min(ZOOM_TAGE[zoom], tageZwischen(startDatum, board.bis).length));
    const dateList = Array.from({ length: totalDays }, (_, i) => addDaysIso(startDatum, i));
    const dateIdx = new Map(dateList.map((d, idx) => [d, idx]));
    const workDaysCount = Math.max(1, dateList.filter((d) => !isWeekend(d)).length);
    const defaultWindowSoll = workDaysCount * dailySoll;

    const list: ResourceLoadRow[] = [];
    const machineMap = new Map<
      string,
      { name: string; planned: number; daily: number[]; conflicts: number }
    >();
    for (const m of board.optionen.maschinen) {
      machineMap.set(m.id, {
        name: m.name,
        planned: 0,
        daily: Array.from({ length: Math.min(totalDays, 14) }, () => 0),
        conflicts: 0,
      });
    }

    for (const z of board.zeilen) {
      const daily = Array.from({ length: Math.min(totalDays, 14) }, () => 0);
      let planned = 0;
      for (const e of z.einsaetze) {
        if (e.status === 'abgesagt') continue;
        const h = dauerStunden(e);
        planned += h;
        const idx = dateIdx.get(e.datum);
        if (idx !== undefined && idx < daily.length) {
          daily[idx] += h;
        }
        if (e.maschine_id) {
          const entry = machineMap.get(e.maschine_id) ?? {
            name: e.maschine_name ?? 'Maschine / Fahrzeug',
            planned: 0,
            daily: Array.from({ length: Math.min(totalDays, 14) }, () => 0),
            conflicts: 0,
          };
          entry.planned += h;
          if (idx !== undefined && idx < entry.daily.length) {
            entry.daily[idx] += h;
          }
          machineMap.set(e.maschine_id, entry);
        }
      }
      const target = z.soll_stunden && z.soll_stunden > 0 && dailySoll === 8
        ? z.soll_stunden
        : defaultWindowSoll;
      const pct = target > 0 ? Math.round((planned / target) * 100) : 0;
      list.push({
        id: `emp-${z.mitarbeiter_id}`,
        kind: 'mitarbeiter',
        name: z.name,
        sublabel: z.kolonne_name ?? z.abteilung ?? 'Einzelressource',
        plannedHours: Math.round(planned * 10) / 10,
        targetHours: Math.round(target * 10) / 10,
        utilizationPct: pct,
        status: statusForPct(pct),
        conflicts: z.konflikte.length,
        dailyHours: daily,
      });
    }

    for (const [mid, m] of machineMap.entries()) {
      const pct = defaultWindowSoll > 0 ? Math.round((m.planned / defaultWindowSoll) * 100) : 0;
      list.push({
        id: `mach-${mid}`,
        kind: isVehicleResource(m.name) ? 'fahrzeug' : 'maschine',
        name: m.name,
        sublabel: isVehicleResource(m.name) ? 'Fahrzeug' : 'Maschine / Gerät',
        plannedHours: Math.round(m.planned * 10) / 10,
        targetHours: Math.round(defaultWindowSoll * 10) / 10,
        utilizationPct: pct,
        status: statusForPct(pct),
        conflicts: m.conflicts,
        dailyHours: m.daily,
      });
    }

    const totalPlanned = list.reduce((sum, r) => sum + r.plannedHours, 0);
    const avgPct =
      list.length > 0
        ? Math.round(list.reduce((sum, r) => sum + r.utilizationPct, 0) / list.length)
        : 0;
    const overloadCount = list.filter((r) => r.status === 'ueberlast').length;

    return {
      rows: list,
      kpis: {
        resources: list.length,
        plannedHours: Math.round(totalPlanned * 10) / 10,
        avgPct,
        overloadCount,
      },
    };
  }, [board, startDatum, zoom, dailySoll]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return rows.filter((r) => {
      if (statusFilter !== 'alle' && r.status !== statusFilter) return false;
      if (!q) return true;
      return r.name.toLowerCase().includes(q) || r.sublabel.toLowerCase().includes(q);
    });
  }, [rows, statusFilter, search]);

  return (
    <section
      data-testid="auslastungsmonitor-panel"
      aria-label="Ressourcenauslastungsmonitor"
      className="space-y-4 rounded-xl border border-ink-border bg-surface p-4 shadow-sm sm:p-5"
    >
      {/* KPI-Leiste */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
          <div className="text-xs font-medium text-ink-muted">
            Erfasste Ressourcen
          </div>
          <div className="mt-1 text-2xl font-bold tabular-nums text-ink">{kpis.resources}</div>
        </div>
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
          <div className="text-xs font-medium text-ink-muted">
            Geplante Stunden
          </div>
          <div className="mt-1 text-2xl font-bold tabular-nums text-ink">
            {kpis.plannedHours.toFixed(1)} h
          </div>
        </div>
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
          <div className="text-xs font-medium text-ink-muted">
            Mittlere Auslastung
          </div>
          <div className="mt-1 text-2xl font-bold tabular-nums text-primary-ink">
            {kpis.avgPct} %
          </div>
        </div>
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
          <div className="text-xs font-medium text-ink-muted">
            Überlast-Ressourcen
          </div>
          <div
            className={cn(
              'mt-1 flex items-center gap-1.5 text-2xl font-bold tabular-nums',
              kpis.overloadCount > 0 ? 'text-rose-700' : 'text-emerald-700'
            )}
          >
            {kpis.overloadCount > 0 ? (
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
            )}
            <span>{kpis.overloadCount}</span>
          </div>
        </div>
      </div>

      {/* Feinjustierungs-Steuerleiste */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-ink-border bg-surface-sunken/50 px-3.5 py-2.5 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-2 font-semibold text-ink">
            <Sliders className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
            <span>Soll/Tag Feinjustierung:</span>
            <input
              type="range"
              min={6}
              max={10}
              step={0.5}
              value={dailySoll}
              onChange={(e) => setDailySoll(Number(e.target.value))}
              data-testid="auslastung-soll-slider"
              aria-label="Sollstunden pro Arbeitstag feinjustieren"
              className="accent-primary-600"
            />
            <span className="rounded border border-ink-border bg-surface px-2 py-0.5 tabular-nums">
              {dailySoll.toFixed(1)} h
            </span>
          </label>

          <div className="flex flex-wrap gap-1" role="group" aria-label="Auslastungsfilter">
            {(
              [
                ['alle', 'Alle'],
                ['frei', 'Frei (<75%)'],
                ['optimal', 'Optimal (75–100%)'],
                ['ueberlast', 'Überlast (>100%)'],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setStatusFilter(id)}
                className={cn(
                  'min-h-[34px] rounded border px-2.5 py-1 text-xs font-semibold',
                  statusFilter === id
                    ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                    : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken'
                )}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="relative w-full sm:w-56">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-muted"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Mitarbeiter, Fahrzeug, Maschine..."
            aria-label="Ressourcen im Monitor suchen"
            className="min-h-[36px] w-full rounded border border-ink-border bg-surface pl-8 pr-2.5 text-xs text-ink"
          />
        </div>
      </div>

      {/* Balkenliste pro Ressource */}
      {filtered.length === 0 ? (
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-6 text-center text-sm text-ink-muted">
          Keine Ressource passt zum aktuellen Filter.
        </div>
      ) : (
        <div className="space-y-2.5">
          {filtered.map((r) => {
            const meta = STATUS_BADGE[r.status];
            const barWidth = Math.min(100, Math.max(2, r.utilizationPct));
            return (
              <div
                key={r.id}
                className="flex flex-col gap-2 rounded-lg border border-ink-border bg-surface-canvas p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-[200px] items-center gap-2.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-ink-border bg-surface text-primary-ink">
                    {r.kind === 'fahrzeug' ? (
                      <VehicleIcon className="h-4 w-4" />
                    ) : r.kind === 'maschine' ? (
                      <MachineIcon className="h-4 w-4" />
                    ) : (
                      <WorkerIcon className="h-4 w-4" />
                    )}
                  </span>
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-ink">{r.name}</div>
                    <div className="text-[11px] text-ink-muted">{r.sublabel}</div>
                  </div>
                </div>

                <div className="flex-1 space-y-1">
                  <div className="h-3 w-full overflow-hidden rounded-full border border-ink-border bg-surface">
                    <div
                      className={cn('h-full transition-all duration-200', meta.bar)}
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-muted">
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Clock className="h-3 w-3" aria-hidden="true" />
                      {r.plannedHours.toFixed(1)} h / {r.targetHours.toFixed(1)} h Soll
                    </span>
                    <div className="flex items-center gap-1">
                      {r.dailyHours.slice(0, 7).map((dh, idx) => (
                        <span
                          key={idx}
                          title={`Tag ${idx + 1}: ${dh.toFixed(1)}h`}
                          className={cn(
                            'inline-block h-2.5 w-2.5 rounded-sm border border-ink-border',
                            dh === 0
                              ? 'bg-surface'
                              : dh > dailySoll
                                ? 'bg-rose-600'
                                : 'bg-primary-600'
                          )}
                        />
                      ))}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 sm:justify-end">
                  <span className="w-12 text-right text-sm font-bold tabular-nums text-ink">
                    {r.utilizationPct} %
                  </span>
                  <span
                    className={cn(
                      'inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-bold',
                      meta.cls
                    )}
                  >
                    <span aria-hidden="true">{meta.symbol}</span>
                    <span>{meta.label}</span>
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
};
