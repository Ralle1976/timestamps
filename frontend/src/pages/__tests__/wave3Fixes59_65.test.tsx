import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { AxiosError, AxiosHeaders } from 'axios';
import { I18nProvider } from '../../i18n';
import type {
  KolonneMember,
  KolonneResponse,
  MatrixLegendeEintrag,
  MatrixStatus,
  TeamMatrix as TeamMatrixTyp,
} from '../../types';
import type { PeriodenCockpitZeile } from '../../services/monatsabschlussService';
import type { PlanResponse } from '../../services/schichtplanService';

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
      currentStatus: 'checked_out' as const,
      todayEntries: [],
      isLoading: false,
      isClockingIn: false,
      clockIn: vi.fn(),
      clockOut: vi.fn(),
      startPause: vi.fn(),
      endPause: vi.fn(),
      fetchStatus: vi.fn(),
      fetchTodayEntries: vi.fn(),
      selectedTimezone: 'Europe/Berlin',
      setSelectedTimezone: vi.fn(),
    }),
    useGpsStamp: () => ({
      policy: null,
      platform: 'desktop',
      consentChoice: null,
      promptOpen: false,
      isCapturingGps: false,
      resolveGpsCapture: vi.fn(),
      confirmAllow: vi.fn(),
      confirmSkip: vi.fn(),
      cancelPrompt: vi.fn(),
      setConsentPreference: vi.fn(),
    }),
  };
});

import { DashboardPage } from '../DashboardPage';
import { CockpitRowActions } from '../MonatsabschlussPage';
import {
  arbzgZeilenKey,
  isArbzgZeileBestaetigt,
  setArbzgZeileBestaetigt,
} from '../monatsabschlussUtils';
import { createSchichtplanLoader, ladeTeamMitgliederParallel } from '../schichtplanLoader';
import { fetchMeinKontoOrError } from '../urlaubskontoUtils';
import { TeamMatrix } from '../../components/kalender/TeamMatrix';
import { AnalyticsTabBar } from '../../components/analytics/AnalyticsTabBar';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';

const LEGENDE = Object.fromEntries(
  (
    ['vollstaendig', 'offen', 'unvollstaendig', 'arbzg', 'fehlt', 'abwesend', 'frei', 'zukunft'] as MatrixStatus[]
  ).map((status) => [status, { label: status, ton: 'grau', beschreibung: `Beschreibung ${status}` }]),
) as Record<MatrixStatus, MatrixLegendeEintrag>;

describe('Wave 3 Frontend Fixes (#59–#65 & #56)', () => {
  beforeEach(() => {
    authState.user.rolle = 'mitarbeiter';
    authState.user.erfassungsmodus = 'kommen_gehen';
    authState.user.kolonnen = [{ id: 'kol-1', name: 'Kolonne Nord' }];
    authState.isAdmin = false;
    authState.isKolonnenführer = false;
    moduleFlagsState.istAktiv = () => true;
  });

  it('#59 PresetOnboardingDialog erzwingt max-h-[90dvh], flex-col, scrollbaren Body und Body-Scroll-Lock', () => {
    const src = readFileSync(
      path.resolve(import.meta.dirname, '../../components/branchen/PresetOnboardingDialog.tsx'),
      'utf8',
    );
    expect(src).toContain('max-h-[90dvh]');
    expect(src).toContain('flex-col overflow-hidden');
    expect(src).toContain('min-h-0 flex-1 overflow-y-auto');
    expect(src).toContain("document.body.style.overflow = 'hidden'");
  });

  it('#60 & #65 TeamMatrix kapselt Tabellenbreite mobil sicher und rendert button-Zellen statt nur title auf td', () => {
    const matrix: TeamMatrixTyp = {
      von_datum: '2026-12-01',
      bis_datum: '2026-12-02',
      tage: [
        { datum: '2026-12-01', wochentag: 'Di', ist_wochenende: false, ist_heute: false, ist_feiertag: false },
        { datum: '2026-12-02', wochentag: 'Mi', ist_wochenende: false, ist_heute: false, ist_feiertag: false },
      ],
      mitarbeiter: [
        {
          id: 'u1',
          name: 'Lukas Becker',
          kolonne_id: 'k1',
          kolonne_name: 'Kolonne Nord',
          tage: {
            '2026-12-01': {
              status: 'arbzg',
              netto_stunden: 10.5,
              pausen_minuten: 30,
              fehlbuchungen: ['Pause zu kurz'],
              hinweise: ['ArbZG §4 Hinweis'],
              export_gesperrt: true,
              export_sperre_grund: 'Offener Korrekturantrag',
              korrektur_offen: 1,
            },
          },
        },
      ],
      legende: LEGENDE,
      generiert_am: '2026-12-17T00:00:00Z',
    };

    const html = renderToStaticMarkup(
      <MemoryRouter>
        <TeamMatrix matrix={matrix} />
      </MemoryRouter>,
    );

    expect(html).toContain('min-w-0 w-full max-w-full space-y-4');
    expect(html).toContain('relative w-full max-w-full min-w-0 overflow-x-auto');
    expect(html).toContain('data-testid="team-matrix-zelle-u1-2026-12-01"');
    expect(html).toContain('<button type="button"');
    expect(html).toContain('Lukas Becker, Di 01.12.2026');
  });

  it('#61 DashboardPage zeigt Erfassungsmodus-Hinweis genau 1x (auch bei Kolonne) und nur sichtbare Steuerelemente im Leitfaden', () => {
    // 1) Normaler Kommen/Gehen-Mitarbeiter ohne TeamSelector
    const kommaHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/dashboard']}>
        <I18nProvider initialLocale="de">
          <DashboardPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(kommaHtml.match(/Zugewiesener Erfassungsmodus:/g)).toHaveLength(1);
    expect(kommaHtml).not.toContain('Zugewiesener Buchungsmodus:');
    expect(kommaHtml).toContain('Arbeit starten (Kommen)');
    expect(kommaHtml).not.toContain('Kolonne wählen');

    // 2) Kolonnen-Modus: keine Doppelung durch KolonneModusForm ("Zugewiesener Buchungsmodus:")
    authState.user.erfassungsmodus = 'kolonne';
    const kolonneHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/dashboard']}>
        <I18nProvider initialLocale="de">
          <DashboardPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(kolonneHtml.match(/Zugewiesener Erfassungsmodus:/g)).toHaveLength(1);
    expect(kolonneHtml).not.toContain('Zugewiesener Buchungsmodus:');
  });

  it('#62 SchichtplanPage-Loader ruft getTeamMembers parallel (Promise.all) statt seriell auf und dedupliziert Anfragen', async () => {
    const teams: KolonneResponse[] = [
      { id: 't1', name: 'Kolonne A', is_active: true, created_at: '' },
      { id: 't2', name: 'Kolonne B', is_active: true, created_at: '' },
      { id: 't3', name: 'Kolonne C', is_active: true, created_at: '' },
      { id: 't2', name: 'Kolonne B Duplikat', is_active: true, created_at: '' },
    ];

    const pending: Record<string, (val: KolonneMember[]) => void> = {};
    const started: string[] = [];

    const fetchMembers = vi.fn((teamId: string) => {
      started.push(teamId);
      return new Promise<KolonneMember[]>((resolve) => {
        pending[teamId] = resolve;
      });
    });

    const parallelPromise = ladeTeamMitgliederParallel(teams, fetchMembers);

    // Alle 3 eindeutigen Teams muessen sofort gestartet sein, BEVOR irgendein Promise aufgeloest wurde!
    expect(started).toEqual(['t1', 't2', 't3']);
    expect(fetchMembers).toHaveBeenCalledTimes(3);

    pending['t3']([{ id: 'm3', name: 'Clara' } as KolonneMember]);
    pending['t1']([{ id: 'm1', name: 'Anton' } as KolonneMember]);
    pending['t2']([
      { id: 'm1', name: 'Anton' } as KolonneMember, // Duplikat ueber zwei Kolonnen
      { id: 'm2', name: 'Berta' } as KolonneMember,
    ]);

    const result = await parallelPromise;
    expect(result.map((p) => p.id)).toEqual(['m1', 'm2', 'm3']);

    // Deduplizierung & Request-Guard beim Initial-Mount + Zeitraumwechsel
    let resolvePlan1!: (p: PlanResponse) => void;
    let resolvePlan2!: (p: PlanResponse) => void;
    const getPlan = vi
      .fn()
      .mockImplementationOnce(
        () =>
          new Promise<PlanResponse>((r) => {
            resolvePlan1 = r;
          }),
      )
      .mockImplementationOnce(
        () =>
          new Promise<PlanResponse>((r) => {
            resolvePlan2 = r;
          }),
      );
    const getTeamMembersMock = vi.fn(async () => [{ id: 'm1', name: 'Anton' } as KolonneMember]);
    const getActiveTeamsMock = vi.fn(async () => [teams[0], teams[1]]);

    const loader = createSchichtplanLoader({
      getPlan,
      getDefinitionen: vi.fn(async () => []),
      getZyklen: vi.fn(async () => []),
      getGruppen: vi.fn(async () => []),
      getActiveTeams: getActiveTeamsMock,
      getTeamMembers: getTeamMembersMock,
      getMitarbeiterListe: vi.fn(async () => []),
    });

    // Doppelter Mount mit identischem Zeitraum -> genau 1 In-Flight-Request
    const p1a = loader.load({ von: '2026-12-01', bis: '2026-12-14', isAdmin: false });
    const p1b = loader.load({ von: '2026-12-01', bis: '2026-12-14', isAdmin: false });
    expect(getPlan).toHaveBeenCalledTimes(1);

    // Zeitraumwechsel bevor p1 fertig ist -> p1 wird als stale markiert
    const p2 = loader.load({ von: '2026-12-15', bis: '2026-12-28', isAdmin: false });
    expect(getPlan).toHaveBeenCalledTimes(2);

    resolvePlan2({
      von: '2026-12-15',
      bis: '2026-12-28',
      beginntag_prinzip: 'schichtbeginn',
      tage: [],
      definitionen: [],
      zuordnungen: [],
    });
    resolvePlan1({
      von: '2026-12-01',
      bis: '2026-12-14',
      beginntag_prinzip: 'schichtbeginn',
      tage: [],
      definitionen: [],
      zuordnungen: [],
    });

    const [r1a, r1b, r2] = await Promise.all([p1a, p1b, p2]);
    expect(r1a.stale).toBe(true);
    expect(r1b.stale).toBe(true);
    expect(r2.stale).toBe(false);
    // Stammdaten/Teams wurden nur 1x parallel abgefragt, nicht bei Zeitraumwechsel erneut
    expect(getActiveTeamsMock).toHaveBeenCalledTimes(1);
    expect(getTeamMembersMock).toHaveBeenCalledTimes(2);
  });

  it('#63 MonatsabschlussPage: ArbZG-Bestaetigung gilt strikt je Zeile (user_id-monat); Anhaken von Zeile A schaltet Zeile B nicht frei', () => {
    const mapInitial = {};
    const mapNachA = setArbzgZeileBestaetigt(mapInitial, 'user-a', 12, true);

    expect(arbzgZeilenKey('user-a', 12)).toBe('user-a-12');
    expect(isArbzgZeileBestaetigt(mapNachA, 'user-a', 12)).toBe(true);
    expect(isArbzgZeileBestaetigt(mapNachA, 'user-b', 12)).toBe(false);
    expect(isArbzgZeileBestaetigt(mapNachA, 'user-a', 11)).toBe(false);

    const zeileA: PeriodenCockpitZeile = {
      user_id: 'user-a',
      name: 'Anton Bau',
      stufe: 'mitarbeiter',
      periode_status: 'OPEN',
      ist_festgehalt: false,
      employment_type: 'vollzeit',
      arbzg_bestaetigt: false,
      r8_blocker_count: 0,
      r8_blocker_codes: [],
    };
    const zeileB: PeriodenCockpitZeile = {
      ...zeileA,
      user_id: 'user-b',
      name: 'Berta Tiefbau',
    };

    const htmlA = renderToStaticMarkup(
      <CockpitRowActions
        zeile={zeileA}
        monat={12}
        canWriteLohn
        inlineOffen={false}
        arbzgOkByRow={mapNachA}
        busy={null}
        onToggleCheckliste={vi.fn()}
        onToggleArbzg={vi.fn()}
        onPruefen={vi.fn()}
        onFestschreiben={vi.fn()}
      />,
    );
    const htmlB = renderToStaticMarkup(
      <CockpitRowActions
        zeile={zeileB}
        monat={12}
        canWriteLohn
        inlineOffen={false}
        arbzgOkByRow={mapNachA}
        busy={null}
        onToggleCheckliste={vi.fn()}
        onToggleArbzg={vi.fn()}
        onPruefen={vi.fn()}
        onFestschreiben={vi.fn()}
      />,
    );

    const pruefenBtnAMatch = htmlA.match(/<button[^>]*data-testid="d6-pruefen-btn-user-a-12"[^>]*>/)?.[0] ?? '';
    expect(htmlA).toContain('data-testid="d6-arbzg-check-user-a-12"');
    expect(htmlA).toContain('checked=""');
    expect(pruefenBtnAMatch).not.toBe('');
    expect(pruefenBtnAMatch).not.toContain('disabled=""');

    const pruefenBtnBMatch = htmlB.match(/<button[^>]*data-testid="d6-pruefen-btn-user-b-12"[^>]*>/)?.[0] ?? '';
    expect(htmlB).toContain('data-testid="d6-arbzg-check-user-b-12"');
    expect(htmlB).not.toContain('checked=""');
    expect(pruefenBtnBMatch).not.toBe('');
    expect(pruefenBtnBMatch).toContain('disabled=""');
  });

  it('#64 Unbenutzte ZielgruppenPortfolioCard ist entfernt und AnalyticsTabBar setzt data-testid auf Gesamtuebersicht', () => {
    const legacyCardPath = path.resolve(
      import.meta.dirname,
      '../../components/analytics/ZielgruppenPortfolioCard.tsx',
    );
    expect(existsSync(legacyCardPath)).toBe(false);

    const tabBarHtml = renderToStaticMarkup(
      <AnalyticsTabBar
        tab="uebersicht"
        onSelect={vi.fn()}
        canViewTeamAnalytics
        isKolonnenfuehrer={false}
        isAdmin
        isPruefer={false}
        gpsLabel="GPS-Routen"
      />,
    );
    expect(tabBarHtml).toContain('data-testid="analytics-tab-uebersicht"');
    expect(tabBarHtml).toContain('data-testid="analytics-tab-zeitkarte"');
  });

  it('#56 Urlaubskonto unterscheidet 404 (kein Konto) von 5xx/Netzwerkfehler (klare Fehlermeldung)', async () => {
    const err404 = new AxiosError('Not Found', 'ERR_BAD_REQUEST', undefined, undefined, {
      status: 404,
      statusText: 'Not Found',
      headers: new AxiosHeaders(),
      config: { headers: new AxiosHeaders() },
      data: { detail: 'Kein Urlaubskonto gefunden' },
    });
    const res404 = await fetchMeinKontoOrError(2026, async () => {
      throw err404;
    });
    expect(res404).toEqual({ konto: null, fehler: '' });

    const err500 = new AxiosError('Internal Server Error', 'ERR_BAD_RESPONSE', undefined, undefined, {
      status: 500,
      statusText: 'Internal Server Error',
      headers: new AxiosHeaders(),
      config: { headers: new AxiosHeaders() },
      data: {},
    });
    const res500 = await fetchMeinKontoOrError(2026, async () => {
      throw err500;
    });
    expect(res500.konto).toBeNull();
    expect(res500.fehler).toContain('HTTP 500');

    const errNet = new AxiosError('Network Error', 'ERR_NETWORK');
    const resNet = await fetchMeinKontoOrError(2026, async () => {
      throw errNet;
    });
    expect(resNet.konto).toBeNull();
    expect(resNet.fehler).toContain('nicht erreichbar');
  });
});
