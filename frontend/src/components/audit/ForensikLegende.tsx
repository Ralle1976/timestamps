/**
 * Lese-Hilfen unter der Zeitachse: die Zahlen in Prüfersprache und die Erklärung,
 * welche Form welches Gewicht hat und ab welchen Schwellen das Backend anschlägt.
 */
import { ChevronRight } from 'lucide-react';
import { cn } from '../../utils';
import type { ForensikAntwort, ForensikEreignis } from '../../services';
import {
  ANOMALIE_TEXT,
  GRAD_FORM,
  SCHWELLEN_LABEL,
  TYP_LABEL,
  fundGrad,
  fundLabel,
  type ForensikGrad,
} from './forensikUtils';

const FORM_NAME: Record<ForensikGrad, string> = { hoch: 'Achteck', mittel: 'Dreieck', niedrig: 'Kreis' };
const GEWICHTE: ForensikGrad[] = ['hoch', 'mittel', 'niedrig'];

export function ForensikZusammenfassung({ daten }: { daten: ForensikAntwort }) {
  const typen = Object.entries(daten.anzahl_nach_typ).map(
    ([typ, anzahl]) => `${TYP_LABEL[typ as ForensikEreignis['typ']] ?? typ} ${anzahl}`
  );
  const funde = Object.entries(daten.anzahl_nach_anomalie).map(([code, anzahl]) => ({
    grad: fundGrad(code),
    label: fundLabel(code),
    anzahl,
  }));

  return (
    <div className="space-y-2 text-sm text-ink">
      <p>
        <span className="font-semibold">{`Diese Liste enthält ${daten.gesamt} ${daten.gesamt === 1 ? 'Ereignis' : 'Ereignisse'}`}</span>
        {typen.length > 0 && ` – ${typen.join(' · ')}`}
      </p>
      {funde.length > 0 && (
        <ul className="flex flex-wrap gap-x-4 gap-y-1" aria-label="Auffälligkeiten nach Art">
          {funde.map((fund) => {
            const form = GRAD_FORM[fund.grad];
            const FormIcon = form.icon;
            return (
              <li key={fund.label} className="flex items-center gap-1.5">
                <FormIcon
                  className={cn('h-4 w-4 shrink-0', form.iconKlasse)}
                  aria-hidden="true"
                />
                {`${fund.label} ${fund.anzahl}`}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

export function ForensikLegende({ schwellen }: { schwellen: Record<string, number> }) {
  return (
    <details className="group rounded-lg border border-ink-border bg-surface-canvas px-4 py-1 text-sm">
      <summary className="flex min-h-[44px] cursor-pointer list-none items-center gap-1.5 text-sm font-medium text-primary-ink hover:text-primary-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1C1B18]">
        <ChevronRight
          className="h-4 w-4 transition-transform duration-150 group-open:rotate-90"
          aria-hidden="true"
        />
        Anomalie-Marker und Schwellenwerte
      </summary>

      <div className="space-y-5 border-t border-ink-border pb-4 pt-3">
        <section>
          <h4 className="font-semibold text-ink">Die Form zeigt, wie schwer ein Fund wiegt</h4>
          <ul className="mt-2 grid gap-2 sm:grid-cols-3">
            {GEWICHTE.map((grad) => {
              const form = GRAD_FORM[grad];
              const FormIcon = form.icon;
              return (
                <li
                  key={grad}
                  className={cn('flex items-center gap-3 rounded-md border px-3 py-2', form.flaeche)}
                >
                  <FormIcon
                    className={cn('h-4 w-4 shrink-0', form.iconKlasse)}
                    aria-hidden="true"
                  />
                  <span className="text-ink">{`${FORM_NAME[grad]} – Schweregrad ${grad}`}</span>
                </li>
              );
            })}
          </ul>
        </section>

        <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
          {Object.entries(ANOMALIE_TEXT).map(([code, { label, grad, erklaerung }]) => {
            const form = GRAD_FORM[grad];
            const FormIcon = form.icon;
            return (
              <div key={code} className="flex items-start gap-2.5">
                <FormIcon
                  className={cn('mt-0.5 h-4 w-4 shrink-0', form.iconKlasse)}
                  aria-hidden="true"
                />
                <div>
                  <dt className="font-medium text-ink">{label}</dt>
                  <dd className="text-ink-muted">{erklaerung}</dd>
                </div>
              </div>
            );
          })}
        </dl>

        <section>
          <h4 className="font-semibold text-ink">Schwellenwerte dieses Mandanten</h4>
          <dl className="mt-2 grid gap-x-8 sm:grid-cols-2">
            {Object.entries(schwellen).map(([key, wert]) => (
              <div
                key={key}
                className="flex justify-between gap-4 border-b border-ink-border py-1.5"
              >
                <dt className="text-ink-muted">{SCHWELLEN_LABEL[key] ?? key}</dt>
                <dd className="font-medium tabular-nums text-ink">{wert}</dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
    </details>
  );
}
