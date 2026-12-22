import React, { useEffect, useState } from 'react';
import { Bell, BellRing, CheckCircle2, Globe, Send } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, Spinner } from '../common';
import { LOCALE_META, SUPPORTED_LOCALES, useI18n } from '../../i18n';
import {
  getErrorMessage,
  getNotificationPreferences,
  getVapidPublicKey,
  subscribeWebPush,
  testDispatchAlert,
  updateNotificationPreferences,
  type NotificationPreferencesDto,
} from '../../services';
import type { SupportedLocale } from '../../types';

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; i += 1) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

function bufferToBase64Url(buf: ArrayBuffer | null): string {
  if (!buf) return '';
  const bytes = new Uint8Array(buf);
  let binary = '';
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return window.btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export const PushAlertSettingsCard: React.FC = () => {
  const { t, setLocale } = useI18n();
  const [prefs, setPrefs] = useState<NotificationPreferencesDto | null>(null);
  const [vapidPublicKey, setVapidPublicKey] = useState('');
  const [pushConfigured, setPushConfigured] = useState(false);
  const [pushEnabled, setPushEnabled] = useState(false);
  const [saving, setSaving] = useState(false);

  const pushSupported =
    typeof window !== 'undefined' &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    'Notification' in window;

  useEffect(() => {
    let active = true;
    const init = async () => {
      try {
        const [p, v] = await Promise.all([getNotificationPreferences(), getVapidPublicKey()]);
        if (!active) return;
        setPrefs(p);
        setVapidPublicKey(v.public_key || '');
        setPushConfigured(Boolean(v.configured));
        if (p.preferred_locale) {
          await setLocale(p.preferred_locale, false);
        }
        if (pushSupported) {
          const reg = await navigator.serviceWorker.getRegistration();
          const sub = await reg?.pushManager.getSubscription();
          if (active) setPushEnabled(Boolean(sub));
        }
      } catch {
        // graceful fallback
      }
    };
    void init();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pushSupported]);

  const handleEnablePush = async () => {
    if (!pushSupported) {
      toast.error(t('alerts.pushUnsupported'));
      return;
    }
    if (!pushConfigured || !vapidPublicKey) {
      toast.error('VAPID-Schlüssel auf dem Server nicht konfiguriert.');
      return;
    }
    try {
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') {
        toast.error('Browser-Benachrichtigungen wurden abgelehnt.');
        return;
      }
      const reg = await navigator.serviceWorker.ready;
      const appServerKey = urlBase64ToUint8Array(vapidPublicKey);
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: appServerKey.buffer as ArrayBuffer,
      });
      await subscribeWebPush({
        endpoint: sub.endpoint,
        p256dh: bufferToBase64Url(sub.getKey('p256dh')),
        auth: bufferToBase64Url(sub.getKey('auth')),
      });
      setPushEnabled(true);
      toast.success(t('alerts.pushActive'));
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleSavePrefs = async () => {
    if (!prefs) return;
    setSaving(true);
    try {
      const updated = await updateNotificationPreferences(prefs);
      setPrefs(updated);
      await setLocale(updated.preferred_locale, false);
      toast.success(t('common.save'));
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    try {
      const res = await testDispatchAlert({
        alert_code: 'ARBZG_9H30_WARN',
        title: 'TimeStamps Test-Hinweis (§ 12.1)',
        body: 'Testbenachrichtigung über Push / E-Mail-Fallback.',
      });
      toast.success(
        `Push: ${res.push_sent}, E-Mail: ${res.email_sent ? 'gesendet' : res.suppressed_in_demo ? 'DEMO_MODE blockiert' : 'aus'}`
      );
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <Card data-testid="push-alert-settings-card">
      <CardHeader>
        <div className="flex items-center gap-2">
          <BellRing className="h-5 w-5 text-primary-ink" aria-hidden="true" />
          <CardTitle>{t('alerts.pushTitle')}</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        {!prefs ? (
          <Spinner size="sm" />
        ) : (
          <>
            <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
              <span className="flex items-center gap-1.5">
                <Globe className="h-3.5 w-3.5" aria-hidden="true" />
                {t('common.language')}
              </span>
              <select
                value={prefs.preferred_locale}
                onChange={(e) => {
                  const next = e.target.value as SupportedLocale;
                  setPrefs({ ...prefs, preferred_locale: next });
                  void setLocale(next, false);
                }}
                className="min-h-[44px] rounded border border-ink-border bg-surface px-3 text-sm text-ink"
              >
                {SUPPORTED_LOCALES.map((loc) => (
                  <option key={loc} value={loc}>
                    {LOCALE_META[loc].code} · {LOCALE_META[loc].label}
                  </option>
                ))}
              </select>
            </label>

            <div className="space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-3 text-xs">
              <label className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600"
                  checked={prefs.notify_target_reached}
                  onChange={(e) => setPrefs({ ...prefs, notify_target_reached: e.target.checked })}
                />
                <span>Tages-Sollzeit erreicht melden (Opt-in)</span>
              </label>
              <label className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600"
                  checked={prefs.notify_arbzg_warning}
                  onChange={(e) => setPrefs({ ...prefs, notify_arbzg_warning: e.target.checked })}
                />
                <span>ArbZG § 3 Warnung bei 9:30h / 9:45h / 10:00h aktivieren</span>
              </label>
              <label className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer flex-wrap items-center gap-2">
                <input
                  type="checkbox"
                  className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600"
                  checked={prefs.notify_forgot_clockout}
                  onChange={(e) => setPrefs({ ...prefs, notify_forgot_clockout: e.target.checked })}
                />
                <span>Erinnerung bei offenem Stempel nach</span>
                <input
                  type="number"
                  min={8}
                  max={16}
                  value={prefs.notify_forgot_clockout_hours}
                  onChange={(e) =>
                    setPrefs({
                      ...prefs,
                      notify_forgot_clockout_hours: Number(e.target.value || 11),
                    })
                  }
                  className="w-16 rounded border border-ink-border bg-surface px-2 py-1 tabular-nums"
                />
                <span>Std.</span>
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" onClick={() => void handleSavePrefs()} isLoading={saving}>
                {t('common.save')}
              </Button>
              {pushSupported ? (
                <Button
                  type="button"
                  variant={pushEnabled ? 'secondary' : 'primary'}
                  onClick={() => void handleEnablePush()}
                >
                  {pushEnabled ? (
                    <>
                      <CheckCircle2 className="me-1.5 h-4 w-4 text-success-600" />
                      {t('alerts.pushActive')}
                    </>
                  ) : (
                    <>
                      <Bell className="me-1.5 h-4 w-4" />
                      {t('alerts.enablePush')}
                    </>
                  )}
                </Button>
              ) : (
                <span className="text-xs text-ink-muted">{t('alerts.pushUnsupported')}</span>
              )}
              <Button type="button" variant="ghost" size="sm" onClick={() => void handleTest()}>
                <Send className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
                {t('alerts.testPush')}
              </Button>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
};
