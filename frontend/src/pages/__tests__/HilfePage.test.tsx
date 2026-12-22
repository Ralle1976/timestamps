import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { FAQ_ITEMS, MODULE_GUIDES, ROLE_GUIDES } from '../../data/helpContent';
import { HilfePage } from '../HilfePage';

vi.mock('../../hooks', () => ({
  useAuth: () => ({
    user: { id: 'u1', email: 'admin@demo.local', vorname: 'Sabine', nachname: 'Test', rolle: 'admin', is_active: true },
    isAuthenticated: true,
    logout: vi.fn(),
  }),
  useModuleFlags: () => ({
    geladen: true,
    istAktiv: () => true,
  }),
  useOfflineStatus: () => ({
    isOnline: true,
    pendingCount: 0,
    isSyncing: false,
    syncNow: vi.fn(),
  }),
  useBrancheLabel: () => 'Bau & Handwerk',
}));

vi.mock('../../layouts', () => ({
  MainLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main>,
}));

vi.mock('../../components/common/VideoGuidesSection', () => ({
  VideoGuidesSection: () => <div data-testid="video-guides" />,
}));

vi.mock('../../components/hilfe/ScenarioPickerLauncher', () => ({
  ScenarioPickerLauncher: () => <div data-testid="scenario-picker" />,
}));

vi.mock('../../components/hilfe/RechtsKompassSection', () => ({
  RechtsKompassSection: () => <div data-testid="rechts-kompass" />,
}));

describe('HilfePage module keys (#285)', () => {
  it('uses unique composite keys even when multiple module guides share a route', () => {
    const routes = MODULE_GUIDES.map((m) => m.route);
    expect(routes.filter((r) => r === '/einstellungen').length).toBeGreaterThan(1);
    expect(routes.filter((r) => r === '/audit').length).toBeGreaterThan(1);
    expect(routes.filter((r) => r === '/auswertung').length).toBeGreaterThan(1);

    const compositeKeys = MODULE_GUIDES.map((m) => `${m.route}::${m.title}`);
    expect(new Set(compositeKeys).size).toBe(compositeKeys.length);

    const roleKeys = ROLE_GUIDES.map((r) => r.role);
    expect(new Set(roleKeys).size).toBe(roleKeys.length);

    const faqKeys = FAQ_ITEMS.map((f) => f.question);
    expect(new Set(faqKeys).size).toBe(faqKeys.length);

    for (const mod of MODULE_GUIDES) {
      expect(new Set(mod.steps).size).toBe(mod.steps.length);
    }
  });

  it('renders HilfePage without duplicate React key warnings', () => {
    const errSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      const html = renderToStaticMarkup(
        <MemoryRouter initialEntries={['/hilfe']}>
          <HilfePage />
        </MemoryRouter>,
      );
      expect(html).toContain('Hilfe &amp; Schnellstart');
      expect(html).toContain('Forensik-Zeitachse');
      expect(html).toContain('Wunschbericht');
      expect(html).toContain('BMF-Reisepauschalen (Admin)');

      const messages = [
        ...errSpy.mock.calls.map((args) => args.join(' ')),
        ...warnSpy.mock.calls.map((args) => args.join(' ')),
      ];
      expect(messages.filter((m) => m.includes('same key'))).toEqual([]);
    } finally {
      errSpy.mockRestore();
      warnSpy.mockRestore();
    }
  });
});
