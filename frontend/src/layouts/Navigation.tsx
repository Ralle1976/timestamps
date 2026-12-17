/**
 * Geräte-adaptive Navigation (UI Screen Spec § 0–1):
 * - Smartphone (< 768px): Fixe Bottom-Tab-Bar (<= 5 Tabs) + kompaktes Backoffice-Hinweisbanner.
 *   Kein „Menü (23)“ Drawer mehr!
 * - Tablet (768px–1279px): Einklappbare Navigation-Rail (<= 6 Kernpunkte).
 * - Desktop (>= 1280px): Strukturierte 6-Gruppen-Sidebar (<= 4 Unterpunkte je Gruppe) bzw.
 *   reduzierte 5-Punkt-Sidebar für reine Mitarbeiter.
 */

import React, { useEffect, useMemo, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { ChevronDown, ChevronLeft, ChevronRight, HelpCircle, Info } from 'lucide-react';
import { useAuth, useModuleFlags } from '../hooks';
import { useI18n } from '../i18n';
import { cn } from '../utils';
import {
  GROUP_META,
  NAV_GROUP_ORDER,
  buildEmployeeCompactItems,
  buildMobileBottomTabs,
  buildTabletRailItems,
  canAccessNavItem,
  navItems,
  type NavFilterContext,
  type NavGroup,
  type NavItem,
} from './navItems';

export interface NavigationProps {
  inboxBadgeCount?: number;
}

function tourTagForPath(path: string): string | undefined {
  switch (path) {
    case '/dashboard':
    case '/time-tracking':
      return 'nav-stempeln';
    case '/auftraege':
    case '/regieberichte':
      return 'nav-auftraege';
    case '/planer':
    case '/teams':
    case '/schichtplan':
    case '/kalender':
      return 'nav-planer';
    case '/cockpit':
      return 'nav-cockpit';
    case '/einstellungen':
    case '/einstellungen/branchen':
    case '/audit':
      return 'nav-admin-settings';
    default:
      return undefined;
  }
}

export const Navigation: React.FC<NavigationProps> = ({ inboxBadgeCount = 0 }) => {
  const { user, isAdmin, isKolonnenführer, isBackoffice, canStampTime } = useAuth();
  const { istAktiv } = useModuleFlags();
  const { t, isRtl } = useI18n();
  const location = useLocation();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [railExpanded, setRailExpanded] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<NavGroup, boolean>>({
    inbox: true,
    dispatch: true,
    orders: true,
    timesheets: true,
    staff: true,
    compliance: true,
  });

  const ctx = useMemo<NavFilterContext>(
    () => ({
      role: user?.rolle,
      isAdmin,
      isKolonnenführer,
      isBackoffice,
      canStampTime,
      istAktiv,
    }),
    [user?.rolle, isAdmin, isKolonnenführer, isBackoffice, canStampTime, istAktiv]
  );

  const accessible = useMemo(
    () => navItems.filter((item) => canAccessNavItem(item, ctx)),
    [ctx]
  );

  const activeItem = useMemo(
    () => accessible.find((item) => location.pathname === item.path || location.pathname.startsWith(`${item.path}/`)),
    [accessible, location.pathname]
  );

  useEffect(() => {
    if (activeItem) {
      setOpenGroups((prev) => ({ ...prev, [activeItem.group]: true }));
    }
  }, [activeItem]);

  const itemLabel = (item: NavItem) => {
    if (ctx.isBackoffice && item.adminLabelKey) {
      const translatedAdmin = t(item.adminLabelKey);
      return translatedAdmin !== item.adminLabelKey
        ? translatedAdmin
        : (item.adminFallbackLabel ?? item.fallbackLabel);
    }
    const translated = t(item.labelKey);
    return translated !== item.labelKey ? translated : item.fallbackLabel;
  };

  const mobileLabel = (item: NavItem) => {
    if (item.mobileLabelKey) {
      const translated = t(item.mobileLabelKey);
      if (translated !== item.mobileLabelKey) return translated;
    }
    return itemLabel(item);
  };

  const isPureEmployee = !ctx.isBackoffice && !ctx.isKolonnenführer;
  const mobileBottomTabs = useMemo(() => buildMobileBottomTabs(accessible, ctx), [accessible, ctx]);
  const tabletRailItems = useMemo(
    () => buildTabletRailItems(accessible),
    [accessible]
  );
  const compactEmployeeItems = useMemo(() => buildEmployeeCompactItems(accessible), [accessible]);

  const desktopSections = useMemo(
    () =>
      NAV_GROUP_ORDER.map((group) => {
        const meta = GROUP_META[group];
        const label = t(meta.labelKey) !== meta.labelKey ? t(meta.labelKey) : meta.fallbackLabel;
        return {
          group,
          label,
          items: accessible.filter((item) => item.group === group),
        };
      }).filter((sec) => sec.items.length > 0),
    [accessible, t]
  );

  const CollapseIcon = sidebarCollapsed
    ? isRtl
      ? ChevronLeft
      : ChevronRight
    : isRtl
      ? ChevronRight
      : ChevronLeft;

  const toggleGroup = (group: NavGroup) => {
    setOpenGroups((prev) => ({ ...prev, [group]: !prev[group] }));
  };

  return (
    <>
      {/* 1. Smartphone (< 768px): Hinweisbanner für Backoffice/Prüfer + Fixe Bottom-Tab-Bar (<= 5 Tabs) */}
      {(isBackoffice || user?.rolle === 'pruefer_readonly') && (
        <div
          data-testid="mobile-backoffice-banner"
          className="zr-schichtkante-pause border-b border-warning-600/30 bg-warning-50 px-3 py-2 text-xs text-ink md:hidden"
        >
          <div className="flex items-start gap-2">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning-600" aria-hidden="true" />
            <span>
              {user?.rolle === 'pruefer_readonly'
                ? t('common.readonlyNotice')
                : t('common.backofficeMobileBanner')}
            </span>
          </div>
        </div>
      )}

      <nav
        aria-label="Mobile Navigation"
        data-testid="mobile-bottom-nav"
        className="zr-landscape-bottom-nav fixed inset-x-0 bottom-0 z-40 flex h-16 items-stretch border-t border-ink-border bg-surface md:hidden"
      >
        {mobileBottomTabs.map((item) => {
          const Icon = item.icon;
          const badge = item.badgeKey === 'inbox' && inboxBadgeCount > 0 ? inboxBadgeCount : 0;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              data-tour={tourTagForPath(item.path)}
              className={({ isActive }) =>
                cn(
                  'relative flex min-h-[56px] flex-1 flex-col items-center justify-center gap-0.5 border-t-2 px-1 text-[11px] font-medium transition-colors',
                  isActive
                    ? 'border-primary-600 bg-primary-50/50 text-primary-ink'
                    : 'border-transparent text-ink-muted hover:text-ink'
                )
              }
            >
              <span className="relative">
                <Icon className="h-5 w-5" aria-hidden="true" />
                {badge > 0 && (
                  <span className="absolute -end-2.5 -top-1.5 inline-flex min-w-[16px] items-center justify-center rounded-full bg-danger-600 px-1 text-[10px] font-bold tabular-nums text-[var(--zr-danger-contrast)]">
                    {badge}
                  </span>
                )}
              </span>
              <span className="max-w-full truncate px-0.5">{mobileLabel(item)}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* 2. Tablet (768px - 1279px): Einklappbare Navigation-Rail (<= 6 Einträge) */}
      <aside
        aria-label="Tablet Navigation"
        data-testid="tablet-nav-rail"
        className={cn(
          'hidden shrink-0 flex-col border-e border-ink-border bg-surface transition-[width] duration-150 md:flex xl:hidden',
          railExpanded ? 'w-56' : 'w-[72px]'
        )}
      >
        <div className="flex items-center justify-end border-b border-ink-border p-2">
          <button
            type="button"
            onClick={() => setRailExpanded((v) => !v)}
            aria-label="Tablet-Navigation umschalten"
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken hover:text-ink"
          >
            {railExpanded ? (
              isRtl ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />
            ) : isRtl ? (
              <ChevronLeft className="h-4 w-4" />
            ) : (
              <ChevronRight className="h-4 w-4" />
            )}
          </button>
        </div>
        <div className="flex-1 space-y-1 overflow-y-auto p-2">
          {tabletRailItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                title={itemLabel(item)}
                data-tour={tourTagForPath(item.path)}
                className={({ isActive }) =>
                  cn(
                    'flex min-h-[48px] items-center gap-3 rounded-md px-3 py-2 text-xs font-medium transition-colors',
                    railExpanded ? 'justify-start' : 'justify-center',
                    isActive
                      ? 'bg-primary-50 text-primary-ink'
                      : 'text-ink-muted hover:bg-surface-sunken hover:text-ink'
                  )
                }
              >
                <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                {railExpanded && <span className="truncate">{itemLabel(item)}</span>}
              </NavLink>
            );
          })}
        </div>
        <div className="border-t border-ink-border p-2">
          <NavLink
            to="/hilfe"
            title="Hilfe & Videos"
            data-testid="tablet-nav-hilfe-link"
            className={({ isActive }) =>
              cn(
                'flex min-h-[48px] items-center gap-3 rounded-md px-3 py-2 text-xs font-medium transition-colors',
                railExpanded ? 'justify-start' : 'justify-center',
                isActive
                  ? 'bg-primary-50 text-primary-ink'
                  : 'text-ink-muted hover:bg-surface-sunken hover:text-ink'
              )
            }
          >
            <HelpCircle className="h-5 w-5 shrink-0 text-primary-ink" aria-hidden="true" />
            {railExpanded && <span className="truncate">Hilfe &amp; Videos</span>}
          </NavLink>
        </div>
      </aside>

      {/* 3. Desktop (>= 1280px): 6 Hauptbereiche (max 4 je Gruppe) oder 5-Punkt Mitarbeiter-Bar */}
      <aside
        aria-label="Desktop Hauptnavigation"
        data-testid="desktop-sidebar-nav"
        className={cn(
          'hidden shrink-0 flex-col border-e border-ink-border bg-surface transition-[width] duration-150 xl:flex',
          sidebarCollapsed ? 'w-[68px]' : 'w-64'
        )}
      >
        <div className="flex items-center justify-between border-b border-ink-border px-3 py-2.5">
          {!sidebarCollapsed && (
            <span className="text-xs font-semibold text-ink-muted">
              {isPureEmployee ? t('nav.items.meineZeit') : t('common.workspaces')}
            </span>
          )}
          <button
            type="button"
            onClick={() => setSidebarCollapsed((v) => !v)}
            aria-label="Seitenleiste umschalten"
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken hover:text-ink"
          >
            <CollapseIcon className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-2.5">
          {isPureEmployee ? (
            <div className="space-y-1">
              {compactEmployeeItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    title={itemLabel(item)}
                    data-tour={tourTagForPath(item.path)}
                    className={({ isActive }) =>
                      cn(
                        'flex min-h-[44px] items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors',
                        sidebarCollapsed && 'justify-center px-2',
                        isActive
                          ? 'border-s-[3px] border-primary-600 bg-primary-50 text-primary-ink'
                          : 'text-ink hover:bg-surface-sunken'
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    {!sidebarCollapsed && <span className="truncate">{itemLabel(item)}</span>}
                  </NavLink>
                );
              })}
            </div>
          ) : (
            desktopSections.map((section) => {
              const isOpen = openGroups[section.group] ?? true;
              return (
                <div key={section.group} className="space-y-1" data-nav-group={section.group}>
                  {!sidebarCollapsed && (
                      <button
                        type="button"
                        onClick={() => toggleGroup(section.group)}
                        aria-expanded={isOpen}
                        className="flex min-h-[44px] w-full items-center justify-between rounded px-2 py-1 text-start text-xs font-semibold text-ink-muted hover:bg-surface-sunken hover:text-ink"
                      >
                      <span className="truncate">{section.label}</span>
                      <ChevronDown
                        className={cn(
                          'h-3.5 w-3.5 shrink-0 transition-transform duration-150',
                          !isOpen && '-rotate-90'
                        )}
                        aria-hidden="true"
                      />
                    </button>
                  )}
                  {(sidebarCollapsed || isOpen) && (
                    <div className="space-y-0.5">
                      {section.items.map((item) => {
                        const Icon = item.icon;
                        const badge =
                          item.badgeKey === 'inbox' && inboxBadgeCount > 0 ? inboxBadgeCount : 0;
                        return (
                          <NavLink
                            key={item.path}
                            to={item.path}
                            title={itemLabel(item)}
                            data-tour={tourTagForPath(item.path)}
                              className={({ isActive }) =>
                                cn(
                                  'flex min-h-[44px] items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors',
                                  sidebarCollapsed && 'justify-center px-2',
                                  isActive
                                    ? 'border-s-[3px] border-primary-600 bg-primary-50 text-primary-ink'
                                    : 'text-ink hover:bg-surface-sunken'
                                )
                              }
                          >
                            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                            {!sidebarCollapsed && (
                              <span className="flex-1 truncate">{itemLabel(item)}</span>
                            )}
                            {!sidebarCollapsed && badge > 0 && (
                              <span className="inline-flex min-w-[20px] items-center justify-center rounded-full bg-danger-600 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-[var(--zr-danger-contrast)]">
                                {badge}
                              </span>
                            )}
                          </NavLink>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
        <div className="border-t border-ink-border p-2.5">
          <NavLink
            to="/hilfe"
            title="Hilfe & Videos"
            data-testid="nav-hilfe-link"
            className={({ isActive }) =>
              cn(
                'flex min-h-[44px] items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors',
                sidebarCollapsed && 'justify-center px-2',
                isActive
                  ? 'border-s-[3px] border-primary-600 bg-primary-50 text-primary-ink'
                  : 'text-ink hover:bg-surface-sunken'
              )
            }
          >
            <HelpCircle className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
            {!sidebarCollapsed && <span className="truncate">Hilfe &amp; Videos</span>}
          </NavLink>
        </div>
      </aside>
    </>
  );
};
