import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { LoginForm } from '../LoginForm';
import axios from 'axios';
import { LoginFehler } from '../LoginFehler';
import { formatLoginError, INVALID_CREDENTIALS_DE } from '../loginErrorUtils';
import { DemoQuickstartPanel } from '../DemoQuickstartPanel';
import { I18nProvider } from '../../../i18n';
import { setCachedDemoMode } from '../../layout/demoUtils';
import { getEmployeePortalHref, getLoginPathForRoute } from '../../../utils/adminPortal';

const render = (element: React.ReactElement) => renderToStaticMarkup(<MemoryRouter>{element}</MemoryRouter>);

// Rendert wie im Browser auf der gegebenen Seite: Host und Pfad entscheiden ueber das Portal.
const renderAuf = (hostname: string, pathname: string, element: React.ReactElement) => {
  vi.stubGlobal('window', { location: { hostname, pathname } });
  try {
    return render(element);
  } finally {
    vi.unstubAllGlobals();
  }
};

describe('Weg zwischen Mitarbeiter- und Admin-Portal (#28)', () => {
  it('oeffnet vom Mitarbeiter-Login den Weg zum Admin-Portal', () => {
    const html = renderAuf('zeit.example.com', '/login', <LoginForm portal="employee" />);
    expect(html).toContain('href="/admin/login"');
    expect(html).toContain('Zum Admin-Portal');
    expect(html).not.toContain('href="/login"');
  });

  it('oeffnet bei Pfad-Trennung vom Admin-Login den Weg zurueck ins Mitarbeiter-Portal', () => {
    const html = renderAuf('zeit.example.com', '/admin/login', <LoginForm portal="admin" />);
    expect(html).toContain('href="/login"');
    expect(html).toContain('Zum Mitarbeiter-Portal');
    expect(html).not.toContain('href="/admin/login"');
  });

  it('verlinkt auf einem Admin-Host nicht auf sich selbst', () => {
    const html = renderAuf('admin.zeit.example.com', '/login', <LoginForm />);
    expect(html).toContain('TimeStamps Admin-Portal');
    expect(html).not.toContain('href="/login"');
    expect(html).not.toContain('href="/admin/login"');
  });

  it('nimmt in den 403-Hinweis den Weg ins andere Portal auf', () => {
    const html = render(
      <LoginFehler
        meldung="Administratoren melden sich ausschließlich über das separate Admin-Portal an."
        wechsel="/admin/login"
        state={{ from: { pathname: '/mitarbeiter' } }}
      />
    );
    expect(html).toContain('role="alert"');
    expect(html).toContain('href="/admin/login"');
    expect(html).toContain('Zum Admin-Portal');
    expect(html).toContain('min-h-[44px]');
  });

  it('zeigt den Portal-Weg nur, wenn das Konto ins andere Portal gehoert', () => {
    const html = render(<LoginFehler meldung="Ungültige Anmeldedaten" wechsel={null} state={null} />);
    expect(html).toContain('Ungültige Anmeldedaten');
    expect(html).not.toContain('<a');
  });

  it('lokalisiert englische 401-Anmeldefehler einheitlich auf Deutsch (#136)', () => {
    const err401 = new axios.AxiosError('Request failed', 'ERR_BAD_REQUEST', undefined, undefined, {
      status: 401,
      data: { detail: 'Invalid email or password' },
    } as never);
    const err401De = new axios.AxiosError('Request failed', 'ERR_BAD_REQUEST', undefined, undefined, {
      status: 401,
      data: { detail: INVALID_CREDENTIALS_DE },
    } as never);
    expect(formatLoginError(err401)).toBe(INVALID_CREDENTIALS_DE);
    expect(formatLoginError(err401De)).toBe(INVALID_CREDENTIALS_DE);
    expect(formatLoginError(err401)).not.toMatch(/Invalid email/i);
  });

  it('schickt Abgemeldete je Route in das Portal, das ihre Rollen anmelden darf', () => {
    // Reine Admin-Routen und Stammdaten (Admin + Pruefer): nur dort nimmt das Backend sie an.
    expect(getLoginPathForRoute('admin')).toBe('/admin/login');
    expect(getLoginPathForRoute(undefined, ['admin', 'pruefer_readonly'])).toBe('/admin/login');
    // Backoffice-Mische enthalten Rollen, die das Admin-Portal mit 403 abweist.
    expect(getLoginPathForRoute(undefined, ['admin', 'disponent', 'projektleiter'])).toBe('/login');
    expect(getLoginPathForRoute(undefined, ['admin', 'sachbearbeiter_lohn', 'pruefer_readonly'])).toBe('/login');
    expect(getLoginPathForRoute('kolonnenführer')).toBe('/login');
    expect(getLoginPathForRoute()).toBe('/login');
  });

  it('haelt den Admin-Host-Zuruecklink konfigurierbar und blendet ihn ohne VITE_EMPLOYEE_APP_URL aus (#31)', () => {
    expect(getEmployeePortalHref('zeit.example.com')).toBe('/login');
    expect(getEmployeePortalHref('admin.qa.test')).toBeNull();
    expect(
      getEmployeePortalHref('admin.qa.test', 'https://zeit.example.com/login')
    ).toBe('https://zeit.example.com/login');
    expect(
      getEmployeePortalHref('admin.qa.test', 'https://admin.other.example.com/login')
    ).toBeNull();
    expect(getEmployeePortalHref('admin.qa.test', 'javascript:alert(1)')).toBeNull();

    setCachedDemoMode(true);
    try {
      const normalHostHtml = renderAuf(
        'zeit.example.com',
        '/admin/login',
        <I18nProvider initialLocale="de">
          <DemoQuickstartPanel portal="admin" />
        </I18nProvider>
      );
      expect(normalHostHtml).toContain('data-testid="demo-back-employee-portal"');
      expect(normalHostHtml).toContain('href="/login"');

      const adminHostHtml = renderAuf(
        'admin.qa.test',
        '/login',
        <I18nProvider initialLocale="de">
          <DemoQuickstartPanel portal="admin" />
        </I18nProvider>
      );
      expect(adminHostHtml).toContain('data-testid="demo-login-admin"');
      expect(adminHostHtml).not.toContain('data-testid="demo-back-employee-portal"');
      expect(adminHostHtml).not.toContain('href="/login"');
      expect(adminHostHtml).not.toContain('Zurück zum Mitarbeiter-');
    } finally {
      setCachedDemoMode(false);
    }
  });
});
