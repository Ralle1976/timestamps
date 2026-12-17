import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { createRoutesFromElements, MemoryRouter } from 'react-router-dom';
import type { AuthUser, BerechtigungsProfil, ModuleFlags, UserRole } from '../../types';
import { darfAuswertungExportieren } from '../../types';

interface MockAuthState {
  user: AuthUser;
  isAdmin: boolean;
  isKolonnenführer: boolean;
  isBackoffice: boolean;
  isReadOnly: boolean;
  canStampTime: boolean;
  canToggleOwnStamping: boolean;
  canExportAnalytics: boolean;
}

const { mockAuth, mockFlags } = vi.hoisted<{
  mockAuth: MockAuthState;
  mockFlags: { flags: Partial<ModuleFlags>; geladen: boolean; istAktiv: (flag: keyof ModuleFlags) => boolean };
}>(() => ({
  mockAuth: {
    user: {
      id: 'u-1',
      email: 'admin@example.com',
      vorname: 'Sabine',
      nachname: 'Admin',
      rolle: 'admin',
      tenant_id: 't-1',
      erfasst_eigene_zeit: false,
    },
    isAdmin: true,
    isKolonnenführer: false,
    isBackoffice: true,
    isReadOnly: false,
    canStampTime: false,
    canToggleOwnStamping: false,
    canExportAnalytics: true,
  },
  mockFlags: {
    flags: {},
    geladen: true,
    istAktiv: () => true,
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => ({
      ...mockAuth,
      isAuthenticated: true,
      isLoading: false,
      error: null,
      checkAuth: vi.fn(),
      setUser: vi.fn(),
    }),
    useModuleFlags: () => mockFlags,
    useCockpitKpi: () => ({
      kpi: null,
      laedt: false,
      fehler: null,
      veraltet: false,
      neuLaden: vi.fn(),
    }),
    useTimeEntry: () => ({
      currentStatus: 'checked_out',
      dashboardStats: {
        today_hours: 0,
        today_work_hours: 0,
        today_pause_hours: 0,
        week_hours: 0,
        month_hours: 0,
        current_status: 'checked_out',
      },
      isClockingIn: false,
      clockIn: vi.fn(),
    }),
  };
});

vi.mock('../../layouts', () => ({
  MainLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

import { ProtectedRoute } from '../../components/auth';
import { ms13Routes } from '../ms13Routes';
import { planningAndAdminRoutes } from '../planningAndAdminRoutes';
import { coreAppRoutes } from '../coreAppRoutes';
import { StundenzettelPage } from '../../pages/StundenzettelPage';
import { StundenzettelAktionen } from '../../components/stundenzettel/StundenzettelAktionen';
import { AnalyticsPage } from '../../pages/AnalyticsPage';
import { CockpitPage } from '../../pages/CockpitPage';
import { MerkmalePage } from '../../pages/MerkmalePage';
import { MitarbeiterPage } from '../../pages/MitarbeiterPage';
import { ArbeitsunfaellePage } from '../../pages/ArbeitsunfaellePage';
import { UnfallDetail } from '../../components/arbeitsunfall/UnfallDetail';
import Werkzeugleiste from '../../components/planungstafel/workbench/Werkzeugleiste';

function setRole(
  rolle: UserRole,
  opts: { canStamp?: boolean; perms?: Partial<BerechtigungsProfil> } = {},
) {
  const canStamp = opts.canStamp ?? (rolle === 'mitarbeiter' || rolle === 'kolonnenführer');
  const user: AuthUser = {
    id: `u-${rolle}`,
    email: `${rolle}@example.com`,
    vorname: 'Test',
    nachname: rolle,
    rolle,
    tenant_id: 't-1',
    erfasst_eigene_zeit: canStamp,
    ...(opts.perms ? { effektive_berechtigungen: opts.perms as BerechtigungsProfil } : {}),
  };
  mockAuth.user = user;
  mockAuth.isAdmin = rolle === 'admin';
  mockAuth.isKolonnenführer = rolle === 'kolonnenführer';
  mockAuth.isBackoffice = ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'].includes(rolle);
  mockAuth.isReadOnly = rolle === 'pruefer_readonly';
  mockAuth.canStampTime = canStamp && rolle !== 'admin' && rolle !== 'pruefer_readonly';
  mockAuth.canToggleOwnStamping = rolle !== 'admin' && rolle !== 'pruefer_readonly';
  mockAuth.canExportAnalytics = darfAuswertungExportieren(user);
}

describe('RBAC Wave 4 Parity (#67, #68, #72)', () => {
  beforeEach(() => {
    setRole('admin');
    mockFlags.flags = {};
    mockFlags.geladen = true;
    mockFlags.istAktiv = () => true;
  });

  it('#72: darfAuswertungExportieren sperrt Nicht-Exporter auch ohne Override und schuetzt pruefer_readonly', () => {
    expect(darfAuswertungExportieren({ ...mockAuth.user, rolle: 'admin' })).toBe(true);
    expect(darfAuswertungExportieren({ ...mockAuth.user, rolle: 'sachbearbeiter_lohn' })).toBe(true);
    expect(darfAuswertungExportieren({ ...mockAuth.user, rolle: 'kolonnenführer' })).toBe(false);
    expect(darfAuswertungExportieren({ ...mockAuth.user, rolle: 'disponent' })).toBe(false);
    expect(darfAuswertungExportieren({ ...mockAuth.user, rolle: 'projektleiter' })).toBe(false);
    expect(darfAuswertungExportieren({ ...mockAuth.user, rolle: 'mitarbeiter' })).toBe(false);
    expect(
      darfAuswertungExportieren({
        ...mockAuth.user,
        rolle: 'pruefer_readonly',
        effektive_berechtigungen: { auswertung_export: true } as BerechtigungsProfil,
      }),
    ).toBe(false);
    expect(
      darfAuswertungExportieren({
        ...mockAuth.user,
        rolle: 'disponent',
        effektive_berechtigungen: { auswertung_export: true } as BerechtigungsProfil,
      }),
    ).toBe(true);
  });

  it('#72: AnalyticsPage blendet Exporte fuer Kolonnenfuehrer/Pruefer aus und zeigt sie fuer Admin', () => {
    setRole('kolonnenführer');
    const kfHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AnalyticsPage />
      </MemoryRouter>,
    );
    expect(kfHtml).not.toContain('zeitkarte-admin-exports');
    expect(kfHtml).not.toContain('zeitkarte-pdf-btn');

    setRole('admin');
    const admHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AnalyticsPage />
      </MemoryRouter>,
    );
    expect(admHtml).toContain('zeitkarte-admin-exports');
    expect(admHtml).toContain('zeitkarte-pdf-btn');
  });

  it('#67: /stundenzettel Route laesst admin und stempelnde Rollen zu, sperrt pruefer_readonly', () => {
    const routes = createRoutesFromElements(ms13Routes);
    const stundenRoute = routes.find((r) => r.path === '/stundenzettel');
    expect(stundenRoute).toBeDefined();

    setRole('admin', { canStamp: false });
    expect(renderToStaticMarkup(<MemoryRouter>{stundenRoute!.element}</MemoryRouter>)).not.toContain(
      'Zugriff verweigert',
    );

    setRole('mitarbeiter', { canStamp: true });
    expect(renderToStaticMarkup(<MemoryRouter>{stundenRoute!.element}</MemoryRouter>)).not.toContain(
      'Zugriff verweigert',
    );

    setRole('pruefer_readonly', { canStamp: false });
    expect(renderToStaticMarkup(<MemoryRouter>{stundenRoute!.element}</MemoryRouter>)).toContain(
      'Zugriff verweigert',
    );

    // requiresStamp allein sperrt Admin weiterhin
    setRole('admin', { canStamp: false });
    expect(
      renderToStaticMarkup(
        <MemoryRouter>
          <ProtectedRoute requiresStamp>
            <span>Geheim</span>
          </ProtectedRoute>
        </MemoryRouter>,
      ),
    ).toContain('Zugriff verweigert');
  });

  it('#67: StundenzettelPage & StundenzettelAktionen trennen Admin-Inbox von Kolonnenfuehrer-Ansicht', () => {
    setRole('admin', { canStamp: false });
    const admPage = renderToStaticMarkup(
      <MemoryRouter>
        <StundenzettelPage />
      </MemoryRouter>,
    );
    expect(admPage).toContain('Stundenzettel');

    setRole('kolonnenführer', { canStamp: true });
    const kfPage = renderToStaticMarkup(
      <MemoryRouter>
        <StundenzettelPage />
      </MemoryRouter>,
    );
    expect(kfPage).toContain('Stundenzettel');

    const bogen = {
      id: 'b-1',
      user_id: 'u-other',
      user_name: 'Erika',
      kw_start: '2026-12-07',
      status: 'abgegeben' as const,
      gesamt_stunden: '40.00',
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
      positionen: [],
      tages_summen: ['0', '0', '0', '0', '0', '0', '0'],
      auftrag_summen: [],
    };
    expect(
      renderToStaticMarkup(
        <StundenzettelAktionen detail={bogen} istAdmin={false} istEigentuemer={false} busy={false} onAktion={() => undefined} />,
      ),
    ).toBe('');
    const adminAktionen = renderToStaticMarkup(
      <StundenzettelAktionen detail={bogen} istAdmin={true} istEigentuemer={false} busy={false} onAktion={() => undefined} />,
    );
    expect(adminAktionen).toContain('Freigeben');
    expect(adminAktionen).toContain('Zurückgeben');
  });

  it('#68: /planer/druck und Werkzeugleiste stimmen fuer kolonnenfuehrer, pruefer_readonly und admin ueberein', () => {
    const routes = createRoutesFromElements(planningAndAdminRoutes);
    const druckRoute = routes.find((r) => r.path === '/planer/druck');
    expect(druckRoute).toBeDefined();

    setRole('kolonnenführer');
    expect(renderToStaticMarkup(<MemoryRouter>{druckRoute!.element}</MemoryRouter>)).not.toContain(
      'Zugriff verweigert',
    );
    const kfBar = renderToStaticMarkup(
      <MemoryRouter>
        <Werkzeugleiste
          ansicht="board"
          onAnsicht={() => undefined}
          horizont="woche"
          onHorizont={() => undefined}
          start="2026-12-07"
          ende="2026-12-13"
          onAnker={() => undefined}
          konflikte={{ hart: 0, weich: 0 }}
          onFehlzeiten={() => undefined}
          monitorOffen={false}
          onMonitor={() => undefined}
        />
      </MemoryRouter>,
    );
    expect(kfBar).toContain('Druckansicht');
    expect(kfBar).not.toContain('Zweitmonitor');

    setRole('pruefer_readonly');
    expect(renderToStaticMarkup(<MemoryRouter>{druckRoute!.element}</MemoryRouter>)).toContain(
      'Zugriff verweigert',
    );
  });

  it('#68: /arbeitsunfaelle laesst pruefer_readonly read-only ohne Neu/Edit/Melde-Buttons zu', () => {
    const routes = createRoutesFromElements(coreAppRoutes);
    const unfallRoute = routes.find((r) => r.path === '/arbeitsunfaelle');
    expect(unfallRoute).toBeDefined();

    setRole('pruefer_readonly');
    expect(renderToStaticMarkup(<MemoryRouter>{unfallRoute!.element}</MemoryRouter>)).not.toContain(
      'Zugriff verweigert',
    );

    const pageHtml = renderToStaticMarkup(
      <MemoryRouter>
        <ArbeitsunfaellePage />
      </MemoryRouter>,
    );
    expect(pageHtml).toContain('Arbeitsunfälle');
    expect(pageHtml).not.toContain('>Neu</button>');

    const detailHtml = renderToStaticMarkup(
      <UnfallDetail
        unfall={{
          id: 'au-1',
          unfall_nummer: 'AU-2026-001',
          mitarbeiter_id: 'm-1',
          betroffener_name: 'Max Muster',
          auftrag_id: null,
          ereignis_zeitpunkt: '2026-12-01T08:00:00Z',
          ort: 'Baustelle',
          unfallhergang: 'Sturz',
          verletzungsart: 'Prellung',
          koerperstelle: null,
          toedlich: false,
          arbeitsunfaehig_tage: 4,
          meldepflichtig: true,
          meldefrist_bis: '2026-12-10',
          erste_hilfe: null,
          erste_hilfe_durch: null,
          zeugen: [],
          status: 'erfasst',
          bg_gemeldet_am: null,
          bg_aktenzeichen: null,
          created_at: '2026-12-01T08:00:00Z',
          updated_at: '2026-12-01T08:00:00Z',
        }}
        mitarbeiter={[]}
        onGeaendert={() => undefined}
        onZurueck={() => undefined}
      />,
    );
    expect(detailHtml).toContain('Melde-PDF');
    expect(detailHtml).not.toContain('>Bearbeiten</button>');
    expect(detailHtml).not.toContain('>BG-Meldung</button>');
    expect(detailHtml).not.toContain('>Abschluss</button>');
    expect(detailHtml).not.toContain('>Storno</button>');
  });

  it('#68: CockpitPage prueft Modul-Flags; MerkmalePage & MitarbeiterPage blenden 403-Links fuer pruefer_readonly aus', () => {
    setRole('admin');
    mockFlags.istAktiv = (flag) => flag !== 'schichtplan' && flag !== 'kolonnen';
    const cockpitHtml = renderToStaticMarkup(
      <MemoryRouter>
        <CockpitPage />
      </MemoryRouter>,
    );
    expect(cockpitHtml).not.toContain('href="/schichtplan"');
    expect(cockpitHtml).not.toContain('href="/teams"');
    expect(cockpitHtml).toContain('href="/auswertung"');

    setRole('pruefer_readonly');
    mockFlags.istAktiv = () => true;
    const merkmaleHtml = renderToStaticMarkup(
      <MemoryRouter>
        <MerkmalePage />
      </MemoryRouter>,
    );
    expect(merkmaleHtml).not.toContain('href="/auftraege"');
    expect(merkmaleHtml).not.toContain('href="/einstellungen"');
    expect(merkmaleHtml).not.toContain('Neues Merkmal definieren');

    const maHtml = renderToStaticMarkup(
      <MemoryRouter>
        <MitarbeiterPage />
      </MemoryRouter>,
    );
    expect(maHtml).not.toContain('href="/teams"');
  });
});
