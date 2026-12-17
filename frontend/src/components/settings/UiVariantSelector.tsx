/**
 * UiVariantSelector — optical surface variants of the tenant design (form, density, contrast).
 *
 * Brushed Graphite is the opt-in 5th variant. It always renders on a dark base,
 * so the hint says what Hell/Dunkel does there.
 */
import React from 'react';
import { Check } from 'lucide-react';
import { UI_VARIANT_LIST } from '../../theme';
import type { ColorMode } from '../../theme';
import type { UiVariantKey } from '../../types';

interface UiVariantSelectorProps {
  value: UiVariantKey;
  colorMode: ColorMode;
  onSelect: (variantKey: UiVariantKey) => void;
}

export const UiVariantSelector: React.FC<UiVariantSelectorProps> = ({
  value,
  colorMode,
  onSelect,
}) => {
  const graphiteSelected = value === 'brushed_graphite';

  return (
    <div className="space-y-2.5" data-testid="ui-variant-selector">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-semibold text-ink">
          Optische Oberflächen-Variante (Form, Dichte &amp; Kontrast)
        </p>
        <span className="text-xs text-ink-muted">
          {graphiteSelected
            ? `Bleibt dunkel — Hell/Dunkel wechselt nur die Tiefe (aktuell: ${
                colorMode === 'dark' ? 'Graphit' : 'Satin'
              })`
            : 'Frei mit jedem Farbschema & Hell/Dunkel kombinierbar'}
        </span>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {UI_VARIANT_LIST.map((variantMeta) => {
          const activeVar = value === variantMeta.key;
          return (
            <button
              key={variantMeta.key}
              type="button"
              data-testid={`ui-variant-${variantMeta.key}`}
              aria-pressed={activeVar}
              onClick={() => onSelect(variantMeta.key)}
              className={`flex min-h-[84px] w-full flex-col justify-between gap-2 rounded-lg p-3.5 text-left transition-colors duration-150 ${
                activeVar
                  ? 'border-2 border-primary-600 bg-primary-50'
                  : 'border border-ink-border bg-surface hover:border-ink-strong'
              }`}
            >
              <div className="flex w-full flex-wrap items-center justify-between gap-x-2 gap-y-1">
                <span className="text-sm font-semibold text-ink">{variantMeta.label}</span>
                <span className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded border border-ink-border bg-surface-sunken px-2 py-0.5 text-[11px] font-medium text-ink">
                  {activeVar && <Check className="h-3 w-3 text-primary-700" aria-hidden="true" />}
                  {variantMeta.badge}
                </span>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">{variantMeta.description}</p>
              <div className="flex items-center gap-2 text-[11px] font-medium text-ink-muted">
                <span className="rounded border border-ink-border bg-surface-canvas px-1.5 py-0.5">
                  Ecken: {variantMeta.radiusLabel}
                </span>
                <span className="rounded border border-ink-border bg-surface-canvas px-1.5 py-0.5">
                  Dichte: {variantMeta.densityLabel}
                </span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
