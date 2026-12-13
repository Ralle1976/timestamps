import React from 'react';
import { Button } from '../common';
import { useI18n } from '../../i18n';
import type { ApplicationType } from '../../types';

const COUNTER_TYPES: ApplicationType[] = ['urlaub', 'fza', 'sonderurlaub', 'unbezahlt'];

interface AntragCounterProposalBoxProps {
  typ: ApplicationType;
  von: string;
  bis: string;
  grund: string;
  typLabels: Record<string, string>;
  isProcessing: boolean;
  onChangeTyp: (value: ApplicationType) => void;
  onChangeVon: (value: string) => void;
  onChangeBis: (value: string) => void;
  onChangeGrund: (value: string) => void;
  onSubmit: () => void;
  onCancel: () => void;
}

export const AntragCounterProposalBox: React.FC<AntragCounterProposalBoxProps> = ({
  typ,
  von,
  bis,
  grund,
  typLabels,
  isProcessing,
  onChangeTyp,
  onChangeVon,
  onChangeBis,
  onChangeGrund,
  onSubmit,
  onCancel,
}) => {
  const { t } = useI18n();

  return (
    <div className="mt-3 space-y-2.5 rounded-lg border border-ink-border bg-surface-canvas p-3">
      <p className="text-xs font-semibold text-ink">{t('antraege.counter.proposeTitle')}</p>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('antraege.counter.newType')}</span>
          <select
            value={typ}
            onChange={(e) => onChangeTyp(e.target.value as ApplicationType)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm text-ink"
          >
            {COUNTER_TYPES.map((ct) => (
              <option key={ct} value={ct}>
                {typLabels[ct] ?? ct}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('antraege.counter.newFrom')}</span>
          <input
            type="date"
            value={von}
            onChange={(e) => onChangeVon(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('antraege.counter.newTo')}</span>
          <input
            type="date"
            value={bis}
            min={von || undefined}
            onChange={(e) => onChangeBis(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
          />
        </label>
      </div>
      <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
        <span>{t('antraege.counter.reasonLabel')}</span>
        <textarea
          value={grund}
          onChange={(e) => onChangeGrund(e.target.value)}
          rows={2}
          minLength={5}
          className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="primary"
          size="sm"
          isLoading={isProcessing}
          disabled={grund.trim().length < 5}
          onClick={onSubmit}
        >
          {t('antraege.counter.submitProposal')}
        </Button>
        <Button variant="ghost" size="sm" onClick={onCancel}>
          {t('common.cancel')}
        </Button>
      </div>
    </div>
  );
};
