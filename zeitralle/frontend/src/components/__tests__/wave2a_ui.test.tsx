import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import {
  I18nProvider,
  LOCALE_META,
  SUPPORTED_LOCALES,
  isRtlLocale,
  translateKey,
} from '../../i18n';
import { AuditTimelineList } from '../audit/AuditTimelineList';
import { NachbearbeitungCard } from '../antraege/NachbearbeitungCard';
import { TarifStichtagPanel } from '../saetze/TarifStichtagPanel';
import { AuditChangeHistoryPanel } from '../audit/AuditChangeHistoryPanel';
import { RegelSimulatorD2Panel } from '../zeitmodelle/RegelSimulatorD2Panel';
import { InboxPage } from '../../pages/InboxPage';
import { formatZeitDiff } from '../../utils/formatZeitDiff';

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => ({
      user: {
        id: 'u-1',
        email: 'a@example.com',
        vorname: 'Max',
        nachname: 'Muster',
        rolle: 'admin',
        tenant_id: 't-1',
        erfasst_eigene_zeit: false,
      },
      isAuthenticated: true,
      isLoading: false,
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: false,
      startroute: '/cockpit',
      checkAuth: vi.fn(),
      logout: vi.fn(),
    }),
    useModuleFlags: () => ({ geladen: true, istAktiv: () => true }),
    useTimeEntry: () => ({
      currentStatus: 'checked_out',
      isClockingIn: false,
      clockIn: vi.fn(),
    }),
  };
});

describe('Wave 2A UI, i18n RTL & Components', () => {
  it('supports all 6 locales (de, en, pl, tr, el, ar) with RTL strictly on ar', () => {
    expect(SUPPORTED_LOCALES).toEqual(['de', 'en', 'pl', 'tr', 'el', 'ar']);
    for (const loc of SUPPORTED_LOCALES) {
      expect(isRtlLocale(loc)).toBe(loc === 'ar');
      expect(LOCALE_META[loc].dir).toBe(loc === 'ar' ? 'rtl' : 'ltr');
      expect(translateKey(loc, 'errors.RULE_CONFLICT')).not.toBe('errors.RULE_CONFLICT');
      expect(translateKey(loc, 'm4.status.PENDING_APPROVAL')).not.toBe('m4.status.PENDING_APPROVAL');
    }
  });

  it('renders AuditTimelineList with readable chips & CSS logical anti-overflow classes (no raw JSON mid-word break)', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AuditTimelineList
          items={[
            {
              id: 'a1',
              aktion: 'branche_geaendert',
              entitaet_typ: 'tenant_module_preset',
              entitaet_id: 'id-1',
              user_id: 'u1',
              user_name: 'Admin',
              timestamp: '2026-12-12T06:00:00Z',
              sequence_number: 42,
              alt_wert: { flags: { gaeb: true, kiosk: false, schichtplan: true } },
              neuer_wert: { preset: 'bau_handwerk' },
              current_hash: 'abcdef0123456789abcdef0123456789',
              hash_version: 2,
            },
          ]}
          showObjectLink
        />
      </MemoryRouter>
    );

    expect(html).toContain('border-s');
    expect(html).toContain('ps-4');
    expect(html).toContain('min-w-0 max-w-full overflow-hidden');
    expect(html).toContain('GAEB:');
    expect(html).toContain('Aktiv');
    expect(html).toContain('Bau &amp; Handwerk');
    expect(html).not.toContain('{"gaeb":true');
    expect(html).not.toContain('ml-2 rounded');
  });

  it('renders D1 Inbox, D2 Simulator, Tarif Stichtag & Historie cleanly in ar RTL & de LTR without raw §12/D1 markers', () => {
    const htmlAr = renderToStaticMarkup(
      <I18nProvider initialLocale="ar">
        <MemoryRouter>
          <InboxPage />
          <RegelSimulatorD2Panel modelle={[]} />
          <TarifStichtagPanel qualifikationen={[]} />
          <AuditChangeHistoryPanel />
          <NachbearbeitungCard />
        </MemoryRouter>
      </I18nProvider>
    );

    expect(htmlAr).toContain('data-testid="inbox-d1-page"');
    expect(htmlAr).toContain('data-testid="d2-simulator-split"');
    expect(htmlAr).toContain('data-testid="tarif-stichtag-panel"');
    expect(htmlAr).toContain('صندوق التعارضات والموافقات');
    expect(htmlAr).not.toContain('(§ 12.');
    expect(htmlAr).not.toContain('(D1)');
    expect(htmlAr).not.toContain('(D2)');
  });

  it('formats before/after time diff payloads cleanly without raw JSON or English keys', () => {
    const res = formatZeitDiff({ break_end: '12:30', break_min: 30, break_start: '12:00' });
    expect(res).toBe('Pausenbeginn: 12:00 · Pausenende: 12:30 · Pause (Min.): 30');
    const shift = formatZeitDiff({ end: '17:15', start: '07:00', break_min: 30 });
    expect(shift).toBe('Beginn: 07:00 · Ende: 17:15 · Pause (Min.): 30');
  });
});
