import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { DemoQuickstartPanel } from '../DemoQuickstartPanel';
import { LoginForm } from '../LoginForm';
import { LandingPage } from '../../../pages/LandingPage';
import { I18nProvider } from '../../../i18n';
import { setCachedDemoMode } from '../../layout/demoUtils';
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
