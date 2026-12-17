/**
 * AuftragsPlanerGrid (Wave 8A)
 * Zeigt denselben Planungszeitraum nach Kundenauftrag/Baustelle gruppiert:
 * je Zeile ein Auftrag mit OrderSiteIcon, pro Tag zugeordnete Mitarbeiter + Fahrzeuge/Maschinen
 * sowie aufsummierte Planstunden.
 */
import React, { useMemo } from 'react';
import { ResizableMaximizeCanvas } from '../common';
import type { BoardResponse, EinsatzOut, ZeileOut } from '../../services/planungstafelService';
import type { DatumSlotZelle } from './datumSlotZelle';
import { ZOOM_TAGE, type Thema, THEMEN, type Zoom } from './boardStyles';
import { tageZwischen } from './workbench/kalenderRaster';
import { KEINE_BADGE_KARTE, type TafelBadge as BadgeWert } from './workbench/hinweise';
import TafelBadge from './workbench/TafelBadge';
import {
  MachineIcon,
  OrderSiteIcon,
  VehicleIcon,
  WorkerIcon,
} from './ResourceIcons';
import { isVehicleResource } from './resourceIconUtils';

/** Typ-Icon einer Zeile (Mitarbeiter/Fahrzeug/Maschine). */
function ZeilenTypIcon({ zeile }: { zeile: ZeileOut }) {
  if (zeile.ressource_typ === 'fahrzeug') {
    return <VehicleIcon className="h-3 w-3 shrink-0 text-primary-ink" />;
  }
  if (zeile.ressource_typ === 'maschine') {
    return <MachineIcon className="h-3 w-3 shrink-0 text-primary-ink" />;
  }
  return <WorkerIcon className="h-3 w-3 shrink-0 text-primary-ink" />;
}

interface Props {
  board: BoardResponse;
  startDatum: string;
  zoom: Zoom;
  thema: Thema;
  onZellClick: (zelle: DatumSlotZelle) => void;
  /** Badges je Einsatz (Hinweise, Slice 2) — unter dem Eintrag; ab dem Monat nur Symbol und Icon. */
  badges?: Map<string, BadgeWert[]>;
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
  badges = KEINE_BADGE_KARTE,
}) => {
  const t = THEMEN[thema];
  // Wie die Tafel (BAENDER): nur Woche und zwei Wochen haben Platz für den Badge-Text.
  const badgeMitText = zoom === 'woche' || zoom === 'zweiwochen';
  const days = useMemo(() => {
    // Ein Monat hat 28–31 Tage: keine leeren Spalten über das geladene Board hinaus.
    const count = Math.max(1, Math.min(ZOOM_TAGE[zoom], tageZwischen(startDatum, board.bis).length));
    return Array.from({ length: count }, (_, idx) => addDaysIso(startDatum, idx));
  }, [startDatum, zoom, board.bis]);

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

    for (const zeile of [...board.zeilen, ...board.ressourcen_zeilen]) {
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
    <ResizableMaximizeCanvas
      storageKey="planer-auftraege"
      title="Auftragsplaner"
      subtitle={`${rows.length} Aufträge · ${days.length} Tage`}
    >
      <div
        data-testid="auftragsplaner-grid"
        className={`overflow-x-auto rounded-lg border ${t.tabelle}`}
      >
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className={t.kopf}>
            {/* Eigene Fläche wie die Zeile: Als klebende Zelle liegt sie beim seitlichen Scroll über den Tagen. */}
            <th className={`sticky left-0 z-10 min-w-[14rem] border-b border-r px-3 py-2 text-xs font-semibold ${t.kopf}`}>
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
                    <OrderSiteIcon className="mt-0.5 h-4 w-4 shrink-0 text-primary-ink" />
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
                        <span aria-hidden="true" className="block text-center text-ink-muted">—</span>
                      ) : (
                        <div className="space-y-1">
                          {items.map(({ einsatz, zeile, stunden }) => {
                            const liste = badges.get(einsatz.id) ?? [];
                            return (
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
                                className="flex w-full flex-col gap-px rounded border border-primary-600/30 bg-primary-50/70 px-1.5 py-1 text-left text-[11px] font-medium text-ink hover:bg-primary-100"
                                title={`${zeile.name}${einsatz.maschine_name ? ` · ${einsatz.maschine_name}` : ''} (${stunden}h)`}
                              >
                                <span className="flex w-full items-center justify-between gap-1">
                                  <span className="inline-flex min-w-0 items-center gap-1">
                                    <ZeilenTypIcon zeile={zeile} />
                                    <span className="truncate">
                                      {zeile.ressource_typ === 'mitarbeiter' ? zeile.name.split(' ')[0] : zeile.name}
                                    </span>
                                    {einsatz.maschine_name && (
                                      isVehicleResource(einsatz.maschine_name) ? (
                                        <VehicleIcon className="h-3 w-3 shrink-0 text-warning-600" />
                                      ) : (
                                        <MachineIcon className="h-3 w-3 shrink-0 text-warning-600" />
                                      )
                                    )}
                                  </span>
                                  <span className="shrink-0 tabular-nums text-ink-muted">
                                    {stunden}h
                                  </span>
                                </span>
                                {liste.length > 0 && (
                                  <span className="flex w-full flex-wrap gap-1">
                                    {liste.map((b) => (
                                      <TafelBadge key={b.typ} badge={b} mitText={badgeMitText} />
                                    ))}
                                  </span>
                                )}
                              </button>
                            );
                          })}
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
    </ResizableMaximizeCanvas>
  );
};
