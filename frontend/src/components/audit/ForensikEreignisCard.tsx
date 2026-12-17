/**
 * Ein Ereignis der Forensik-Zeitachse als reine Ansicht: was passiert ist,
 * wer beteiligt war, wann es erfasst wurde - und was daran auffällt.
 * Kennung und Rohwerte stehen in den Details, nicht im Blickfang.
 */
import { ChevronRight, Clock } from 'lucide-react';
import { cn } from '../../utils';
import { formatDate, formatDateTime } from '../../utils';
import type { ForensikAnomalie, ForensikEreignis } from '../../services';
import {
  GRAD_FORM,
  GRAD_FOLGE,
  TYP_LABEL,
  fundLabel,
  hoechsterGrad,
  kartenRahmen,
} from './forensikUtils';

export interface ForensikEreignisCardProps {
  ereignis: ForensikEreignis;
}

/** Der schwerste Fund zuerst: Er bleibt beim Überfliegen der Liste als erster hängen. */
function nachGewicht(funde: ForensikAnomalie[]): ForensikAnomalie[] {
  return [...funde].sort((a, b) => GRAD_FOLGE[a.grad] - GRAD_FOLGE[b.grad]);
}

export function ForensikEreignisCard({ ereignis }: ForensikEreignisCardProps) {
  const funde = nachGewicht(ereignis.anomalien);
  const grad = hoechsterGrad(ereignis.anomalien);

  return (
    <article
      data-testid={`forensik-ereignis-${ereignis.id}`}
      className={cn('rounded-lg border bg-surface p-4', kartenRahmen(grad))}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
            {TYP_LABEL[ereignis.typ] ?? ereignis.typ}
          </p>
          <h5 className="mt-0.5 text-base font-semibold text-ink">{ereignis.titel}</h5>
        </div>
        <p className="flex shrink-0 items-center gap-1.5 text-sm text-ink-muted">
          <Clock className="h-4 w-4" aria-hidden="true" />
          {`Erfasst ${formatDateTime(ereignis.zeitpunkt)} Uhr`}
        </p>
      </div>

      <dl className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm">
        {ereignis.mitarbeiter_name && (
          <div className="flex gap-1.5">
            <dt className="text-ink-muted">Mitarbeiter:</dt>
            <dd className="font-medium text-ink">{ereignis.mitarbeiter_name}</dd>
          </div>
        )}
        {ereignis.akteur_name && (
          <div className="flex gap-1.5">
            <dt className="text-ink-muted">Durchgeführt von:</dt>
            <dd className="font-medium text-ink">{ereignis.akteur_name}</dd>
          </div>
        )}
        {ereignis.wirksam_ab && (
          <div className="flex gap-1.5">
            <dt className="text-ink-muted">Wirksam ab:</dt>
            <dd className="font-medium text-ink">{formatDate(ereignis.wirksam_ab)}</dd>
          </div>
        )}
      </dl>

      {funde.length > 0 && (
        <ul className="mt-3 space-y-2" aria-label="Auffälligkeiten">
          {funde.map((fund, index) => {
            const form = GRAD_FORM[fund.grad];
            const FormIcon = form.icon;
            return (
              <li
                key={`${fund.code}-${index}`}
                className={cn('flex items-start gap-3 rounded-md border px-3 py-2', form.flaeche)}
              >
                <FormIcon className={cn('mt-0.5 h-4 w-4 shrink-0', form.iconKlasse)} aria-hidden="true" />
                <div className="min-w-0">
                  <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-ink">
                    {fundLabel(fund.code)}
                    <span
                      className={cn(
                        'rounded border px-1.5 py-0.5 text-xs font-medium',
                        form.badge
                      )}
                    >
                      {`Schweregrad ${fund.grad}`}
                    </span>
                  </p>
                  {fund.text && <p className="mt-0.5 break-words text-sm text-ink">{fund.text}</p>}
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <details className="group mt-3 text-sm">
        <summary className="flex min-h-[44px] cursor-pointer list-none items-center gap-1.5 text-sm font-medium text-primary-700 hover:text-primary-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1C1B18]">
          <ChevronRight
            className="h-4 w-4 transition-transform duration-150 group-open:rotate-90"
            aria-hidden="true"
          />
          Details und Kennung
        </summary>
        <dl className="mt-2 grid gap-x-6 gap-y-2 border-t border-ink-border pt-3 text-xs sm:grid-cols-2">
          <div>
            <dt className="text-ink-muted">Kennung</dt>
            <dd className="break-all text-ink">{ereignis.id}</dd>
          </div>
          {Object.entries(ereignis.details).map(([name, wert]) => (
            <div key={name}>
              <dt className="text-ink-muted">{name}</dt>
              <dd className="break-words text-ink">{wert}</dd>
            </div>
          ))}
        </dl>
      </details>
    </article>
  );
}
