import api from './api';
import type { SupportedLocale } from '../types';

export interface RuleTemplateDto {
  id: string;
  code: string;
  time_model_type: string;
  employment_type: string;
  weekly_hours: number;
  weekly_target_min_by_weekday: number[];
  rounding_mode: string;
  karenz_before_min: number;
  karenz_after_min: number;
  auto_break_enabled: boolean;
  hourly_wage_eur: string;
}

export interface RuleSnapshotDraft {
  rule_model_id: string;
  rule_snapshot_version: number;
  effective_from: string;
  time_model_type: string;
  employment_type: string;
  rounding_mode: string;
  requested_rounding_modes: string[];
  rounding_interval_min: number;
  rounding_direction: string;
  pause_rounding_mode: string;
  requested_pause_rounding_modes: string[];
  pause_rounding_interval_min: number;
  pause_rounding_threshold_min: number;
  karenz_before_min: number;
  karenz_after_min: number;
  karenz_order_policy: string;
  auto_break_enabled: boolean;
  auto_break_order_policy: string;
  auto_break_override_enabled: boolean;
  allow_short_break_credit: boolean;
  deduct_recorded_breaks_from_auto: boolean;
  weekly_target_min_by_weekday: number[];
  overtime_inclusive_hours: string;
  overtime_inclusive_cap_hours: string | null;
  overtime_cap_hours: string | null;
  overtime_cap_behavior: string;
  hourly_wage_eur: string;
  is_fixed_salary: boolean;
  acknowledged_risks: string[];
  bv_reference_note: string;
}

export interface RuleConflictDetail {
  code: string;
  risk_key: string;
  action: string;
  legal_ref: string;
  features: string[];
}

export interface RuleWarningDto {
  risk_key: string;
  action: string;
  legal_ref: string;
  acknowledged: boolean;
}

export interface CalculationStepDto {
  stage: string | number;
  code: string;
  raw_min: number;
  effective_min: number;
  metadata: Record<string, unknown>;
}

export interface SimulateRulesResponse {
  compliance_status: 'GREEN' | 'YELLOW' | 'RED';
  blocking_items: Array<{ code: string; severity: string; metadata: Record<string, unknown> }>;
  warnings: RuleWarningDto[];
  timeline: {
    soll: { start: string; end: string; minutes: number };
    ist_roh: { start: string; end: string; minutes: number };
    bewertet: {
      start: string;
      end: string;
      minutes: number;
      karenz_pinned: boolean;
      karenz_clipped_min: number;
    };
  };
  day_summary: {
    work_date: string;
    target_min: number;
    raw_gross_min: number;
    paid_net_min: number;
    qualifying_break_min: number;
    unpaid_short_break_min: number;
    auto_break_min: number;
    auto_break_state: string;
    raw_order_min: number;
    info_codes: string[];
  };
  steps: CalculationStepDto[];
}

export interface TarifRateSliceDto {
  id: string;
  entity_type: 'tarif_rate' | 'leistung_rate' | 'qualifikation_rate';
  entity_id: string;
  code: string;
  label: string;
  hourly_rate_eur: string;
  valid_from: string;
  valid_to: string | null;
  reason: string;
  created_at_utc: string | null;
}

export interface AuditChangeHistoryItemDto {
  id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor_user_id: string | null;
  actor_role: string;
  changed_at_utc: string;
  valid_from_date: string | null;
  reason: string;
  before_json: Record<string, unknown> | null;
  after_json: Record<string, unknown> | null;
  changed_fields: string[];
}

export interface AutoPauseKonfliktDto {
  id: string;
  user_id: string;
  user_name: string;
  work_date: string;
  raw_gross_min: number;
  recorded_break_min: number;
  auto_break_min: number;
  raw_order_min: number;
  effective_order_min: number;
  state: 'AUTO_BREAK_UNREVIEWED' | 'REMINDED_EMPLOYEE' | 'RESOLVED_REAL_BREAK' | 'OVERRIDDEN_WORKED_THROUGH' | 'PERIOD_LOCKED';
  repeat_count_30d: number;
  reminded_count: number;
  override_reason_code: string | null;
  reason: string | null;
}

export type NachbearbeitungEditKind =
  | 'MISSING_BREAK'
  | 'CLOCK_OUT'
  | 'CLOCK_IN'
  | 'WORKED_THROUGH_OVERRIDE';

export interface NachbearbeitungAntragDto {
  id: string;
  user_id?: string;
  user_name?: string;
  zeiteintrag_id?: string | null;
  work_date: string;
  edit_kind: NachbearbeitungEditKind;
  before_json: Record<string, unknown>;
  after_json: Record<string, unknown>;
  reason: string;
  status: 'PENDING_APPROVAL' | 'APPROVED' | 'REJECTED';
  decision_reason: string | null;
  created_at_utc: string;
}

export interface InboxOverviewDto {
  auto_pause_konflikte: AutoPauseKonfliktDto[];
  nachbearbeitungen: NachbearbeitungAntragDto[];
  r8_summary: {
    red_blockers: number;
    auto_break_unreviewed: number;
    reminded_employee: number;
    pending_approval: number;
  };
}

export interface LiveAlertDto {
  code: string;
  severity: 'GREEN' | 'YELLOW' | 'RED' | 'INFO';
  elapsed_min: number;
  threshold_min: number;
  metadata?: Record<string, unknown>;
}

export interface NotificationPreferencesDto {
  preferred_locale: SupportedLocale;
  notify_target_reached: boolean;
  notify_arbzg_warning: boolean;
  notify_forgot_clockout: boolean;
  notify_forgot_clockout_hours: number;
}

export async function getRuleTemplates(): Promise<{ templates: RuleTemplateDto[]; matrix_pairs_count: number }> {
  const { data } = await api.get('/regeln/templates');
  return data;
}

export async function simulateRules(payload: {
  snapshot: RuleSnapshotDraft;
  preset_id?: string;
  work_date: string;
  sched_start: string;
  sched_end: string;
  punch_in: string;
  punch_out: string;
  break_start?: string | null;
  break_end?: string | null;
  order_start?: string | null;
  order_end?: string | null;
  require_policy_acknowledgements?: boolean;
}): Promise<SimulateRulesResponse> {
  const { data } = await api.post('/regeln/simulate', payload);
  return data;
}

export async function saveZeitmodellVersion(
  modellId: string,
  payload: { snapshot: RuleSnapshotDraft; effective_from: string; reason: string }
): Promise<{ id: string; version: number; effective_from: string; regelwerk: Record<string, unknown> }> {
  const { data } = await api.post(`/regeln/zeitmodelle/${modellId}/versionen`, payload);
  return data;
}

export async function getTarifSlices(params?: {
  entity_type?: string;
  entity_id?: string;
  reference_date?: string;
}): Promise<{
  reference_date: string;
  current: TarifRateSliceDto[];
  scheduled: TarifRateSliceDto[];
  historical: TarifRateSliceDto[];
  all: TarifRateSliceDto[];
}> {
  const { data } = await api.get('/tarif-slices', { params });
  return data;
}

export async function createTarifSlice(payload: {
  entity_type: 'tarif_rate' | 'leistung_rate' | 'qualifikation_rate';
  entity_id: string;
  code: string;
  label: string;
  hourly_rate_eur: string;
  valid_from: string;
  valid_to?: string | null;
  reason: string;
}): Promise<TarifRateSliceDto> {
  const { data } = await api.post('/tarif-slices', payload);
  return data;
}

export async function getAuditChangeHistory(params?: {
  entity_type?: string;
  entity_id?: string;
  actor_user_id?: string;
  feld?: string;
  limit?: number;
}): Promise<{ total: number; items: AuditChangeHistoryItemDto[] }> {
  const { data } = await api.get('/audit-history', { params });
  return data;
}

export async function getInboxOverview(): Promise<InboxOverviewDto> {
  const { data } = await api.get('/inbox/overview');
  return data;
}

export async function resolveAutoPauseBreak(
  konfliktId: string,
  payload: { break_start_utc: string; break_end_utc: string; reason: string }
): Promise<{ id: string; state: string; effective_order_min: number }> {
  const { data } = await api.post(`/inbox/auto-pause/${konfliktId}/resolve-break`, payload);
  return data;
}

export async function remindAutoPauseEmployee(
  konfliktId: string
): Promise<{ id: string; state: string; reminded_count: number }> {
  const { data } = await api.post(`/inbox/auto-pause/${konfliktId}/remind`);
  return data;
}

export async function overrideAutoPauseWorkedThrough(
  konfliktId: string,
  payload: { override_reason_code: string; reason: string }
): Promise<{ id: string; state: string; effective_order_min: number }> {
  const { data } = await api.post(`/inbox/auto-pause/${konfliktId}/override`, payload);
  return data;
}

export async function getMyNachbearbeitungen(): Promise<NachbearbeitungAntragDto[]> {
  const { data } = await api.get('/inbox/nachbearbeitungen/meine');
  return Array.isArray(data) ? data : [];
}

export async function createNachbearbeitung(payload: {
  work_date: string;
  zeiteintrag_id?: string | null;
  edit_kind: NachbearbeitungEditKind;
  before_json: Record<string, unknown>;
  after_json: Record<string, unknown>;
  reason: string;
}): Promise<{ id: string; status: string }> {
  const { data } = await api.post('/inbox/nachbearbeitungen', payload);
  return data;
}

export async function approveNachbearbeitung(
  antragId: string,
  decisionReason?: string
): Promise<{ id: string; status: string }> {
  const { data } = await api.post(`/inbox/nachbearbeitungen/${antragId}/approve`, {
    decision_reason: decisionReason || null,
  });
  return data;
}

export async function rejectNachbearbeitung(
  antragId: string,
  decisionReason: string
): Promise<{ id: string; status: string }> {
  const { data } = await api.post(`/inbox/nachbearbeitungen/${antragId}/reject`, {
    decision_reason: decisionReason,
  });
  return data;
}

export async function getVapidPublicKey(): Promise<{ public_key: string | null; configured: boolean }> {
  const { data } = await api.get('/notifications/vapid-public-key');
  return data;
}

export async function subscribeWebPush(payload: {
  endpoint: string;
  p256dh: string;
  auth: string;
}): Promise<{ id: string; is_active: boolean }> {
  const { data } = await api.post('/notifications/push-subscribe', payload);
  return data;
}

export async function unsubscribeWebPush(endpoint: string): Promise<{ id: string; is_active: boolean }> {
  const { data } = await api.post('/notifications/push-unsubscribe', { endpoint });
  return data;
}

export async function getNotificationPreferences(): Promise<NotificationPreferencesDto> {
  const { data } = await api.get('/notifications/preferences');
  return data;
}

export async function updateNotificationPreferences(
  payload: Partial<NotificationPreferencesDto>
): Promise<NotificationPreferencesDto> {
  const { data } = await api.put('/notifications/preferences', payload);
  return data;
}

export async function getLiveAlerts(): Promise<{ worked_today_min: number; alerts: LiveAlertDto[] }> {
  const { data } = await api.get('/notifications/live-alerts');
  return data;
}

export async function testDispatchAlert(payload: {
  alert_code: string;
  title: string;
  body: string;
}): Promise<{
  code: string;
  push_sent: number;
  push_failed: number;
  email_sent: boolean;
  suppressed_in_demo: boolean;
  in_app: boolean;
}> {
  const { data } = await api.post('/notifications/test-dispatch', payload);
  return data;
}
