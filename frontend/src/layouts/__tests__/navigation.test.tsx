/**
 * Geräte-adaptive Navigation (UI Spec § 0-1):
 * - Schluss mit "Menü (23)" & "Mehr (N)"
 * - Smartphone Bottom-Bar (<= 5 Tabs), Tablet-Rail (<= 6), Desktop 6-Gruppen-Sidebar (<= 4 je Gruppe)
 * - Harte Rollenparität (Admin ohne Stempeln, Kolonnenführer ohne Exporte, Prüfer RO)
 */
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import type { UserRole } from '../../types';

interface Hooks {
  authHook: {
    user: { rolle: UserRole } | null;
    isAdmin: boolean;
    isKolonnenführer: boolean;
    isBackoffice: boolean;
    canStampTime: boolean;
  };
  flagsHook: { geladen: boolean; istAktiv: (flag: string) => boolean };
}

const { authHook, flagsHook } = vi.hoisted<Hooks>(() => ({
  authHook: {
    user: { rolle: 'mitarbeiter' },
    isAdmin: false,
    isKolonnenführer: false,
    isBackoffice: false,
    canStampTime: true,
  },
  flagsHook: { geladen: true, istAktiv: () => true },
}));

vi.mock('../../hooks', () => ({
  useAuth: () => authHook,
  useModuleFlags: () => flagsHook,
}));

import { Navigation } from '../Navigation';
import {
  GROUP_META,
  NAV_GROUP_ORDER,
  buildMobileBottomTabs,
  buildTabletRailItems,
  canAccessNavItem,
  navItems,
  type NavFilterContext,
} from '../navItems';
import { I18nProvider } from '../../i18n';

const html = (path = '/cockpit') =>
  renderToStaticMarkup(
    <I18nProvider initialLocale="de">
      <MemoryRouter initialEntries={[path]}>
        <Navigation inboxBadgeCount={2} />
      </MemoryRouter>
    </I18nProvider>
  );

describe('Navigation (Wave 2A Device-Adaptive & Role Parity)', () => {
  beforeEach(() => {
    Object.assign(authHook, {
      user: { rolle: 'mitarbeiter' },
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: false,
      canStampTime: true,
    });
    Object.assign(flagsHook, { geladen: true, istAktiv: () => true });
  });

  it('rendert niemals ein flaches "Menü (23)" oder "Mehr (N)" Menue', () => {
    Object.assign(authHook, {
      user: { rolle: 'admin' },
      isAdmin: true,
      isBackoffice: true,
      canStampTime: false,
    });
    const markup = html('/inbox');

    expect(markup).not.toContain('Menü (');
    expect(markup).not.toContain('Mehr (');
    expect(markup).toContain('data-testid="mobile-bottom-nav"');
    expect(markup).toContain('data-testid="tablet-nav-rail"');
    expect(markup).toContain('data-testid="desktop-sidebar-nav"');
  });

  it('erzwingt Zwei-Konten-Prinzip: Admin sieht niemals Stempel-Routen', () => {
    Object.assign(authHook, {
      user: { rolle: 'admin' },
      isAdmin: true,
      isBackoffice: true,
      canStampTime: true, // selbst bei inkonsistentem Flag strikt gesperrt!
    });
    const markup = html('/cockpit');

    expect(markup).not.toContain('href="/time-tracking"');
    expect(markup).not.toContain('href="/dashboard"');
    expect(markup).toContain('href="/stundenzettel"');
    expect(markup).toContain('href="/inbox"');
    expect(markup).toContain('href="/zeitmodelle"');
    expect(markup).toContain('data-testid="mobile-backoffice-banner"');
  });

  it('sperrt Lohn-Auswertung & Monatsabschluss strikt fuer Kolonnenfuehrer', () => {
    Object.assign(authHook, {
      user: { rolle: 'kolonnenführer' },
      isAdmin: false,
      isKolonnenführer: true,
      isBackoffice: false,
      canStampTime: true,
    });
    const markup = html('/teams');

    expect(markup).toContain('href="/teams"');
    expect(markup).toContain('href="/time-tracking"');
    expect(markup).not.toContain('href="/auswertung"');
    expect(markup).not.toContain('href="/monatsabschluss"');
    expect(markup).not.toContain('href="/zeitmodelle"');
  });

  it('liefert maximal 5 Bottom-Tabs je Rolle auf Smartphone (< 768px)', () => {
    const roles: Array<{ label: string; ctx: NavFilterContext; expectedMax: number }> = [
      {
        label: 'mitarbeiter',
        ctx: { role: 'mitarbeiter', isAdmin: false, isKolonnenführer: false, isBackoffice: false, canStampTime: true, istAktiv: () => true },
        expectedMax: 5,
      },
      {
        label: 'kolonnenführer',
        ctx: { role: 'kolonnenführer', isAdmin: false, isKolonnenführer: true, isBackoffice: false, canStampTime: true, istAktiv: () => true },
        expectedMax: 5,
      },
      {
        label: 'admin',
        ctx: { role: 'admin', isAdmin: true, isKolonnenführer: false, isBackoffice: true, canStampTime: false, istAktiv: () => true },
        expectedMax: 4,
      },
      {
        label: 'pruefer_readonly',
        ctx: { role: 'pruefer_readonly', isAdmin: false, isKolonnenführer: false, isBackoffice: true, canStampTime: false, istAktiv: () => true },
        expectedMax: 3,
      },
    ];

    for (const r of roles) {
      const accessible = navItems.filter((item) => canAccessNavItem(item, r.ctx));
      const tabs = buildMobileBottomTabs(accessible, r.ctx);
      expect(tabs.length, r.label).toBeGreaterThanOrEqual(3);
      expect(tabs.length, r.label).toBeLessThanOrEqual(r.expectedMax);
    }
  });

  it('ordnet Desktop-Sidebar in genau 6 Hauptbereiche mit maximal 4 sichtbaren Eintraegen je Gruppe', () => {
    expect(NAV_GROUP_ORDER).toHaveLength(6);
    expect(Object.keys(GROUP_META)).toHaveLength(6);

    const adminCtx: NavFilterContext = {
      role: 'admin',
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: false,
      istAktiv: () => true,
    };
    const accessibleAdmin = navItems.filter((item) => canAccessNavItem(item, adminCtx));
    for (const grp of NAV_GROUP_ORDER) {
      const count = accessibleAdmin.filter((i) => i.group === grp).length;
      expect(count, `Gruppe ${grp}`).toBeGreaterThan(0);
      expect(count, `Gruppe ${grp}`).toBeLessThanOrEqual(4);
    }
  });

  it('blendet deaktivierte Modul-Flags zuverlaessig aus', () => {
    Object.assign(authHook, {
      user: { rolle: 'admin' },
      isAdmin: true,
      isBackoffice: true,
      canStampTime: false,
    });
    flagsHook.istAktiv = () => false;
    const markup = html('/cockpit');

    expect(markup).not.toContain('href="/teams"');
    expect(markup).not.toContain('href="/auftraege"');
    expect(markup).not.toContain('href="/schichtplan"');
    expect(markup).toContain('href="/inbox"');
  });

  it('sperrt /saetze und /zeitmodelle fuer sachbearbeiter_lohn und schuetzt /cockpit fuer Backoffice-Rollen', () => {
    const lohnCtx: NavFilterContext = {
      role: 'sachbearbeiter_lohn',
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: false,
      istAktiv: () => true,
    };
    const prueferCtx: NavFilterContext = {
      role: 'pruefer_readonly',
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: false,
      istAktiv: () => true,
    };
    const feldCtx: NavFilterContext = {
      role: 'kolonnenführer',
      isAdmin: false,
      isKolonnenführer: true,
      isBackoffice: false,
      canStampTime: true,
      istAktiv: () => true,
    };

    const saetze = navItems.find((i) => i.path === '/saetze')!;
    const zeitmodelle = navItems.find((i) => i.path === '/zeitmodelle')!;
    const cockpit = navItems.find((i) => i.path === '/cockpit')!;

    expect(canAccessNavItem(saetze, lohnCtx)).toBe(false);
    expect(canAccessNavItem(zeitmodelle, lohnCtx)).toBe(false);
    expect(canAccessNavItem(saetze, prueferCtx)).toBe(true);
    expect(canAccessNavItem(zeitmodelle, prueferCtx)).toBe(true);

    expect(canAccessNavItem(cockpit, lohnCtx)).toBe(true);
    expect(canAccessNavItem(cockpit, prueferCtx)).toBe(true);
    expect(canAccessNavItem(cockpit, feldCtx)).toBe(false);
  });

  it('zeigt fuer Mitarbeiter/Kolonnenfuehrer "Meine Termine" und fuer Admin/Disponent "Team-Termine"', () => {
    Object.assign(authHook, {
      user: { rolle: 'mitarbeiter' },
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: false,
      canStampTime: true,
    });
    const mitarbeiterHtml = html('/dashboard');
    expect(mitarbeiterHtml).toContain('Meine Termine');
    expect(mitarbeiterHtml).not.toContain('Team-Termine');

    Object.assign(authHook, {
      user: { rolle: 'kolonnenführer' },
      isAdmin: false,
      isKolonnenführer: true,
      isBackoffice: false,
      canStampTime: true,
    });
    const kolonneHtml = html('/teams');
    expect(kolonneHtml).toContain('Meine Termine');
    expect(kolonneHtml).not.toContain('Team-Termine');

    Object.assign(authHook, {
      user: { rolle: 'admin' },
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: false,
    });
    const adminHtml = html('/cockpit');
    expect(adminHtml).toContain('Team-Termine');
    expect(adminHtml).not.toContain('Meine Termine');

    Object.assign(authHook, {
      user: { rolle: 'disponent' },
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: true,
    });
    const disponentHtml = html('/cockpit');
    expect(disponentHtml).toContain('Team-Termine');
    expect(disponentHtml).not.toContain('Meine Termine');
  });

  it('macht /stundenzettel fuer Mitarbeiter und Kolonnenfuehrer ueber Preset und Vollausbau erreichbar (#41)', () => {
    const mitarbeiterAllCtx: NavFilterContext = {
      role: 'mitarbeiter',
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: false,
      canStampTime: true,
      istAktiv: () => true,
    };
    const mitarbeiterSheetCtx: NavFilterContext = {
      ...mitarbeiterAllCtx,
      istAktiv: (flag) => flag !== 'stempeluhr',
    };

    const allAccessible = navItems.filter((item) => canAccessNavItem(item, mitarbeiterAllCtx));
    const sheetAccessible = navItems.filter((item) => canAccessNavItem(item, mitarbeiterSheetCtx));

    const stundenzettelItem = navItems.find((i) => i.path === '/stundenzettel')!;
    expect(stundenzettelItem.tablet).toBe(true);

    expect(sheetAccessible.filter((i) => i.tablet).slice(0, 6).map((i) => i.path)).toContain('/stundenzettel');
    expect(allAccessible.filter((i) => i.tablet).slice(0, 6).map((i) => i.path)).toContain('/stundenzettel');

    const sheetMobilePaths = buildMobileBottomTabs(sheetAccessible, mitarbeiterSheetCtx).map((i) => i.path);
    expect(sheetMobilePaths).toContain('/stundenzettel');

    // Preset „Stundenzettel“ (stempeluhr aus, stundenzettel an): Desktop, Tablet und Mobile enthalten /stundenzettel
    flagsHook.istAktiv = (flag) => flag !== 'stempeluhr';
    Object.assign(authHook, {
      user: { rolle: 'mitarbeiter' },
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: false,
      canStampTime: true,
    });
    const employeeSheetHtml = html('/stundenzettel');
    expect(employeeSheetHtml).toContain('href="/stundenzettel"');

    const kolonneSheetCtx: NavFilterContext = {
      role: 'kolonnenführer',
      isAdmin: false,
      isKolonnenführer: true,
      isBackoffice: false,
      canStampTime: true,
      istAktiv: (flag) => flag !== 'stempeluhr',
    };
    const kolonneAccessible = navItems.filter((item) => canAccessNavItem(item, kolonneSheetCtx));
    expect(buildMobileBottomTabs(kolonneAccessible, kolonneSheetCtx).map((i) => i.path)).toContain('/stundenzettel');
  });

  it('schneidet /monatsabschluss, /urlaubskonto, /auswertung, /mitarbeiter, /passwort und /zeitkarten weder in Sidebar noch Tablet-Rail ab (#69)', () => {
    Object.assign(authHook, {
      user: { rolle: 'sachbearbeiter_lohn' },
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: true,
    });
    flagsHook.istAktiv = () => true;
    const lohnHtml = html('/cockpit');

    expect(lohnHtml).toContain('href="/time-tracking"');
    expect(lohnHtml).toContain('href="/dashboard"');
    expect(lohnHtml).toContain('href="/stundenzettel"');
    expect(lohnHtml).toContain('href="/auswertung"');
    expect(lohnHtml).toContain('href="/monatsabschluss"');
    expect(lohnHtml).toContain('href="/urlaubskonto"');
    expect(lohnHtml).toContain('href="/passwort"');

    const adminCtx: NavFilterContext = {
      role: 'admin',
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: false,
      istAktiv: () => true,
    };
    const adminTabletPaths = buildTabletRailItems(
      navItems.filter((i) => canAccessNavItem(i, adminCtx)),
    ).map((i) => i.path);
    expect(adminTabletPaths).toContain('/auswertung');
    expect(adminTabletPaths).toContain('/monatsabschluss');
    expect(adminTabletPaths).toContain('/urlaubskonto');
    expect(adminTabletPaths).toContain('/mitarbeiter');
    expect(adminTabletPaths).toContain('/passwort');
    expect(adminTabletPaths).toContain('/stundenzettel');

    Object.assign(authHook, {
      user: { rolle: 'mitarbeiter' },
      isAdmin: false,
      isKolonnenführer: false,
      isBackoffice: false,
      canStampTime: true,
    });
    const maHtml = html('/dashboard');
    expect(maHtml).toContain('href="/zeitkarten"');
    expect(maHtml).toContain('href="/urlaubskonto"');
  });
});
