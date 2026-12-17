import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';

const { authState, moduleFlagsState } = vi.hoisted(() => ({
  authState: {
    user: {
      id: 'u-1',
      email: 'mitarbeiter@demo.local',
      vorname: 'Lukas',
      nachname: 'Becker',
      rolle: 'mitarbeiter' as string,
      erfassungsmodus: 'kommen_gehen' as
        | 'kommen_gehen'
        | 'auftragsbezogen'
        | 'kolonne'
        | 'multikolonne'
        | undefined,
      kolonne_id: 'kol-1',
      kolonnen: [{ id: 'kol-1', name: 'Kolonne Nord' }],
      tenant_id: 't-1',
      erfasst_eigene_zeit: true,
    },
    isAuthenticated: true,
    isLoading: false,
    isAdmin: false,
    isKolonnenführer: false,
    isBackoffice: false,
    isReadOnly: false,
    canToggleOwnStamping: true,
    canStampTime: true,
    startroute: '/dashboard',
    checkAuth: vi.fn(),
    logout: vi.fn(),
    demoLogin: vi.fn(),
  },
  moduleFlagsState: {
    geladen: true,
    istAktiv: (() => true) as (flag: string) => boolean,
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => authState,
    useModuleFlags: () => moduleFlagsState,
    useSyncStatus: () => ({
      status: 'online' as const,
      pendingOperations: 0,
      unresolvedConflicts: 0,
      lastSyncAt: null,
      syncNow: vi.fn(),
    }),
    useTimeEntry: () => ({
      currentStatus: null,
      todayEntries: [],
      isLoading: false,
      isClockingIn: false,
      clockIn: vi.fn(),
      clockOut: vi.fn(),
      startPause: vi.fn(),
      endPause: vi.fn(),
      fetchStatus: vi.fn(),
      fetchTodayEntries: vi.fn(),
    }),
    useGpsStamp: () => ({
      policy: 'disabled',
      platform: 'desktop',
      consentChoice: null,
      promptOpen: false,
      resolveGpsCapture: vi.fn(),
      confirmAllow: vi.fn(),
      confirmSkip: vi.fn(),
      cancelPrompt: vi.fn(),
      setConsentPreference: vi.fn(),
    }),
  };
});

import { LandingPage } from '../LandingPage';
import { DemoLandingGuide } from '../../components/layout/DemoLandingGuide';
import { setCachedDemoMode } from '../../components/layout/demoUtils';
import { DashboardPage } from '../DashboardPage';
import { MonatsabschlussPage } from '../MonatsabschlussPage';
import { StundenzettelMatrix } from '../../components/stundenzettel/StundenzettelMatrix';
import type { Auftrag, StundenzettelDetail } from '../../types';

const STUNDENZETTEL_DETAIL: StundenzettelDetail = {
  id: 'b1',
  user_id: 'u-1',
  user_name: 'Lukas Becker',
  kw_start: '2026-12-07',
  status: 'entwurf',
  gesamt_stunden: '16.00',
  notiz: null,
  abgegeben_am: null,
  abgegeben_von_name: null,
  freigegeben_am: null,
  freigegeben_von_name: null,
  freigegeben_notiz: null,
  zurueckgegeben_am: null,
  zurueckgegeben_von_name: null,
  zurueckgabe_grund: null,
  storniert_am: null,
  storniert_von_name: null,
  storno_grund: null,
  erstellt_am: null,
  aktualisiert_am: null,
  positionen: [
    {
      id: 'p1',
      auftrag_id: 'a1',
      auftrag_nummer: 'A-1',
      auftrag_name: 'Neubau',
      wochentag: 0,
      stunden: '8.00',
      notiz: null,
    },
  ],
  tages_summen: ['8.00', '0.00', '0.00', '0.00', '0.00', '0.00', '0.00'],
  auftrag_summen: [{ auftrag_id: 'a1', stunden: '8.00' }],
};

const AUFTRAEGE: Auftrag[] = [
  {
    id: 'a1',
    tenant_id: 't-1',
    name: 'Neubau',
    nummer: 'A-1',
    status: 'aktiv' as Auftrag['status'],
    is_active: true,
    created_at: '',
    updated_at: '',
  },
];

describe('Käufer-Veto Polish Fixes (Landing, Dashboard, Monatsabschluss, StundenzettelMatrix)', () => {
  beforeEach(() => {
    authState.user.rolle = 'mitarbeiter';
    authState.user.erfassungsmodus = 'kommen_gehen';
    authState.isAdmin = false;
    authState.isKolonnenführer = false;
    authState.canStampTime = true;
    moduleFlagsState.istAktiv = () => true;
  });

  it('LandingPage & DemoLandingGuide vermeiden Entwickler-Jargon und verlinken sauber auf ?modus=kommen_gehen', () => {
    setCachedDemoMode(true);
    let landingHtml = '';
    let guideHtml = '';
    try {
      landingHtml = renderToStaticMarkup(
        <MemoryRouter>
          <I18nProvider initialLocale="de">
            <LandingPage />
          </I18nProvider>
        </MemoryRouter>
      );
      guideHtml = renderToStaticMarkup(
        <MemoryRouter>
          <I18nProvider initialLocale="de">
            <DemoLandingGuide />
          </I18nProvider>
        </MemoryRouter>
      );
    } finally {
      setCachedDemoMode(false);
    }

    for (const jargon of [
      'WebXR',
      'REST-API-Sandbox',
      'Sculta',
      'Erklärbär',
      'FastAPI',
      'SQLAlchemy',
      'Pydantic',
      'Offline-PWA-FIFO-Warteschlange',
      'pg_dump',
    ]) {
      expect(landingHtml).not.toContain(jargon);
      expect(guideHtml).not.toContain(jargon);
    }
    expect(landingHtml).toContain('Zeiterfassung fürs Handwerk');
    expect(landingHtml).toContain('Schnittstellen-Test');
    expect(landingHtml).toContain('3D-Leitstand');
    expect(landingHtml).not.toContain('?modus=zeit');
    expect(guideHtml).not.toContain('?modus=zeit');
  });

  it('DashboardPage zeigt MODUS_HINT genau einmal und ohne widerspruechlichen Umschalter-Text', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/dashboard']}>
        <I18nProvider initialLocale="de">
          <DashboardPage />
        </I18nProvider>
      </MemoryRouter>
    );
    const matches = html.match(/Zugewiesener Erfassungsmodus: Kommen \/ Gehen/g) ?? [];
    expect(matches).toHaveLength(1);
    expect(html).not.toContain('Wählen Sie oben zwischen einfacher Tageszeiterfassung');
    expect(html).toContain('Wie funktioniert dieser Bereich?');
  });

  it('DashboardPage zeigt Kolonnen-Auswahl auch bei erfassungsmodus === "kolonne" im Kommen/Gehen-Fallback', () => {
    authState.user.erfassungsmodus = 'kolonne';
    authState.isKolonnenführer = false;
    moduleFlagsState.istAktiv = (flag: string) => flag !== 'auftragsbuchung';

    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/dashboard']}>
        <I18nProvider initialLocale="de">
          <DashboardPage />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(html).toContain('Kolonne wählen');
    expect(html).toContain('Zugewiesener Erfassungsmodus: Kolonne (Teamauswahl)');
  });

  it('MonatsabschlussPage blendet Meine Monate fuer nicht-stempelberechtigte Admins aus und zeigt sie fuer Stempelberechtigte', () => {
    authState.user.rolle = 'admin';
    authState.isAdmin = true;
    authState.canStampTime = false;

    const adminHtml = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <MonatsabschlussPage />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(adminHtml).not.toContain('data-testid="d6-meine-monate"');
    expect(adminHtml).not.toContain('Meine Monate');

    authState.canStampTime = true;
    const stampHtml = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <MonatsabschlussPage />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(stampHtml).toContain('data-testid="d6-meine-monate"');
    expect(stampHtml).toContain('Meine Monate');
  });

  it('StundenzettelMatrix rendert die mobile Kartenansicht ohne Horizontal-Overflow', () => {
    const html = renderToStaticMarkup(
      <StundenzettelMatrix
        detail={STUNDENZETTEL_DETAIL}
        auftraege={AUFTRAEGE}
        editierbar
        speichert={false}
        onSpeichern={() => undefined}
      />
    );
    expect(html).toContain('data-testid="stundenzettel-matrix-mobil"');
    expect(html).toContain('Neubau Mo (Mobil)');
    expect(html).toContain('Wochensumme');
  });
});
