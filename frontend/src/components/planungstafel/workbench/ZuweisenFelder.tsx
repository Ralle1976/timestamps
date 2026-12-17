/**
 * Felder der Bedienleiste im Zuweisungs-Modus (Planer 2.0): Auftrag,
 * gewählte Ressourcen, Zeitraum mit Wochentag-Schaltern und Schicht.
 */
import type { ComponentType } from 'react';
import { X } from 'lucide-react';
import type { AuftragDockOut, Slot } from '../../../services/planungstafelService';
import { Input, Select } from '../../common';
import { ISO_WOCHENTAG_KURZ } from './kalenderRaster';
import { SLOTS, SLOT_KURZ } from './schichtZeiten';
import { SPUR_ICON, type Spur } from './spuren';
import { ALLE_WOCHENTAGE, type ZuweisenState } from './zuweisung';
import type { AktionsLeisteAktionen } from './AktionsLeiste';

export const FELD = 'text-[11px] font-semibold uppercase tracking-wide text-ink-muted';
const TOGGLE = 'min-h-[44px] w-10 text-xs font-semibold';
const MAX_CHIPS = 6;

export function SlotFeld({ slot, setzen }: { slot: Slot; setzen(s: Slot): void }) {
  return (
    <label className="flex flex-col gap-0.5">
      <span className={FELD}>Schicht</span>
      <Select value={slot} onChange={(e) => setzen(e.target.value as Slot)} className="w-40">
        {SLOTS.map((s) => <option key={s} value={s}>{SLOT_KURZ[s]}</option>)}
      </Select>
    </label>
  );
}

export default function ZuweisenFelder({
  state, spuren, auftraege, aktionen, zeitraum,
}: {
  state: ZuweisenState;
  spuren: Spur[];
  auftraege: Pick<AuftragDockOut, 'id' | 'nummer' | 'name'>[];
  aktionen: AktionsLeisteAktionen;
  /** Erster und letzter Tag der Tafel — weiter außen gibt es keine Zellen. */
  zeitraum: { von: string; bis: string };
}) {
  const gewaehlt = spuren.filter((s) => state.zellen.some((z) => z.startsWith(`${s.id}|`)));
  return (
    <div className="flex flex-wrap items-end gap-x-4 gap-y-2 px-3 py-2">
      <label className="flex w-full flex-col gap-0.5 sm:w-56 sm:flex-none">
        <span className={FELD}>Auftrag</span>
        <Select
          value={state.auftragId ?? ''}
          onChange={(e) => aktionen.auftrag(e.target.value || null)}
          data-testid="planer-auftrag-waehlen"
        >
          <option value="">Auftrag wählen …</option>
          {auftraege.map((a) => (
            <option key={a.id} value={a.id}>{a.nummer ? `${a.nummer} · ` : ''}{a.name}</option>
          ))}
        </Select>
      </label>

      <div className="flex min-w-[200px] max-w-full flex-1 flex-col gap-0.5 sm:flex-none">
        <span className={FELD}>
          Ressourcen
          {gewaehlt.length === 0 && (
            <span className="ml-2 font-normal normal-case tracking-normal">Zellen anmalen oder Haken setzen</span>
          )}
        </span>
        <div className="flex min-h-[44px] flex-wrap items-center gap-1.5">
          {gewaehlt.slice(0, MAX_CHIPS).map((s) => {
            const Icon: ComponentType<{ className?: string }> = SPUR_ICON[s.typ];
            return (
              <span
                key={s.id}
                className="inline-flex items-center gap-1 rounded-full border border-ink-border bg-surface-sunken py-0.5 pl-2 pr-0.5 text-xs text-ink"
              >
                <Icon className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                <span className="max-w-[140px] truncate">{s.name}</span>
                <button
                  type="button"
                  onClick={() => aktionen.spurRaus(s.id)}
                  aria-label={`${s.name} aus der Auswahl nehmen`}
                  className="flex h-6 w-6 items-center justify-center rounded-full text-ink-muted hover:bg-ink-border/40 hover:text-ink"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </span>
            );
          })}
          {gewaehlt.length > MAX_CHIPS && (
            <span className="text-xs text-ink-muted" title={gewaehlt.slice(MAX_CHIPS).map((s) => s.name).join(', ')}>
              + {gewaehlt.length - MAX_CHIPS} weitere
            </span>
          )}
        </div>
      </div>

      <div className="flex items-end gap-2">
        {(['von', 'bis'] as const).map((seite) => (
          <label key={seite} className="flex flex-col gap-0.5">
            <span className={FELD}>{seite === 'von' ? 'Von' : 'Bis'}</span>
            <Input
              type="date"
              min={zeitraum.von}
              max={zeitraum.bis}
              value={state[seite]}
              onChange={(e) => {
                if (e.target.value) {
                  aktionen.bereich(seite === 'von' ? e.target.value : state.von, seite === 'bis' ? e.target.value : state.bis);
                }
              }}
              data-testid={`planer-${seite}`}
              className="w-[136px]"
            />
          </label>
        ))}
      </div>
      <div className="flex flex-col gap-0.5">
        <span className={FELD}>Tage</span>
        <div role="group" aria-label="Wochentage" className="flex overflow-hidden rounded-md border border-ink-strong">
          {ALLE_WOCHENTAGE.map((tag) => {
            const an = state.wochentage.includes(tag);
            return (
              <button
                key={tag}
                type="button"
                aria-pressed={an}
                onClick={() => aktionen.wochentag(tag)}
                data-testid={`planer-wochentag-${tag}`}
                className={`${TOGGLE} border-r border-ink-border last:border-r-0 ${an ? 'bg-primary-600 text-primary-contrast' : 'bg-surface text-ink hover:bg-surface-sunken'}`}
              >
                {ISO_WOCHENTAG_KURZ[tag]}
              </button>
            );
          })}
        </div>
      </div>
      <SlotFeld slot={state.slot} setzen={aktionen.slot} />
    </div>
  );
}
