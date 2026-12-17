/**
 * NotFoundPage (QA #27):
 * - Abgemeldet: klare Links zu Login (/login), Startseite (/landing) & Zurueck-Button
 * - Demo-Modus aktiv: sichtbarer Demo-Hinweis + DemoBanner
 * - Angemeldet (Admin / Mitarbeiter): Einbindung in MainLayout + passende Startroute (/cockpit vs. /dashboard)
 */

import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { I18nProvider } from '../../i18n';
import { setCachedDemoMode } from '../../components/layout/demoUtils';
import type { AuthUser } from '../../types';

interface MockAuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isAdmin: boolean;
  isBackoffice: boolean;
  isReadOnly: boolean;
  canStampTime: boolean;
  canToggleOwnStamping: boolean;
  startroute: string;
  checkAuth: () => Promise<void>;
  logout: () => Promise<void>;
}

const { mockAuth } = vi.hoisted<{ mockAuth: MockAuthState }>(() => ({
  mockAuth: {
    user: null,
    isAuthenticated: false,
    isLoading: false,
    isAdmin: false,
    isBackoffice: false,
    isReadOnly: false,
    canStampTime: false,
    canToggleOwnStamping: false,
    startroute: '/dashboard',
    checkAuth: async () => undefined,
    logout: async () => undefined,
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => mockAuth,
  };
});

import { NotFoundPage } from '../NotFoundPage';

function renderAt(path: string): string {
  return renderToStaticMarkup(
    <I18nProvider initialLocale="de">
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>
  );
}

describe('NotFoundPage (QA #27)', () => {
  beforeEach(() => {
    setCachedDemoMode(false);
    Object.assign(mockAuth, {
      user: null,
      isAuthenticated: false,
      isLoading: false,
      isAdmin: false,
      isBackoffice: false,
      isReadOnly: false,
      canStampTime: false,
      canToggleOwnStamping: false,
      startroute: '/dashboard',
    });
  });

  it('rendert abgemeldet klare Rueckkehr-Links zu Login, Startseite und Zurueck ohne Demo-Hinweis', () => {
    const html = renderAt('/gibt-es-nicht');

    expect(html).toContain('data-testid="not-found-page"');
    expect(html).toContain('404');
    expect(html).toContain('Seite nicht gefunden');
    expect(html).toContain('/gibt-es-nicht');
    expect(html).toContain('href="/login"');
    expect(html).toContain('Zum Login');
    expect(html).toContain('href="/landing"');
    expect(html).toContain('Zur Startseite');
    expect(html).toContain('data-testid="not-found-back-button"');
    expect(html).toContain('data-testid="color-mode-toggle"');
    expect(html).not.toContain('data-testid="not-found-demo-hint"');
  });

  it('zeigt im Demo-Modus fuer abgemeldete Nutzende einen Demo-Hinweis an', () => {
    setCachedDemoMode(true);
    try {
      const html = renderAt('/unbekannt-demo');
      expect(html).toContain('data-testid="not-found-demo-hint"');
      expect(html).toContain('Demo-Modus aktiv:');
      expect(html).toContain('href="/login"');
      expect(html).toContain('href="/landing"');
    } finally {
      setCachedDemoMode(false);
    }
  });

  it('bindet angemeldete Backoffice-Konten in MainLayout mit Leitstellen-Link ein', () => {
    Object.assign(mockAuth, {
      user: {
        id: '11111111-1111-1111-1111-111111111111',
        email: 'admin@example.com',
        vorname: 'Ada',
        nachname: 'Admin',
        rolle: 'admin',
        tenant_id: '22222222-2222-2222-2222-222222222222',
        erfasst_eigene_zeit: false,
      },
      isAuthenticated: true,
      isAdmin: true,
      isBackoffice: true,
      startroute: '/cockpit',
    });

    const html = renderAt('/veraltete-route');

    expect(html).toContain('id="hauptinhalt"');
    expect(html).toContain('data-testid="not-found-home-link"');
    expect(html).toContain('href="/cockpit"');
    expect(html).toContain('Zur Leitstelle');
    expect(html).toContain('href="/hilfe"');
    expect(html).not.toContain('data-testid="not-found-login-link"');
  });

  it('bindet angemeldete Mitarbeitende in MainLayout mit Dashboard-Startroute ein', () => {
    Object.assign(mockAuth, {
      user: {
        id: '33333333-3333-3333-3333-333333333333',
        email: 'max@example.com',
        vorname: 'Max',
        nachname: 'Muster',
        rolle: 'mitarbeiter',
        tenant_id: '22222222-2222-2222-2222-222222222222',
        erfasst_eigene_zeit: true,
      },
      isAuthenticated: true,
      isAdmin: false,
      isBackoffice: false,
      canStampTime: true,
      startroute: '/dashboard',
    });

    const html = renderAt('/falscher-pfad');

    expect(html).toContain('id="hauptinhalt"');
    expect(html).toContain('href="/dashboard"');
    expect(html).toContain('Zur Startseite');
    expect(html).toContain('href="/hilfe"');
  });
});
