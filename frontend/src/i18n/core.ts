import { createContext, useContext } from 'react';
import de from '../locales/de.json';
import en from '../locales/en.json';
import pl from '../locales/pl.json';
import tr from '../locales/tr.json';
import el from '../locales/el.json';
import ar from '../locales/ar.json';
import type { SupportedLocale } from '../types';

export const SUPPORTED_LOCALES: readonly SupportedLocale[] = ['de', 'en', 'pl', 'tr', 'el', 'ar'] as const;

export const LOCALE_META: Record<SupportedLocale, { code: string; label: string; dir: 'ltr' | 'rtl' }> = {
  de: { code: 'DE', label: 'Deutsch', dir: 'ltr' },
  en: { code: 'EN', label: 'English', dir: 'ltr' },
  pl: { code: 'PL', label: 'Polski', dir: 'ltr' },
  tr: { code: 'TR', label: 'Türkçe', dir: 'ltr' },
  el: { code: 'EL', label: 'Ελληνικά', dir: 'ltr' },
  ar: { code: 'AR', label: 'العربية', dir: 'rtl' },
};

const DICTIONARIES: Record<SupportedLocale, Record<string, unknown>> = {
  de,
  en,
  pl,
  tr,
  el,
  ar,
};

export const LOCALE_STORAGE_KEY = 'timestamps_locale';

export function isValidLocale(val: unknown): val is SupportedLocale {
  return typeof val === 'string' && (SUPPORTED_LOCALES as readonly string[]).includes(val);
}

export function isRtlLocale(locale: SupportedLocale): boolean {
  return locale === 'ar';
}

function getNestedValue(obj: Record<string, unknown>, path: string): string | null {
  const parts = path.split('.');
  let cur: unknown = obj;
  for (const part of parts) {
    if (!cur || typeof cur !== 'object' || !(part in cur)) {
      return null;
    }
    cur = (cur as Record<string, unknown>)[part];
  }
  return typeof cur === 'string' ? cur : null;
}

function interpolate(template: string, vars?: Record<string, string | number>): string {
  if (!vars) return template;
  return template.replace(/\{\{(\w+)\}\}/g, (_, key) =>
    key in vars ? String(vars[key]) : `{{${key}}}`
  );
}

const ARABIC_CHAR_RE = /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]/;
const STRONG_LTR_RE = /[A-Za-z\u00C0-\u024F]/;

function ensureRtlLeadForMixedArabic(text: string): string {
  if (!ARABIC_CHAR_RE.test(text)) return text;
  for (const ch of text) {
    if (ARABIC_CHAR_RE.test(ch)) return text;
    if (STRONG_LTR_RE.test(ch)) return `\u200F${text}`;
  }
  return text;
}

export function translateKey(
  locale: SupportedLocale,
  key: string,
  vars?: Record<string, string | number>
): string {
  const localized = getNestedValue(DICTIONARIES[locale], key);
  if (localized !== null) {
    const out = interpolate(localized, vars);
    return locale === 'ar' ? ensureRtlLeadForMixedArabic(out) : out;
  }
  const fallback = getNestedValue(DICTIONARIES.de, key);
  if (fallback !== null) return interpolate(fallback, vars);
  return key;
}

export interface I18nContextValue {
  locale: SupportedLocale;
  dir: 'ltr' | 'rtl';
  isRtl: boolean;
  setLocale: (next: SupportedLocale, syncRemote?: boolean) => Promise<void>;
  t: (key: string, vars?: Record<string, string | number>) => string;
  translateErrorCode: (code: string, fallback?: string) => string;
}

export const I18nContext = createContext<I18nContextValue>({
  locale: 'de',
  dir: 'ltr',
  isRtl: false,
  setLocale: async () => {},
  t: (key, vars) => translateKey('de', key, vars),
  translateErrorCode: (code, fallback) =>
    translateKey('de', `errors.${code}`) !== `errors.${code}`
      ? translateKey('de', `errors.${code}`)
      : fallback || code,
});

export function readStoredLocale(): SupportedLocale {
  if (typeof window === 'undefined') return 'de';
  try {
    const raw = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    if (isValidLocale(raw)) return raw;
  } catch {
    // ignore storage access issues
  }
  return 'de';
}

export function useI18n(): I18nContextValue {
  return useContext(I18nContext);
}
