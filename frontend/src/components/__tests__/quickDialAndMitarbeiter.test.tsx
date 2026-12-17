import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';

const { mockAuth, mockFlags } = vi.hoisted(() => ({
  mockAuth: {
    user: {
      id: 'u-emp',
      email: 'mitarbeiter@example.com',
      vorname: 'Lukas',
      nachname: 'Becker',
      rolle: 'mitarbeiter',
      erfasst_eigene_zeit: true,
    },
    isAdmin: false,
    isKolonnenführer: false,
    canStampTime: true,
  },
  mockFlags: {
    geladen: true,
    stempeluhr: true,
  },
}));

vi.mock('../../hooks', () => ({
  useAuth: () => mockAuth,
  useModuleFlags: () => ({
    geladen: mockFlags.geladen,
    istAktiv: (flag: string) => (flag === 'stempeluhr' ? mockFlags.stempeluhr : true),
  }),
  useTimeEntry: () => ({
    currentStatus: 'checked_out',
    isClockingIn: false,
    clockIn: vi.fn(),
  }),
  useMeineZeitStatus: () => null,
  useGpsStamp: () => ({
    policy: null,
    platform: 'desktop',
    promptOpen: false,
    resolveGpsCapture: vi.fn(async () => ({})),
    confirmAllow: vi.fn(),
    confirmSkip: vi.fn(),
    cancelPrompt: vi.fn(),
  }),
}));

import { QuickStampDial } from '../time/QuickStampDial';
import { DemoScenarioGuide } from '../layout/DemoScenarioGuide';
import { HilfePage } from '../../pages/HilfePage';

describe('Schnellwahl-Stern (QuickStampDial), Szenario-Guide & Video-Hilfe', () => {
  it('zeigt den Schnellwahl-Sternchen-Button fuer stempelnde Rollen und versteckt ihn fuer Admins', () => {
    Object.assign(mockAuth, {
      user: {
        id: 'u-emp',
        email: 'mitarbeiter@example.com',
        vorname: 'Lukas',
        nachname: 'Becker',
        rolle: 'mitarbeiter',
        erfasst_eigene_zeit: true,
      },
      isAdmin: false,
      isKolonnenführer: false,
      canStampTime: true,
    });

    const empHtml = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <QuickStampDial />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(empHtml).toContain('data-testid="quick-stamp-dial-trigger"');
    expect(empHtml).toContain('Schnellwahl-Sternchen');

    Object.assign(mockAuth, {
      user: {
        id: 'u-adm',
        email: 'admin@example.com',
        vorname: 'Thomas',
        nachname: 'Weber',
        rolle: 'admin',
        erfasst_eigene_zeit: false,
      },
      isAdmin: true,
      isKolonnenführer: false,
      canStampTime: false,
    });

    const admHtml = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <QuickStampDial />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(admHtml).toBe('');

    Object.assign(mockAuth, {
      user: {
        id: 'u-emp',
        email: 'mitarbeiter@example.com',
        vorname: 'Lukas',
        nachname: 'Becker',
        rolle: 'mitarbeiter',
        erfasst_eigene_zeit: true,
      },
      isAdmin: false,
      isKolonnenführer: false,
      canStampTime: true,
    });
    mockFlags.stempeluhr = false;
    const disabledHtml = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <QuickStampDial />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(disabledHtml).toBe('');
    mockFlags.stempeluhr = true;
  });

  it('rendert alle Video-Anleitungen und praxistaugliche Anleitungsbegriffe auf /hilfe', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <HilfePage />
        </I18nProvider>
      </MemoryRouter>
    );

    expect(html).toContain('data-testid="hilfe-video-section"');
    expect(html).toContain('/videos/01-mitarbeiter-stempeln.webm');
    expect(html).toContain('/videos/02-auftrag-und-vortag.webm');
    expect(html).toContain('/videos/03-kolonne-team-stempeln.webm');
    expect(html).toContain('/videos/04-admin-komplettablauf.webm');
    expect(html).toContain('/videos/05-multikolonne-auswertung.webm');
    expect(html).not.toContain('Schicht-B-Buchung');
    expect(html).not.toContain('Mitarbeiter-ID und Gueltigkeitszeitraum');
  });

  it('rendert DemoScenarioGuide im offenen Zustand nicht standardmaessig blockierend', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <DemoScenarioGuide />
      </MemoryRouter>
    );
    expect(html).toBe('');
  });
});
