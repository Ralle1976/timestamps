/**
 * Navigations-Daten (§ 1 UI Screen Spec) — 6 kanonische Desktop-Hauptbereiche,
 * Tablet-Rail (<= 6 Punkte) und Smartphone-Bottom-Tabs (<= 5 Tabs, Schluss mit Menü (23)).
 */

import type { ComponentType } from 'react';
import {
  LayoutDashboard,
  Inbox,
  Clock,
  History,
  CalendarDays,
  CalendarRange,
  CalendarCheck2,
  CalendarClock,
  Users,
  Briefcase,
  FileText,
  FileSignature,
  FileSpreadsheet,
  Palmtree,
  Wallet,
  FileCheck,
  Coins,
  ShieldCheck,
  Settings,
  Siren,
  KeyRound,
  SlidersHorizontal,
  Activity,
  BarChart3,
} from 'lucide-react';
import type { ModuleFlag, UserRole } from '../types';

export type NavGroup =
  | 'inbox'
  | 'dispatch'
  | 'orders'
  | 'timesheets'
  | 'staff'
  | 'compliance';

export interface NavItem {
  path: string;
  labelKey: string;
  fallbackLabel: string;
  adminLabelKey?: string;
  adminFallbackLabel?: string;
  mobileLabelKey?: string;
  icon: ComponentType<{ className?: string }>;
  group: NavGroup;
  backoffice?: boolean;
  requiresStamp?: boolean;
  allowedRoles?: UserRole[];
  flag?: ModuleFlag;
  /** Zeigt Element im Tablet-Rail (max 6 pro Rolle). */
  tablet?: boolean;
  /** Badge-Typ (z.B. offene Konflikte in D1 Inbox). */
  badgeKey?: 'inbox';
}

export const GROUP_META: Record<NavGroup, { labelKey: string; fallbackLabel: string }> = {
  inbox: { labelKey: 'nav.groups.inbox', fallbackLabel: 'Übersicht & Inbox' },
  dispatch: { labelKey: 'nav.groups.dispatch', fallbackLabel: 'Disposition & Einsatz' },
  orders: { labelKey: 'nav.groups.orders', fallbackLabel: 'Aufträge & Baustellen-Akte' },
  timesheets: { labelKey: 'nav.groups.timesheets', fallbackLabel: 'Zeitkarten & Lohn' },
  staff: { labelKey: 'nav.groups.staff', fallbackLabel: 'Mitarbeiter & Modelle' },
  compliance: { labelKey: 'nav.groups.compliance', fallbackLabel: 'Compliance & System' },
};

export const NAV_GROUP_ORDER: NavGroup[] = [
  'inbox',
  'dispatch',
  'orders',
  'timesheets',
  'staff',
  'compliance',
];

export const navItems: NavItem[] = [
  // 1. Übersicht & Inbox (max 4)
  {
    path: '/cockpit',
    labelKey: 'nav.items.cockpit',
    fallbackLabel: 'Tages-Cockpit',
    mobileLabelKey: 'nav.mobile.cockpit',
    icon: LayoutDashboard,
    group: 'inbox',
    backoffice: true,
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'],
    tablet: true,
  },
  {
    path: '/inbox',
    labelKey: 'nav.items.inbox',
    fallbackLabel: 'Konflikt- & Freigabe-Inbox',
    mobileLabelKey: 'nav.mobile.inbox',
    icon: Inbox,
    group: 'inbox',
    backoffice: true,
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'],
    tablet: true,
    badgeKey: 'inbox',
  },
  {
    path: '/planer/monitor',
    labelKey: 'nav.items.monitor',
    fallbackLabel: 'Live-Monitor',
    icon: Activity,
    group: 'inbox',
    backoffice: true,
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'],
  },
  {
    path: '/antraege',
    labelKey: 'nav.items.antraege',
    fallbackLabel: 'Anträge & Nachbearbeitung',
    mobileLabelKey: 'nav.mobile.antraege',
    icon: FileText,
    group: 'inbox',
    tablet: true,
  },

  // 2. Disposition & Einsatz (max 4)
  {
    path: '/planer',
    labelKey: 'nav.items.planer',
    fallbackLabel: 'Einsatzplaner',
    icon: CalendarClock,
    group: 'dispatch',
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'kolonnenführer'],
    tablet: true,
  },
  {
    path: '/schichtplan',
    labelKey: 'nav.items.schichtplan',
    fallbackLabel: 'Schichtplan',
    icon: CalendarRange,
    group: 'dispatch',
    flag: 'schichtplan',
  },
  {
    path: '/abwesenheiten',
    labelKey: 'nav.items.abwesenheiten',
    fallbackLabel: 'Abwesenheiten',
    icon: Palmtree,
    group: 'dispatch',
  },
  {
    path: '/teams',
    labelKey: 'nav.items.teams',
    fallbackLabel: 'Kolonnen & Mitarbeiter',
    mobileLabelKey: 'nav.mobile.kolonne',
    icon: Users,
    group: 'dispatch',
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'kolonnenführer'],
    flag: 'kolonnen',
    tablet: true,
  },

  // 3. Aufträge & Baustellen-Akte (max 4)
  {
    path: '/auftraege',
    labelKey: 'nav.items.auftraege',
    fallbackLabel: 'Aufträge',
    mobileLabelKey: 'nav.mobile.auftraege',
    icon: Briefcase,
    group: 'orders',
    allowedRoles: ['admin', 'disponent', 'projektleiter'],
    flag: 'auftragsbuchung',
    tablet: true,
  },
  {
    path: '/regieberichte',
    labelKey: 'nav.items.regieberichte',
    fallbackLabel: 'Regieberichte',
    icon: FileSignature,
    group: 'orders',
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'kolonnenführer', 'pruefer_readonly'],
  },
  {
    path: '/meine-termine',
    labelKey: 'nav.items.meineTermine',
    fallbackLabel: 'Meine Termine',
    adminLabelKey: 'nav.items.teamTermine',
    adminFallbackLabel: 'Team-Termine',
    icon: CalendarCheck2,
    group: 'orders',
  },
  {
    path: '/kalender',
    labelKey: 'nav.items.kalender',
    fallbackLabel: 'Kalender',
    icon: CalendarDays,
    group: 'orders',
  },

  // 4. Zeitkarten & Lohn (max 4 sichtbare je Rolle — Admin sieht nie Stempeln!)
  {
    path: '/time-tracking',
    labelKey: 'nav.items.stempeln',
    fallbackLabel: 'Stempeln',
    mobileLabelKey: 'nav.mobile.stempeln',
    icon: History,
    group: 'timesheets',
    requiresStamp: true,
    flag: 'stempeluhr',
    tablet: true,
  },
  {
    path: '/dashboard',
    labelKey: 'nav.items.meineZeit',
    fallbackLabel: 'Meine Zeit',
    mobileLabelKey: 'nav.mobile.zeit',
    icon: Clock,
    group: 'timesheets',
    requiresStamp: true,
    flag: 'stempeluhr',
    tablet: true,
  },
  {
    path: '/stundenzettel',
    labelKey: 'nav.items.stundenzettel',
    fallbackLabel: 'Stundenzettel',
    icon: FileSpreadsheet,
    group: 'timesheets',
    allowedRoles: [
      'admin',
      'kolonnenführer',
      'mitarbeiter',
      'disponent',
      'projektleiter',
      'sachbearbeiter_lohn',
    ],
    flag: 'stundenzettel',
    tablet: true,
  },
  {
    path: '/zeitkarten',
    labelKey: 'nav.items.zeitkarten',
    fallbackLabel: 'Meine Zeitkarte',
    icon: BarChart3,
    group: 'timesheets',
    allowedRoles: ['mitarbeiter', 'kolonnenführer'],
    tablet: true,
  },
  {
    path: '/auswertung',
    labelKey: 'nav.items.auswertung',
    fallbackLabel: 'Lohn-Auswertung & DATEV',
    icon: BarChart3,
    group: 'timesheets',
    backoffice: true,
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly'],
    tablet: true,
  },
  {
    path: '/monatsabschluss',
    labelKey: 'nav.items.monatsabschluss',
    fallbackLabel: 'Monatsabschluss',
    icon: FileCheck,
    group: 'timesheets',
    backoffice: true,
    allowedRoles: ['admin', 'sachbearbeiter_lohn', 'pruefer_readonly'],
    tablet: true,
  },

  // 5. Mitarbeiter & Modelle (max 4)
  {
    path: '/mitarbeiter',
    labelKey: 'nav.items.mitarbeiter',
    fallbackLabel: 'Mitarbeiter & Rollen',
    icon: Users,
    group: 'staff',
    backoffice: true,
    allowedRoles: ['admin', 'pruefer_readonly'],
    tablet: true,
  },
  {
    path: '/zeitmodelle',
    labelKey: 'nav.items.zeitmodelle',
    fallbackLabel: 'Zeitmodelle & Regeln',
    icon: CalendarRange,
    group: 'staff',
    backoffice: true,
    allowedRoles: ['admin', 'pruefer_readonly'],
  },
  {
    path: '/saetze',
    labelKey: 'nav.items.saetze',
    fallbackLabel: 'Sätze & Qualifikationen',
    icon: Coins,
    group: 'staff',
    backoffice: true,
    allowedRoles: ['admin', 'pruefer_readonly'],
  },
  {
    path: '/urlaubskonto',
    labelKey: 'nav.items.urlaubskonto',
    fallbackLabel: 'Urlaubskonto',
    icon: Wallet,
    group: 'timesheets',
    tablet: true,
  },
  {
    path: '/arbeitsunfaelle',
    labelKey: 'nav.items.arbeitsunfaelle',
    fallbackLabel: 'Arbeitsunfälle',
    icon: Siren,
    group: 'staff',
    allowedRoles: ['admin', 'disponent', 'projektleiter', 'kolonnenführer', 'sachbearbeiter_lohn'],
  },

  // 6. Compliance & System (max 4)
  {
    path: '/audit',
    labelKey: 'nav.items.audit',
    fallbackLabel: 'GoBD-Audit',
    icon: ShieldCheck,
    group: 'compliance',
    backoffice: true,
    allowedRoles: ['admin', 'sachbearbeiter_lohn', 'pruefer_readonly'],
  },
  {
    path: '/einstellungen/branchen',
    labelKey: 'nav.items.branchen',
    fallbackLabel: 'Branchen & Module',
    icon: SlidersHorizontal,
    group: 'compliance',
    allowedRoles: ['admin'],
  },
  {
    path: '/einstellungen',
    labelKey: 'nav.items.einstellungen',
    fallbackLabel: 'Mandant & Einstellungen',
    icon: Settings,
    group: 'compliance',
    allowedRoles: ['admin'],
  },
  {
    path: '/passwort',
    labelKey: 'nav.items.passwort',
    fallbackLabel: 'Konto, Sprache & Push',
    mobileLabelKey: 'nav.mobile.konto',
    icon: KeyRound,
    group: 'compliance',
    tablet: true,
  },
];

export interface NavFilterContext {
  role?: UserRole | null;
  isAdmin: boolean;
  isKolonnenführer: boolean;
  isBackoffice: boolean;
  canStampTime: boolean;
  istAktiv: (flag: ModuleFlag) => boolean;
}

export function canAccessNavItem(item: NavItem, ctx: NavFilterContext): boolean {
  if (item.flag && !ctx.istAktiv(item.flag)) return false;

  // Zwei-Konten-Prinzip: Admin & Prüfer stempeln strikt NIE
  if (item.requiresStamp) {
    if (!ctx.canStampTime || ctx.isAdmin || ctx.role === 'pruefer_readonly') {
      return false;
    }
  }

  if (item.backoffice && !ctx.isBackoffice) {
    return false;
  }

  if (item.allowedRoles) {
    if (ctx.role) {
      return item.allowedRoles.includes(ctx.role);
    }
    // Test-Fallback falls nur Booleans gemockt sind
    if (item.allowedRoles.includes('admin') && item.allowedRoles.length === 1) {
      return ctx.isAdmin;
    }
    if (item.allowedRoles.includes('kolonnenführer')) {
      return ctx.isAdmin || ctx.isKolonnenführer || ctx.isBackoffice;
    }
    if (item.backoffice) {
      return ctx.isBackoffice;
    }
    return ctx.isAdmin;
  }

  return true;
}

/**
 * Verbindliche Smartphone-Bottom-Tabs (<= 5 Items) je Rollenklasse:
 * - Mitarbeiter: Stempeln, Meine Zeit, Anträge, Konto
 * - Kolonnenführer: Kolonne, Stempeln, Regie/Termine, Anträge, Konto
 * - Backoffice: Inbox, Cockpit, Aufträge/Kalender, Konto (Admin ohne Stempeln!)
 * - Prüfer: Cockpit, Audit, Konto
 */
export function buildMobileBottomTabs(accessible: NavItem[], ctx: NavFilterContext): NavItem[] {
  const byPath = new Map(accessible.map((item) => [item.path, item]));
  const pick = (paths: string[]) =>
    paths.map((p) => byPath.get(p)).filter((x): x is NavItem => Boolean(x)).slice(0, 5);

  if (ctx.role === 'pruefer_readonly') {
    return pick(['/cockpit', '/audit', '/passwort']);
  }
  if (ctx.isBackoffice) {
    return pick(['/inbox', '/cockpit', byPath.has('/auftraege') ? '/auftraege' : '/kalender', '/passwort']);
  }
  if (ctx.isKolonnenführer) {
    if (!byPath.has('/time-tracking') && byPath.has('/stundenzettel')) {
      return pick(['/stundenzettel', '/teams', '/meine-termine', '/antraege', '/passwort']);
    }
    if (!byPath.has('/time-tracking') && byPath.has('/zeitkarten')) {
      return pick(['/zeitkarten', '/teams', '/meine-termine', '/antraege', '/passwort']);
    }
    return pick(['/dashboard', '/teams', '/time-tracking', '/antraege', '/passwort']);
  }
  if (!byPath.has('/time-tracking') && byPath.has('/stundenzettel')) {
    return pick(['/stundenzettel', '/zeitkarten', '/meine-termine', '/antraege', '/passwort']);
  }
  if (!byPath.has('/time-tracking') && byPath.has('/zeitkarten')) {
    return pick(['/zeitkarten', '/meine-termine', '/antraege', '/passwort']);
  }
  return pick(['/time-tracking', '/dashboard', '/meine-termine', '/antraege', '/passwort']);
}

/**
 * Reduzierte Desktop-/Tablet-Punkte für reine Mitarbeiter ohne Team-/Admin-Rechte.
 */
export function buildEmployeeCompactItems(accessible: NavItem[]): NavItem[] {
  const byPath = new Map(accessible.map((item) => [item.path, item]));
  return [
    '/time-tracking',
    '/dashboard',
    '/stundenzettel',
    '/zeitkarten',
    '/urlaubskonto',
    '/meine-termine',
    '/antraege',
    '/passwort',
  ]
    .map((p) => byPath.get(p))
    .filter((x): x is NavItem => Boolean(x));
}

/**
 * Tablet-Rail: zeigt alle als tablet-relevant markierten, zugänglichen Punkte
 * ohne stummes Abschneiden von /monatsabschluss, /urlaubskonto, /auswertung,
 * /mitarbeiter oder /passwort (#69).
 */
export function buildTabletRailItems(accessible: NavItem[]): NavItem[] {
  return accessible.filter((item) => Boolean(item.tablet));
}
