import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';

const { mockAuth } = vi.hoisted(() => ({
  mockAuth: {
    user: {
      id: 'u-adm',
      email: 'admin@example.com',
      vorname: 'Sabine',
      nachname: 'Mustermann',
      rolle: 'admin',
      erfasst_eigene_zeit: false,
    },
    isAdmin: true,
    isKolonnenführer: false,
    canStampTime: false,
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => mockAuth,
    useModuleFlags: () => ({ geladen: true, istAktiv: () => true }),
    useTimeEntry: () => ({
      currentStatus: null,
      isClockingIn: false,
      clockIn: vi.fn(),
    }),
    useGpsStamp: () => ({
      policy: 'disabled',
      platform: 'desktop',
      promptOpen: false,
      resolveGpsCapture: vi.fn(),
      confirmAllow: vi.fn(),
      confirmSkip: vi.fn(),
      cancelPrompt: vi.fn(),
    }),
  };
});

import { ZweiStufenHilfeBlock } from '../common/ZweiStufenHilfeBlock';
import { DEMO_STEP_VIDEOS } from '../../data/videoGuides';
import { ApiKeysTabPanel } from '../integrations/ApiKeysTabPanel';
import { HilfePage } from '../../pages/HilfePage';

describe('Wave 5 UI: Zwei-Stufen-Hilfe, 12 Videos & API-Schluessel', () => {
  it('rendert Stufe 1 Einrichtungs-Reihenfolge und Stufe 2 A-Z Fachkurs inkl. Pro/Contra Datenschutz', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <ZweiStufenHilfeBlock />
      </MemoryRouter>
    );
    expect(html).toContain('data-testid="hilfe-stufe-1"');
    expect(html).toContain('data-testid="hilfe-stufe-2"');
    expect(html).toContain('Zeitmodelle');
    expect(html).toContain('Qualifikationen');
    expect(html).toContain('Merkmale');
    expect(html).toContain('Mitarbeiter anlegen');
    expect(html).toContain('Pro Abschottung');
    expect(html).toContain('Bidirektionaler ERP-Abgleich');
  });

  it('bietet alle 12 kategorisierten Studio-Videos (01-12) in VideoGuidesSection und auf /hilfe', () => {
    expect(DEMO_STEP_VIDEOS).toHaveLength(12);
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <HilfePage />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(html).toContain('data-testid="hilfe-video-section"');
    for (const v of DEMO_STEP_VIDEOS) {
      expect(html).toContain(v.file);
    }
  });

  it('rendert ApiKeysTabPanel mit X-API-Key Erzeugung und Einweg/Bidirektional-Dokumentation', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <ApiKeysTabPanel />
      </MemoryRouter>
    );
    expect(html).toContain('data-testid="api-keys-tab-panel"');
    expect(html).toContain('X-API-Key');
    expect(html).toContain('Bidirektional');
    expect(html).toContain('/api/v1/auftraege');
  });
});
