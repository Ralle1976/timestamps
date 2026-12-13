/**
 * Header Component — DESIGN.md v2
 * Top bar mit Marke, persistenter 1-Klick-Stempeluhr (HeaderStampBar) fuer
 * alle berechtigten Rollen, Benutzerinfo, Hinweisen und Abmelden.
 */

import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { LogOut, User, Clock, Globe, ChevronDown, Sun, Moon, Smartphone } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../hooks';
import { usePwaInstall } from '../hooks/usePwaInstall';
import { Button } from '../components/common';
import { HeaderStampBar } from '../components/time/HeaderStampBar';
import { HinweisBell } from '../components/hinweis/HinweisBell';
import { LOCALE_META, SUPPORTED_LOCALES, useI18n } from '../i18n';
import { useTenantTheme } from '../theme';
import { displayName, ROLE_LABELS, type SupportedLocale } from '../types';
import { getLoginPath } from '../utils/adminPortal';

export const Header: React.FC = () => {
  const navigate = useNavigate();
  const { user, isAdmin, startroute, logout } = useAuth();
  const { locale, setLocale, t } = useI18n();
  const { brandName, colorMode, toggleColorMode } = useTenantTheme();
  const { canPromptInstall, promptInstall } = usePwaInstall();
  const resolvedBrandName = brandName?.trim() || 'TimeStamps';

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
        <div className="zr-landscape-header flex min-h-[60px] items-center justify-between gap-1.5 py-2 sm:gap-2">
          {/* Logo/Title */}
          <Link
            to={startroute}
            className="flex min-h-[44px] shrink-0 items-center gap-2 rounded-md pe-1 text-ink transition-colors duration-150 hover:text-primary-700 sm:pe-2"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary-600 text-white">
              <Clock className="h-5 w-5" aria-hidden="true" />
            </span>
            <span className="hidden text-lg font-semibold tracking-tight sm:block">{resolvedBrandName}</span>
          </Link>

          {/* Persistente 1-Klick-Stempeluhr, Sprache & Benutzer-Aktionen */}
          <div className="flex min-w-0 items-center gap-1 sm:gap-3">
            <HeaderStampBar />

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
              <div className="hidden min-w-0 items-center gap-2 border-s border-ink-border ps-3 text-sm text-ink lg:flex">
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

            <button
              type="button"
              onClick={toggleColorMode}
              data-testid="color-mode-toggle"
              aria-label={
                colorMode === 'dark' ? t('brand.lightModeTooltip') : t('brand.darkModeTooltip')
              }
              title={
                colorMode === 'dark' ? t('brand.lightModeTooltip') : t('brand.darkModeTooltip')
              }
              aria-pressed={colorMode === 'dark'}
              className="inline-flex min-h-[44px] min-w-[44px] shrink-0 items-center justify-center rounded-md border border-ink-strong bg-surface-canvas text-ink transition-colors hover:bg-surface-sunken"
            >
              {colorMode === 'dark' ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>

            {canPromptInstall && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void promptInstall()}
                data-testid="pwa-install-btn"
                className="shrink-0"
                title="Als Smartphone-/Desktop-App installieren"
              >
                <Smartphone className="h-4 w-4 xl:me-1.5 text-primary-600" aria-hidden="true" />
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
