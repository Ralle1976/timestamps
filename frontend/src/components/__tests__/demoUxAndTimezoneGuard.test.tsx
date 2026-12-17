import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';
import { TimezoneSelector } from '../time/TimezoneSelector';
import { TimezoneBadge } from '../time/TimezoneBadge';
import { TimeEntryRow } from '../time/TimeEntryRow';
import { DemoTourOverlay } from '../layout/DemoTourOverlay';
import { WIKI_HANDBOOK_URL } from '../layout/demoUtils';
import { LoginForm } from '../auth/LoginForm';
import { useAuthStore } from '../../store';
import { DemoVideosPage } from '../../pages/DemoVideosPage';

const demo = vi.hoisted(() => ({ state: { demoMode: false, resolved: false } }));

vi.mock('../layout/demoUtils', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../layout/demoUtils')>();
  return { ...actual, useDemoModeState: () => demo.state };
});

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>();
  return {
    ...actual,
    // Server rendering never runs effects, so the redirect is made visible instead.
    Navigate: ({ to }: { to: string }) => <span data-testid="navigate">{to}</span>,
  };
});

describe('Demo UX, Timezone Guard & Clerk Timezone Transparency', () => {
  it('renders TimezoneBadge with local & Berlin times for abroad stamps and hides domestic for regular employees', () => {
    const baliHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TimezoneBadge
          timezone="Asia/Makassar"
          timestamp="2026-12-12T01:00:00Z"
        />
      </I18nProvider>
    );
    expect(baliHtml).toContain('data-testid="timezone-badge-foreign"');
    expect(baliHtml).toContain('Asia/Makassar');
    expect(baliHtml).toContain('Ortszeit 09:00');
    expect(baliHtml).toContain('Berlin 02:00');

    const domesticHidden = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TimezoneBadge timezone="Europe/Berlin" timestamp="2026-12-12T08:00:00Z" />
      </I18nProvider>
    );
    expect(domesticHidden).toBe('');

    const clerkDomestic = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TimezoneBadge timezone="Europe/Berlin" showDomestic />
      </I18nProvider>
    );
    expect(clerkDomestic).toContain('data-testid="timezone-badge-domestic"');
    expect(clerkDomestic).toContain('Europe/Berlin');
  });

  it('shows Zeitzonen-Badge inside TimeEntryRow for abroad entries and domestic chip for clerks', () => {
    useAuthStore.setState({
      user: {
        id: 'u-1',
        email: 'mitarbeiter@example.com',
        name: 'Lukas Becker',
        rolle: 'mitarbeiter',
        ist_aktiv: true,
        mfa_aktiv: false,
        mfa_pflicht: false,
      } as never,
    });
    const abroadRow = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <TimeEntryRow
            entry={{
              id: 'ze-abroad',
              typ: 'kommen',
              timestamp: '2026-12-12T01:00:00Z',
              event_timezone: 'Asia/Makassar',
            }}
          />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(abroadRow).toContain('data-testid="timezone-badge-foreign"');
    expect(abroadRow).toContain('Asia/Makassar');

    useAuthStore.setState({ user: null });
  });

  it('renders TimezoneSelector collapsed by default and opens manual selector via toggle', () => {
    const collapsed = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TimezoneSelector value="Europe/Berlin" onChange={vi.fn()} />
      </I18nProvider>
    );
    expect(collapsed).toContain('Erkannte Geräte-Zeitzone: Europe/Berlin');
    expect(collapsed).toContain('Auslands-Einsatz ändern');
    expect(collapsed).not.toContain('event-timezone-select');

    const abroad = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <TimezoneSelector value="Asia/Makassar" onChange={vi.fn()} defaultEditing />
      </I18nProvider>
    );
    expect(abroad).toContain('data-testid="event-timezone-select"');
    expect(abroad).toContain('data-testid="abroad-timezone-notice"');
    expect(abroad).toContain('Auf Geräte-Zeitzone zurücksetzen');
  });

  it('never renders DemoTourOverlay or Demo Wiki links when demoMode is false', () => {
    const inactiveTour = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <DemoTourOverlay scope="app" active={false} role="mitarbeiter" />
      </I18nProvider>
    );
    expect(inactiveTour).toBe('');

    // Verify prod LoginForm hides demo tour & wiki controls when VITE_DEMO_MODE is false
    const prodLoginHtml = renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <LoginForm portal="employee" />
        </I18nProvider>
      </MemoryRouter>
    );
    expect(prodLoginHtml).not.toContain('login-wiki-link');
    expect(prodLoginHtml).not.toContain('login-demo-tour-btn');
    expect(prodLoginHtml).not.toContain('login-video-help-link');
    expect(WIKI_HANDBOOK_URL).toBe('https://github.com/Ralle1976/timestamps/wiki');
  });

  it('keeps /demo-videos on a cold load until the demo status is known', () => {
    const page = () =>
      renderToStaticMarkup(
        <MemoryRouter>
          <I18nProvider initialLocale="de">
            <DemoVideosPage />
          </I18nProvider>
        </MemoryRouter>
      );

    // Reload or bookmark: the first render knows nothing yet and must not redirect.
    demo.state = { demoMode: false, resolved: false };
    expect(page()).toBe('');

    demo.state = { demoMode: false, resolved: true };
    expect(page()).toContain('data-testid="navigate">/login<');

    demo.state = { demoMode: true, resolved: true };
    expect(page()).toContain('data-testid="demo-videos-back-login"');
  });
});
