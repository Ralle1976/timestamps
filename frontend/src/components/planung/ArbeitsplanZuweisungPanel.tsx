/**
 * ArbeitsplanZuweisungPanel (Wave 3C §12.4 Bidirektionale Arbeitspläne)
 * Perspektive 1: Mitarbeiter-Ansicht (PUT /arbeitsplaene/mitarbeiter/{id})
 * Perspektive 2: Auftrags-Ansicht (PUT /arbeitsplaene/auftraege/{auftrag_id} mit Mehrfachauswahl)
 * Inklusive Konflikt-Hinweis, Force-Option & REST-Sync-Status.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Briefcase, CheckCircle2, RefreshCw, Users } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, InlineAlert, Spinner } from '../common';
import { ArbeitsplanSlotForm, type ArbeitsplanSlotStatus } from './ArbeitsplanSlotForm';
import { useI18n } from '../../i18n';
import {
  getAuftragArbeitsplan,
  getErrorMessage,
  getMitarbeiterArbeitsplan,
  syncArbeitsplaene,
  upsertAuftragArbeitsplan,
  upsertMitarbeiterArbeitsplan,
  type AuftragArbeitsplanResponse,
  type MitarbeiterArbeitsplanResponse,
} from '../../services';

export interface ArbeitsplanMitarbeiterOption {
  id: string;
  name: string;
}

export interface ArbeitsplanAuftragOption {
  id: string;
  name: string;
}

interface ArbeitsplanZuweisungPanelProps {
  vonDatum: string;
  bisDatum: string;
  mitarbeiter: ArbeitsplanMitarbeiterOption[];
  auftraege: ArbeitsplanAuftragOption[];
  onChanged?: () => void;
}

type Perspektive = 'mitarbeiter' | 'auftrag';

function toIsoUtc(dateStr: string, timeStr: string): string {
  return `${dateStr}T${timeStr}:00Z`;
}

function parseKonflikteFromError(err: unknown): string[] {
  const detail = (
    err as { response?: { status?: number; data?: { detail?: { konflikte?: Array<{ meldung?: string; text?: string; typ?: string }> } } } }
  )?.response?.data?.detail;
  if (!detail || !Array.isArray(detail.konflikte)) return [];
  return detail.konflikte.map((k) => k.meldung ?? k.text ?? k.typ ?? 'Konflikt');
}

export const ArbeitsplanZuweisungPanel: React.FC<ArbeitsplanZuweisungPanelProps> = ({
  vonDatum,
  bisDatum,
  mitarbeiter,
  auftraege,
  onChanged,
}) => {
  const { t } = useI18n();
  const [perspektive, setPerspektive] = useState<Perspektive>('mitarbeiter');

  const [selectedMitarbeiterId, setSelectedMitarbeiterId] = useState<string>(mitarbeiter[0]?.id ?? '');
  const [selectedAuftragId, setSelectedAuftragId] = useState<string>(auftraege[0]?.id ?? '');
  const [multiMitarbeiterIds, setMultiMitarbeiterIds] = useState<Set<string>>(new Set());

  const [maPlan, setMaPlan] = useState<MitarbeiterArbeitsplanResponse | null>(null);
  const [auftragPlan, setAuftragPlan] = useState<AuftragArbeitsplanResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [konflikte, setKonflikte] = useState<string[]>([]);

  const [slotDatum, setSlotDatum] = useState(vonDatum);
  const [startZeit, setStartZeit] = useState('07:00');
  const [endeZeit, setEndeZeit] = useState('15:30');
  const [slotTitel, setSlotTitel] = useState('Baustelleneinsatz');
  const [slotAuftragId, setSlotAuftragId] = useState<string>(auftraege[0]?.id ?? '');
  const [slotStatus, setSlotStatus] = useState<ArbeitsplanSlotStatus>('freigegeben');
  const [grund, setGrund] = useState('');
  const [force, setForce] = useState(false);
  const [syncStatusText, setSyncStatusText] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedMitarbeiterId && mitarbeiter[0]?.id) setSelectedMitarbeiterId(mitarbeiter[0].id);
  }, [mitarbeiter, selectedMitarbeiterId]);

  useEffect(() => {
    if (!selectedAuftragId && auftraege[0]?.id) setSelectedAuftragId(auftraege[0].id);
    if (!slotAuftragId && auftraege[0]?.id) setSlotAuftragId(auftraege[0].id);
  }, [auftraege, selectedAuftragId, slotAuftragId]);

  const loadPlan = useCallback(async () => {
    setError(null);
    if (perspektive === 'mitarbeiter') {
      if (!selectedMitarbeiterId) {
        setMaPlan(null);
        return;
      }
      setLoading(true);
      try {
        const res = await getMitarbeiterArbeitsplan(selectedMitarbeiterId, vonDatum, bisDatum);
        if (!res || typeof res !== 'object' || !Array.isArray(res.plan_eintraege)) {
          setMaPlan(null);
          setError('Antwort des Servers zum Mitarbeiter-Arbeitsplan ist unvollständig.');
        } else {
          setMaPlan(res);
        }
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setLoading(false);
      }
    } else {
      if (!selectedAuftragId) {
        setAuftragPlan(null);
        return;
      }
      setLoading(true);
      try {
        const res = await getAuftragArbeitsplan(selectedAuftragId, vonDatum, bisDatum);
        if (!res || typeof res !== 'object' || !Array.isArray(res.zugewiesene_mitarbeiter)) {
          setAuftragPlan(null);
          setMultiMitarbeiterIds(new Set());
          setError('Antwort des Servers zum Auftrags-Arbeitsplan ist unvollständig.');
        } else {
          setAuftragPlan(res);
          setMultiMitarbeiterIds(new Set(res.zugewiesene_mitarbeiter.map((m) => m.mitarbeiter_id)));
        }
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setLoading(false);
      }
    }
  }, [perspektive, selectedMitarbeiterId, selectedAuftragId, vonDatum, bisDatum]);

  useEffect(() => {
    void loadPlan();
  }, [loadPlan]);

  const toggleMitarbeiter = (id: string) => {
    setMultiMitarbeiterIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setKonflikte([]);
    if (!slotDatum || !slotTitel.trim()) return;
    setSaving(true);
    try {
      if (perspektive === 'mitarbeiter') {
        if (!selectedMitarbeiterId) return;
        const res = await upsertMitarbeiterArbeitsplan(selectedMitarbeiterId, {
          eintraege: [
            {
              titel: slotTitel.trim(),
              start: toIsoUtc(slotDatum, startZeit),
              ende: toIsoUtc(slotDatum, endeZeit),
              auftrag_id: slotAuftragId || null,
              status: slotStatus,
            },
          ],
          grund: grund.trim() || undefined,
          force,
        });
        if (Array.isArray(res?.konflikte) && res.konflikte.length > 0) {
          setKonflikte(res.konflikte.map((k) => k.meldung ?? k.text ?? 'Konflikt'));
        }
        toast.success(t('arbeitsplaene.saveEmployeePlan'));
      } else {
        if (!selectedAuftragId || multiMitarbeiterIds.size === 0) return;
        const res = await upsertAuftragArbeitsplan(selectedAuftragId, {
          mitarbeiter_ids: Array.from(multiMitarbeiterIds),
          titel: slotTitel.trim(),
          start: toIsoUtc(slotDatum, startZeit),
          ende: toIsoUtc(slotDatum, endeZeit),
          status: slotStatus,
          grund: grund.trim() || undefined,
          force,
        });
        if (Array.isArray(res?.konflikte) && res.konflikte.length > 0) {
          setKonflikte(res.konflikte.map((k) => k.meldung ?? k.text ?? 'Konflikt'));
        }
        toast.success(t('arbeitsplaene.saveOrderPlan'));
      }
      await loadPlan();
      onChanged?.();
    } catch (err) {
      const parsed = parseKonflikteFromError(err);
      if (parsed.length > 0) {
        setKonflikte(parsed);
      } else {
        setError(getErrorMessage(err));
      }
    } finally {
      setSaving(false);
    }
  };

  const handleSyncCheck = async () => {
    if (!selectedMitarbeiterId) return;
    setSaving(true);
    try {
      const res = await syncArbeitsplaene({
        extern_quelle: 'timestamps_ui',
        eintraege: [
          {
            extern_id: `ui-${selectedMitarbeiterId}-${slotDatum}`,
            mitarbeiter_id: selectedMitarbeiterId,
            titel: slotTitel.trim() || 'Sync-Slot',
            start: toIsoUtc(slotDatum, startZeit),
            ende: toIsoUtc(slotDatum, endeZeit),
            auftrag_id: (perspektive === 'auftrag' ? selectedAuftragId : slotAuftragId) || null,
            status: slotStatus,
          },
        ],
      });
      const total = (res?.anzahl?.angelegt ?? 0) + (res?.anzahl?.aktualisiert ?? 0) + (res?.anzahl?.unveraendert ?? 0);
      setSyncStatusText(t('arbeitsplaene.syncOk', { count: total }));
      toast.success(t('arbeitsplaene.syncOk', { count: total }));
      await loadPlan();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4" data-testid="arbeitsplan-zuweisung-panel">
      <Card variant="elevated" className="zr-schichtkante-akzent">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>{t('arbeitsplaene.title')}</CardTitle>
              <p className="mt-0.5 text-xs text-ink-muted">{t('arbeitsplaene.subtitle')}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div
                role="tablist"
                aria-label={t('arbeitsplaene.title')}
                className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={perspektive === 'mitarbeiter'}
                  data-testid="arbeitsplan-tab-mitarbeiter"
                  onClick={() => setPerspektive('mitarbeiter')}
                  className={
                    perspektive === 'mitarbeiter'
                      ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast'
                      : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
                  }
                >
                  <Users className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{t('arbeitsplaene.viewEmployee')}</span>
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={perspektive === 'auftrag'}
                  data-testid="arbeitsplan-tab-auftrag"
                  onClick={() => setPerspektive('auftrag')}
                  className={
                    perspektive === 'auftrag'
                      ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast'
                      : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
                  }
                >
                  <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{t('arbeitsplaene.viewOrder')}</span>
                </button>
              </div>

              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void handleSyncCheck()}
                disabled={saving || !selectedMitarbeiterId}
              >
                <RefreshCw className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
                <span>{t('arbeitsplaene.syncAction')}</span>
              </Button>
            </div>
          </div>
          {syncStatusText && (
            <p className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-success-600">
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t('arbeitsplaene.syncTitle')}: {syncStatusText}</span>
            </p>
          )}
        </CardHeader>

        <CardContent className="space-y-4">
          {error && <InlineAlert variant="danger">{error}</InlineAlert>}
          {konflikte.length > 0 && (
            <InlineAlert variant="warning" title={t('arbeitsplaene.conflictTitle')}>
              <ul className="list-inside list-disc space-y-1 text-xs">
                {konflikte.map((k, idx) => (
                  <li key={`${k}-${idx}`}>{k}</li>
                ))}
              </ul>
            </InlineAlert>
          )}

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            {/* Linke Seite: Aktuelle Ansicht & bestehende Einträge */}
            <div className="space-y-3">
              {perspektive === 'mitarbeiter' ? (
                <label className="block text-xs font-medium text-ink-muted">
                  <span>{t('arbeitsplaene.employeeLabel')}</span>
                  <select
                    data-testid="arbeitsplan-select-mitarbeiter"
                    value={selectedMitarbeiterId}
                    onChange={(e) => setSelectedMitarbeiterId(e.target.value)}
                    className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink"
                  >
                    {mitarbeiter.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </label>
              ) : (
                <label className="block text-xs font-medium text-ink-muted">
                  <span>{t('arbeitsplaene.orderLabel')}</span>
                  <select
                    data-testid="arbeitsplan-select-auftrag"
                    value={selectedAuftragId}
                    onChange={(e) => setSelectedAuftragId(e.target.value)}
                    className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink"
                  >
                    {auftraege.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}

              {loading ? (
                <Spinner size="sm" />
              ) : perspektive === 'mitarbeiter' && maPlan ? (
                <div className="space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-3 text-xs">
                  <div className="flex flex-wrap justify-between gap-2 font-semibold tabular-nums text-ink">
                    <span>{t('arbeitsplaene.targetHours')}: {maPlan.gesamt_soll_stunden ?? 0} h</span>
                    <span>{t('arbeitsplaene.plannedHours')}: {maPlan.gesamt_geplant_stunden ?? 0} h</span>
                  </div>
                  {(Array.isArray(maPlan.plan_eintraege) ? maPlan.plan_eintraege : []).length === 0 ? (
                    <EmptyState
                      title="Keine Planeinträge im Zeitraum"
                      description="Legen Sie rechts einen neuen Einsatzslot für diesen Mitarbeiter an."
                    />
                  ) : (
                    <ul className="space-y-1.5">
                      {(Array.isArray(maPlan.plan_eintraege) ? maPlan.plan_eintraege : []).map((slot) => (
                        <li
                          key={slot.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded border border-ink-border bg-surface px-2.5 py-2"
                        >
                          <span className="font-medium text-ink">{slot.titel}</span>
                          <span className="tabular-nums text-ink-muted">
                            {(slot.start ?? '').slice(0, 16).replace('T', ' ')} – {(slot.ende ?? '').slice(11, 16)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ) : perspektive === 'auftrag' && auftragPlan ? (
                <div className="space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-3 text-xs">
                  <div className="flex flex-wrap justify-between gap-2 font-semibold tabular-nums text-ink">
                    <span>{auftragPlan.name ?? ''}</span>
                    <span>{t('arbeitsplaene.plannedHours')}: {auftragPlan.gesamt_geplant_stunden ?? 0} h</span>
                  </div>
                  {(Array.isArray(auftragPlan.zugewiesene_mitarbeiter) ? auftragPlan.zugewiesene_mitarbeiter : []).length === 0 ? (
                    <EmptyState
                      title="Noch keine Mitarbeiter zugewiesen"
                      description="Wählen Sie rechts die einzuplanenden Mitarbeiter per Mehrfachauswahl."
                    />
                  ) : (
                    <ul className="space-y-1.5">
                      {(Array.isArray(auftragPlan.zugewiesene_mitarbeiter) ? auftragPlan.zugewiesene_mitarbeiter : []).map((m) => (
                        <li
                          key={m.mitarbeiter_id}
                          className="flex items-center justify-between rounded border border-ink-border bg-surface px-2.5 py-2"
                        >
                          <span className="font-medium text-ink">{m.name}</span>
                          <span className="tabular-nums text-ink-muted">{m.geplante_stunden} h</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ) : null}
            </div>

            {/* Rechte Seite: Zuweisung / Upsert */}
            <ArbeitsplanSlotForm
              perspektive={perspektive}
              slotTitel={slotTitel}
              slotDatum={slotDatum}
              slotStatus={slotStatus}
              startZeit={startZeit}
              endeZeit={endeZeit}
              slotAuftragId={slotAuftragId}
              multiMitarbeiterIds={multiMitarbeiterIds}
              mitarbeiter={mitarbeiter}
              auftraege={auftraege}
              grund={grund}
              force={force}
              saving={saving}
              canSubmit={
                !saving &&
                (perspektive === 'mitarbeiter'
                  ? Boolean(selectedMitarbeiterId)
                  : Boolean(selectedAuftragId) && multiMitarbeiterIds.size > 0)
              }
              onChangeSlotTitel={setSlotTitel}
              onChangeSlotDatum={setSlotDatum}
              onChangeSlotStatus={setSlotStatus}
              onChangeStartZeit={setStartZeit}
              onChangeEndeZeit={setEndeZeit}
              onChangeSlotAuftragId={setSlotAuftragId}
              onToggleMitarbeiter={toggleMitarbeiter}
              onChangeGrund={setGrund}
              onChangeForce={setForce}
              onSubmit={handleSave}
            />
          </div>
        </CardContent>
      </Card>
    </div>
  );
};
