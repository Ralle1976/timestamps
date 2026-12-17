import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../../i18n';
import type { AuthUser, ErfassungsModus, UserRole } from '../../../types';

// Static renders read the store's initial state; the banner gets a controllable
// user here.
const { mockStore } = vi.hoisted(() => ({ mockStore: { user: null as AuthUser | null } }));

vi.mock('../../../store', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../store')>();
  const state = () => ({ user: mockStore.user, setUser: () => {} });
  return {
    ...actual,
    useAuthStore: ((selector: (s: ReturnType<typeof state>) => unknown = (s) => s) =>
      selector(state())) as unknown as typeof actual.useAuthStore,
  };
});

import { DemoBanner } from '../DemoBanner';
import { getCachedDemoMode, needsDemoRoleSwitch, openDemoFeatureRoute, setCachedDemoMode } from '../demoUtils';

const mkUser = (rolle: UserRole, erfassungsmodus: ErfassungsModus): AuthUser => ({
  id: `u-${rolle}-${erfassungsmodus}`,
  email: 'demo@example.com',
  vorname: 'Demo',
  nachname: 'Konto',
  rolle,
  tenant_id: 't1',
  erfasst_eigene_zeit: rolle !== 'admin',
  erfassungsmodus,
});

const KOLONNE = mkUser('kolonnenführer', 'kolonne');
const MULTIKOLONNE = mkUser('kolonnenführer', 'multikolonne');
const ZEIT = mkUser('mitarbeiter', 'kommen_gehen');
const AUFTRAG = mkUser('mitarbeiter', 'auftragsbezogen');
const ADMIN = mkUser('admin', 'kommen_gehen');
// a demoted Kolonnenführer keeps the old modus on the backend
const STALE_MODUS = mkUser('mitarbeiter', 'kolonne');

const CHIPS = [
  'demo-switch-mitarbeiter',
  'demo-switch-mitarbeiter_auftrag',
  'demo-switch-kolonnenführer',
  'demo-switch-kolonnenfuehrer_multi',
  'demo-switch-admin',
];

/** Opening tag of the banner chip with the given test id. */
function chipTag(html: string, testId: string): string {
  const at = html.indexOf(`data-testid="${testId}"`);
  return at < 0 ? '' : html.slice(html.lastIndexOf('<', at), html.indexOf('>', at) + 1);
}

function renderBanner(user: AuthUser): string {
  const prevDemoMode = getCachedDemoMode();
  mockStore.user = user;
  setCachedDemoMode(true);
  try {
    return renderToStaticMarkup(
      <MemoryRouter>
        <I18nProvider initialLocale="de">
          <DemoBanner />
        </I18nProvider>
      </MemoryRouter>
    );
  } finally {
    setCachedDemoMode(prevDemoMode);
    mockStore.user = null;
  }
}

describe('Demo-Rollenwechsel vergleicht Rolle und Erfassungsmodus (#24)', () => {
  it('unterscheidet Kolonne und Multikolonne, die der Server unter derselben Rolle ausliefert', () => {
    expect(needsDemoRoleSwitch(KOLONNE, true, 'kolonnenfuehrer')).toBe(false);
    expect(needsDemoRoleSwitch(KOLONNE, true, 'kolonnenfuehrer_multi')).toBe(true);
    expect(needsDemoRoleSwitch(MULTIKOLONNE, true, 'kolonnenfuehrer_multi')).toBe(false);
    expect(needsDemoRoleSwitch(MULTIKOLONNE, true, 'kolonnenfuehrer')).toBe(true);
    expect(needsDemoRoleSwitch(ZEIT, true, 'mitarbeiter')).toBe(false);
    expect(needsDemoRoleSwitch(ZEIT, true, 'mitarbeiter_auftrag')).toBe(true);
    expect(needsDemoRoleSwitch(AUFTRAG, true, 'mitarbeiter_auftrag')).toBe(false);
    expect(needsDemoRoleSwitch(AUFTRAG, true, 'mitarbeiter')).toBe(true);
    expect(needsDemoRoleSwitch(STALE_MODUS, true, 'mitarbeiter')).toBe(true);
    expect(needsDemoRoleSwitch(STALE_MODUS, true, 'mitarbeiter_auftrag')).toBe(true);
  });

  it('wechselt von jeder Demo-Rolle in jede andere und bleibt bei derselben Rolle angemeldet', () => {
    const users = { kolonne: KOLONNE, multikolonne: MULTIKOLONNE, zeit: ZEIT, auftrag: AUFTRAG, admin: ADMIN };
    const targets = {
      kolonne: 'kolonnenfuehrer',
      multikolonne: 'kolonnenfuehrer_multi',
      zeit: 'mitarbeiter',
      auftrag: 'mitarbeiter_auftrag',
      admin: 'admin',
    } as const;
    for (const [from, user] of Object.entries(users)) {
      for (const [to, target] of Object.entries(targets)) {
        expect(needsDemoRoleSwitch(user, user.erfasst_eigene_zeit, target), `${from} -> ${to}`).toBe(from !== to);
      }
    }
    expect(needsDemoRoleSwitch(null, false, 'kolonnenfuehrer_multi')).toBe(true);
  });

  it('meldet beim Oeffnen von "Bauleiter (Jan)" als Kolonnenführerin das Multikolonne-Konto an', async () => {
    const calls: string[] = [];
    const navigated: string[] = [];
    const demoLogin = (rolle: string) => {
      calls.push(rolle);
      return Promise.resolve();
    };
    const navigate = (to: string) => {
      navigated.push(to);
    };

    await openDemoFeatureRoute({
      demoMode: true,
      isAuthenticated: true,
      user: KOLONNE,
      canStampTime: true,
      targetRolle: 'kolonnenfuehrer_multi',
      targetRoute: '/teams',
      demoLogin,
      navigate,
    });
    expect(calls).toEqual(['kolonnenfuehrer_multi']);
    expect(navigated).toEqual(['/teams']);

    // Opening the same view again -> no redundant demoLogin call
    await openDemoFeatureRoute({
      demoMode: true,
      isAuthenticated: true,
      user: MULTIKOLONNE,
      canStampTime: true,
      targetRolle: 'kolonnenfuehrer_multi',
      targetRoute: '/teams',
      demoLogin,
      navigate,
    });
    expect(calls).toEqual(['kolonnenfuehrer_multi']);
    expect(navigated).toEqual(['/teams', '/teams']);
  });

  it('bietet im Banner alle fuenf Demo-Ansichten und markiert nur die aktive', () => {
    const cases: Array<[AuthUser, string]> = [
      [KOLONNE, 'demo-switch-kolonnenführer'],
      [MULTIKOLONNE, 'demo-switch-kolonnenfuehrer_multi'],
      [ZEIT, 'demo-switch-mitarbeiter'],
      [AUFTRAG, 'demo-switch-mitarbeiter_auftrag'],
      [ADMIN, 'demo-switch-admin'],
    ];
    for (const [user, activeChip] of cases) {
      const html = renderBanner(user);
      const active = CHIPS.filter((id) => chipTag(html, id).includes('aria-pressed="true"'));
      expect(active, `${user.rolle}/${user.erfassungsmodus}`).toEqual([activeChip]);
    }
  });
});
