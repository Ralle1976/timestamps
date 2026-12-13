import React, { useCallback, useEffect, useMemo, useState } from 'react';
import type { SupportedLocale } from '../types';
import api from '../services/api';
import {
  I18nContext,
  type I18nContextValue,
  isRtlLocale,
  isValidLocale,
  LOCALE_META,
  LOCALE_STORAGE_KEY,
  readStoredLocale,
  translateKey,
} from './core';

export const I18nProvider: React.FC<{
  initialLocale?: SupportedLocale;
  children: React.ReactNode;
}> = ({ initialLocale, children }) => {
  const [locale, setLocaleState] = useState<SupportedLocale>(() =>
    initialLocale && isValidLocale(initialLocale) ? initialLocale : readStoredLocale()
  );

  useEffect(() => {
    if (initialLocale && isValidLocale(initialLocale)) {
      setLocaleState(initialLocale);
    }
  }, [initialLocale]);

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = locale;
      document.documentElement.dir = LOCALE_META[locale].dir;
    }
    try {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, locale);
    } catch {
      // ignore storage quota
    }
  }, [locale]);

  const setLocale = useCallback(async (next: SupportedLocale, syncRemote = true) => {
    if (!isValidLocale(next)) return;
    setLocaleState(next);
    if (typeof document !== 'undefined') {
      document.documentElement.lang = next;
      document.documentElement.dir = LOCALE_META[next].dir;
    }
    try {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
    } catch {
      // ignore
    }
    if (syncRemote && typeof window !== 'undefined' && window.localStorage.getItem('access_token')) {
      try {
        await api.put('/notifications/preferences', { preferred_locale: next });
      } catch {
        // non-blocking preference sync
      }
    }
  }, []);

  const t = useCallback(
    (key: string, vars?: Record<string, string | number>) => translateKey(locale, key, vars),
    [locale]
  );

  const translateErrorCode = useCallback(
    (code: string, fallback?: string) => {
      const resolved = translateKey(locale, `errors.${code}`);
      if (resolved !== `errors.${code}`) return resolved;
      return fallback || translateKey(locale, 'errors.DEFAULT');
    },
    [locale]
  );

  const value = useMemo<I18nContextValue>(
    () => ({
      locale,
      dir: LOCALE_META[locale].dir,
      isRtl: isRtlLocale(locale),
      setLocale,
      t,
      translateErrorCode,
    }),
    [locale, setLocale, t, translateErrorCode]
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
};
