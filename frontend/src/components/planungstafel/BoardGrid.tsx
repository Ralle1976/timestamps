/**
 * BoardGrid (MS 10 SOLL-Ressourcenplaner): Zeilen je Mitarbeiter,
 * Spalten je Tag (Zoom woche..quartal) bzw. je Slot (Zoom tag).
 * Drag-to-Create/Move/Resize via useDragSelect, Sonntag + Feiertag
 * schraffiert (feiertage.ts), Farbmodus immer Symbol+Text (boardStyles).
 */
import { useMemo } from 'react';
import { AlertTriangle, Plus } from 'lucide-react';
import type { BoardResponse, ZeileOut, EinsatzOut } from '../../services/planungstafelService';
import {
  THEMEN, ZEILENHOEHE_CLASS, SLOT_LABEL, ZOOM_TAGE,
  zellInhalt, abwInhalt,
} from './boardStyles';
import type { Farbmodus, Thema, Zeilenhoehe, Zoom } from './boardStyles';
import { feiertageFuer, istSonntag, type Bundesland } from './feiertage';
import { useDragSelect, type DragInfo } from './useDragSelect';
import { fehlzeitStyleFuer } from '../../utils/fehlzeiten';
import {
  MachineIcon,
  VehicleIcon,
  WorkerIcon,
} from './ResourceIcons';
import { isVehicleResource } from './resourceIconUtils';

export interface DatumSlotZelle {
  zeile: ZeileOut;
  datum: string;
  slot: string | null;
  einsatz: EinsatzOut | null;
}

interface Props {
  board: BoardResponse;
  startDatum: string;
  zoom: Zoom;
  zeilenhoehe: Zeilenhoehe;
  thema: Thema;
  modus: Farbmodus;
  land: Bundesland;
  onZellClick: (zelle: DatumSlotZelle) => void;
  onDragLive?: (info: DragInfo | null) => void;
  onDragCommit?: (info: DragInfo) => void;
}

const SLOTS = ['tag', 'frueh', 'spaet', 'nacht'];

function addTage(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

interface Spalte {
  datum: string;
  slot: string | null;
  /** Nur bei Zoom 'stunde': 0..23. */
  stunde?: number;
}

/** Spalten des Boards: Zoom stunde = 24 Stunden, tag = Slots, sonst Kalendertage. */
function spalten(zoom: Zoom, startDatum: string): Spalte[] {
  if (zoom === 'stunde') {
    return Array.from({ length: 24 }, (_, h) => ({
      datum: startDatum, slot: null, stunde: h,
    }));
  }
  if (zoom === 'tag') return SLOTS.map((s) => ({ datum: startDatum, slot: s }));
  const anzahl = ZOOM_TAGE[zoom];
  const out: Spalte[] = [];
  for (let i = 0; i < anzahl; i++) out.push({ datum: addTage(startDatum, i), slot: null });
  return out;
}

/** Standard-Zeitfenster je Slot (Stunden, nacht kreuzt Mitternacht -> 30). */
const SLOT_ZEIT: Record<string, [number, number]> = {
  tag: [8, 17], frueh: [6, 14], spaet: [14, 22], nacht: [22, 30],
};

function stundenBereich(e: EinsatzOut): [number, number] {
  if (e.start_zeit && e.end_zeit) {
    const s = Number(e.start_zeit.slice(0, 2)) + Number(e.start_zeit.slice(3, 5)) / 60;
    let en = Number(e.end_zeit.slice(0, 2)) + Number(e.end_zeit.slice(3, 5)) / 60;
    if (en <= s) en += 24; // Schicht ueber Mitternacht
    return [s, en];
  }
  return SLOT_ZEIT[e.slot] ?? [8, 17];
}

/** Liegt der Einsatz in der Stunde h des angezeigten Kalendertags? */
function inStunde(e: EinsatzOut, datum: string, h: number): boolean {
  const [s, en] = stundenBereich(e);
  if (en <= 24) return e.datum === datum && h >= Math.floor(s) && h < Math.ceil(en);
  // Ueber Mitternacht: Abendteil am Einsatzdatum, Fruehteil am Folgetag
  if (e.datum === datum) return h >= Math.floor(s);
  return addTage(e.datum, 1) === datum && h < Math.ceil(en - 24);
}

/** Einsatz-Stunden: aus Start/Ende, sonst 8h-Block-Naeherung je Slot. */
function dauerStunden(e: EinsatzOut): number {
  if (e.start_zeit && e.end_zeit) {
    const [sh, sm] = e.start_zeit.split(':').map(Number);
    const [eh, em] = e.end_zeit.split(':').map(Number);
    const diff = eh + em / 60 - (sh + sm / 60);
    return diff > 0 ? Math.round(diff * 10) / 10 : 8;
  }
  return 8;
}

const WOCHTAG = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];

function tagLabel(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return `${WOCHTAG[d.getUTCDay()]} ${iso.slice(8, 10)}.${iso.slice(5, 7)}.`;
}

export default function BoardGrid({
  board, startDatum, zoom, zeilenhoehe, thema, modus, land,
  onZellClick, onDragLive, onDragCommit,
}: Props) {
  const t = THEMEN[thema];
  const hClass = ZEILENHOEHE_CLASS[zeilenhoehe];
  const cols = spalten(zoom, startDatum);
  const feiertage = useMemo(() => {
    const client = feiertageFuer(startDatum, addTage(startDatum, ZOOM_TAGE[zoom] - 1), land);
    return { ...client, ...(board.feiertage ?? {}) };
  }, [startDatum, zoom, land, board.feiertage]);
  const drag = useDragSelect(onZellClick, (info) => {
    onDragLive?.(null);
    onDragCommit?.(info);
  });

  const zelleFuer = (zeile: ZeileOut, col: Spalte) => {
    const abw = abwInhalt(zeile, col.datum);
    if (col.stunde !== undefined) {
      const e = zeile.einsaetze.find((x) => inStunde(x, col.datum, col.stunde!)) ?? null;
      const konflikte = e
        ? zeile.konflikte.filter((k) => k.datum === col.datum && k.slot === e.slot)
        : [];
      const zell = zellInhalt({
        einsatz: e, zeile, optionen: board.optionen, modus,
        stunden: e ? dauerStunden(e) : 0,
      });
      return { abw, konflikte, e, zell, mehr: '' };
    }
    const konflikte = zeile.konflikte.filter(
      (k) => k.datum === col.datum && (!col.slot || k.slot === col.slot),
    );
    const tagesEinsaetze = zeile.einsaetze.filter((e) => e.datum === col.datum);
    const e = col.slot
      ? tagesEinsaetze.find((x) => x.slot === col.slot) ?? null
      : tagesEinsaetze[0] ?? null;
    const stunden = col.slot
      ? (e ? dauerStunden(e) : 0)
      : tagesEinsaetze.reduce((sum, x) => sum + dauerStunden(x), 0);
    const zell = zellInhalt({
      einsatz: e, zeile, optionen: board.optionen, modus, stunden,
    });
    const mehr = !col.slot && tagesEinsaetze.length > 1
      ? ` +${tagesEinsaetze.length - 1}` : '';
    return { abw, konflikte, e, zell, mehr };
  };

  return (
    <div className={`overflow-x-auto rounded-lg border ${t.tabelle}`}>
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className={t.kopf}>
            <th className="sticky left-0 z-10 min-w-[11rem] border-b border-r px-2 py-2">
              Mitarbeiter
            </th>
            {cols.map((col, i) => {
              if (col.stunde !== undefined) {
                return (
                  <th key={i} className="border-b px-0.5 py-2 text-center text-[10px] font-semibold"
                    title={`${String(col.stunde).padStart(2, '0')}:00–${String(col.stunde + 1).padStart(2, '0')}:00`}>
                    {String(col.stunde).padStart(2, '0')}
                  </th>
                );
              }
              if (col.slot) {
                return (
                  <th key={i} className="border-b px-1 py-2 text-center text-xs font-semibold">
                    {SLOT_LABEL[col.slot]}
                  </th>
                );
              }
              const feierName = feiertage[col.datum];
              const sonntag = istSonntag(col.datum);
              return (
                <th key={i}
                  className={`min-w-[64px] border-b border-r border-ink-border/80 px-1.5 py-2 text-center text-xs font-semibold tabular-nums ${feierName || sonntag ? 'bg-surface-sunken/60 text-warning-600' : ''}`}
                  title={feierName ?? (sonntag ? 'Sonntag' : undefined)}>
                  {tagLabel(col.datum)}
                  {feierName && <span className="block truncate text-[10px] font-medium">{feierName}</span>}
                  {!feierName && sonntag && <span className="block text-[10px] font-medium">Sonntag</span>}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {board.zeilen.map((zeile) => (
            <tr key={zeile.mitarbeiter_id} className={hClass}>
              <th
                className={`sticky left-0 z-10 min-w-[13rem] border-b border-r px-2 py-1 align-middle ${t.zeileKopf}`}
                scope="row"
              >
                <div className="flex items-start gap-2">
                  <WorkerIcon className="mt-0.5 h-4 w-4 shrink-0 text-primary-600" />
                  <div className="min-w-0 flex-1">
                    <span className="block truncate font-semibold">{zeile.name}</span>
                    <span className="block truncate text-[10px] opacity-70">
                      {zeile.kolonne_name ?? zeile.abteilung ?? '—'}
                    </span>
                    {(zeile.soll_stunden !== undefined || zeile.plan_stunden !== undefined) && (() => {
                      const plan = zeile.plan_stunden ?? 0;
                      const soll = zeile.soll_stunden ?? 0;
                      const pct = soll > 0 ? Math.round((plan / soll) * 100) : 0;
                      const overload = soll > 0 && plan > soll;
                      return (
                        <div className="mt-1 space-y-0.5">
                          <span
                            className={`block text-[10px] font-medium tabular-nums ${
                              overload ? 'text-[#C2410C]' : 'text-ink-muted'
                            }`}
                          >
                            Plan {plan.toFixed(1)} / Soll {soll.toFixed(1)} h ({pct}%)
                          </span>
                          <div className="h-1.5 w-full overflow-hidden rounded-full bg-ink-border/40">
                            <div
                              className={`h-full ${overload ? 'bg-rose-600' : pct >= 75 ? 'bg-emerald-600' : 'bg-sky-600'}`}
                              style={{ width: `${Math.min(100, Math.max(4, pct))}%` }}
                            />
                          </div>
                        </div>
                      );
                    })()}
                  </div>
                </div>
              </th>
              {cols.map((col, i) => {
                const { abw, konflikte, e, zell, mehr } = zelleFuer(zeile, col);
                const zelle: DatumSlotZelle = {
                  zeile, datum: col.datum, slot: col.slot ?? 'tag', einsatz: e,
                };
                const feiertagName = col.stunde === undefined && !col.slot ? feiertage[col.datum] : undefined;
                const sonntag = col.stunde === undefined && !col.slot && istSonntag(col.datum);
                const freieZeile = feiertagName || sonntag;
                const imDrag = drag.istImRange(zeile.mitarbeiter_id, col.datum, col.slot);
                if (abw) {
                  const style = fehlzeitStyleFuer(abw.code);
                  return (
                    <td
                      key={i}
                      className={`border-b border-r border-ink-border/70 px-1 py-1 text-center align-middle ${konflikte.length ? t.konflikt : 'bg-surface-canvas'}`}
                      title={`${abw.typ} (${style.lohnWertung})${konflikte.length ? ' · KONFLIKT mit Einsatz!' : ''}`}
                    >
                      <span
                        className={`inline-flex items-center justify-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-bold leading-none ${style.badgeClass}`}
                      >
                        <span>{style.kuerzel}</span>
                      </span>
                      <span className="mt-0.5 block truncate text-[10px] font-medium text-ink-muted">
                        {style.kurzLabel}
                      </span>
                    </td>
                  );
                }
                return (
                  <td
                    key={i}
                    onMouseDown={() => drag.mousedown(zelle)}
                    onMouseEnter={() => {
                      drag.mouseenter(zelle);
                      onDragLive?.(drag.rangeInfo(zelle));
                    }}
                    className={[
                      'select-none cursor-pointer border-b text-center text-[10px]',
                      konflikte.length ? t.konflikt : '',
                      imDrag ? 'ring-2 ring-primary-500 ring-inset bg-primary-100' : '',
                    ].join(' ')}
                    style={freieZeile && !e && imDrag === false ? {
                      backgroundImage: 'repeating-linear-gradient(45deg, rgba(217,119,6,.18) 0 5px, transparent 5px 10px)',
                    } : undefined}
                    title={konflikte.map((k) => k.text).join('; ')
                      || (feiertagName ? `Feiertag: ${feiertagName}` : sonntag ? 'Sonntag' : undefined)}
                  >
                    {e ? (
                      <span className={`inline-flex w-full items-center justify-center gap-1 rounded px-1.5 py-1 text-xs font-medium text-white ${zell.bg}`}>
                        <span aria-hidden="true">{zell.symbol}</span>
                        <span className="truncate">{zell.text}{mehr}</span>
                        {e.maschine_name && (
                          isVehicleResource(e.maschine_name) ? (
                            <VehicleIcon className="h-3 w-3 shrink-0 opacity-90" />
                          ) : (
                            <MachineIcon className="h-3 w-3 shrink-0 opacity-90" />
                          )
                        )}
                      </span>
                    ) : (
                      <span className="inline-flex items-center justify-center text-[#8A8375]/60" aria-label="Einsatz hinzufügen">
                        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                      </span>
                    )}
                    {konflikte.length > 0 && (
                      <span
                        className="mt-0.5 inline-flex items-center gap-0.5 text-[10px] font-bold text-[#B91C1C]"
                        title={konflikte[0].text}
                      >
                        <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                        Konflikt
                      </span>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
