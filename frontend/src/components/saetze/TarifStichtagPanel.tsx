import React, { useCallback, useEffect, useState } from 'react';
import { CalendarClock, CheckCircle2, Coins, History } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, InlineAlert, Spinner } from '../common';
import { useI18n } from '../../i18n';
import {
  createTarifSlice,
  getErrorMessage,
  getTarifSlices,
  type TarifRateSliceDto,
} from '../../services';
import type { Qualifikation } from '../../types';

export interface TarifStichtagPanelProps {
  qualifikationen: Qualifikation[];
}

export const TarifStichtagPanel: React.FC<TarifStichtagPanelProps> = ({ qualifikationen }) => {
  const { t } = useI18n();
  const [current, setCurrent] = useState<TarifRateSliceDto[]>([]);
  const [scheduled, setScheduled] = useState<TarifRateSliceDto[]>([]);
  const [historical, setHistorical] = useState<TarifRateSliceDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [entityType, setEntityType] = useState<'tarif_rate' | 'leistung_rate' | 'qualifikation_rate'>('tarif_rate');
  const [selectedQualId, setSelectedQualId] = useState<string>(qualifikationen[0]?.id ?? '');
  const [code, setCode] = useState<string>(qualifikationen[0]?.name?.slice(0, 12).toUpperCase().replace(/\s+/g, '_') || 'MEISTER');
  const [label, setLabel] = useState<string>(qualifikationen[0]?.name ?? 'Meister-Stundensatz');
  const [rateEur, setRateEur] = useState<string>('56.00');
  const [validFrom, setValidFrom] = useState<string>('2027-01-01');
  const [reason, setReason] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getTarifSlices();
      setCurrent(res.current || []);
      setScheduled(res.scheduled || []);
      setHistorical(res.historical || []);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleQualSelect = (id: string) => {
    setSelectedQualId(id);
    const match = qualifikationen.find((q) => q.id === id);
    if (match) {
      setCode((match.name || 'TARIF').slice(0, 12).toUpperCase().replace(/\s+/g, '_'));
      setLabel(match.name || 'Tarifsatz');
      setEntityType('qualifikation_rate');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetId = selectedQualId || '00000000-0000-0000-0000-000000000001';
    if (reason.trim().length < 5) {
      toast.error('Bitte Begründung mit mindestens 5 Zeichen eingeben.');
      return;
    }
    setSubmitting(true);
    try {
      await createTarifSlice({
        entity_type: entityType,
        entity_id: targetId,
        code: code.trim(),
        label: label.trim(),
        hourly_rate_eur: rateEur.replace(',', '.'),
        valid_from: validFrom,
        reason: reason.trim(),
      });
      toast.success(`Stichtag-Satz ab ${validFrom} geplant`);
      setReason('');
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const renderGroup = (
    items: TarifRateSliceDto[],
    badgeLabel: string,
    badgeClass: string,
    Icon: React.ComponentType<{ className?: string }>
  ) => (
    <div className="space-y-2">
      <h3 className="flex items-center gap-1.5 text-xs font-semibold text-ink-muted">
        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
        <span>{badgeLabel}</span>
        <span className="tabular-nums">({items.length})</span>
      </h3>
      {items.length === 0 ? (
        <p className="rounded border border-ink-border bg-surface-canvas px-3 py-2 text-xs text-ink-muted">
          {t('common.noData')}
        </p>
      ) : (
        <div className="grid gap-2 sm:grid-cols-2">
          {items.map((item) => (
            <div
              key={item.id}
              className="rounded-lg border border-ink-border bg-surface p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-ink">
                  {item.label} <span className="font-mono text-ink-muted">({item.code})</span>
                </span>
                <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium tabular-nums ${badgeClass}`}>
                  <Icon className="h-3 w-3" aria-hidden="true" />
                  {badgeLabel}
                </span>
              </div>
              <div className="mt-2 flex items-baseline justify-between gap-2">
                <span className="text-lg font-bold tabular-nums text-ink">
                  {item.hourly_rate_eur} €/h
                </span>
                <span className="tabular-nums text-ink-muted">
                  {t('audit.validFrom')}: {item.valid_from}
                  {item.valid_to ? ` – ${item.valid_to}` : ''}
                </span>
              </div>
              <p className="mt-1 text-ink-muted">{item.reason}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );

  return (
    <div className="space-y-6" data-testid="tarif-stichtag-panel">
      <InlineAlert variant="info">{t('saetze.gobdHistoryNotice')}</InlineAlert>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Coins className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <CardTitle>{t('audit.scheduleRate')}</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
              <span>Qualifikation / Tarif-Bezug</span>
              <select
                value={selectedQualId}
                onChange={(e) => handleQualSelect(e.target.value)}
                className="min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 text-sm text-ink"
              >
                <option value="">Freier Tarif- / Leistungssatz</option>
                {qualifikationen.map((q) => (
                  <option key={q.id} value={q.id}>
                    {q.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
              <span>Kürzel</span>
              <input
                type="text"
                required
                value={code}
                onChange={(e) => setCode(e.target.value)}
                className="min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 text-sm text-ink"
              />
            </label>

            <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
              <span>Bezeichnung</span>
              <input
                type="text"
                required
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                className="min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 text-sm text-ink"
              />
            </label>

            <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
              <span>Stundensatz (€/h)</span>
              <input
                type="number"
                step="0.01"
                min="1"
                required
                value={rateEur}
                onChange={(e) => setRateEur(e.target.value)}
                className="min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
              />
            </label>

            <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
              <span>{t('audit.validFrom')}</span>
              <input
                type="date"
                required
                value={validFrom}
                onChange={(e) => setValidFrom(e.target.value)}
                className="min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
              />
            </label>

            <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted sm:col-span-3">
              <span>{t('common.reason')} (mind. 5 Zeichen)</span>
              <input
                type="text"
                required
                minLength={5}
                placeholder="z.B. Tarifvertrag Bauhauptgewerbe Anpassung ab 01.01.2027"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 text-sm text-ink"
              />
            </label>

            <div className="sm:col-span-3">
              <Button type="submit" isLoading={submitting}>
                {t('audit.scheduleRate')}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <ErrorBanner message={error} />
      {loading ? (
        <Spinner size="sm" />
      ) : (
        <div className="space-y-5">
          {renderGroup(
            current,
            t('audit.current'),
            'border-success-600/40 bg-success-50 text-success-600',
            CheckCircle2
          )}
          {renderGroup(
            scheduled,
            t('audit.scheduled'),
            'border-primary-600/40 bg-primary-50 text-primary-ink',
            CalendarClock
          )}
          {renderGroup(
            historical,
            t('audit.historical'),
            'border-ink-border bg-surface-sunken text-ink-muted',
            History
          )}
        </div>
      )}
    </div>
  );
};
