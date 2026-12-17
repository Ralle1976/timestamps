import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';

vi.mock('../../hooks', () => ({
  useAuth: vi.fn(),
}));
vi.mock('../../components/layout/demoUtils', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../components/layout/demoUtils')>();
  return {
    ...actual,
    useIsDemoMode: vi.fn(() => false),
    openDemoFeatureRoute: vi.fn(),
  };
});

import { LandingPage } from '../../pages/LandingPage';
import { DEMO_STEP_VIDEOS } from '../../data/videoGuides';
import { useAuth } from '../../hooks';
import { useIsDemoMode } from '../../components/layout/demoUtils';

const mockUseAuth = useAuth as ReturnType<typeof vi.fn>;
const mockUseIsDemoMode = useIsDemoMode as ReturnType<typeof vi.fn>;

const videoLink = `Alle ${DEMO_STEP_VIDEOS.length} Videos`;

const renderPage = (demoMode: boolean, authenticated = false) => {
  mockUseIsDemoMode.mockReturnValue(demoMode);
  mockUseAuth.mockReturnValue({
    user: authenticated
      ? ({ id: 'u-1', rolle: 'mitarbeiter', name: 'Test' } as never)
      : null,
    isAuthenticated: authenticated,
    canStampTime: authenticated,
    demoLogin: vi.fn(),
  });
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={['/']}>
      <I18nProvider initialLocale="de">
        <LandingPage />
      </I18nProvider>
    </MemoryRouter>
  );
};

beforeEach(() => {
  vi.resetAllMocks();
});

describe('LandingPage videos links (qa-key:landing-auth:videos-link-echtbetrieb)', () => {
  it('renders no Videos links when demoMode is false (production/self-hosted)', () => {
    const html = renderPage(false);
    expect(html).not.toContain('href="/demo-videos"');
    expect(html).not.toContain(videoLink);
    expect(html).not.toContain('Videos →');
  });

  it('renders Videos links when demoMode is true', () => {
    const html = renderPage(true);
    expect(html).toContain('href="/demo-videos"');
    expect(html).toContain(videoLink);
    expect(html).toContain('Videos →');
  });
});
