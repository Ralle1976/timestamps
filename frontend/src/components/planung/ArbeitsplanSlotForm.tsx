import React from 'react';
import { Button } from '../common';
import { useI18n } from '../../i18n';
import type {
  ArbeitsplanAuftragOption,
  ArbeitsplanMitarbeiterOption,
} from './ArbeitsplanZuweisungPanel';

export type ArbeitsplanSlotStatus = 'entwurf' | 'freigegeben' | 'abgesagt';

interface ArbeitsplanSlotFormProps {
  perspektive: 'mitarbeiter' | 'auftrag';
  slotTitel: string;
  slotDatum: string;
  slotStatus: ArbeitsplanSlotStatus;
  startZeit: string;
  endeZeit: string;
  slotAuftragId: string;
  multiMitarbeiterIds: Set<string>;
  mitarbeiter: ArbeitsplanMitarbeiterOption[];
  auftraege: ArbeitsplanAuftragOption[];
  grund: string;
  force: boolean;
  saving: boolean;
  canSubmit: boolean;
  onChangeSlotTitel: (v: string) => void;
  onChangeSlotDatum: (v: string) => void;
  onChangeSlotStatus: (v: ArbeitsplanSlotStatus) => void;
  onChangeStartZeit: (v: string) => void;
  onChangeEndeZeit: (v: string) => void;
  onChangeSlotAuftragId: (v: string) => void;
  onToggleMitarbeiter: (id: string) => void;
  onChangeGrund: (v: string) => void;
  onChangeForce: (v: boolean) => void;
  onSubmit: (e: React.FormEvent) => void;
}

export const ArbeitsplanSlotForm: React.FC<ArbeitsplanSlotFormProps> = ({
  perspektive,
  slotTitel,
  slotDatum,
  slotStatus,
  startZeit,
  endeZeit,
  slotAuftragId,
  multiMitarbeiterIds,
  mitarbeiter,
  auftraege,
  grund,
  force,
  saving,
  canSubmit,
  onChangeSlotTitel,
  onChangeSlotDatum,
  onChangeSlotStatus,
  onChangeStartZeit,
  onChangeEndeZeit,
  onChangeSlotAuftragId,
  onToggleMitarbeiter,
  onChangeGrund,
  onChangeForce,
  onSubmit,
}) => {
  const { t } = useI18n();

  return (
    <form onSubmit={onSubmit} className="space-y-3 rounded-lg border border-ink-border bg-surface-canvas p-3.5">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted sm:col-span-2">
          <span>{t('arbeitsplaene.slotTitle')}</span>
          <input
            type="text"
            required
            value={slotTitel}
            onChange={(e) => onChangeSlotTitel(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink"
          />
        </label>

        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('common.date')}</span>
          <input
            type="date"
            required
            value={slotDatum}
            onChange={(e) => onChangeSlotDatum(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 text-sm tabular-nums text-ink"
          />
        </label>

        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('arbeitsplaene.statusLabel')}</span>
          <select
            value={slotStatus}
            onChange={(e) => onChangeSlotStatus(e.target.value as ArbeitsplanSlotStatus)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink"
          >
            <option value="entwurf">Entwurf</option>
            <option value="freigegeben">Freigegeben</option>
            <option value="abgesagt">Abgesagt</option>
          </select>
        </label>

        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('arbeitsplaene.startLabel')}</span>
          <input
            type="time"
            required
            value={startZeit}
            onChange={(e) => onChangeStartZeit(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 text-sm tabular-nums text-ink"
          />
        </label>

        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('arbeitsplaene.endLabel')}</span>
          <input
            type="time"
            required
            value={endeZeit}
            onChange={(e) => onChangeEndeZeit(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 text-sm tabular-nums text-ink"
          />
        </label>
      </div>

      {perspektive === 'mitarbeiter' ? (
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('arbeitsplaene.orderLabel')}</span>
          <select
            value={slotAuftragId}
            onChange={(e) => onChangeSlotAuftragId(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink"
          >
            <option value="">— kein Auftrag —</option>
            {auftraege.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-ink-muted">{t('arbeitsplaene.employeesMulti')}</p>
          <div className="grid max-h-40 grid-cols-1 gap-1.5 overflow-y-auto rounded-md border border-ink-border bg-surface p-2 sm:grid-cols-2">
            {mitarbeiter.map((m) => (
              <label
                key={m.id}
                className="flex min-h-[44px] cursor-pointer items-center gap-2 rounded px-2 text-xs text-ink hover:bg-surface-canvas"
              >
                <input
                  type="checkbox"
                  checked={multiMitarbeiterIds.has(m.id)}
                  onChange={() => onToggleMitarbeiter(m.id)}
                  className="h-4 w-4 rounded border-ink-strong"
                />
                <span className="truncate">{m.name}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
        <span>{t('arbeitsplaene.reasonLabel')}</span>
        <input
          type="text"
          value={grund}
          onChange={(e) => onChangeGrund(e.target.value)}
          placeholder="z. B. Kolonne Süd eingeteilt"
          className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink"
        />
      </label>

      <label className="flex min-h-[44px] cursor-pointer items-start gap-2 rounded-md border border-ink-border bg-surface px-3 py-2 text-xs text-ink">
        <input
          type="checkbox"
          data-testid="arbeitsplan-force-toggle"
          checked={force}
          onChange={(e) => onChangeForce(e.target.checked)}
          className="mt-0.5 h-4 w-4 rounded border-ink-strong"
        />
        <span>
          <strong className="block">{t('arbeitsplaene.forceLabel')}</strong>
          <span className="text-ink-muted">{t('arbeitsplaene.forceHint')}</span>
        </span>
      </label>

      <Button type="submit" variant="primary" isLoading={saving} disabled={!canSubmit}>
        {perspektive === 'mitarbeiter'
          ? t('arbeitsplaene.saveEmployeePlan')
          : t('arbeitsplaene.saveOrderPlan')}
      </Button>
    </form>
  );
};
