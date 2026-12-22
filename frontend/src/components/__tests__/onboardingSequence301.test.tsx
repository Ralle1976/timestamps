/**
 * #301: Branchen-Onboarding hat Vorrang vor der geführten Demo-Tour.
 * Prüft deterministische Serialisierung über deferAutoStart und isPresetOnboardingDismissed.
 */
import { beforeEach, describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { I18nProvider } from '../../i18n';
import { DemoTourOverlay } from '../layout/DemoTourOverlay';
import { isPresetOnboardingDismissed } from '../branchen/presetOnboardingStorage';

describe('Onboarding-Reihenfolge (#301)', () => {
  beforeEach(() => {
    const store = new Map<string, string>();
    Object.defineProperty(globalThis, 'sessionStorage', {
      configurable: true,
      value: {
        getItem: (k: string) => store.get(k) ?? null,
        setItem: (k: string, v: string) => void store.set(k, v),
        removeItem: (k: string) => void store.delete(k),
        clear: () => store.clear(),
      },
    });
  });

  it('erkennt ein noch nicht ausgelassenes Branchen-Onboarding korrekt', () => {
    expect(isPresetOnboardingDismissed()).toBe(false);
    sessionStorage.setItem('timestamps-preset-onboarding-ausgelassen', '1');
    expect(isPresetOnboardingDismissed()).toBe(true);
  });

  it('rendert DemoTourOverlay nicht vorab, wenn deferAutoStart aktiv ist', () => {
    const markup = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <DemoTourOverlay scope="app" active role="admin" deferAutoStart />
      </I18nProvider>
    );
    expect(markup).toBe('');
  });
});
