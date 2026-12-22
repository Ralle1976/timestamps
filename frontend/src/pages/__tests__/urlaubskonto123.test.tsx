import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';
import { validateUrlaubskontoInput } from '../urlaubskontoUtils';

const { authState } = vi.hoisted(() => ({
  authState: {
    user: {
      id: 'u-admin',
      email: 'admin@demo.local',
      vorname: 'Admin',
      nachname: 'Chef',
      rolle: 'admin' as string,
      tenant_id: 't-1',
      erfasst_eigene_zeit: false,
    },
    isAuthenticated: true,
    isLoading: false,
    isAdmin: true,
    isKolonnenführer: false,
    isBackoffice: true,
    isReadOnly: false,
    canToggleOwnStamping: false,
    canStampTime: false,
    startroute: '/cockpit',
    checkAuth: vi.fn(),
    logout: vi.fn(),
    demoLogin: vi.fn(),
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => authState,
    useModuleFlags: () => ({ geladen: true, istAktiv: () => true }),
  };
});

import { UrlaubskontoPage } from '../UrlaubskontoPage';

describe('Urlaubskonto #123: Pflichtfeld, Plausibilität, RBAC & Bearbeitung', () => {
  beforeEach(() => {
    authState.user.rolle = 'admin';
    authState.isAdmin = true;
  });

  it('lehnt leeren Jahresanspruch strikt ab statt 0 Tage zu senden', () => {
    const res = validateUrlaubskontoInput({
      userId: 'u-1',
      anspruchStr: '   ',
      uebertragStr: '0',
      vertreterId: '',
      eintrittsdatum: '',
      austrittsdatum: '',
    });
    expect(res.ok).toBe(false);
    if (!res.ok) {
      expect(res.error).toContain('Pflichtfeld');
    }
  });

  it('prüft Plausibilitätsgrenzen (0..365), Datumsreihenfolge und Vertreter', () => {
    expect(
      validateUrlaubskontoInput({
        userId: 'u-1',
        anspruchStr: '-1',
        uebertragStr: '0',
        vertreterId: '',
        eintrittsdatum: '',
        austrittsdatum: '',
      }).ok,
    ).toBe(false);

    expect(
      validateUrlaubskontoInput({
        userId: 'u-1',
        anspruchStr: '366',
        uebertragStr: '0',
        vertreterId: '',
        eintrittsdatum: '',
        austrittsdatum: '',
      }).ok,
    ).toBe(false);

    expect(
      validateUrlaubskontoInput({
        userId: 'u-1',
        anspruchStr: '30',
        uebertragStr: '5',
        vertreterId: 'u-1',
        eintrittsdatum: '',
        austrittsdatum: '',
      }),
    ).toEqual({ ok: false, error: 'Vertreter darf nicht dieselbe Person sein.' });

    expect(
      validateUrlaubskontoInput({
        userId: 'u-1',
        anspruchStr: '30',
        uebertragStr: '5',
        vertreterId: '',
        eintrittsdatum: '2026-07-01',
        austrittsdatum: '2026-06-30',
      }),
    ).toEqual({
      ok: false,
      error: 'Austrittsdatum darf nicht vor dem Eintrittsdatum liegen.',
    });

    const okRes = validateUrlaubskontoInput({
      userId: 'u-1',
      anspruchStr: '28,5',
      uebertragStr: '4',
      vertreterId: 'u-2',
      eintrittsdatum: '2026-02-01',
      austrittsdatum: '2026-11-30',
      notiz: 'Befristet',
    });
    expect(okRes).toEqual({
      ok: true,
      values: {
        jahresanspruch_tage: 28.5,
        uebertrag_tage: 4,
        vertreter_id: 'u-2',
        eintrittsdatum: '2026-02-01',
        austrittsdatum: '2026-11-30',
        notiz: 'Befristet',
      },
    });
  });

  it('rendert Admin-Kontenverwaltung (inkl. Pflichtfeld-Markierung) nur für admin und trennt sachbearbeiter_lohn sauber', () => {
    const adminHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/urlaubskonto']}>
        <I18nProvider initialLocale="de">
          <UrlaubskontoPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(adminHtml).toContain('data-testid="urlaubskonten-admin-section"');
    expect(adminHtml).toContain('data-testid="urlaubskonto-create-form"');
    expect(adminHtml).toContain('data-testid="urlaubskonto-ledger-section"');
    expect(adminHtml).toContain('Jahresanspruch (Tage) *');
    expect(adminHtml).toContain('required=""');

    authState.user.rolle = 'sachbearbeiter_lohn';
    authState.isAdmin = false;
    const lohnHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/urlaubskonto']}>
        <I18nProvider initialLocale="de">
          <UrlaubskontoPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(lohnHtml).not.toContain('data-testid="urlaubskonten-admin-section"');
    expect(lohnHtml).toContain('data-testid="urlaubskonto-ledger-section"');

    authState.user.rolle = 'mitarbeiter';
    const maHtml = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/urlaubskonto']}>
        <I18nProvider initialLocale="de">
          <UrlaubskontoPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(maHtml).not.toContain('data-testid="urlaubskonten-admin-section"');
    expect(maHtml).not.toContain('data-testid="urlaubskonto-ledger-section"');
  });
});
