/**
 * AuftragsPlanerGrid (Wave 8A)
 * Zeigt denselben Planungszeitraum nach Kundenauftrag/Baustelle gruppiert:
 * je Zeile ein Auftrag mit OrderSiteIcon, pro Tag zugeordnete Mitarbeiter + Fahrzeuge/Maschinen
 * sowie aufsummierte Planstunden.
 */
import React, { useMemo } from 'react';
import type { BoardResponse, EinsatzOut, ZeileOut } from '../../services/planungstafelService';
import type { DatumSlotZelle } from './BoardGrid';
import { ZOOM_TAGE, type Thema, THEMEN, type Zoom } from './boardStyles';
import {
  MachineIcon,
  OrderSiteIcon,
  VehicleIcon,
  WorkerIcon,
} from './ResourceIcons';
import { isVehicleResource } from './resourceIconUtils';

interface Props {
  board: BoardResponse;
  startDatum: string;
  zoom: Zoom;
  thema: Thema;
  onZellClick: (zelle: DatumSlotZelle) => void;
}

interface OrderRow {
  auftragId: string | null;
  titel: string;
  nummer?: string | null;
  gesamtStunden: number;
  byDate: Record<string, Array<{ einsatz: EinsatzOut; zeile: ZeileOut; stunden: number }>>;
}

function addDaysIso(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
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

export const AuftragsPlanerGrid: React.FC<Props> = ({
  board,
  startDatum,
  zoom,
  thema,
  onZellClick,
}) => {
  const t = THEMEN[thema];
  const days = useMemo(() => {
    const count = Math.max(1, ZOOM_TAGE[zoom]);
    return Array.from({ length: count }, (_, idx) => addDaysIso(startDatum, idx));
  }, [startDatum, zoom]);

  const rows = useMemo<OrderRow[]>(() => {
    const map = new Map<string, OrderRow>();
    for (const opt of board.optionen.auftraege) {
      map.set(opt.id, {
        auftragId: opt.id,
        titel: opt.name,
        nummer: opt.nummer,
        gesamtStunden: 0,
        byDate: {},
      });
    }
    const ensureRow = (id: string | null, name: string | null): OrderRow => {
      const key = id ?? '__ohne_auftrag__';
      const existing = map.get(key);
      if (existing) return existing;
      const created: OrderRow = {
        auftragId: id,
        titel: name || 'Ohne Auftragszuordnung',
        nummer: null,
        gesamtStunden: 0,
        byDate: {},
      };
      map.set(key, created);
      return created;
    };

    for (const zeile of board.zeilen) {
      for (const e of zeile.einsaetze) {
        if (e.status === 'abgesagt') continue;
        const row = ensureRow(e.auftrag_id, e.auftrag_name);
        const h = dauerStunden(e);
        row.gesamtStunden += h;
        if (!row.byDate[e.datum]) row.byDate[e.datum] = [];
        row.byDate[e.datum].push({ einsatz: e, zeile, stunden: h });
      }
    }

    return Array.from(map.values()).sort((a, b) => b.gesamtStunden - a.gesamtStunden);
  }, [board]);

  return (
    <div
      data-testid="auftragsplaner-grid"
      className={`overflow-x-auto rounded-lg border ${t.tabelle}`}
    >
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className={t.kopf}>
            <th className="sticky left-0 z-10 min-w-[14rem] border-b border-r px-3 py-2 text-xs font-semibold">
              Auftrag / Baustelle
            </th>
            {days.map((d) => (
              <th
                key={d}
                className="min-w-[84px] border-b border-r border-ink-border/80 px-1.5 py-2 text-center text-xs font-semibold tabular-nums"
              >
                {d.slice(8, 10)}.{d.slice(5, 7)}.
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td colSpan={days.length + 1} className="p-6 text-center text-sm text-ink-muted">
                Keine Aufträge oder Einsätze im gewählten Zeitraum.
              </td>
            </tr>
          ) : (
            rows.map((row) => (
              <tr key={row.auftragId ?? '__none__'} className="border-b border-ink-border/70">
                <th
                  scope="row"
                  className={`sticky left-0 z-10 min-w-[14rem] border-r px-3 py-2.5 align-top ${t.zeileKopf}`}
                >
                  <div className="flex items-start gap-2">
                    <OrderSiteIcon className="mt-0.5 h-4 w-4 shrink-0 text-primary-600" />
                    <div className="min-w-0">
                      <div className="truncate text-xs font-semibold">{row.titel}</div>
                      <div className="text-[11px] tabular-nums text-ink-muted">
                        {row.nummer ? `${row.nummer} · ` : ''}
                        {row.gesamtStunden.toFixed(1)} h geplant
                      </div>
                    </div>
                  </div>
                </th>
                {days.map((d) => {
                  const items = row.byDate[d] ?? [];
                  return (
                    <td
                      key={d}
                      className="border-r border-ink-border/70 px-1.5 py-1.5 align-top text-[11px]"
                    >
                      {items.length === 0 ? (
                        <span className="block text-center text-ink-muted/40">—</span>
                      ) : (
                        <div className="space-y-1">
                          {items.map(({ einsatz, zeile, stunden }) => (
                            <button
                              key={einsatz.id}
                              type="button"
                              onClick={() =>
                                onZellClick({
                                  zeile,
                                  datum: einsatz.datum,
                                  slot: einsatz.slot,
                                  einsatz,
                                })
                              }
                              className="flex w-full items-center justify-between gap-1 rounded border border-primary-600/30 bg-primary-50/70 px-1.5 py-1 text-left text-[11px] font-medium text-ink hover:bg-primary-100"
                              title={`${zeile.name}${einsatz.maschine_name ? ` · ${einsatz.maschine_name}` : ''} (${stunden}h)`}
                            >
                              <span className="inline-flex min-w-0 items-center gap-1">
                                <WorkerIcon className="h-3 w-3 shrink-0 text-primary-700" />
                                <span className="truncate">{zeile.name.split(' ')[0]}</span>
                                {einsatz.maschine_name && (
                                  isVehicleResource(einsatz.maschine_name) ? (
                                    <VehicleIcon className="h-3 w-3 shrink-0 text-amber-700" />
                                  ) : (
                                    <MachineIcon className="h-3 w-3 shrink-0 text-amber-700" />
                                  )
                                )}
                              </span>
                              <span className="shrink-0 tabular-nums text-ink-muted">
                                {stunden}h
                              </span>
                            </button>
                          ))}
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
};
