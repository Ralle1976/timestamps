/**
 * Auslastungs-Balken (Planer 2.0): Plan gegen Soll mit Status in Farbe,
 * Zahl und Symbol — nie Farbe allein.
 */
import { AlertTriangle, Minus } from 'lucide-react';
import { AUSLASTUNG_LABEL, stundenText, type Auslastung } from './auslastung';
import { LAST_BAR, LAST_TEXT } from './farben';

interface Props extends Auslastung {
  /**
   * tag = Balken + "8 h" + Symbol (Tageszelle), kompakt = Balken + "24/40"
   * (Spur-Kopf, KW-Spalte), zahl = nur "24" + Symbol (Monatskopf), balken =
   * nur der Balken, den Status nennt der Tooltip (Quartalsspalte).
   */
  form?: 'tag' | 'kompakt' | 'zahl' | 'balken';
  label: string;
  className?: string;
}

export default function AuslastungsBalken({
  form = 'kompakt', plan, soll, status, label, className = '',
}: Props) {
  const pct = soll > 0 ? Math.min(100, Math.round((plan / soll) * 100)) : plan > 0 ? 100 : 0;
  const titel = `${label}: ${stundenText(plan)} von ${stundenText(soll)} h geplant — ${AUSLASTUNG_LABEL[status]}`;
  const symbol = status === 'ueberbucht' ? <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
    : status === 'unterbucht' ? <Minus className="h-3 w-3 shrink-0" aria-hidden="true" /> : null;
  const text = form === 'tag' ? `${stundenText(plan)} h`
    : form === 'kompakt' ? `${stundenText(plan)}/${stundenText(soll)}` : stundenText(plan);

  return (
    <div
      className={`${form === 'tag' ? 'flex items-center gap-1' : 'w-full'} ${className}`}
      title={titel}
      aria-label={titel}
      role="img"
    >
      {form !== 'zahl' && (
        <div className={`overflow-hidden rounded-full bg-ink-border/40 ${form === 'tag' ? 'h-1.5 flex-1' : 'h-1.5 w-full'}`} aria-hidden="true">
          <div className={`h-full ${LAST_BAR[status]}`} style={{ width: `${pct}%` }} />
        </div>
      )}
      {form !== 'balken' && (
        <div className={`flex items-center gap-1 text-[11px] leading-4 tabular-nums ${LAST_TEXT[status]} ${form === 'kompakt' ? 'mt-0.5' : ''}`}>
          <span className="truncate">{text}</span>
          {symbol}
        </div>
      )}
    </div>
  );
}
