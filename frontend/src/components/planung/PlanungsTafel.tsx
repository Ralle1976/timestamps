/**
 * Feinplanung: Tafel mit Ziehen und Dauer-Änderung (MS 9)
 * Spalten = Tage, Zeilen = Ressourcen. Ziehen verschiebt den Termin im
 * 15-Minuten-Raster, die Unterkante ändert die Dauer. Ohne Zusatzpaket:
 * Pointer-Events funktionieren auch auf Touch, Tastatur öffnet den Dialog.
 */

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { addMinutes, startOfDay } from 'date-fns';
import { format } from 'date-fns';
import { de } from 'date-fns/locale';
import { ResizableMaximizeCanvas } from '../common';
import type { Konflikt, KonfliktGrad, Ressource, Termin } from '../../types';
import { formatDate } from '../../utils';
import { TerminKarte } from './TerminKarte';

const START_STUNDE = 6;
const ENDE_STUNDE = 20;
const PX_STUNDE = 44;
const FENSTER_MINUTEN = (ENDE_STUNDE - START_STUNDE) * 60;
const RASTER = 15;

interface DragState {
  termin: Termin;
  art: 'move' | 'resize';
  startX: number;
  startY: number;
  startMin: number;
  dauerMin: number;
  spalte: number;
  verschoben: boolean;
}

interface Zeile {
  key: string;
  name: string;
  typ: string;
  ressourceId: string | null;
  termine: Termin[];
}

function minutenImTag(datum: Date): number {
  return datum.getHours() * 60 + datum.getMinutes();
}

function aufRaster(wert: number): number {
  return Math.round(wert / RASTER) * RASTER;
}

function beginnAmTag(tag: Date, minuten: number): Date {
  return addMinutes(startOfDay(tag), START_STUNDE * 60 + minuten);
}

export interface PlanungsTafelProps {
  tage: Date[];
  ressourcen: Ressource[];
  termine: Termin[];
  konflikte: Konflikt[];
  onTerminClick: (termin: Termin) => void;
  onVerschieben: (termin: Termin, start: Date, ende: Date) => void;
  onNeu: (start: Date) => void;
}

export const PlanungsTafel: React.FC<PlanungsTafelProps> = ({
  tage,
  ressourcen,
  termine,
  konflikte,
  onTerminClick,
  onVerschieben,
  onNeu,
}) => {
  const [drag, setDrag] = useState<DragState | null>(null);
  const [vorschau, setVorschau] = useState<{ spalte: number; startMin: number; dauerMin: number } | null>(null);
  const spaltenRefs = useRef<(HTMLDivElement | null)[]>([]);
  const bewegungRef = useRef(false);

  const zeilen = useMemo<Zeile[]>(() => {
    const zugeordnet = new Set<string>();
    const ressourcenZeilen: Zeile[] = ressourcen.map((ressource) => {
      const eigene = termine.filter((termin) =>
        termin.ressourcen.some((r) => r.id === ressource.id)
      );
      eigene.forEach((termin) => zugeordnet.add(termin.id));
      return {
        key: ressource.id,
        name: ressource.name,
        typ: ressource.typ,
        ressourceId: ressource.id,
        termine: eigene,
      };
    });
    const ohne = termine.filter((termin) => !zugeordnet.has(termin.id));
    if (ohne.length > 0) {
      ressourcenZeilen.push({
        key: 'ohne-ressource',
        name: 'Ohne Ressource',
        typ: '—',
        ressourceId: null,
        termine: ohne,
      });
    }
    return ressourcenZeilen;
  }, [ressourcen, termine]);

  const gradFuer = useCallback(
    (termin: Termin, ressourceId: string | null, tag: Date): KonfliktGrad | null => {
      if (ressourceId === null) return null;
      const tagText = formatDate(tag);
      const treffer = konflikte.filter(
        (konflikt) =>
          konflikt.ressource_id === ressourceId &&
          (konflikt.datum === tagText || konflikt.eintrag_id === termin.id)
      );
      if (treffer.some((konflikt) => konflikt.grad === 'blockiert')) return 'blockiert';
      if (treffer.length > 0) return 'warnung';
      return null;
    },
    [konflikte]
  );

  useEffect(() => {
    if (!drag) return;

    const bewegen = (event: PointerEvent) => {
      const dx = event.clientX - drag.startX;
      const dy = event.clientY - drag.startY;
      if (Math.abs(dx) + Math.abs(dy) > 4) {
        setDrag((alt) => (alt ? { ...alt, verschoben: true } : alt));
      }
      let spalte = drag.spalte;
      spaltenRefs.current.forEach((element, index) => {
        if (!element) return;
        const rect = element.getBoundingClientRect();
        if (event.clientX >= rect.left && event.clientX <= rect.right) spalte = index;
      });
      setVorschau((alt) => {
        const dauer = drag.art === 'resize'
          ? Math.min(Math.max(aufRaster(drag.dauerMin + (dy / PX_STUNDE) * 60), RASTER), FENSTER_MINUTEN)
          : drag.dauerMin;
        const startMin = drag.art === 'move'
          ? Math.min(Math.max(aufRaster(drag.startMin + (dy / PX_STUNDE) * 60), 0), FENSTER_MINUTEN - dauer)
          : drag.startMin;
        return { spalte, startMin, dauerMin: dauer ?? (alt?.dauerMin ?? drag.dauerMin) };
      });
    };

    const loslassen = () => {
      if (drag.verschoben && vorschau) {
        const tag = tage[vorschau.spalte] ?? tage[drag.spalte];
        const start = beginnAmTag(tag, vorschau.startMin);
        onVerschieben(drag.termin, start, addMinutes(start, vorschau.dauerMin));
        bewegungRef.current = true;
      }
      setDrag(null);
      setVorschau(null);
    };

    window.addEventListener('pointermove', bewegen);
    window.addEventListener('pointerup', loslassen);
    return () => {
      window.removeEventListener('pointermove', bewegen);
      window.removeEventListener('pointerup', loslassen);
    };
  }, [drag, vorschau, tage, onVerschieben]);

  const startDrag = (
    event: React.PointerEvent<HTMLDivElement>,
    termin: Termin,
    art: 'move' | 'resize',
    spalte: number
  ) => {
    event.stopPropagation();
    const start = new Date(termin.start);
    const ende = new Date(termin.ende);
    const startMin = Math.min(
      Math.max(minutenImTag(start) - START_STUNDE * 60, 0),
      FENSTER_MINUTEN - RASTER
    );
    bewegungRef.current = false;
    setDrag({
      termin,
      art,
      startX: event.clientX,
      startY: event.clientY,
      startMin,
      dauerMin: Math.max(Math.round((ende.getTime() - start.getTime()) / 60000), RASTER),
      spalte,
      verschoben: false,
    });
    setVorschau({ spalte, startMin, dauerMin: Math.max(Math.round((ende.getTime() - start.getTime()) / 60000), RASTER) });
  };

  const neuAmTag = (event: React.MouseEvent<HTMLDivElement>, tag: Date) => {
    const rect = event.currentTarget.getBoundingClientRect();
    const minuten = Math.min(
      Math.max(aufRaster(((event.clientY - rect.top) / PX_STUNDE) * 60), 0),
      FENSTER_MINUTEN - 60
    );
    onNeu(beginnAmTag(tag, minuten));
  };

  return (
    <ResizableMaximizeCanvas
      storageKey="feinplanung-tafel"
      title="Feinplanung · Ressourcentafel"
      subtitle={`${zeilen.length} Ressourcen · ${tage.length} Tage`}
      bodyClassName="p-0 sm:p-0"
    >
      <section className="overflow-hidden bg-surface" aria-label="Feinplanung Tafel">
        <div
          tabIndex={0}
          role="region"
          aria-label="Feinplanung Tafel, scrollbar"
          className="overflow-x-auto"
        >
          <div className="min-w-[820px]">
            <div className="flex border-b border-ink-border bg-surface-sunken">
              <div className="w-44 shrink-0 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
                Ressource
              </div>
              {tage.map((tag) => (
                <div key={tag.toISOString()} className="flex-1 border-l border-ink-border px-2 py-2 text-center">
                  <p className="text-xs font-semibold text-ink">{format(tag, 'EEE', { locale: de })}</p>
                  <p className="text-[11px] text-ink-muted tabular-nums">{format(tag, 'dd.MM.')}</p>
                </div>
              ))}
            </div>

            {zeilen.map((zeile) => (
              <div key={zeile.key} className="flex border-b border-ink-border/70 last:border-b-0">
                <div className="w-44 shrink-0 px-3 py-2">
                  <p className="truncate text-sm font-medium text-ink">{zeile.name}</p>
                  <p className="text-[11px] text-ink-muted">
                    {zeile.typ === 'mitarbeiter' ? 'Mitarbeiter' : zeile.typ === 'fahrzeug' ? 'Fahrzeug' : zeile.typ === 'maschine' ? 'Maschine' : zeile.typ === 'extern' ? 'Extern' : '—'}
                  </p>
                </div>
                {tage.map((tag, spalte) => (
                  <div
                    key={`${zeile.key}-${spalte}`}
                    ref={(element) => {
                      spaltenRefs.current[spalte] = element;
                    }}
                    onDoubleClick={(event) => neuAmTag(event, tag)}
                    className="relative flex-1 border-l border-ink-border/70"
                    style={{
                      height: (FENSTER_MINUTEN / 60) * PX_STUNDE,
                      backgroundImage:
                        'repeating-linear-gradient(to bottom, #f3f4f6 0 1px, transparent 1px 44px)',
                    }}
                  >
                    {zeile.termine.map((termin) => {
                      const start = new Date(termin.start);
                      const ende = new Date(termin.ende);
                      if (formatDate(start) !== formatDate(tag) && formatDate(ende) !== formatDate(tag)) {
                        return null;
                      }
                      const startMin = Math.max(minutenImTag(start) - START_STUNDE * 60, 0);
                      const dauer = Math.max(Math.round((ende.getTime() - start.getTime()) / 60000), 15);
                      const verschiebung =
                        drag?.termin.id === termin.id && vorschau && vorschau.spalte === spalte ? vorschau : null;
                      return (
                        <TerminKarte
                          key={`${termin.id}-${zeile.key}`}
                          termin={termin}
                          top={((verschiebung?.startMin ?? startMin) / 60) * PX_STUNDE}
                          height={Math.max(((verschiebung?.dauerMin ?? dauer) / 60) * PX_STUNDE, 18)}
                          grad={gradFuer(termin, zeile.ressourceId, tag)}
                          onPointerDown={(event) => startDrag(event, termin, 'move', spalte)}
                          onResizePointerDown={(event) => startDrag(event, termin, 'resize', spalte)}
                          onClick={() => {
                            if (!bewegungRef.current) onTerminClick(termin);
                          }}
                        />
                      );
                    })}
                  </div>
                ))}
              </div>
            ))}

            {zeilen.length === 0 && (
              <p className="px-3 py-6 text-sm text-ink-muted">
                Keine Ressourcen — bitte zuerst unter „Ressourcen“ anlegen.
              </p>
            )}
          </div>
        </div>
        <p className="border-t border-ink-border/70 bg-surface-sunken px-3 py-1.5 text-[11px] text-ink-muted">
          Ziehen verschiebt im 15-Minuten-Raster · Unterkante zieht die Dauer · Doppelklick legt einen Termin an
        </p>
      </section>
    </ResizableMaximizeCanvas>
  );
};
