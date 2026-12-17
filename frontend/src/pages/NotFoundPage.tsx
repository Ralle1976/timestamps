/**
 * NotFoundPage (QA #27)
 * Hilfreiche 404-Fehlerseite mit klarer Rueckkehr-Navigation fuer angemeldete
 * (MainLayout + eigene Startroute) und abgemeldete Nutzende (Startseite,
 * Login, optionaler Demo-Hinweis) sowie Light/Dark-Unterstuetzung.
 */

import React, { useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Clock,
  Compass,
  HelpCircle,
  Home,
  LogIn,
  Moon,
  Sun,
} from 'lucide-react';
import { MainLayout } from '../layouts/MainLayout';
import { DemoBanner } from '../components/layout/DemoBanner';
import { useDemoModeState } from '../components/layout/demoUtils';
import { useAuth } from '../hooks';
import { useTenantTheme } from '../theme';
import { getLoginPath, isAdminPortalHost } from '../utils/adminPortal';
import { BUILD_LABEL } from '../utils/buildInfo';

export const NotFoundPage: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, isAuthenticated, isLoading, isBackoffice, startroute, checkAuth } = useAuth();
  const { demoMode } = useDemoModeState();
  const { brandName, colorMode, toggleColorMode } = useTenantTheme();

  useEffect(() => {
    void checkAuth();
  }, [checkAuth]);

  const resolvedBrandName = brandName?.trim() || 'TimeStamps';
  const loginTarget = getLoginPath(false);
  const publicHomeTarget = isAdminPortalHost() ? '/' : '/landing';
  const authenticatedHomeLabel = isBackoffice ? 'Zur Leitstelle' : 'Zur Startseite';

  const handleGoBack = () => {
    if (typeof window !== 'undefined' && window.history.length > 1) {
      navigate(-1);
      return;
    }
    navigate(isAuthenticated && user ? startroute : publicHomeTarget);
  };

  if (isLoading) {
    return (
      <div className="flex min-h-[100dvh] items-center justify-center bg-surface-canvas text-ink">
        <div
          aria-label="Laden"
          className="h-10 w-10 animate-spin rounded-full border-4 border-primary-200 border-t-primary-600"
        />
      </div>
    );
  }

  const cardContent = (
    <section
      aria-labelledby="not-found-heading"
      data-testid="not-found-page"
      className="w-full max-w-xl rounded-lg border border-ink-border border-l-[3px] border-l-primary-600 bg-surface p-6 shadow-sm sm:p-8"
    >
      <div className="flex items-center gap-2.5 text-sm font-medium text-ink-muted">
        <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-primary-50 text-primary-ink">
          <AlertTriangle className="h-4 w-4" aria-hidden="true" />
        </span>
        <span className="font-semibold tabular-nums text-ink">404</span>
        <span aria-hidden="true">·</span>
        <span>Adresse nicht gefunden</span>
      </div>

      <h1
        id="not-found-heading"
        className="mt-4 text-2xl font-semibold tracking-tight text-ink sm:text-3xl"
      >
        Seite nicht gefunden
      </h1>

      <p className="mt-2 text-sm leading-relaxed text-ink-muted sm:text-base">
        Die aufgerufene Adresse{' '}
        <code
          data-testid="not-found-path"
          className="break-all rounded bg-surface-sunken px-1.5 py-0.5 font-mono text-xs text-ink"
        >
          {location.pathname || '/'}
        </code>{' '}
        existiert nicht oder wurde verschoben.
      </p>

      {demoMode && !isAuthenticated && (
        <div
          data-testid="not-found-demo-hint"
          className="mt-4 rounded-md border border-ink-border bg-surface-sunken px-3.5 py-3 text-sm text-ink"
        >
          <span className="font-semibold">Demo-Modus aktiv:</span>{' '}
          <span className="text-ink-muted">
            Über die Startseite oder den Login können Sie direkt per 1-Klick eine Demo-Rolle wählen.
          </span>
        </div>
      )}

      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        {isAuthenticated && user ? (
          <>
            <Link
              to={startroute}
              data-testid="not-found-home-link"
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-sm font-semibold text-primary-contrast transition-colors duration-150 hover:bg-primary-700"
            >
              <Home className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{authenticatedHomeLabel}</span>
            </Link>
            <Link
              to="/hilfe"
              data-testid="not-found-help-link"
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md border border-ink-strong bg-surface px-4 py-2.5 text-sm font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken"
            >
              <HelpCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Hilfe &amp; Handbuch</span>
            </Link>
          </>
        ) : (
          <>
            <Link
              to={loginTarget}
              data-testid="not-found-login-link"
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-sm font-semibold text-primary-contrast transition-colors duration-150 hover:bg-primary-700"
            >
              <LogIn className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Zum Login</span>
            </Link>
            <Link
              to={publicHomeTarget}
              data-testid="not-found-landing-link"
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md border border-ink-strong bg-surface px-4 py-2.5 text-sm font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken"
            >
              <Compass className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Zur Startseite</span>
            </Link>
          </>
        )}

        <button
          type="button"
          onClick={handleGoBack}
          data-testid="not-found-back-button"
          className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md border border-ink-border bg-surface-canvas px-4 py-2.5 text-sm font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken"
        >
          <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Zurück</span>
        </button>
      </div>
    </section>
  );

  if (isAuthenticated && user) {
    return (
      <MainLayout>
        <div className="flex min-h-[60vh] items-center justify-center py-4 sm:py-8">
          {cardContent}
        </div>
      </MainLayout>
    );
  }

  return (
    <div className="flex min-h-[100dvh] flex-col bg-surface-canvas text-ink">
      <DemoBanner />
      <header className="border-b border-ink-border bg-surface">
        <div className="mx-auto flex min-h-[56px] max-w-[1440px] items-center justify-between gap-3 px-4 py-2 sm:px-6 lg:px-8">
          <Link
            to={publicHomeTarget}
            data-testid="not-found-brand-link"
            className="inline-flex min-h-[44px] items-center gap-2 rounded-md text-ink transition-colors duration-150 hover:text-primary-ink"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary-600 text-primary-contrast">
              <Clock className="h-5 w-5" aria-hidden="true" />
            </span>
            <span className="text-lg font-semibold tracking-tight">{resolvedBrandName}</span>
          </Link>

          <button
            type="button"
            onClick={toggleColorMode}
            data-testid="color-mode-toggle"
            aria-label={colorMode === 'dark' ? 'Hellen Modus aktivieren' : 'Dunkelmodus aktivieren'}
            aria-pressed={colorMode === 'dark'}
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md border border-ink-strong bg-surface-canvas text-ink transition-colors duration-150 hover:bg-surface-sunken"
          >
            {colorMode === 'dark' ? (
              <Sun className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Moon className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-8 sm:py-12">
        {cardContent}
      </main>

      <footer
        data-testid="app-build-version"
        className="border-t border-ink-border bg-surface/90 px-4 py-3 text-xs text-ink-muted sm:px-6 lg:px-8"
      >
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 tabular-nums">
          <span>{BUILD_LABEL}</span>
          <span>DSGVO- &amp; GoBD-konforme Zeiterfassung</span>
        </div>
      </footer>
    </div>
  );
};
