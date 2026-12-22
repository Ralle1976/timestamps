/**
 * GpsSettingsCard — Mandanten-Konfiguration fuer das modulare GPS- & OSM-Add-on.
 * Steuert Aktivierung, Modus, Gruen/Gelb/Rot-Radien, Anti-False-Red-Genauigkeit,
 * Aufbewahrungsfrist sowie die 4-Rollen-Sichtbarkeits-Matrix.
 */
import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Eye, MapPin, Save, ShieldCheck, Sliders } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, Spinner } from '../common';
import { useI18n } from '../../i18n';
import { fetchGpsSettings, getErrorMessage, saveGpsSettings } from '../../services';
import type { GpsModus, GpsSettingsRequest } from '../../types';

const DEFAULT_REQ: GpsSettingsRequest = {
  gps_addon_aktiv: false,
  gps_modus: 'optional',
  gps_default_radius_green_m: 100,
  gps_default_radius_yellow_m: 300,
  gps_max_accuracy_m: 150,
  gps_retention_days: 90,
  gps_sichtbar_admin: true,
  gps_sichtbar_zentral_hr: true,
  gps_sichtbar_abteilungsleiter: true,
  gps_sichtbar_mitarbeiter_eigene: true,
};

export const GpsSettingsCard: React.FC = () => {
  const { t } = useI18n();
  const [form, setForm] = useState<GpsSettingsRequest>(DEFAULT_REQ);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadErr, setLoadErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadErr(null);
    try {
      const res = await fetchGpsSettings();
      setForm({
        gps_addon_aktiv: res.gps_addon_aktiv,
        gps_modus: res.gps_modus,
        gps_default_radius_green_m: res.gps_default_radius_green_m,
        gps_default_radius_yellow_m: res.gps_default_radius_yellow_m,
        gps_max_accuracy_m: res.gps_max_accuracy_m,
        gps_retention_days: res.gps_retention_days,
        gps_sichtbar_admin: res.gps_sichtbar_admin,
        gps_sichtbar_zentral_hr: res.gps_sichtbar_zentral_hr,
        gps_sichtbar_abteilungsleiter: res.gps_sichtbar_abteilungsleiter,
        gps_sichtbar_mitarbeiter_eigene: res.gps_sichtbar_mitarbeiter_eigene,
      });
    } catch (err) {
      setLoadErr(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSave = async () => {
    if (form.gps_default_radius_yellow_m <= form.gps_default_radius_green_m) {
      toast.error(t('gps.settings.radiiOrderError'));
      return;
    }
    setSaving(true);
    try {
      await saveGpsSettings(form);
      toast.success(t('gps.settings.savedToast'));
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <Card>
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  if (loadErr) {
    return (
      <Card>
        <CardContent>
          <p className="text-sm text-danger-600">{loadErr}</p>
        </CardContent>
      </Card>
    );
  }

  const maxPreviewR = Math.max(form.gps_default_radius_yellow_m * 1.25, 350);
  const yellowPx = Math.min(58, Math.max(20, (form.gps_default_radius_yellow_m / maxPreviewR) * 58));
  const greenPx = Math.min(yellowPx - 6, Math.max(8, (form.gps_default_radius_green_m / maxPreviewR) * 58));

  return (
    <Card data-testid="gps-settings-card">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <MapPin className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <CardTitle>{t('gps.settings.title')}</CardTitle>
          </div>
          <span
            data-testid="gps-addon-badge"
            className={
              'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ' +
              (form.gps_addon_aktiv && form.gps_modus !== 'aus'
                ? 'border-success-600/30 bg-success-50 text-success-600'
                : 'border-ink-border bg-surface-sunken text-ink-muted')
            }
          >
            {form.gps_addon_aktiv && form.gps_modus !== 'aus'
              ? t('gps.settings.badgeActive')
              : t('gps.settings.badgeInactive')}
          </span>
        </div>
      </CardHeader>

      <CardContent className="space-y-5">
        <p className="text-sm text-ink-muted">{t('gps.settings.subtitle')}</p>

        {/* Master Switch & Modus */}
        <div className="grid grid-cols-1 gap-4 rounded-md border border-ink-border bg-surface-sunken p-4 sm:grid-cols-2">
          <label className="flex min-h-[44px] cursor-pointer items-center gap-3">
            <input
              type="checkbox"
              data-testid="gps-addon-toggle"
              checked={form.gps_addon_aktiv}
              onChange={(e) => setForm((p) => ({ ...p, gps_addon_aktiv: e.target.checked }))}
              className="h-6 w-6 shrink-0 rounded border-ink-strong text-primary-600 focus:ring-primary-600"
            />
            <div>
              <div className="text-sm font-semibold text-ink">{t('gps.settings.addonSwitch')}</div>
              <div className="text-xs text-ink-muted">{t('gps.settings.addonSwitchHint')}</div>
            </div>
          </label>

          <div>
            <label htmlFor="gps-modus-select" className="block text-xs font-semibold text-ink">
              {t('gps.settings.modusLabel')}
            </label>
            <select
              id="gps-modus-select"
              data-testid="gps-modus-select"
              value={form.gps_modus}
              onChange={(e) => setForm((p) => ({ ...p, gps_modus: e.target.value as GpsModus }))}
              className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
            >
              <option value="aus">{t('gps.settings.modes.aus')}</option>
              <option value="optional">{t('gps.settings.modes.optional')}</option>
              <option value="aussendienst_pflicht">{t('gps.settings.modes.aussendienst_pflicht')}</option>
              <option value="immer_pflicht_mit_consent">
                {t('gps.settings.modes.immer_pflicht_mit_consent')}
              </option>
            </select>
          </div>
        </div>

        {/* Geofence Radien + SVG Vorschau */}
        <div className="rounded-md border border-ink-border bg-surface p-4">
          <div className="mb-3 flex items-center gap-2">
            <Sliders className="h-4 w-4 text-primary-ink" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-ink">{t('gps.settings.radiiTitle')}</h3>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-12 md:items-center">
            <div className="space-y-3 md:col-span-8">
              <div>
                <div className="flex items-center justify-between text-xs font-medium text-ink">
                  <label id="gps-green-m-label" htmlFor="gps-green-m">{t('gps.settings.greenRadius')}</label>
                  <span className="font-semibold tabular-nums text-success-600">
                    {form.gps_default_radius_green_m} m
                  </span>
                </div>
                <div className="mt-1 flex items-center gap-3">
                  <input
                    id="gps-green-m-slider"
                    type="range"
                    min={20}
                    max={500}
                    step={10}
                    value={Math.min(500, form.gps_default_radius_green_m)}
                    aria-labelledby="gps-green-m-label"
                    aria-valuetext={`${form.gps_default_radius_green_m} m`}
                    onChange={(e) =>
                      setForm((p) => {
                        const green = Number(e.target.value);
                        return {
                          ...p,
                          gps_default_radius_green_m: green,
                          gps_default_radius_yellow_m: Math.max(p.gps_default_radius_yellow_m, green + 50),
                        };
                      })
                    }
                    className="min-h-[44px] sm:min-h-[28px] flex-1 cursor-pointer accent-success-600"
                  />
                  <input
                    id="gps-green-m"
                    data-testid="gps-green-input"
                    type="number"
                    min={10}
                    max={50000}
                    value={form.gps_default_radius_green_m}
                    onChange={(e) =>
                      setForm((p) => ({
                        ...p,
                        gps_default_radius_green_m: Math.max(10, Number(e.target.value) || 10),
                      }))
                    }
                    className="min-h-[40px] w-24 rounded-md border border-ink-strong bg-surface px-2.5 py-1 text-end text-sm tabular-nums text-ink"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between text-xs font-medium text-ink">
                  <label id="gps-yellow-m-label" htmlFor="gps-yellow-m">{t('gps.settings.yellowRadius')}</label>
                  <span className="font-semibold tabular-nums text-warning-600">
                    {form.gps_default_radius_yellow_m} m
                  </span>
                </div>
                <div className="mt-1 flex items-center gap-3">
                  <input
                    id="gps-yellow-m-slider"
                    type="range"
                    min={50}
                    max={1500}
                    step={25}
                    value={Math.min(1500, form.gps_default_radius_yellow_m)}
                    aria-labelledby="gps-yellow-m-label"
                    aria-valuetext={`${form.gps_default_radius_yellow_m} m`}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, gps_default_radius_yellow_m: Number(e.target.value) }))
                    }
                    className="min-h-[44px] sm:min-h-[28px] flex-1 cursor-pointer accent-warning-600"
                  />
                  <input
                    id="gps-yellow-m"
                    data-testid="gps-yellow-input"
                    type="number"
                    min={20}
                    max={50000}
                    value={form.gps_default_radius_yellow_m}
                    onChange={(e) =>
                      setForm((p) => ({
                        ...p,
                        gps_default_radius_yellow_m: Math.max(20, Number(e.target.value) || 20),
                      }))
                    }
                    className="min-h-[40px] w-24 rounded-md border border-ink-strong bg-surface px-2.5 py-1 text-end text-sm tabular-nums text-ink"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="gps-max-acc" className="block text-xs font-medium text-ink">
                    {t('gps.settings.maxAccuracy')}
                  </label>
                  <input
                    id="gps-max-acc"
                    data-testid="gps-max-acc-input"
                    type="number"
                    min={20}
                    max={5000}
                    value={form.gps_max_accuracy_m}
                    onChange={(e) =>
                      setForm((p) => ({
                        ...p,
                        gps_max_accuracy_m: Math.max(20, Number(e.target.value) || 20),
                      }))
                    }
                    className="mt-1 min-h-[40px] w-full rounded-md border border-ink-strong bg-surface px-2.5 py-1 text-sm tabular-nums text-ink"
                  />
                  <p className="mt-1 text-[11px] text-ink-muted">{t('gps.settings.maxAccuracyHint')}</p>
                </div>

                <div>
                  <label htmlFor="gps-retention" className="block text-xs font-medium text-ink">
                    {t('gps.settings.retentionDays')}
                  </label>
                  <input
                    id="gps-retention"
                    type="number"
                    min={7}
                    max={3650}
                    value={form.gps_retention_days}
                    onChange={(e) =>
                      setForm((p) => ({
                        ...p,
                        gps_retention_days: Math.max(7, Math.min(3650, Number(e.target.value) || 7)),
                      }))
                    }
                    className="mt-1 min-h-[40px] w-full rounded-md border border-ink-strong bg-surface px-2.5 py-1 text-sm tabular-nums text-ink"
                  />
                  <p className="mt-1 text-[11px] text-ink-muted">{t('gps.settings.retentionHint')}</p>
                </div>
              </div>
            </div>

            {/* Concentric SVG Zone Preview */}
            <div className="flex flex-col items-center justify-center rounded-md border border-ink-border bg-surface-sunken p-3 md:col-span-4">
              <svg width="136" height="136" viewBox="0 0 136 136" aria-hidden="true">
                <circle
                  cx="68"
                  cy="68"
                  r={yellowPx}
                  fill="#A16207"
                  fillOpacity="0.16"
                  stroke="#A16207"
                  strokeWidth="2"
                />
                <circle
                  cx="68"
                  cy="68"
                  r={greenPx}
                  fill="#15803D"
                  fillOpacity="0.24"
                  stroke="#15803D"
                  strokeWidth="2"
                />
                <circle cx="68" cy="68" r="4.5" fill="#C2410C" stroke="#FFFFFF" strokeWidth="1.5" />
              </svg>
              <div className="mt-2 flex flex-wrap justify-center gap-2 text-[11px] text-ink">
                <span className="inline-flex items-center gap-1">
                  <span className="h-2.5 w-2.5 rounded-full bg-success-600" />
                  {form.gps_default_radius_green_m}m
                </span>
                <span className="inline-flex items-center gap-1">
                  <span className="h-2.5 w-2.5 rounded-full bg-warning-600" />
                  {form.gps_default_radius_yellow_m}m
                </span>
                <span className="inline-flex items-center gap-1 text-danger-600">
                  &gt;{form.gps_default_radius_yellow_m}m
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Rollen-Sichtbarkeits-Matrix */}
        <div className="rounded-md border border-ink-border bg-surface p-4">
          <div className="mb-2 flex items-center gap-2">
            <Eye className="h-4 w-4 text-primary-ink" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-ink">{t('gps.settings.visibilityTitle')}</h3>
          </div>
          <p className="mb-3 text-xs text-ink-muted">{t('gps.settings.visibilityHint')}</p>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {(
              [
                ['gps_sichtbar_admin', t('gps.settings.roles.admin')],
                ['gps_sichtbar_zentral_hr', t('gps.settings.roles.zentralHr')],
                ['gps_sichtbar_abteilungsleiter', t('gps.settings.roles.abteilungsleiter')],
                ['gps_sichtbar_mitarbeiter_eigene', t('gps.settings.roles.mitarbeiterEigene')],
              ] as const
            ).map(([field, label]) => (
              <label
                key={field}
                className="flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-xs font-medium text-ink"
              >
                <input
                  type="checkbox"
                  data-testid={`gps-vis-${field}`}
                  checked={Boolean(form[field])}
                  onChange={(e) => setForm((p) => ({ ...p, [field]: e.target.checked }))}
                  className="h-6 w-6 shrink-0 rounded border-ink-strong text-primary-600 focus:ring-primary-600"
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <span className="inline-flex items-center gap-1.5 text-xs text-ink-muted">
            <ShieldCheck className="h-4 w-4 text-success-600" aria-hidden="true" />
            {t('gps.settings.auditNote')}
          </span>
          <Button
            variant="primary"
            onClick={() => void handleSave()}
            isLoading={saving}
            data-testid="gps-settings-save"
            className="min-h-[44px]"
          >
            <Save className="me-1.5 h-4 w-4" aria-hidden="true" />
            {t('gps.settings.saveButton')}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
};
