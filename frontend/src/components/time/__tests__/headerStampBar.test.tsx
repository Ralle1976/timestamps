/**
 * HeaderStampBar × Modul-Flag „Stempeluhr" (GitHub #43).
 *
 * Ein Mandant ohne Modul „Stempeluhr" bekommt keine Stempelleiste im Header.
 * Bis der Modul-Stand geladen ist, bleibt die Leiste wie vorher sichtbar
 * (fail-open, analog ProtectedRoute).
 */
import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { I18nProvider } from '../../../i18n';

const { authState, timeState, gpsState, flagsState } = vi.hoisted(() => ({
  authState: {
    user: { erfassungsmodus: 'kommen_gehen' },
    isAuthenticated: true,
    isAdmin: false,
    canStampTime: true,
  },
  timeState: {
    currentStatus: 'checked_out',
    isClockingIn: false,
    clockIn: vi.fn(),
  },
  gpsState: {
    policy: null,
    platform: 'desktop',
    promptOpen: false,
    resolveGpsCapture: vi.fn(),
    confirmAllow: vi.fn(),
    confirmSkip: vi.fn(),
    cancelPrompt: vi.fn(),
  },
  flagsState: {
    geladen: true,
    flags: {} as Record<string, boolean>,
    istAktiv: (flag: string) => flagsState.flags[flag] !== false,
  },
}));

vi.mock('../../../hooks', () => ({
  useAuth: () => authState,
  useTimeEntry: () => timeState,
  useGpsStamp: () => gpsState,
  useModuleFlags: () => flagsState,
  useMeineZeitStatus: () => null,
}));

import { HeaderStampBar } from '../HeaderStampBar';

const renderBar = () =>
  renderToStaticMarkup(
    <I18nProvider initialLocale="de">
      <HeaderStampBar />
    </I18nProvider>,
  );

describe('HeaderStampBar beim abgeschalteten Modul Stempeluhr', () => {
  beforeEach(() => {
    authState.isAuthenticated = true;
    authState.isAdmin = false;
    authState.canStampTime = true;
    authState.user = { erfassungsmodus: 'kommen_gehen' };
    flagsState.geladen = true;
    flagsState.flags = {};
  });

  it('bleibt sichtbar, solange der Modul-Stand nicht geladen ist', () => {
    flagsState.geladen = false;
    flagsState.flags = { stempeluhr: false };

    expect(renderBar()).toContain('data-testid="header-stamp-primary"');
  });

  it('zeigt die Stempelleiste bei aktivem Modul', () => {
    expect(renderBar()).toContain('data-testid="header-stamp-primary"');
  });

  it('verschwindet, wenn das Modul Stempeluhr abgeschaltet ist', () => {
    flagsState.flags = { stempeluhr: false };

    expect(renderBar()).toBe('');
  });

  it('bleibt sichtbar, wenn nur ein anderes Modul abgeschaltet ist', () => {
    flagsState.flags = { kiosk: false };

    expect(renderBar()).toContain('data-testid="header-stamp-primary"');
  });
});
