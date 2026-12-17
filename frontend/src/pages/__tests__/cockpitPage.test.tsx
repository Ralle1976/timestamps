/**
 * CockpitPage: Ladezustand, Live-Kennzahlen, Fehlerfall mit veraltetem Stand
 * sowie integriertes Selbst-Stempeln („Meine Zeit“, D-R1).
 */
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';
import type { CockpitKpi } from '../../types';

interface CockpitZustand {
  kpi: CockpitKpi | null;
  laedt: boolean;
  fehler: string | null;
  veraltet: boolean;
  neuLaden: () => Promise<void>;
}

const { cockpit, auth } = vi.hoisted<{
  cockpit: CockpitZustand;
  auth: {
    rolle: 'admin' | 'pruefer_readonly';
    isAdmin: boolean;
    isKolonnenfuehrer: boolean;
    isBackoffice: boolean;
    isReadOnly: boolean;
    canStampTime: boolean;
    canToggleOwnStamping: boolean;
  };
}>(() => ({
  cockpit: {
    kpi: null,
    laedt: true,
    fehler: null,
    veraltet: false,
    neuLaden: () => Promise.resolve(),
  },
  auth: {
    rolle: 'admin',
    isAdmin: true,
    isKolonnenfuehrer: false,
    isBackoffice: true,
    isReadOnly: false,
    canStampTime: true,
    canToggleOwnStamping: true,
  },
}));

vi.mock('../../services', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../services')>();
  return { ...actual, getCockpitKpi: vi.fn() };
});

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => ({
      user: {
        id: '11111111-1111-1111-1111-111111111111',
        email: 'admin@demo.local',
        vorname: 'Sabine',
        nachname: 'Mustermann',
        rolle: auth.rolle,
        tenant_id: '22222222-2222-2222-2222-222222222222',
        erfasst_eigene_zeit: auth.canStampTime,
      },
      isAdmin: auth.isAdmin,
      isKolonnenführer: auth.isKolonnenfuehrer,
      isBackoffice: auth.isBackoffice,
      isReadOnly: auth.isReadOnly,
      canStampTime: auth.canStampTime,
      canToggleOwnStamping: auth.canToggleOwnStamping,
      setUser: vi.fn(),
    }),
    useCockpitKpi: () => cockpit,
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

import { CockpitPage } from '../CockpitPage';

const KPI: CockpitKpi = {
  stand: '2026-12-09T12:00:00Z',
  mitarbeiter: { gesamt: 42, aktiv: 40, heute_im_dienst: 31, heute_offen: 3 },
  heute: { gekommen: 31, gegangen: 28, offene_schichten: 3 },
  antraege: { offen: 7, krank: 2 },
  korrekturen: { offen: 4, rueckfrage: 1 },
  monatsabschluss: { stufe: 'Freigabe', stufe_nummer: 3, abgeschlossen: 8, gesamt: 10 },
  audit: { integritaet_prozent: 100, eintraege: 512 },
  ueberstunden_stunden: 12.5,
  urlaub: { offene_antraege_tage: 5, resturlaub_tage: 18 },
  export: { gesperrt: false, letzter_lauf: null },
  hinweise: { offen: 5 },
  fehler: [],
};

const html = () =>
  renderToStaticMarkup(
    <MemoryRouter>
      <CockpitPage />
    </MemoryRouter>,
  );

describe('CockpitPage', () => {
  beforeEach(() => {
    cockpit.kpi = null;
    cockpit.laedt = true;
    cockpit.fehler = null;
    cockpit.veraltet = false;
    auth.rolle = 'admin';
    auth.isAdmin = true;
    auth.isBackoffice = true;
    auth.isReadOnly = false;
    auth.canStampTime = false;
    auth.canToggleOwnStamping = false;
  });

  it('zeigt beim Laden einen Spinner und keine Kennzahlen', () => {
    const markup = html();

    expect(markup).toContain('animate-spin');
    expect(markup).not.toContain('Mitarbeiter gesamt');
  });

  it('rendert die Kennzahlen samt Stand-Zeitstempel', () => {
    cockpit.kpi = KPI;
    cockpit.laedt = false;
    const markup = html();

    expect(markup).toContain('Stand:');
    expect(markup).toContain('Mitarbeiter gesamt');
    expect(markup).toContain('42');
    expect(markup).toContain('Audit-Integrität');
    expect(markup).toContain('100 %');
    expect(markup).toContain('12,50 Std');
    expect(markup).toContain('18 Tage');
    expect(markup).toContain('Freigabe');
    expect(markup).toContain('Aktualisieren');
  });

  it('zeigt den Fehler und weist den letzten Stand als veraltet aus', () => {
    cockpit.kpi = KPI;
    cockpit.laedt = false;
    cockpit.fehler = 'Der Server ist nicht erreichbar. Bitte Verbindung prüfen und erneut versuchen.';
    cockpit.veraltet = true;
    const markup = html();

    expect(markup).toContain(
      'Der Server ist nicht erreichbar. Bitte Verbindung prüfen und erneut versuchen.',
    );
    expect(markup).toContain('veraltet');
    expect(markup).toContain('Mitarbeiter gesamt');
  });

  it('zeigt nicht berechenbare Kennzahlen als unbekannt statt als 0', () => {
    cockpit.kpi = { ...KPI, audit: { integritaet_prozent: 0, eintraege: 0 }, fehler: ['audit'] };
    cockpit.laedt = false;
    const markup = html();

    expect(markup).toContain('Nicht berechenbare Kennzahlen: audit');
    expect(markup).toContain('nicht berechenbar');
  });

  it('blendet das Stempelpanel im Admin-Cockpit strikt aus (keine Eigenstempelung)', () => {
    const markup = html();

    expect(markup).not.toContain('Einstempeln (Kommen)');
    expect(markup).not.toContain('Sie stempeln als');
    expect(markup).toContain('Sabine Mustermann');
  });

  it('blendet Stempelpanel auch fuer pruefer_readonly strikt aus', () => {
    auth.rolle = 'pruefer_readonly';
    auth.isAdmin = false;
    auth.isReadOnly = true;
    auth.canStampTime = false;
    auth.canToggleOwnStamping = false;
    const roMarkup = html();
    expect(roMarkup).not.toContain('Einstempeln (Kommen)');
    expect(roMarkup).not.toContain('Eigene Zeiterfassung aktivieren');
  });

  it('rendert ruhig mit Fallback wenn kpi.stand fehlt oder ungueltig ist', () => {
    cockpit.laedt = false;

    cockpit.kpi = { ...KPI, stand: '' };
    const emptyStandMarkup = html();
    expect(emptyStandMarkup).toContain('Stand: —');

    cockpit.kpi = { ...KPI, stand: undefined as unknown as string };
    const missingStandMarkup = html();
    expect(missingStandMarkup).toContain('Stand: —');

    cockpit.kpi = { ...KPI, stand: 'ungueltiger-zeitstempel' };
    cockpit.veraltet = true;
    const invalidStandMarkup = html();
    expect(invalidStandMarkup).toContain('Stand: —');
    expect(invalidStandMarkup).toContain('veraltet');
  });

  it('rendert alle Cockpit-Ueberschriften und KPI-Kacheln unter Locale ar auf Arabisch mit logischem me-1.5 Abstand', () => {
    cockpit.kpi = KPI;
    cockpit.laedt = false;
    const arMarkup = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="ar">
          <CockpitPage />
        </I18nProvider>
      </MemoryRouter>,
    );

    expect(arMarkup).toContain('لوحة الإدارة');
    expect(arMarkup).toContain('مؤشرات التشغيل');
    expect(arMarkup).toContain('تحديث');
    expect(arMarkup).toContain('إجمالي الموظفين');
    expect(arMarkup).toContain('في الخدمة اليوم');
    expect(arMarkup).toContain('مساحات العمل');
    expect(arMarkup).toContain('me-1.5');
    expect(arMarkup).not.toContain('mr-1.5');
    expect(arMarkup).not.toContain('Verwaltungs-Cockpit');
    expect(arMarkup).not.toContain('Betriebs-Kennzahlen');
    expect(arMarkup).not.toContain('Mitarbeiter gesamt');
    expect(arMarkup).not.toContain('Aktualisieren');
  });
});
