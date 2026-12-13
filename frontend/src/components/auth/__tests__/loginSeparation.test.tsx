import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { LoginForm } from '../LoginForm';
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
  });
});
