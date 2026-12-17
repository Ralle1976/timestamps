/**
 * Header Component — DESIGN.md v2
 * Top bar mit Marke, persistenter 1-Klick-Stempeluhr (HeaderStampBar) fuer
 * alle berechtigten Rollen, Benutzerinfo, Hinweisen und Abmelden.
 */

import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { LogOut, User, Globe, ChevronDown, Smartphone } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../hooks';
import { usePwaInstall } from '../hooks/usePwaInstall';
import { Button, ThemeModeToggle } from '../components/common';
import { HeaderStampBar } from '../components/time/HeaderStampBar';
import { ServerLiveClock } from '../components/time/ServerLiveClock';
import { HinweisBell } from '../components/hinweis/HinweisBell';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { LOCALE_META, SUPPORTED_LOCALES, useI18n } from '../i18n';
import { useTenantTheme } from '../theme';
import { displayName, ROLE_LABELS, type SupportedLocale } from '../types';
import { getLoginPath } from '../utils/adminPortal';

export const Header: React.FC = () => {
  const navigate = useNavigate();
  const { user, isAdmin, startroute, logout } = useAuth();
  const { locale, setLocale, t } = useI18n();
  const { brandName } = useTenantTheme();
  const { canPromptInstall, promptInstall } = usePwaInstall();
  const resolvedBrandName = brandName?.trim() || 'TimeStamps';
  const rowRef = React.useRef<HTMLDivElement>(null);
  const brandRef = React.useRef<HTMLAnchorElement>(null);
  const stampGroupRef = React.useRef<HTMLDivElement>(null);
  const actionsRef = React.useRef<HTMLDivElement>(null);
  const [stackStampRow, setStackStampRow] = React.useState(true);

  const measureHeaderFit = React.useCallback(() => {
    const row = rowRef.current;
    const brand = brandRef.current;
    const stampGroup = stampGroupRef.current;
    const actions = actionsRef.current;
    if (!row || !brand || !stampGroup || !actions) return;

    const sumChildrenWidth = (container: HTMLElement, gapPx: number) => {
      const children = Array.from(container.children) as HTMLElement[];
      return children.reduce(
        (total, child, idx) => total + child.getBoundingClientRect().width + (idx > 0 ? gapPx : 0),
        0
      );
    };

    const availableWidth = row.clientWidth;
    if (availableWidth <= 0) return;

    const brandWidth = brand.getBoundingClientRect().width;
    const stampWidth = sumChildrenWidth(stampGroup, 10);
    const actionsWidth = sumChildrenWidth(actions, 10);
    const neededSingleRow = Math.ceil(brandWidth + stampWidth + actionsWidth + 24);
    const shouldStack = availableWidth < neededSingleRow;
    setStackStampRow((prev) => (prev === shouldStack ? prev : shouldStack));
  }, []);

  React.useLayoutEffect(() => {
    measureHeaderFit();
    const row = rowRef.current;
    const brand = brandRef.current;
    const stampGroup = stampGroupRef.current;
    const actions = actionsRef.current;
    if (!row || typeof ResizeObserver === 'undefined') {
      window.addEventListener('resize', measureHeaderFit);
      return () => window.removeEventListener('resize', measureHeaderFit);
    }

    const observer = new ResizeObserver(() => measureHeaderFit());
    observer.observe(row);
    if (brand) observer.observe(brand);
    if (stampGroup) {
      observer.observe(stampGroup);
      Array.from(stampGroup.children).forEach((child) => observer.observe(child));
    }
    if (actions) {
      observer.observe(actions);
      Array.from(actions.children).forEach((child) => observer.observe(child));
    }
    window.addEventListener('resize', measureHeaderFit);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', measureHeaderFit);
    };
  }, [measureHeaderFit, user?.id, canPromptInstall, resolvedBrandName, locale]);

  const handleLogout = async () => {
    const ziel = getLoginPath(isAdmin);
    try {
      await logout();
      toast.success('Erfolgreich abgemeldet');
      navigate(ziel);
    } catch (error) {
      toast.error('Fehler beim Abmelden');
    }
  };

  return (
    <header className="overflow-x-clip border-b border-ink-border bg-surface">
      <div className="mx-auto max-w-[1440px] px-2.5 sm:px-6 lg:px-8">
        <div
          ref={rowRef}
          data-header-stacked={stackStampRow ? 'true' : 'false'}
          className={
            stackStampRow
              ? 'zr-landscape-header flex min-h-[60px] flex-wrap items-center justify-between gap-x-1.5 gap-y-2 py-2 sm:gap-2'
              : 'zr-landscape-header flex min-h-[60px] flex-nowrap items-center justify-between gap-2 py-2'
          }
        >
          {/* Logo/Title */}
          <Link
            ref={brandRef}
            to={startroute}
            className="order-1 flex min-h-[44px] shrink-0 items-center gap-2 rounded-md pe-1 text-ink transition-colors duration-150 hover:text-primary-ink sm:pe-2"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary-600 text-xs font-extrabold tracking-tight text-primary-contrast">
              TS
            </span>
            <span className="hidden text-lg font-semibold tracking-tight sm:block">{resolvedBrandName}</span>
          </Link>

          {/* Persistente 1-Klick-Stempeluhr + Serverzeit (umbruchbasiert nach verfuegbarem Platz) */}
          <div
            ref={stampGroupRef}
            data-testid="header-stamp-clock-group"
            className={
              stackStampRow
                ? 'order-3 flex w-full min-w-0 flex-wrap items-center justify-between gap-2 border-t border-ink-border/60 pt-1.5'
                : 'order-2 ms-auto flex w-auto shrink-0 items-center justify-start gap-2.5'
            }
          >
            <HeaderStampBar />
            {/* Ohne Stempelleiste (Modul „Stempeluhr" aus) bleibt die Uhr rechts, statt ans linke Zeilenende zu rutschen */}
            <div className="ms-auto sm:ms-0">
              <ServerLiveClock />
            </div>
          </div>

          {/* Sprache, Benutzer-Info, Hinweise, Theme & Abmelden */}
          <div
            ref={actionsRef}
            data-testid="header-actions-group"
            className={
              stackStampRow
                ? 'order-2 flex min-w-0 flex-1 flex-wrap items-center justify-end gap-1 sm:gap-2.5'
                : 'order-3 flex min-w-0 shrink-0 items-center gap-2.5'
            }
          >

            <div className="relative inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-md border border-ink-strong bg-surface-canvas px-2 text-xs font-medium text-ink sm:px-2.5">
              <Globe className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
              <span className="tabular-nums sm:hidden">{LOCALE_META[locale].code}</span>
              <span className="hidden sm:inline">
                {LOCALE_META[locale].code} · {LOCALE_META[locale].label}
              </span>
              <ChevronDown className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
              <select
                aria-label={t('common.language')}
                data-testid="locale-switcher"
                value={locale}
                onChange={(e) => void setLocale(e.target.value as SupportedLocale, true)}
                className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
              >
                {SUPPORTED_LOCALES.map((loc) => (
                  <option key={loc} value={loc}>
                    {LOCALE_META[loc].code} · {LOCALE_META[loc].label}
                  </option>
                ))}
              </select>
            </div>

            {user && (
              <div className="hidden min-w-0 max-w-[11rem] items-center gap-2 border-s border-ink-border ps-3 text-sm text-ink lg:flex">
                <User className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                <div className="min-w-0">
                  <div className="truncate font-medium leading-tight">{displayName(user)}</div>
                  <div className="truncate text-xs text-ink-muted">
                    {t(`roles.${user.rolle}`) !== `roles.${user.rolle}`
                      ? t(`roles.${user.rolle}`)
                      : (ROLE_LABELS[user.rolle] ?? user.rolle)}
                  </div>
                </div>
              </div>
            )}

            <HinweisBell />

            <ScenarioPickerLauncher variant="compact" />

            <ThemeModeToggle />

            {canPromptInstall && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void promptInstall()}
                data-testid="pwa-install-btn"
                className="shrink-0"
                title="Als Smartphone-/Desktop-App installieren"
              >
                <Smartphone className="h-4 w-4 xl:me-1.5 text-primary-ink" aria-hidden="true" />
                <span className="hidden xl:inline">Als App</span>
              </Button>
            )}

            <Button
              variant="ghost"
              size="sm"
              onClick={handleLogout}
              className="shrink-0"
              aria-label={t('common.logout')}
            >
              <LogOut className="h-4 w-4 xl:me-1.5" aria-hidden="true" />
              <span className="hidden xl:inline">{t('common.logout')}</span>
            </Button>
          </div>
        </div>
      </div>
    </header>
  );
};
