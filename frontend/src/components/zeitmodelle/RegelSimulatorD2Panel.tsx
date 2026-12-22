import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  Lock,
  ShieldAlert,
  SlidersHorizontal,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, Spinner } from '../common';
import { useAuth } from '../../hooks';
import { useI18n } from '../../i18n';
import {
  getErrorMessage,
  getRuleTemplates,
  saveZeitmodellVersion,
  simulateRules,
  type RuleConflictDetail,
  type RuleSnapshotDraft,
  type RuleTemplateDto,
  type SimulateRulesResponse,
} from '../../services';
import type { Zeitmodell } from '../../types';

const TEMPLATE_LABELS: Record<string, string> = {
  FULLTIME_40H: 'Vollzeit Büro/Bau (40h)',
  CRAFT_MON_THU_85_FRI_60: 'Handwerk Vollzeit (Mo–Do 8,5h · Fr 6h · 40h)',
  PARTTIME_20H: 'Teilzeit (20h)',
  FLEXTIME_AMPEL: 'Gleitzeit mit Ampel (40h)',
  SHIFT_CYCLE_3: '3-Schichtbetrieb (40h)',
  MINIJOB_2026_603: 'Minijob (603 €-Grenze · 10h)',
  APPRENTICE_U18_JARBSCHG: 'Azubi unter 18 J. (JArbSchG · 40h)',
};

const TIME_MODEL_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'STANDARD_WEEKLY', label: 'Feste Wochenarbeitszeit' },
  { value: 'SHORT_FRIDAY', label: 'Handwerk (kurzer Freitag)' },
  { value: 'CUSTOM_WORKDAYS', label: 'Individuelle Arbeitstage' },
  { value: 'MONTHLY_HOURS', label: 'Monatssollzeit' },
  { value: 'ANNUAL_HOURS', label: 'Jahresarbeitszeit' },
  { value: 'SAISON_BRTV', label: 'Saisonmodell (Bau-Tarif)' },
  { value: 'FLEXTIME_AMPEL', label: 'Gleitzeit-Konto mit Ampel' },
  { value: 'SHIFT_CYCLE', label: 'Schichtzyklus' },
  { value: 'TRUST_BASED', label: 'Vertrauensarbeitszeit' },
];

const EMPLOYMENT_TYPE_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'FULL_TIME', label: 'Vollzeit' },
  { value: 'PART_TIME', label: 'Teilzeit' },
  { value: 'FLEXTIME', label: 'Gleitzeit' },
  { value: 'SHIFT', label: 'Schichtdienst' },
  { value: 'MINIJOB', label: 'Minijob (603 €)' },
  { value: 'SHORT_TERM', label: 'Kurzfristig Beschäftigte' },
  { value: 'WORKING_STUDENT', label: 'Werkstudent' },
  { value: 'APPRENTICE_UNDER_18', label: 'Azubi unter 18 Jahre (JArbSchG)' },
  { value: 'APPRENTICE_18_PLUS', label: 'Azubi ab 18 Jahre' },
  { value: 'SEASONAL_KUG', label: 'Saison-Kurzarbeitergeld' },
  { value: 'TRUST_BASED', label: 'Vertrauensarbeitszeit' },
];

const ROUNDING_LABELS: Record<'NONE' | 'PER_PUNCH' | 'DAILY_NET_SUM', string> = {
  NONE: 'Minutengenau (Standard)',
  PER_PUNCH: 'Je Stempelung runden',
  DAILY_NET_SUM: 'Tagessumme runden',
};

const STAGE_LABELS: Record<string, string> = {
  STAGE_1_RAW_CAPTURE: '1 · Rohstempel',
  STAGE_2_WORK_DATE_SLICES: '2 · Tageszuordnung',
  STAGE_3_KARENZ: '3 · Karenzfenster',
  STAGE_4_ROUNDING: '4 · Rundungsregeln',
  STAGE_5_BREAKS_AND_AUTO_PAUSE: '5 · Pausen & Auto-Pause',
  STAGE_6_TARGET_VS_ACTUAL: '6 · Soll-/Ist-Abgleich',
  STAGE_7_ARBZG_GUARDS: '7 · Arbeitszeitgesetz',
  STAGE_8_SFN_BONUSES: '8 · Zuschläge (SFN)',
  STAGE_9_MONTHLY_WATERFALL: '9 · Monatskonto',
  STAGE_10_EXPORT_LOCK: '10 · Abschluss-Prüfung',
};

const STEP_CODE_LABELS: Record<string, string> = {
  CALENDAR_SLICES: 'Tagesgrenzen & Zeitschnitte',
  KARENZ_EVAL: 'Karenzprüfung am Schichtrand',
  KARENZ_PINNED: 'Karenz verankert',
  ROUNDING_APPLIED: 'Rundung angewendet',
  NO_ROUNDING: 'Minutengenaue Bewertung',
  NO_AUTO_BREAK: 'Reguläre Pause (kein Auto-Abzug)',
  AUTO_BREAK_APPLIED: 'Gesetzliche Auto-Pause abgezogen',
  SHIFT_PLAN: 'Schichtplan-Sollzeit',
  EMPLOYEE_MODEL: 'Mitarbeiter-Zeitmodell',
  HOLIDAY_CHECK: 'Feiertagsprüfung (Einsatzort)',
};

const STATUS_LABELS: Record<string, string> = {
  GREEN: 'Rechtskonform',
  YELLOW: 'Prüfhinweis',
  RED: 'Blockiert',
};

function labelFromDict(val: string | number, dict: Record<string, string>): string {
  const key = String(val);
  return dict[key] ?? key.replace(/_/g, ' ');
}

const DEFAULT_SNAPSHOT: RuleSnapshotDraft = {
  rule_model_id: 'DRAFT',
  rule_snapshot_version: 1,
  effective_from: '2026-01-01',
  time_model_type: 'STANDARD_WEEKLY',
  employment_type: 'FULL_TIME',
  rounding_mode: 'NONE',
  requested_rounding_modes: ['NONE'],
  rounding_interval_min: 1,
  rounding_direction: 'MATHEMATICAL',
  pause_rounding_mode: 'NONE',
  requested_pause_rounding_modes: ['NONE'],
  pause_rounding_interval_min: 1,
  pause_rounding_threshold_min: 0,
  karenz_before_min: 15,
  karenz_after_min: 15,
  karenz_order_policy: 'ORDER_OVERRIDES_KARENZ',
  auto_break_enabled: true,
  auto_break_order_policy: 'STRICT_NO_FALSIFICATION',
  auto_break_override_enabled: true,
  allow_short_break_credit: false,
  deduct_recorded_breaks_from_auto: true,
  weekly_target_min_by_weekday: [480, 480, 480, 480, 480, 0, 0],
  overtime_inclusive_hours: '0.00',
  overtime_inclusive_cap_hours: null,
  overtime_cap_hours: null,
  overtime_cap_behavior: 'NONE',
  hourly_wage_eur: '22.00',
  is_fixed_salary: false,
  acknowledged_risks: [],
  bv_reference_note: '',
};

export interface RegelSimulatorD2PanelProps {
  modelle: Zeitmodell[];
  onVersionSaved?: () => void;
}

export const RegelSimulatorD2Panel: React.FC<RegelSimulatorD2PanelProps> = ({
  modelle,
  onVersionSaved,
}) => {
  const { isAdmin } = useAuth();
  const { t, translateErrorCode } = useI18n();

  const [templates, setTemplates] = useState<RuleTemplateDto[]>([]);
  const [matrixPairsCount, setMatrixPairsCount] = useState<number>(45);
  const [draft, setDraft] = useState<RuleSnapshotDraft>(DEFAULT_SNAPSHOT);
  const [simulateDualRoundingConflict, setSimulateDualRoundingConflict] = useState(false);

  // Sample test punch inputs
  const [workDate, setWorkDate] = useState('2026-03-16');
  const [schedStart, setSchedStart] = useState('07:10');
  const [schedEnd, setSchedEnd] = useState('15:45');
  const [punchIn, setPunchIn] = useState('06:55');
  const [punchOut, setPunchOut] = useState('15:45');
  const [breakStart, setBreakStart] = useState('12:00');
  const [breakEnd, setBreakEnd] = useState('12:30');
  const [orderStart] = useState('');
  const [orderEnd] = useState('');

  const [simResult, setSimResult] = useState<SimulateRulesResponse | null>(null);
  const [conflicts, setConflicts] = useState<RuleConflictDetail[]>([]);
  const [simLoading, setSimLoading] = useState(false);

  const [selectedModellId, setSelectedModellId] = useState<string>(modelle[0]?.id ?? '');
  const [saveReason, setSaveReason] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!selectedModellId && modelle[0]?.id) {
      setSelectedModellId(modelle[0].id);
    }
  }, [modelle, selectedModellId]);

  const runSimulation = useCallback(
    async (snapToTest: RuleSnapshotDraft, forceDualConflict = simulateDualRoundingConflict) => {
      setSimLoading(true);
      setConflicts([]);
      const payloadSnap: RuleSnapshotDraft = {
        ...snapToTest,
        requested_rounding_modes: forceDualConflict
          ? ['PER_PUNCH', 'DAILY_NET_SUM']
          : [snapToTest.rounding_mode],
        requested_pause_rounding_modes: [snapToTest.pause_rounding_mode],
      };
      try {
        const res = await simulateRules({
          snapshot: payloadSnap,
          work_date: workDate,
          sched_start: schedStart,
          sched_end: schedEnd,
          punch_in: punchIn,
          punch_out: punchOut,
          break_start: breakStart || null,
          break_end: breakEnd || null,
          order_start: orderStart || null,
          order_end: orderEnd || null,
          require_policy_acknowledgements: false,
        });
        setSimResult(res);
      } catch (err: unknown) {
        const detail = (err as {
          response?: { status?: number; data?: { detail?: { code?: string; conflicts?: RuleConflictDetail[] } } };
        })?.response?.data?.detail;
        if (detail?.code === 'RULE_CONFLICT' && Array.isArray(detail.conflicts)) {
          setConflicts(detail.conflicts);
          setSimResult(null);
        } else {
          toast.error(getErrorMessage(err));
        }
      } finally {
        setSimLoading(false);
      }
    },
    [
      breakEnd,
      breakStart,
      orderEnd,
      orderStart,
      punchIn,
      punchOut,
      schedEnd,
      schedStart,
      simulateDualRoundingConflict,
      workDate,
    ]
  );

  useEffect(() => {
    let active = true;
    const init = async () => {
      try {
        const res = await getRuleTemplates();
        if (!active) return;
        setTemplates(res.templates || []);
        setMatrixPairsCount(res.matrix_pairs_count || 45);
      } catch {
        // non-blocking
      }
      if (active) {
        void runSimulation(DEFAULT_SNAPSHOT, false);
      }
    };
    void init();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const applyTemplate = (tpl: RuleTemplateDto) => {
    const next: RuleSnapshotDraft = {
      ...draft,
      rule_model_id: tpl.code,
      time_model_type: tpl.time_model_type,
      employment_type: tpl.employment_type,
      weekly_target_min_by_weekday: [...tpl.weekly_target_min_by_weekday],
      rounding_mode: tpl.rounding_mode,
      requested_rounding_modes: [tpl.rounding_mode],
      karenz_before_min: tpl.karenz_before_min,
      karenz_after_min: tpl.karenz_after_min,
      auto_break_enabled: tpl.auto_break_enabled,
      hourly_wage_eur: tpl.hourly_wage_eur,
    };
    setSimulateDualRoundingConflict(false);
    setDraft(next);
    void runSimulation(next, false);
  };

  const toggleRiskAck = (riskKey: string) => {
    setDraft((prev) => {
      const exists = prev.acknowledged_risks.includes(riskKey);
      return {
        ...prev,
        acknowledged_risks: exists
          ? prev.acknowledged_risks.filter((k) => k !== riskKey)
          : [...prev.acknowledged_risks, riskKey],
      };
    });
  };

  const unacknowledgedWarnings = (simResult?.warnings ?? []).filter(
    (w) => !draft.acknowledged_risks.includes(w.risk_key)
  );
  const saveBlocked =
    !isAdmin ||
    !selectedModellId ||
    conflicts.length > 0 ||
    unacknowledgedWarnings.length > 0 ||
    saveReason.trim().length < 5;

  const handleSaveVersion = async () => {
    if (saveBlocked) return;
    setSaving(true);
    try {
      const payloadSnap: RuleSnapshotDraft = {
        ...draft,
        requested_rounding_modes: [draft.rounding_mode],
        requested_pause_rounding_modes: [draft.pause_rounding_mode],
      };
      await saveZeitmodellVersion(selectedModellId, {
        snapshot: payloadSnap,
        effective_from: draft.effective_from,
        reason: saveReason.trim(),
      });
      toast.success(`Regel-Version ab ${draft.effective_from} gespeichert.`);
      setSaveReason('');
      onVersionSaved?.();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: { code?: string; conflicts?: RuleConflictDetail[] } } } })
        ?.response?.data?.detail;
      if (detail?.conflicts) setConflicts(detail.conflicts);
      toast.error(translateErrorCode(detail?.code || '', getErrorMessage(err)));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-12" data-testid="d2-simulator-split">
      {/* Left 55% (7 cols): Templates & Rule Form */}
      <div className="space-y-4 xl:col-span-7">
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="h-5 w-5 text-primary-ink" aria-hidden="true" />
                <CardTitle>{t('d2.templates')} ({templates.length || 7})</CardTitle>
              </div>
              <span className="rounded border border-ink-border bg-surface-canvas px-2 py-0.5 text-xs font-medium tabular-nums text-ink-muted">
                {matrixPairsCount} Regelprüfungen aktiv
              </span>
            </div>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {templates.map((tpl) => (
              <Button
                key={tpl.id}
                type="button"
                size="sm"
                variant={draft.rule_model_id === tpl.code ? 'primary' : 'secondary'}
                onClick={() => applyTemplate(tpl)}
              >
                {TEMPLATE_LABELS[tpl.code] ?? tpl.code}
              </Button>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Regel-Konfiguration &amp; Stichtag</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>{t('d2.effectiveFrom')}</span>
              <input
                type="date"
                value={draft.effective_from}
                onChange={(e) => setDraft({ ...draft, effective_from: e.target.value })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm tabular-nums text-ink"
              />
            </label>

            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>Zeitmodell-Typ</span>
              <select
                value={draft.time_model_type}
                onChange={(e) => setDraft({ ...draft, time_model_type: e.target.value })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm text-ink"
              >
                {TIME_MODEL_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>Beschäftigungsart</span>
              <select
                value={draft.employment_type}
                onChange={(e) => setDraft({ ...draft, employment_type: e.target.value })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm text-ink"
              >
                {EMPLOYMENT_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>Stundenlohn (€/h · gesetzl. Mindestlohn 13,90 €)</span>
              <input
                type="number"
                step="0.10"
                value={draft.hourly_wage_eur}
                onChange={(e) => setDraft({ ...draft, hourly_wage_eur: e.target.value })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm tabular-nums text-ink"
              />
            </label>

            <div className="space-y-1 sm:col-span-2">
              <span className="font-medium text-ink-muted">Rundungsmodus (nur eine Auswahl möglich)</span>
              <div className="flex flex-wrap gap-3 pt-1">
                {(['NONE', 'PER_PUNCH', 'DAILY_NET_SUM'] as const).map((rm) => (
                  <label key={rm} className="inline-flex min-h-[24px] cursor-pointer items-center gap-2 text-sm text-ink">
                    <input
                      type="radio"
                      name="d2_rounding_mode"
                      className="h-6 w-6 shrink-0 accent-primary-600"
                      checked={draft.rounding_mode === rm}
                      onChange={() => {
                        setSimulateDualRoundingConflict(false);
                        setDraft({ ...draft, rounding_mode: rm, requested_rounding_modes: [rm] });
                      }}
                    />
                    <span>{ROUNDING_LABELS[rm]}</span>
                  </label>
                ))}
              </div>
              <label className="mt-1 inline-flex min-h-[24px] cursor-pointer items-center gap-2 text-xs text-danger-600">
                <input
                  type="checkbox"
                  className="h-6 w-6 shrink-0 accent-danger-600"
                  checked={simulateDualRoundingConflict}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    setSimulateDualRoundingConflict(checked);
                    void runSimulation(draft, checked);
                  }}
                />
                <span>Regelkonflikt testen (Einzel- + Tagesrundung kombiniert)</span>
              </label>
            </div>

            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>Karenz vor Schichtbeginn (Min.)</span>
              <input
                type="number"
                min={0}
                max={120}
                value={draft.karenz_before_min}
                onChange={(e) => setDraft({ ...draft, karenz_before_min: Number(e.target.value || 0) })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm tabular-nums text-ink"
              />
            </label>

            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>Karenz nach Schichtende (Min.)</span>
              <input
                type="number"
                min={0}
                max={120}
                value={draft.karenz_after_min}
                onChange={(e) => setDraft({ ...draft, karenz_after_min: Number(e.target.value || 0) })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm tabular-nums text-ink"
              />
            </label>

            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>Auftragsbuchung im Karenzfenster</span>
              <select
                value={draft.karenz_order_policy}
                onChange={(e) => setDraft({ ...draft, karenz_order_policy: e.target.value })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm text-ink"
              >
                <option value="ORDER_OVERRIDES_KARENZ">Auftrag übersteuert Karenz</option>
                <option value="BLOCK_ORDER_IN_KARENZ">Auftragsbuchung in Karenz sperren</option>
                <option value="SILENT_DIFFERENCE">Stille Differenz dokumentieren</option>
              </select>
            </label>

            <label className="flex flex-col gap-1 font-medium text-ink-muted">
              <span>Auto-Pause &amp; Auftragszeit</span>
              <select
                value={draft.auto_break_order_policy}
                onChange={(e) => setDraft({ ...draft, auto_break_order_policy: e.target.value })}
                className="min-h-[42px] rounded border border-ink-border bg-surface px-2.5 text-sm text-ink"
              >
                <option value="STRICT_NO_FALSIFICATION">Streng unverfälscht (Auftragszeit bleibt roh)</option>
                <option value="SYNC_ORDER_AND_WAGE">Lohn und Auftrag synchron abgleichen</option>
              </select>
            </label>

            <label className="inline-flex min-h-[24px] cursor-pointer items-center gap-2 sm:col-span-2">
              <input
                type="checkbox"
                className="h-6 w-6 shrink-0 accent-primary-600"
                checked={draft.auto_break_enabled}
                onChange={(e) => setDraft({ ...draft, auto_break_enabled: e.target.checked })}
              />
              <span className="text-sm text-ink">ArbZG § 4 Pausen-Automatik aktivieren</span>
            </label>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Simulations-Tag &amp; Stempelwerte</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
            <label className="flex min-w-0 flex-col gap-1">
              <span>Datum</span>
              <input type="date" value={workDate} onChange={(e) => setWorkDate(e.target.value)} className="min-h-[40px] w-full min-w-0 rounded border border-ink-border px-2 tabular-nums" />
            </label>
            <fieldset className="flex min-w-0 flex-col gap-1">
              <legend className="mb-1">Schicht Soll</legend>
              <div className="flex min-w-0 flex-wrap gap-1.5">
                <input type="time" aria-label="Schicht Soll Beginn" value={schedStart} onChange={(e) => setSchedStart(e.target.value)} className="min-h-[40px] min-w-[6.75rem] flex-1 rounded border border-ink-border px-1.5 tabular-nums" />
                <input type="time" aria-label="Schicht Soll Ende" value={schedEnd} onChange={(e) => setSchedEnd(e.target.value)} className="min-h-[40px] min-w-[6.75rem] flex-1 rounded border border-ink-border px-1.5 tabular-nums" />
              </div>
            </fieldset>
            <fieldset className="flex min-w-0 flex-col gap-1">
              <legend className="mb-1">Stempel Roh</legend>
              <div className="flex min-w-0 flex-wrap gap-1.5">
                <input type="time" aria-label="Stempel Roh Kommen" value={punchIn} onChange={(e) => setPunchIn(e.target.value)} className="min-h-[40px] min-w-[6.75rem] flex-1 rounded border border-ink-border px-1.5 tabular-nums" />
                <input type="time" aria-label="Stempel Roh Gehen" value={punchOut} onChange={(e) => setPunchOut(e.target.value)} className="min-h-[40px] min-w-[6.75rem] flex-1 rounded border border-ink-border px-1.5 tabular-nums" />
              </div>
            </fieldset>
            <fieldset className="flex min-w-0 flex-col gap-1">
              <legend className="mb-1">Pause</legend>
              <div className="flex min-w-0 flex-wrap gap-1.5">
                <input type="time" aria-label="Pause Beginn" value={breakStart} onChange={(e) => setBreakStart(e.target.value)} className="min-h-[40px] min-w-[6.75rem] flex-1 rounded border border-ink-border px-1.5 tabular-nums" />
                <input type="time" aria-label="Pause Ende" value={breakEnd} onChange={(e) => setBreakEnd(e.target.value)} className="min-h-[40px] min-w-[6.75rem] flex-1 rounded border border-ink-border px-1.5 tabular-nums" />
              </div>
            </fieldset>
            <div className="flex items-end gap-2 sm:col-span-2">
              <Button type="button" onClick={() => void runSimulation(draft)} isLoading={simLoading}>
                <FlaskConical className="me-1.5 h-4 w-4" aria-hidden="true" />
                {t('d2.runSimulation')}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Right 45% (5 cols): Sticky Live Simulator + 3-Line Timeline + Risk Gate */}
      <div className="space-y-4 xl:sticky xl:top-4 xl:col-span-5 xl:self-start">
        {conflicts.length > 0 && (
          <Card className="border-danger-600/50 bg-red-50" data-testid="d2-rule-conflict-box">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-base text-red-900">
                <ShieldAlert className="h-5 w-5" aria-hidden="true" />
                {t('errors.RULE_CONFLICT')}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs text-red-900">
              {conflicts.map((c, idx) => (
                <div key={`${c.code}-${idx}`} className="rounded border border-red-300 bg-surface p-2">
                  <p className="font-semibold">
                    Unzulässige Regelkombination ({c.action === 'HARD_BLOCK' ? 'Gesperrt' : 'Warnung'})
                  </p>
                  <p className="text-red-700">Rechtsgrundlage: {c.legal_ref}</p>
                  <p className="mt-0.5 text-ink-muted">{c.features.map((f) => f.replace(/_/g, ' ')).join(' × ')}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        <Card data-testid="d2-simulator-output">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>{t('d2.simulator')}</CardTitle>
              {simResult && (
                <span
                  className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold ${
                    simResult.compliance_status === 'GREEN'
                      ? 'border-success-600/40 bg-emerald-50 text-emerald-900'
                      : simResult.compliance_status === 'YELLOW'
                        ? 'border-warning-600/40 bg-amber-50 text-amber-900'
                        : 'border-danger-600/40 bg-red-50 text-red-900'
                  }`}
                >
                  {simResult.compliance_status === 'GREEN' ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <AlertTriangle className="h-3.5 w-3.5" />
                  )}
                  {STATUS_LABELS[simResult.compliance_status] ?? simResult.compliance_status}
                </span>
              )}
            </div>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {simLoading && !simResult ? (
              <Spinner size="sm" />
            ) : simResult ? (
              <>
                {/* 3-Zeilen-Timeline */}
                <div className="space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{t('d2.timelineSoll')}</span>
                    <span className="tabular-nums">
                      {simResult.timeline.soll.start}–{simResult.timeline.soll.end} ·{' '}
                      {simResult.timeline.soll.minutes} Min.
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{t('d2.timelineIst')}</span>
                    <span className="tabular-nums">
                      {simResult.timeline.ist_roh.start}–{simResult.timeline.ist_roh.end} ·{' '}
                      {simResult.timeline.ist_roh.minutes} Min.
                    </span>
                  </div>
                  <div className="flex items-center justify-between border-t border-ink-border pt-2">
                    <span className="flex items-center gap-1.5 font-semibold text-primary-ink">
                      <span>{t('d2.timelineBewertet')}</span>
                      {simResult.timeline.bewertet.karenz_pinned && (
                        <span className="rounded bg-primary-50 px-1.5 py-0.5 text-[10px]">
                          {t('d2.karenzPinned')} (−{simResult.timeline.bewertet.karenz_clipped_min}m)
                        </span>
                      )}
                    </span>
                    <span className="font-bold tabular-nums text-primary-ink">
                      {simResult.timeline.bewertet.start}–{simResult.timeline.bewertet.end} ·{' '}
                      {simResult.timeline.bewertet.minutes} Min.
                    </span>
                  </div>
                </div>

                {/* Compliance Warning Checkboxes */}
                {simResult.warnings.length > 0 && (
                  <div className="space-y-2 rounded-lg border border-warning-600/40 bg-amber-50 p-3">
                    <p className="flex items-center gap-1 font-semibold text-amber-900">
                      <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                      Rechtliche Bestätigung vor Speichern erforderlich:
                    </p>
                    {simResult.warnings.map((w) => (
                      <label key={w.risk_key} className="flex min-h-[24px] cursor-pointer items-center gap-2 text-amber-950">
                        <input
                          type="checkbox"
                          checked={draft.acknowledged_risks.includes(w.risk_key)}
                          onChange={() => toggleRiskAck(w.risk_key)}
                          className="h-6 w-6 shrink-0 accent-warning-600"
                        />
                        <span>
                          <strong>{w.risk_key.replace(/_/g, ' ')}</strong> ({w.legal_ref})
                        </span>
                      </label>
                    ))}
                  </div>
                )}

                {/* CalculationStep trace */}
                <div
                  tabIndex={0}
                  role="region"
                  aria-label="Berechnungsschritte"
                  className="max-h-56 overflow-y-auto rounded border border-ink-border"
                >
                  <table className="w-full text-start text-[11px]">
                    <thead className="bg-surface-sunken text-ink-muted">
                      <tr>
                        <th className="px-2 py-1 text-start">Schritt</th>
                        <th className="px-2 py-1 text-start">Bewertung</th>
                        <th className="px-2 py-1 text-end tabular-nums">Roh</th>
                        <th className="px-2 py-1 text-end tabular-nums">Eff.</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-ink-border">
                      {simResult.steps.map((s, idx) => (
                        <tr key={`${s.stage}-${idx}`}>
                          <td className="px-2 py-1 font-medium text-ink">
                            {labelFromDict(s.stage, STAGE_LABELS)}
                          </td>
                          <td className="px-2 py-1 text-ink-muted">
                            {labelFromDict(s.code, STEP_CODE_LABELS)}
                          </td>
                          <td className="px-2 py-1 text-end tabular-nums">{s.raw_min}m</td>
                          <td className="px-2 py-1 text-end font-semibold tabular-nums">
                            {s.effective_min}m
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : null}

            {/* Bi-temporal version save */}
            {isAdmin && (
              <div className="space-y-2 border-t border-ink-border pt-3">
                <label className="flex flex-col gap-1 font-medium text-ink-muted">
                  <span>Ziel-Zeitmodell</span>
                  <select
                    value={selectedModellId}
                    onChange={(e) => setSelectedModellId(e.target.value)}
                    className="min-h-[40px] rounded border border-ink-border bg-surface px-2 text-ink"
                  >
                    {modelle.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1 font-medium text-ink-muted">
                  <span>{t('common.reason')} (mind. 5 Zeichen)</span>
                  <input
                    type="text"
                    minLength={5}
                    placeholder="z. B. Betriebsvereinbarung 2026 Pausenregel angepasst"
                    value={saveReason}
                    onChange={(e) => setSaveReason(e.target.value)}
                    className="min-h-[40px] rounded border border-ink-border bg-surface px-2 text-ink"
                  />
                </label>
                <Button
                  type="button"
                  fullWidth
                  disabled={saveBlocked}
                  isLoading={saving}
                  onClick={() => void handleSaveVersion()}
                >
                  {t('d2.saveVersion')}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
