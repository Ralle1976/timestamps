import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { AxiosResponse } from 'axios';

import { I18nProvider } from '../../i18n';
import { AntragList } from '../antrag/AntragList';
import { AntragApprovalPanel } from '../antrag/AntragApprovalPanel';
import { AntragStatusBadge } from '../antrag/AntragStatusBadge';
import { AntragStornoBox } from '../antrag/AntragStornoBox';
import { STATUS_OPTIONS } from '../antrag/antragLabels';
import { aktionLabel } from '../audit/auditLabels';
import { MODULE_GUIDES } from '../../data/helpContent';
import { apiClient } from '../../services/api';
import { storniereAntrag } from '../../services/antragService';
import type { AntragResponse } from '../../types';

const { mockUseAntragState } = vi.hoisted(() => ({
  mockUseAntragState: {
    antraege: [] as AntragResponse[],
    statusFilter: null,
    isLoading: false,
    isSubmitting: false,
    isProcessing: false,
    error: null,
    filterByStatus: vi.fn(),
    withdraw: vi.fn(),
    stornieren: vi.fn(),
    approve: vi.fn(),
    reject: vi.fn(),
    proposeCounter: vi.fn(),
    acceptCounter: vi.fn(),
    rejectCounter: vi.fn(),
    create: vi.fn(),
    fetchAntraege: vi.fn(),
    clearError: vi.fn(),
    reset: vi.fn(),
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAntrag: () => mockUseAntragState,
    useAuth: () => ({
      user: {
        id: 'u-1',
        email: 'admin@timestamps.local',
        vorname: 'Max',
        nachname: 'Mustermann',
        rolle: 'admin',
        tenant_id: 't-1',
        erfasst_eigene_zeit: true,
      },
      isAuthenticated: true,
      isLoading: false,
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: true,
      startroute: '/cockpit',
      checkAuth: vi.fn(),
      logout: vi.fn(),
    }),
  };
});

afterEach(() => {
  mockUseAntragState.antraege = [];
  vi.restoreAllMocks();
});

describe('Issue #115: Genehmigter Urlaub Storno / Genehmigung aufheben', () => {
  it('kennt Status storniert in Badge, Filter-Optionen und Audit-Labels', () => {
    const badgeHtml = renderToStaticMarkup(<AntragStatusBadge status="storniert" />);
    expect(badgeHtml).toContain('data-testid="antrag-status-storniert"');
    expect(badgeHtml).toContain('Storniert');
    expect(STATUS_OPTIONS.some((o) => o.value === 'storniert' && o.label === 'Storniert')).toBe(true);
    expect(aktionLabel('storniere_antrag')).toBe('Antrag storniert');
  });

  it('sendet PATCH /antraege/{id}/stornieren mit Pflichtbegründung', async () => {
    const patchSpy = vi
      .spyOn(apiClient, 'patch')
      .mockResolvedValue({ data: { id: 'a-1', status: 'storniert' } } as AxiosResponse);

    const res = await storniereAntrag('a-1', 'Urlaub verschoben');
    expect(patchSpy).toHaveBeenCalledWith('/antraege/a-1/stornieren', {
      grund: 'Urlaub verschoben',
    });
    expect(res.status).toBe('storniert');
  });

  it('zeigt Stornieren-Button nur bei genehmigten Nicht-Krank-Anträgen und zeigt Stornogrund an', () => {
    mockUseAntragState.antraege = [
      {
        id: 'app-1',
        typ: 'urlaub',
        von_datum: '2026-08-10',
        bis_datum: '2026-08-14',
        status: 'genehmigt',
        created_at: '2026-08-01T08:00:00Z',
        genehmigt_am: '2026-08-02T09:00:00Z',
      },
      {
        id: 'app-2',
        typ: 'urlaub',
        von_datum: '2026-09-01',
        bis_datum: '2026-09-03',
        status: 'storniert',
        storniert_am: '2026-08-20T10:00:00Z',
        storno_grund: 'Projekttermin vorgezogen',
        created_at: '2026-08-01T08:00:00Z',
      },
      {
        id: 'sick-1',
        typ: 'krank',
        von_datum: '2026-08-03',
        bis_datum: '2026-08-04',
        status: 'angezeigt',
        created_at: '2026-08-03T07:00:00Z',
      },
    ];

    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <AntragList />
      </I18nProvider>
    );

    expect(html).toContain('data-testid="antrag-storno-btn-app-1"');
    expect(html).not.toContain('data-testid="antrag-storno-btn-app-2"');
    expect(html).not.toContain('data-testid="antrag-storno-btn-sick-1"');
    expect(html).toContain('Stornierungsbegründung: Projekttermin vorgezogen');
    expect(html).toContain('Storniert am');
  });

  it('deaktiviert Bestätigung in AntragStornoBox bei weniger als 5 Zeichen', () => {
    const shortHtml = renderToStaticMarkup(
      <AntragStornoBox
        antragId="a-1"
        grund="kurz"
        isProcessing={false}
        onChangeGrund={vi.fn()}
        onConfirm={vi.fn()}
        onCancel={vi.fn()}
      />
    );
    expect(shortHtml).toContain('disabled=""');
    expect(shortHtml).toContain('mindestens 5 Zeichen');

    const validHtml = renderToStaticMarkup(
      <AntragStornoBox
        antragId="a-1"
        grund="Urlaub abgesagt"
        isProcessing={false}
        onChangeGrund={vi.fn()}
        onConfirm={vi.fn()}
        onCancel={vi.fn()}
      />
    );
    expect(validHtml).not.toContain('disabled=""');
  });

  it('bietet im Admin-Panel den Reiter für genehmigte Anträge und Hilfe-Doku unter /antraege', () => {
    const panelHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <AntragApprovalPanel />
      </I18nProvider>
    );
    expect(panelHtml).toContain('data-testid="approval-tab-offen"');
    expect(panelHtml).toContain('data-testid="approval-tab-genehmigt"');

    const helpEntry = MODULE_GUIDES.find((g) => g.route === '/antraege');
    expect(helpEntry).toBeDefined();
    const joined = (helpEntry?.steps ?? []).join(' ');
    expect(joined).toContain('Genehmigung aufheben');
    expect(joined).toContain('Stornieren');
    expect(joined).toContain('GoBD');
  });
});
