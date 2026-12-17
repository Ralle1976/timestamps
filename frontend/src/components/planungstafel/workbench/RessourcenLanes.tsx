/**
 * Ressourcen-Lanes (Planer 2.0): die Tafel. Mit der Maus ueberstrichene
 * Zellen einer Spur werden zur Auswahl — ab einer gewaehlten Zelle wird
 * radiert. Drag & Drop legt Auftraege und Einsatz-Chips ab.
 */
import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { Package } from 'lucide-react';
import type { Slot, ZeileOut } from '../../../services/planungstafelService';
import { EmptyState } from '../../common';
import { useCanvasLayout } from '../../common/resizableCanvasUtils';
import { cn } from '../../../utils';
import { dragTyp } from './dragDaten';
import { KEINE_BADGE_KARTE, type TafelBadge as BadgeWert } from './hinweise';
import type { Spur } from './spuren';
import { SPUR_KOPF, TAFEL_MIN, type TafelDaten, type WorkbenchAktionen, type ZellAktionen } from './tafelTypen';
import TafelKopf from './TafelKopf';
import TafelZeile from './TafelZeile';
import { useFillHeight } from './useFillHeight';
import type { ZellMark } from './zuweisungVorschau';

const ABSCHNITT: Record<Spur['typ'], string> = {
  mitarbeiter: 'Mitarbeiter', kolonne: 'Kolonnen', fahrzeug: 'Fahrzeuge', maschine: 'Maschinen',
};

/** Bewegung ab dieser Distanz in px gilt als Malen, nicht als Klick. */
const MAL_SCHWELLE = 6;

interface Pinsel { spurId: string; von: string; bis: string }
interface PinselStart { spurId: string; start: string; x: number; y: number; aktiv: boolean; entfernen: boolean }

interface Props {
  spuren: Spur[];
  daten: TafelDaten;
  blatt: ZeileOut[];
  /** Gewaehlte Zellen "spur|datum" der laufenden Zuweisung. */
  auswahl: Set<string>;
  /** Spuren mit mindestens einer gewaehlten Zelle. */
  gewaehlt: Set<string>;
  /** Konflikt-Vorschau je Zelle: Ring, Icon und Tooltip. */
  vorschau: Map<string, ZellMark>;
  /** Vorschau-Chip in gewaehlten Zellen; null ohne laufende Zuweisung. */
  geist: { slot: Slot; label: string } | null;
  /** Badges je Einsatz (Hinweise) — eine Zeile im Chip, Symbole im Band. */
  badges?: Map<string, BadgeWert[]>;
  aktionen: WorkbenchAktionen;
  /** Aendert sich, wenn sich das Layout ueber der Tafel verschiebt (Aktionsleiste). */
  ausloeser: string;
}

function zelleUnter(x: number, y: number, spurId: string): string | null {
  const zelle = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-zelle]')?.dataset.zelle;
  return zelle?.startsWith(`${spurId}|`) ? zelle.slice(spurId.length + 1) : null;
}

function gruppen(spuren: Spur[]): { typ: Spur['typ']; titel: string; spuren: Spur[] }[] {
  const out: { typ: Spur['typ']; titel: string; spuren: Spur[] }[] = [];
  for (const s of spuren) {
    const g = out.find((x) => x.typ === s.typ);
    if (g) g.spuren.push(s);
    else out.push({ typ: s.typ, titel: ABSCHNITT[s.typ], spuren: [s] });
  }
  return out;
}

export default function RessourcenLanes({
  spuren, daten, blatt, auswahl, gewaehlt, vorschau, geist, badges = KEINE_BADGE_KARTE, aktionen, ausloeser,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const hoehe = useFillHeight(container, ausloeser);
  const { isInsideCanvas, isMaximized, customHeightPx } = useCanvasLayout();
  const canvasManaged = isInsideCanvas && (isMaximized || customHeightPx !== null);
  const [dropKey, setDropKey] = useState<string | null>(null);
  const [pinsel, setPinsel] = useState<Pinsel | null>(null);
  const start = useRef<PinselStart | null>(null);
  const leaveTimer = useRef<number | undefined>(undefined);
  // Handler lesen den neuesten Stand, ohne dass die Zeilen deshalb neu rendern.
  const aktuell = useRef({ aktionen, auswahl, spuren });
  useEffect(() => {
    aktuell.current = { aktionen, auswahl, spuren };
  });

  const zellAktionen = useMemo<ZellAktionen>(() => ({
    down(e) {
      if (e.button !== 0) return;
      const zelle = e.currentTarget.dataset.zelle;
      if (!zelle || (e.target as HTMLElement).closest('[data-chip]')) return;
      const i = zelle.lastIndexOf('|');
      start.current = {
        spurId: zelle.slice(0, i), start: zelle.slice(i + 1), x: e.clientX, y: e.clientY,
        aktiv: false, entfernen: aktuell.current.auswahl.has(zelle),
      };
      e.currentTarget.setPointerCapture(e.pointerId);
    },
    move(e) {
      const s = start.current;
      if (!s) return;
      if (!s.aktiv && Math.hypot(e.clientX - s.x, e.clientY - s.y) < MAL_SCHWELLE) return;
      s.aktiv = true;
      const ziel = zelleUnter(e.clientX, e.clientY, s.spurId);
      if (!ziel) return;
      setPinsel({ spurId: s.spurId, von: s.start < ziel ? s.start : ziel, bis: s.start < ziel ? ziel : s.start });
    },
    up(e) {
      const s = start.current;
      start.current = null;
      if (!s) return;
      if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId);
      setPinsel(null);
      const ziel = s.aktiv ? zelleUnter(e.clientX, e.clientY, s.spurId) : s.start;
      if (ziel) {
        aktuell.current.aktionen.malen(
          s.spurId, s.start < ziel ? s.start : ziel, s.start < ziel ? ziel : s.start, s.entfernen,
        );
      }
    },
    abbruch() {
      start.current = null;
      setPinsel(null);
    },
    einsatzKlick: (einsatz) => aktuell.current.aktionen.einsatzKlick(einsatz),
    einsatzDragStart: (einsatz, spurId, e) => aktuell.current.aktionen.einsatzDragStart(einsatz, spurId, e),
    spurToggle: (spur) => aktuell.current.aktionen.spurToggle(spur),
    ersatzOeffnen: (einsatz) => aktuell.current.aktionen.ersatzOeffnen?.(einsatz),
    dragOver(e) {
      const typ = dragTyp(e);
      if (!typ) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = typ === 'einsatz' ? 'move' : 'copy';
      window.clearTimeout(leaveTimer.current);
      const key = e.currentTarget.dataset.zelle ?? null;
      setDropKey((alt) => (alt === key ? alt : key));
    },
    dragLeave() {
      // dragleave feuert auch zwischen Kindelementen — erst kurz warten.
      window.clearTimeout(leaveTimer.current);
      leaveTimer.current = window.setTimeout(() => setDropKey(null), 80);
    },
    drop(e) {
      e.preventDefault();
      window.clearTimeout(leaveTimer.current);
      setDropKey(null);
      const spur = aktuell.current.spuren.find((s) => s.id === e.currentTarget.dataset.spur);
      if (!spur) return;
      const aufChipSlot = (e.target as HTMLElement).closest<HTMLElement>('[data-chip]')?.dataset.slot;
      aktuell.current.aktionen.drop(
        { spur, datum: e.currentTarget.dataset.datum ?? null, aufChipSlot: (aufChipSlot as Slot | undefined) ?? null },
        e,
      );
    },
  }), []);

  useEffect(() => () => window.clearTimeout(leaveTimer.current), []);

  const liste = useMemo(() => gruppen(spuren), [spuren]);
  const spalten = 1 + (daten.mitKwSpalte ? daten.wochen.length : 0) + daten.tage.length;
  const mitAbschnitten = liste.length > 1;

  return (
    <div
      ref={container}
      data-testid="planer-tafel"
      className={cn(
        'relative overflow-auto rounded-lg border border-ink-border bg-surface',
        canvasManaged && 'lg:h-full lg:min-h-0 flex-1',
      )}
      style={hoehe ? { maxHeight: hoehe } : undefined}
    >
      {spuren.length === 0 ? (
        <EmptyState
          icon={Package}
          title="Keine Ressourcen in dieser Ansicht"
          description="Für den gewählten Filter gibt es keine Spuren. Ressourcen anlegen oder einen anderen Ressourcentyp wählen."
          className="border-0 shadow-none"
        />
      ) : (
        <table
          aria-label="Planungstafel"
          className={`${TAFEL_MIN[daten.horizont]} w-full table-fixed border-separate border-spacing-0`}
        >
          <TafelKopf daten={daten} blatt={blatt} />
          <tbody>
            {liste.map((g) => (
              <Fragment key={g.typ}>
                {mitAbschnitten && (
                  <tr>
                    <th
                      scope="rowgroup"
                      className={`${SPUR_KOPF} sticky left-0 z-[5] border-b border-ink-border bg-surface-sunken px-3 py-1 text-left text-[11px] font-semibold uppercase tracking-wide text-ink-muted`}
                    >
                      {g.titel} · {g.spuren.length}
                    </th>
                    <td colSpan={spalten - 1} className="border-b border-ink-border bg-surface-sunken" />
                  </tr>
                )}
                {g.spuren.map((spur) => (
                  <TafelZeile
                    key={spur.id}
                    spur={spur}
                    daten={daten}
                    spurGewaehlt={gewaehlt.has(spur.id)}
                    auswahl={auswahl}
                    vorschau={vorschau}
                    geist={geist}
                    badges={badges}
                    pinsel={pinsel?.spurId === spur.id ? pinsel : null}
                    dropKey={dropKey}
                    aktionen={zellAktionen}
                  />
                ))}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
