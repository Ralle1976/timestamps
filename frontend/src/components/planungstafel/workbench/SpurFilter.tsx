/**
 * Spur-Filter (Planer 2.0): welche Ressourcen die Tafel zeigt — alle in
 * einer Tafel oder ein Typ. Radiogroup, per Tastatur erreichbar.
 */
import { SPUR_FILTER, SPUR_ICON, type SpurFilter as SpurFilterWert } from './spuren';
import { radioTasten } from './radioTasten';

const IDS = SPUR_FILTER.map((s) => s.id);

export default function SpurFilter({
  filter, onFilter,
}: {
  filter: SpurFilterWert;
  onFilter: (f: SpurFilterWert) => void;
}) {
  const tasten = radioTasten(IDS, filter, onFilter);
  return (
    <div
      role="radiogroup"
      aria-label="Ressourcentyp"
      data-testid="planer-ressourcentyp"
      onKeyDown={tasten.onKeyDown}
      className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
    >
      {SPUR_FILTER.map(({ id, label }) => {
        const Icon = id === 'alle' ? null : SPUR_ICON[id];
        return (
          <button
            key={id}
            type="button"
            role="radio"
            aria-checked={filter === id}
            data-testid={`planer-ressourcentyp-${id}`}
            data-radio={id}
            tabIndex={tasten.tabIndex(id)}
            aria-label={label}
            title={label}
            onClick={() => onFilter(id)}
            className={
              filter === id
                ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-2.5 py-1.5 text-xs font-semibold text-primary-contrast'
                : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-2.5 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
            }
          >
            {Icon && <Icon className="h-3.5 w-3.5" aria-hidden="true" />}
            {/* Auf dem Handy tragen die Icons — fünf Worteraten laufen sonst über den Rand. */}
            <span className={Icon ? 'hidden sm:inline' : undefined}>{label}</span>
          </button>
        );
      })}
    </div>
  );
}
