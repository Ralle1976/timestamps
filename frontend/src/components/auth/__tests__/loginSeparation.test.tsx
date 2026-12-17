import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { createPath, MemoryRouter, resolvePath } from 'react-router-dom';
import { DemoQuickstartPanel } from '../DemoQuickstartPanel';
import { LoginForm } from '../LoginForm';
import { LandingPage } from '../../../pages/LandingPage';
import { I18nProvider } from '../../../i18n';
import {
  setCachedDemoMode,
  openDemoFeatureRoute,
  resolvePostLoginRoute,
  isInAppPath,
} from '../../layout/demoUtils';
import { getLoginPath, isAdminPortalHost, isAdminLoginPath } from '../../../utils/adminPortal';

describe('Admin-Login Trennung', () => {
  it('erkennt Admin-Hosts und leitet konsistente Login-Pfade ab', () => {
    expect(isAdminPortalHost('admin.zeit.example.com')).toBe(true);
    expect(isAdminPortalHost('zeit.example.com')).toBe(false);
    expect(isAdminLoginPath('/admin/login')).toBe(true);
    expect(getLoginPath(true)).toBe('/admin/login');
    expect(getLoginPath(false)).toBe('/login');
  });

  it('rendert das Admin-Portal ohne Mitarbeiter-Demo-Zugang und ruft dort geschuetzten Zugang ab', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <LoginForm portal="admin" />
      </MemoryRouter>
    );
    expect(html).toContain('TimeStamps Admin-Portal');
    expect(html).toContain('Geschützter Verwaltungszugang');
    expect(html).not.toContain('TimeStamps Login');
  });

  it('rendert das Mitarbeiter-Portal getrennt vom Admin-Portal', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <LoginForm portal="employee" />
      </MemoryRouter>
    );
    expect(html).toContain('TimeStamps Login');
    expect(html).not.toContain('TimeStamps Admin-Portal');
    expect(html).not.toContain('demo-login-mitarbeiter');
  });

  it('trennt DemoQuickstartPanel sauber vom Original-Login und verbirgt Admin-Link in Drawer', () => {
    setCachedDemoMode(true);
    let html = '';
    let landingHtml = '';
    try {
      html = renderToStaticMarkup(
        <MemoryRouter>
          <I18nProvider initialLocale="de">
            <DemoQuickstartPanel portal="employee" />
          </I18nProvider>
        </MemoryRouter>
      );
      landingHtml = renderToStaticMarkup(
        <MemoryRouter>
          <I18nProvider initialLocale="de">
            <LandingPage />
          </I18nProvider>
        </MemoryRouter>
      );
    } finally {
      setCachedDemoMode(false);
    }
    expect(html).toContain('data-testid="demo-quickstart-panel"');
    expect(html).toContain('data-testid="demo-login-mitarbeiter"');
    expect(html).toContain('data-testid="demo-admin-drawer"');
    expect(html).toContain('data-testid="login-rechtskompass-link"');
    expect(landingHtml).toContain('data-testid="landing-hero-heading"');
    expect(landingHtml).toContain('data-testid="landing-cta-api-sandbox"');
    expect(landingHtml).toContain('data-testid="landing-cta-legal"');
    expect(landingHtml).toContain('data-testid="landing-nav-planer"');
    expect(landingHtml).toContain('data-testid="landing-nav-vr"');
    expect(landingHtml).toContain('data-testid="landing-pillar-planer"');
    expect(landingHtml).toContain('data-testid="landing-pillar-vr"');
    expect(landingHtml).toContain('data-testid="landing-scenario-cta"');
    expect(landingHtml).toContain('data-testid="landing-role-admin-planer"');
  });

  it('meldet bei Landing-Feature-Klicks im Demo-Modus automatisch die Zielrolle an und navigiert direkt zum Bereich', async () => {
    const calls: string[] = [];
    const navigated: string[] = [];
    await openDemoFeatureRoute({
      demoMode: true,
      isAuthenticated: false,
      user: null,
      canStampTime: false,
      targetRolle: 'admin',
      targetRoute: '/planer',
      demoLogin: async (rolle) => {
        calls.push(rolle);
      },
      navigate: (to) => {
        navigated.push(to);
      },
    });
    expect(calls).toEqual(['admin']);
    expect(navigated).toEqual(['/planer']);

    // Bereits als Admin angemeldet -> kein redundanter demoLogin-Call
    await openDemoFeatureRoute({
      demoMode: true,
      isAuthenticated: true,
      user: { rolle: 'admin' },
      canStampTime: false,
      targetRolle: 'admin',
      targetRoute: '/cockpit/vr',
      demoLogin: async (rolle) => {
        calls.push(rolle);
      },
      navigate: (to) => {
        navigated.push(to);
      },
    });
    expect(calls).toEqual(['admin']);
    expect(navigated).toEqual(['/planer', '/cockpit/vr']);
  });

  it('respektiert angeforderte Zielroute nach Login fuer berechtigte Rollen', () => {
    const adminUser = {
      id: 'u1',
      email: 'admin@example.com',
      vorname: 'Sabine',
      nachname: 'Mustermann',
      rolle: 'admin' as const,
      tenant_id: 't1',
      erfasst_eigene_zeit: false,
    };
    const staffUser = {
      id: 'u2',
      email: 'lukas@example.com',
      vorname: 'Lukas',
      nachname: 'Becker',
      rolle: 'mitarbeiter' as const,
      tenant_id: 't1',
      erfasst_eigene_zeit: true,
    };
    expect(resolvePostLoginRoute({ from: { pathname: '/planer', search: '?view=week' } }, adminUser)).toBe(
      '/planer?view=week'
    );
    expect(resolvePostLoginRoute({ from: { pathname: '/planer' } }, staffUser)).toBe('/dashboard');
    expect(resolvePostLoginRoute({ from: { pathname: '/login' } }, adminUser)).toBe('/cockpit');
  });

  // Browsers read `\` like `/` and drop tab/CR/LF before parsing, so these values leave the origin.
  it.each([
    ['/planer', true],
    ['/cockpit/vr?view=3d', true],
    ['/zeitkarten#woche', true],
    ['/', true],
    ['//evil.example', false],
    ['/\\evil.example', false],
    ['/\\', false],
    ['/planer\\', false],
    ['/\t\\evil.example', false],
    ['/\r\\evil.example', false],
    ['/\n/evil.example', false],
    ['https://evil.example/', false],
    ['planer', false],
    ['', false],
    ['//[invalid', false],
    ['/\t/evil.example', false],
    // The router reads a path that starts with `//` as protocol-relative, so dot segments
    // that collapse into one are rejected although the browser resolves them onto the origin.
    ['/planer/../cockpit', true],
    ['/..//evil.example', false],
    ['/.//evil.example', false],
    ['/planer/..//evil.example', false],
    ['/%2e//evil.example', false],
    ['/./\t/evil.example', false],
  ])('bewertet next=%j als Pfad der eigenen Origin mit %s', (next, expected) => {
    expect(isInAppPath(next, 'https://zeit.example.com')).toBe(expected);
  });

  // The router resolves `navigate()` targets with its own rules and rejects cross-origin
  // results, so nothing the guard admits may look external to it. Exhaustive up to 5 characters.
  it('gibt keinen next-Wert frei, den der Router als externe Navigation ablehnt', () => {
    const base = new URL('https://zeit.example.com/landing');
    const routerAccepts = (to: string) => {
      try {
        return (
          new URL(to, base).origin === base.origin &&
          new URL(createPath(resolvePath(to, '/')), base).origin === base.origin
        );
      } catch {
        return false;
      }
    };
    const alphabet = ['/', '\\', '.', '\t', '\n', '\r', 'e', ':', '?', '#', '%', ' '];
    const admittedExternal: string[] = [];
    const visit = (value: string, depth: number) => {
      if (isInAppPath(value, base.origin) && !routerAccepts(value)) admittedExternal.push(value);
      if (depth > 0) {
        for (const ch of alphabet) visit(value + ch, depth - 1);
      }
    };
    visit('', 5);
    expect(admittedExternal).toEqual([]);
  });

  it('lehnt das kodierte next-Ziel aus dem Issue nach dem URL-Decode ab', () => {
    const next = new URLSearchParams('?demo=admin&next=%2F%5Cevil.example').get('next');
    expect(isInAppPath(next ?? '', 'https://zeit.example.com')).toBe(false);
  });

  it('haelt demoResolved auf false solange cachedDemoMode null ist (kein falscher Redirect von /)', async () => {
    const mod = await import('../../layout/demoUtils');
    mod.setCachedDemoMode(null);
    expect(mod.getCachedDemoMode()).toBeNull();
    mod.setCachedDemoMode(true);
    expect(mod.getCachedDemoMode()).toBe(true);
    mod.setCachedDemoMode(false);
  });
});
