/**
 * Einsatz-Darstellungen der Tafel (Planer 2.0): der Chip in Woche und zwei
 * Wochen, das Schicht-Band im Monat, die Mini-Chips einer Kolonne und die
 * Fehlzeit-Marke. Jeder Einsatz bleibt ein eigenes Drag- und Klickziel.
 */
import { Flag } from 'lucide-react';
import type { EinsatzOut, Slot } from '../../../services/planungstafelService';
import { fehlzeitStyleFuer } from '../../../utils/fehlzeiten';
import { abwesend, type Auslastung } from './auslastung';
import { chipFarbe } from './farben';
import { KEINE_BADGE_LISTE, type TafelBadge as BadgeWert } from './hinweise';
import { SLOTS, SLOT_BUCHSTABE, SLOT_KURZ } from './schichtZeiten';
import { MEILENSTEIN } from './serienMuster';
import type { Spur } from './spuren';
import { BAENDER, SLOT_BADGE, type TafelDaten, type ZellAktionen } from './tafelTypen';
import TafelBadge from './TafelBadge';

const STATUS_TEXT: Record<EinsatzOut['status'], string> = {
  geplant: 'geplant', bestaetigt: 'bestaetigt', abgesagt: 'abgesagt',
};

interface ChipProps {
  spur: Spur;
  daten: TafelDaten;
  last: Auslastung['status'];
  aktionen: ZellAktionen;
  /** Hinweise des Einsatzes — im Chip (Woche, 2 Wochen) eine zweite Zeile. */
  badges?: BadgeWert[];
}

export function Fehlzeit({ spur, datum, horizont }: { spur: Spur; datum: string; horizont: TafelDaten['horizont'] }) {
  const abw = spur.zeile?.abwesenheiten.find((a) => a.von_datum <= datum && datum <= a.bis_datum);
  if (spur.typ !== 'mitarbeiter' || !spur.zeile || !abwesend(spur.zeile, datum) || !abw) return null;
  const stil = fehlzeitStyleFuer(abw.typ);
  return (
    <span
      className={`inline-flex max-w-full items-center rounded border ${horizont === 'quartal' ? 'px-0' : 'px-1'} text-[11px] font-bold leading-4 ${stil.badgeClass}`}
      title={abw.typ_label}
    >
      <span className="truncate">{BAENDER[horizont] ? stil.kuerzel : `${stil.kuerzel} ${stil.kurzLabel}`}</span>
    </span>
  );
}

export default function Chip({ einsatz: e, spur, daten, last, aktionen, badges = KEINE_BADGE_LISTE }: ChipProps & { einsatz: EinsatzOut }) {
  const name = e.auftrag_name ?? 'Ohne Auftrag';
  const bestaetigt = e.status === 'bestaetigt';
  const farbe = chipFarbe(daten.farbmodus, e, spur.zeile!, last);
  // Spec §5: ab dem Monat ist der Einsatz ein Schicht-Band — der Name steht im Tooltip.
  const band = BAENDER[daten.horizont];
  const abgesagt = e.status === 'abgesagt' ? 'opacity-60' : '';
  return (
    <button
      type="button"
      draggable
      data-chip
      data-slot={e.slot}
      data-testid={`planer-einsatz-${e.id}`}
      onClick={() => aktionen.einsatzKlick(e)}
      onDragStart={(ev) => aktionen.einsatzDragStart(e, spur.id, ev)}
      title={`${name} · ${SLOT_KURZ[e.slot]} · ${STATUS_TEXT[e.status]}${e.notiz ? ` · ${e.notiz}` : ''}`}
      aria-label={`Einsatz ${name}, ${SLOT_KURZ[e.slot]}, ${STATUS_TEXT[e.status]}`}
      className={band
        ? `h-full w-full min-w-0 shrink rounded-sm border-l-[5px] hover:brightness-95 ${farbe} ${abgesagt}`
        // Zwei Zeilen statt Ellipse: „Baustelle Nord“ und „Baustelle Süd“ bleiben unterscheidbar.
        : `flex w-full flex-col gap-px rounded-sm border-l-[3px] px-1 py-px text-left text-[11px] leading-4 text-ink hover:brightness-95 ${farbe} ${abgesagt}`}
    >
      {!band && (
        <>
          <span className="flex w-full items-start gap-1">
            <span
              className={`${SLOT_BADGE} mt-px ${bestaetigt ? 'border-success-600 bg-success-600 text-white' : 'border-ink-border bg-surface text-ink'}`}
              aria-hidden="true"
            >
              {SLOT_BUCHSTABE[e.slot]}
            </span>
            {e.notiz?.startsWith(MEILENSTEIN) && (
              <Flag className="mt-px h-3 w-3 shrink-0 text-primary-ink" aria-hidden="true" />
            )}
            <span className={daten.horizont === 'woche' ? 'min-w-0 break-words' : 'truncate'}>{name}</span>
          </span>
          {badges.length > 0 && (
            <span className="flex flex-wrap gap-1">
              {badges.map((b) => <TafelBadge key={b.typ} badge={b} mitText />)}
            </span>
          )}
        </>
      )}
    </button>
  );
}

/** Monat und Quartal (Spec §5): bis zu vier Schicht-Bänder an fester Höhe — früh oben, nacht unten. */
export function MonatBaender({ spur, datum, geist, daten, last, aktionen }: ChipProps & {
  datum: string;
  geist: { slot: Slot } | null;
}) {
  const posten = spur.zeile?.einsaetze.filter((e) => e.datum === datum) ?? [];
  return (
    <div className="flex w-full flex-col gap-px">
      {SLOTS.map((slot) => {
        const imSlot = posten.filter((e) => e.slot === slot);
        if (imSlot.length) {
          // Doppelbelegung im selben Slot: die Bänder teilen sich die Breite.
          return (
            <div key={slot} className={`h-[7px] w-full ${imSlot.length > 1 ? 'flex gap-px' : ''}`}>
              {imSlot.map((e) => <Chip key={e.id} einsatz={e} spur={spur} daten={daten} last={last} aktionen={aktionen} />)}
            </div>
          );
        }
        if (geist?.slot === slot) {
          return (
            <span
              key={slot}
              className="h-[7px] w-full rounded-sm border border-dashed border-primary-600 bg-surface"
              data-testid={`planer-geist-${spur.id}-${datum}`}
            />
          );
        }
        return <span key={slot} className="h-[7px] w-full" aria-hidden="true" />;
      })}
    </div>
  );
}

export function KolonneChips({ spur, datum, eng, klick }: {
  spur: Spur; datum: string; eng: boolean; klick: (e: EinsatzOut) => void;
}) {
  const posten = spur.mitglieder.flatMap((m) => m.einsaetze
    .filter((e) => e.datum === datum).map((e) => ({ e, initial: m.name.charAt(0) })));
  return (
    <>
      {posten.slice(0, 3).map(({ e, initial }) => (
        <button
          key={`${initial}-${e.id}`}
          type="button"
          // Der Chip ist kein Zell-Klick — sonst toggelt der Kolonnen-Haken mit.
          data-chip
          onClick={() => klick(e)}
          title={`${SLOT_KURZ[e.slot]} · ${e.auftrag_name ?? 'Ohne Auftrag'}`}
          aria-label={`Einsatz ${e.auftrag_name ?? 'ohne Auftrag'}, ${SLOT_KURZ[e.slot]}`}
          className="flex w-full items-center gap-1 rounded-sm border-l-[3px] border-ink-border bg-surface-sunken px-1 text-left leading-[18px]"
        >
          <span className={`${SLOT_BADGE} border-ink-border bg-surface text-ink`} aria-hidden="true">{initial}</span>
          <span className="truncate text-[11px] text-ink-muted">{SLOT_BUCHSTABE[e.slot]}</span>
        </button>
      ))}
      {posten.length > 3 && !eng && (
        <span className="text-[11px] leading-4 text-ink-muted">+{posten.length - 3} weitere</span>
      )}
    </>
  );
}
