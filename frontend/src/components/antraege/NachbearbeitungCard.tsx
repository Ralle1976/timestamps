import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Clock, FileEdit, XCircle } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { useI18n } from '../../i18n';
import {
  createNachbearbeitung,
  getErrorMessage,
  getMyNachbearbeitungen,
  type NachbearbeitungAntragDto,
  type NachbearbeitungEditKind,
} from '../../services';
import { useAuth } from '../../hooks';
import { formatZeitDiff } from '../../utils/formatZeitDiff';

const EDIT_KIND_LABELS: Record<NachbearbeitungEditKind, string> = {
  CLOCK_OUT: 'Feierabend / Ausstempeln korrigieren',
  CLOCK_IN: 'Arbeitsbeginn / Einstempeln korrigieren',
  MISSING_BREAK: 'Pause nachtragen / korrigieren',
  WORKED_THROUGH_OVERRIDE: 'Durchgearbeitet melden (BAG-Begründung)',
};

export const NachbearbeitungCard: React.FC = () => {
  const { user, canStampTime } = useAuth();
  const { t, translateErrorCode } = useI18n();
  const [items, setItems] = useState<NachbearbeitungAntragDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [workDate, setWorkDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [editKind, setEditKind] = useState<NachbearbeitungEditKind>('CLOCK_OUT');
  const [oldStart, setOldStart] = useState('07:00');
  const [oldEnd, setOldEnd] = useState('16:00');
  const [newStart, setNewStart] = useState('07:00');
  const [newEnd, setNewEnd] = useState('17:15');
  const [newBreakMin, setNewBreakMin] = useState('30');
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await getMyNachbearbeitungen();
      setItems(list);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (user?.rolle === 'admin' || user?.rolle === 'pruefer_readonly' || !canStampTime) {
    return null;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (reason.trim().length < 5) {
      toast.error('Bitte Begründung mit mindestens 5 Zeichen eingeben.');
      return;
    }
    setSubmitting(true);
    try {
      await createNachbearbeitung({
        work_date: workDate,
        edit_kind: editKind,
        before_json: { start: oldStart, end: oldEnd },
        after_json: {
          start: newStart,
          end: newEnd,
          break_min: Number(newBreakMin || 0),
        },
        reason: reason.trim(),
      });
      toast.success(t('m4.status.PENDING_APPROVAL'));
      setReason('');
      await load();
    } catch (err: unknown) {
      toast.error(translateErrorCode('', getErrorMessage(err)));
    } finally {
      setSubmitting(false);
    }
  };

  const renderBadge = (status: NachbearbeitungAntragDto['status']) => {
    if (status === 'APPROVED') {
      return (
        <span className="inline-flex items-center gap-1 rounded border border-success-600/40 bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-900">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          {t('m4.status.APPROVED')}
        </span>
      );
    }
    if (status === 'REJECTED') {
      return (
        <span className="inline-flex items-center gap-1 rounded border border-danger-600/40 bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-900">
          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
          {t('m4.status.REJECTED')}
        </span>
      );
    }
    return (
      <span
        data-testid="nachbearbeitung-pending-badge"
        className="inline-flex items-center gap-1 rounded border border-warning-600/40 bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-900"
      >
        <Clock className="h-3.5 w-3.5" aria-hidden="true" />
        {t('m4.status.PENDING_APPROVAL')}
      </span>
    );
  };

  return (
    <Card data-testid="m4-nachbearbeitung-card">
      <CardHeader>
        <div className="flex items-center gap-2">
          <FileEdit className="h-5 w-5 text-primary-600" aria-hidden="true" />
          <CardTitle>{t('m4.title')}</CardTitle>
        </div>
        <p className="mt-1 text-xs text-ink-muted">{t('m4.subtitle')}</p>
      </CardHeader>
      <CardContent className="space-y-6">
        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
            <span>{t('m4.workDate')}</span>
            <input
              type="date"
              required
              value={workDate}
              onChange={(e) => setWorkDate(e.target.value)}
              className="min-h-[44px] rounded border border-ink-border bg-surface px-3 text-sm tabular-nums text-ink"
            />
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
            <span>{t('m4.editKind')}</span>
            <select
              value={editKind}
              onChange={(e) => setEditKind(e.target.value as NachbearbeitungEditKind)}
              className="min-h-[44px] rounded border border-ink-border bg-surface px-3 text-sm text-ink"
            >
              {(Object.keys(EDIT_KIND_LABELS) as NachbearbeitungEditKind[]).map((k) => (
                <option key={k} value={k}>
                  {t(`m4.kinds.${k}`) !== `m4.kinds.${k}` ? t(`m4.kinds.${k}`) : EDIT_KIND_LABELS[k]}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
            <span>{t('m4.oldStart')} / {t('m4.oldEnd')}</span>
            <div className="flex items-center gap-2">
              <input
                type="time"
                value={oldStart}
                onChange={(e) => setOldStart(e.target.value)}
                className="min-h-[44px] flex-1 rounded border border-ink-border bg-surface px-2 text-sm tabular-nums text-ink"
              />
              <span className="text-ink-muted">–</span>
              <input
                type="time"
                value={oldEnd}
                onChange={(e) => setOldEnd(e.target.value)}
                className="min-h-[44px] flex-1 rounded border border-ink-border bg-surface px-2 text-sm tabular-nums text-ink"
              />
            </div>
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
            <span>{t('m4.newStart')} / {t('m4.newEnd')}</span>
            <div className="flex items-center gap-2">
              <input
                type="time"
                value={newStart}
                onChange={(e) => setNewStart(e.target.value)}
                className="min-h-[44px] flex-1 rounded border border-ink-border bg-surface px-2 text-sm tabular-nums text-ink"
              />
              <span className="text-ink-muted">–</span>
              <input
                type="time"
                value={newEnd}
                onChange={(e) => setNewEnd(e.target.value)}
                className="min-h-[44px] flex-1 rounded border border-ink-border bg-surface px-2 text-sm tabular-nums text-ink"
              />
            </div>
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
            <span>{t('m4.newBreakMin')}</span>
            <input
              type="number"
              min="0"
              max="240"
              value={newBreakMin}
              onChange={(e) => setNewBreakMin(e.target.value)}
              className="min-h-[44px] rounded border border-ink-border bg-surface px-3 text-sm tabular-nums text-ink"
            />
          </label>

          <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted sm:col-span-2">
            <span>{t('m4.reasonLabel')}</span>
            <textarea
              rows={2}
              required
              minLength={5}
              placeholder={t('m4.reasonPlaceholder')}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full rounded border border-ink-border bg-surface p-2.5 text-sm text-ink"
            />
          </label>

          <div className="sm:col-span-2">
            <Button type="submit" isLoading={submitting}>
              {t('m4.submit')}
            </Button>
          </div>
        </form>

        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-ink">{t('m4.listTitle')}</h3>
          <ErrorBanner message={error} />
          {loading ? (
            <Spinner size="sm" />
          ) : items.length === 0 ? (
            <p className="text-xs text-ink-muted">{t('common.noData')}</p>
          ) : (
            <ul className="space-y-2">
              {items.map((item) => (
                <li
                  key={item.id}
                  className="rounded-lg border border-ink-border bg-surface-canvas p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold tabular-nums text-ink">
                      {item.work_date} · {EDIT_KIND_LABELS[item.edit_kind] ?? item.edit_kind}
                    </span>
                    {renderBadge(item.status)}
                  </div>
                  <p className="mt-1 text-xs text-ink-muted">
                    <span className="font-semibold text-ink">{t('audit.oldVal')}:</span>{' '}
                    {formatZeitDiff(item.before_json)} →{' '}
                    <span className="font-semibold text-ink">{t('audit.newVal')}:</span>{' '}
                    {formatZeitDiff(item.after_json)}
                  </p>
                  <p className="mt-1 text-ink">{item.reason}</p>
                  {item.decision_reason && (
                    <p className="mt-1 text-ink-muted">
                      <strong>Entscheidung:</strong> {item.decision_reason}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </CardContent>
    </Card>
  );
};
