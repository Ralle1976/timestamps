import React, { useCallback, useEffect, useState } from 'react';
import { Calendar, Filter, History, RefreshCw, User } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { useI18n } from '../../i18n';
import {
  getAuditChangeHistory,
  getErrorMessage,
  type AuditChangeHistoryItemDto,
} from '../../services';

export interface AuditChangeHistoryPanelProps {
  entityType?: string;
  entityId?: string;
  title?: string;
}

const ACTION_LABELS: Record<string, string> = {
  SCHEDULE_RATE_SLICE: 'Stichtag-Satz geplant',
  UPDATE_VERSION: 'Regel-Version aktualisiert',
  RESOLVED_REAL_BREAK: 'Echte Pause nachgetragen',
  OVERRIDDEN_WORKED_THROUGH: 'Durchgearbeitet bestätigt',
  APPROVE_NACHBEARBEITUNG: 'Nachbearbeitung genehmigt',
  REJECT_NACHBEARBEITUNG: 'Nachbearbeitung abgelehnt',
};

const ENTITY_LABELS: Record<string, string> = {
  tarif_rate: 'Tarifsatz',
  leistung_rate: 'Leistungssatz',
  qualifikation_rate: 'Qualifikationssatz',
  time_model: 'Zeitmodell',
  correction: 'Auto-Pause-Klärung',
  clock_event_correction: 'Nachbearbeitung',
};

const FIELD_VALUE_LABELS: Record<string, string> = {
  hourly_rate_eur: 'Stundensatz (€/h)',
  valid_from: 'Gültig ab',
  label: 'Bezeichnung',
  version: 'Version',
  effective_from: 'Gültig ab',
  state: 'Status',
  break_min: 'Pause (Min.)',
  effective_order_min: 'Auftragszeit (Min.)',
  auto_break_min: 'Auto-Pause (Min.)',
  start: 'Beginn',
  end: 'Ende',
};

function renderReadableFields(val: Record<string, unknown> | null): React.ReactNode {
  if (!val || Object.keys(val).length === 0) return '—';
  return (
    <div className="mt-1 flex flex-wrap gap-1.5">
      {Object.entries(val).map(([k, v]) => (
        <span
          key={k}
          className="inline-flex flex-wrap items-center gap-1 rounded border border-ink-border/60 bg-surface px-1.5 py-0.5 text-[11px] text-ink"
        >
          <span className="font-medium text-ink-muted">{FIELD_VALUE_LABELS[k] ?? k}:</span>
          <span className="break-words tabular-nums">
            {typeof v === 'object' && v !== null ? 'Regelwerk aktualisiert' : String(v ?? '—')}
          </span>
        </span>
      ))}
    </div>
  );
}

export const AuditChangeHistoryPanel: React.FC<AuditChangeHistoryPanelProps> = ({
  entityType: initialEntityType = '',
  entityId,
  title,
}) => {
  const { t } = useI18n();
  const [items, setItems] = useState<AuditChangeHistoryItemDto[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [entityTypeFilter, setEntityTypeFilter] = useState(initialEntityType);
  const [feldFilter, setFeldFilter] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getAuditChangeHistory({
        entity_type: entityTypeFilter.trim() || undefined,
        entity_id: entityId || undefined,
        feld: feldFilter.trim() || undefined,
        limit: 50,
      });
      setItems(res.items || []);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [entityId, entityTypeFilter, feldFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <Card className="min-w-0 max-w-full overflow-hidden">
      <CardHeader>
        <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <History className="h-5 w-5 shrink-0 text-primary-600" aria-hidden="true" />
            <CardTitle className="truncate">{title ?? t('audit.title')}</CardTitle>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => void load()}
            disabled={loading}
          >
            <RefreshCw className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
            {t('common.refresh')}
          </Button>
        </div>
      </CardHeader>
      <CardContent className="min-w-0 space-y-4">
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          {!initialEntityType && (
            <label className="flex min-w-0 flex-col gap-1 text-xs font-medium text-ink-muted">
              <span className="flex items-center gap-1">
                <Filter className="h-3 w-3" aria-hidden="true" /> Objekt-Typ
              </span>
              <input
                type="text"
                value={entityTypeFilter}
                onChange={(e) => setEntityTypeFilter(e.target.value)}
                placeholder="z.B. zeitmodell, tarif_rate"
                className="min-h-[40px] w-full rounded border border-ink-border bg-surface px-2.5 py-1.5 text-xs text-ink"
              />
            </label>
          )}
          <label className="flex min-w-0 flex-col gap-1 text-xs font-medium text-ink-muted">
            <span>Feld-Filter</span>
            <input
              type="text"
              value={feldFilter}
              onChange={(e) => setFeldFilter(e.target.value)}
              placeholder="z.B. hourly_rate_eur"
              className="min-h-[40px] w-full rounded border border-ink-border bg-surface px-2.5 py-1.5 text-xs text-ink"
            />
          </label>
          <div className="flex items-end">
            <Button type="button" variant="secondary" size="sm" onClick={() => void load()}>
              Filtern
            </Button>
          </div>
        </div>

        <ErrorBanner message={error} />

        {loading && items.length === 0 ? (
          <Spinner size="sm" />
        ) : items.length === 0 ? (
          <p className="rounded border border-ink-border bg-surface-canvas p-3 text-xs text-ink-muted">
            {t('common.noData')}
          </p>
        ) : (
          <ol className="min-w-0 max-w-full space-y-2.5" data-testid="audit-change-history-list">
            {items.map((item) => (
              <li
                key={item.id}
                className="min-w-0 max-w-full overflow-hidden rounded-lg border border-ink-border bg-surface p-3 text-xs"
              >
                <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
                  <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                    <span className="font-semibold text-ink">{ACTION_LABELS[item.action] ?? item.action}</span>
                    <span className="rounded bg-surface-sunken px-1.5 py-0.5 text-[11px] font-medium text-ink-muted">
                      {ENTITY_LABELS[item.entity_type] ?? item.entity_type}
                    </span>
                    {item.valid_from_date && (
                      <span className="inline-flex items-center gap-1 rounded border border-primary-600/30 bg-primary-50 px-1.5 py-0.5 text-[11px] font-medium tabular-nums text-primary-700">
                        <Calendar className="h-3 w-3" aria-hidden="true" />
                        {t('audit.validFrom')}: {item.valid_from_date}
                      </span>
                    )}
                  </div>
                  <div className="flex min-w-0 flex-wrap items-center gap-2 text-[11px] tabular-nums text-ink-muted">
                    <span className="inline-flex items-center gap-1">
                      <User className="h-3 w-3" aria-hidden="true" />
                      {t(`roles.${item.actor_role}`) !== `roles.${item.actor_role}` ? t(`roles.${item.actor_role}`) : item.actor_role}
                    </span>
                    <span>{new Date(item.changed_at_utc).toLocaleString()}</span>
                  </div>
                </div>

                <div className="mt-2 grid min-w-0 gap-1.5 sm:grid-cols-2">
                  <div className="min-w-0 rounded bg-red-50/70 p-2 text-red-900">
                    <span className="font-semibold">{t('audit.oldVal')}:</span>
                    {renderReadableFields(item.before_json)}
                  </div>
                  <div className="min-w-0 rounded bg-emerald-50/70 p-2 text-emerald-900">
                    <span className="font-semibold">{t('audit.newVal')}:</span>
                    {renderReadableFields(item.after_json)}
                  </div>
                </div>

                {item.changed_fields.length > 0 && (
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {item.changed_fields.map((f) => (
                      <span
                        key={f}
                        className="rounded border border-ink-border bg-surface-canvas px-1.5 py-0.5 text-[10px] text-ink-muted"
                      >
                        {FIELD_VALUE_LABELS[f] ?? f}
                      </span>
                    ))}
                  </div>
                )}

                <p className="mt-1.5 break-words text-ink-muted">
                  <strong className="font-medium text-ink">{t('common.reason')}:</strong>{' '}
                  {item.reason}
                </p>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
};
