/**
 * Badge eines Tafel-Hinweises (Planer 2.0, Slice 2): Symbol-Quadrat plus
 * Icon — nie nur Farbe. Mit Text im Chip, ohne Text in den Bändern
 * (Monat/Quartal); dort trägt das aria-label den ausgeschriebenen Grund.
 */
import { CalendarClock, Route, ShieldAlert } from 'lucide-react';
import { BADGE_META, type BadgeTyp, type TafelBadge as BadgeWert } from './hinweise';
import { SLOT_BADGE } from './tafelTypen';

const ICON: Record<BadgeTyp, typeof ShieldAlert> = {
  qualifikation: ShieldAlert, wegezeit: Route, horizont: CalendarClock,
};

interface Props {
  badge: BadgeWert;
  /** false in den Bändern (Monat/Quartal): nur Icon und Symbol, Label im aria-label. */
  mitText: boolean;
}

export default function TafelBadge({ badge, mitText }: Props) {
  const meta = BADGE_META[badge.typ];
  const Icon = ICON[badge.typ];
  // Nur zwei Badge-Farben: hart blockiert (rot), weich weist darauf hin (gelbgrün).
  const farbe = badge.hart ? 'text-danger-600' : 'text-plan-under';
  const testid = `planer-badge-${badge.typ}`;
  if (!mitText) {
    return (
      <span
        className={`inline-flex items-center gap-0.5 ${farbe}`}
        role="img"
        aria-label={badge.text}
        title={badge.text}
        data-testid={testid}
      >
        <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span className={`${SLOT_BADGE} border-current`} aria-hidden="true">{meta.symbol}</span>
      </span>
    );
  }
  return (
    <span
      className={`inline-flex max-w-full flex-wrap content-start items-center gap-0.5 ${farbe}`}
      title={badge.text}
      data-testid={testid}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span className={`${SLOT_BADGE} border-current`} aria-hidden="true">{meta.symbol}</span>
      {/* Der Wochen-Chip ist nur 68 px breit: Icon und Symbol nehmen 30 px, der Text geht in
          voller Breite darunter und bricht so an Wortgrenzen statt mitten im Wort. */}
      <span className="min-w-0 break-words">{meta.label}</span>
    </span>
  );
}