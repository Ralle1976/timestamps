/**
 * LandingPage
 * Strukturierte Produkt-Landingpage vor dem Login/Demo-Einstieg (/ und /landing im Demo-Modus).
 * Trennt Produktübersicht, Rechtskompass-Transparenz, Einsatzplaner/3D-Leitstand,
 * Schnittstellen-Test und Video-Guides sauber vom eigentlichen Anmeldeformular.
 */

import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import {
  ArrowRight,
  Clock,
  Code2,
  Container,
  GitBranch,
  HardHat,
  PlayCircle,
  Scale,
  Sparkles,
} from 'lucide-react';
import { DemoBanner } from '../components/layout/DemoBanner';
import { DemoLandingGuide } from '../components/layout/DemoLandingGuide';
import { isInAppPath, openDemoFeatureRoute, useIsDemoMode } from '../components/layout/demoUtils';
import { useAuth } from '../hooks';
import { getErrorMessage, type DemoRolle } from '../services';
import { DEMO_STEP_VIDEOS } from '../data/videoGuides';
import { BUILD_LABEL } from '../utils/buildInfo';
import { BrandMark } from '../components/layout/BrandMark';
import { ThemeModeToggle } from '../components/common';
import { LandingPillars } from '../components/landing/LandingPillars';
import { SCENARIO_TABS, type ScenarioKey } from '../components/landing/landingScenarios';

export const LandingPage: React.FC = () => {
  const [activeScenario, setActiveScenario] = useState<ScenarioKey>('handwerk');
  const [openingKey, setOpeningKey] = useState<string | null>(null);
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const demoMode = useIsDemoMode();
  const { user, isAuthenticated, canStampTime, demoLogin } = useAuth();
  const currentScenario =
    SCENARIO_TABS.find((item) => item.key === activeScenario) ?? SCENARIO_TABS[0];

  const handleOpenDemoTarget = async (key: string, demoRolle: DemoRolle, targetRoute: string) => {
    if (openingKey) return;
    setOpeningKey(key);
    try {
      await openDemoFeatureRoute({
        demoMode,
        isAuthenticated,
        user,
        canStampTime,
        targetRolle: demoRolle,
        targetRoute,
        demoLogin,
        navigate,
      });
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setOpeningKey(null);
    }
  };

  useEffect(() => {
    const reqDemo = searchParams.get('demo') as DemoRolle | null;
    const reqNext = searchParams.get('next');
    if (!demoMode || !reqDemo || !reqNext) return;
    if (!isInAppPath(reqNext, window.location.origin)) return;
    const allowed: ReadonlyArray<DemoRolle> = [
      'admin',
      'mitarbeiter',
      'mitarbeiter_auftrag',
      'kolonnenfuehrer',
      'kolonnenfuehrer_multi',
    ];
    if (!allowed.includes(reqDemo)) return;
    void openDemoFeatureRoute({
      demoMode,
      isAuthenticated,
      user,
      canStampTime,
      targetRolle: reqDemo,
      targetRoute: reqNext,
      demoLogin,
      navigate,
    }).catch((err) => {
      toast.error(getErrorMessage(err));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [demoMode, searchParams]);

  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas text-ink">
      <DemoBanner />

      {/* Top Navigation */}
      <header className="sticky top-0 z-20 border-b border-ink-border bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <Link to="/landing" className="rounded-md">
            <BrandMark tagline="Zeiterfassung fürs Handwerk" />
          </Link>

          <nav
            aria-label="Produktbereiche"
            className="hidden items-center gap-5 text-xs font-semibold text-ink-muted md:flex"
          >
            <a href="#funktionen" className="hover:text-ink">
              Funktionen
            </a>
            {demoMode ? (
              <button
                type="button"
                data-testid="landing-nav-planer"
                disabled={openingKey !== null}
                onClick={() => void handleOpenDemoTarget('nav-planer', 'admin', '/planer')}
                className="cursor-pointer hover:text-ink disabled:opacity-60"
              >
                {openingKey === 'nav-planer' ? 'Öffnet Planer…' : 'Einsatzplaner'}
              </button>
            ) : (
              <a href="#praxis-szenarien" className="hover:text-ink">
                Einsatzbereiche
              </a>
            )}
            {demoMode ? (
              <button
                type="button"
                data-testid="landing-nav-vr"
                disabled={openingKey !== null}
                onClick={() => void handleOpenDemoTarget('nav-vr', 'admin', '/cockpit/vr')}
                className="cursor-pointer hover:text-ink disabled:opacity-60"
              >
                {openingKey === 'nav-vr' ? 'Öffnet Leitstand…' : '3D-Leitstand'}
              </button>
            ) : null}
            <Link to="/rechtskompass" className="hover:text-ink">
              Rechtskompass
            </Link>
            <a href="/api-sandbox/" className="hover:text-ink">
              Schnittstellen-Test
            </a>
            {demoMode && (
              <Link to="/demo-videos" className="hover:text-ink">
                Videos
              </Link>
            )}
          </nav>

          <div className="flex items-center gap-2">
            <ThemeModeToggle />
            <Link
              to="/login"
              data-testid="landing-to-login-btn"
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md bg-primary-600 px-3.5 py-2 text-xs font-semibold text-primary-contrast transition-colors hover:bg-primary-700"
            >
              <span>Zur Demo &amp; Login</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="border-b border-ink-border bg-surface py-10 sm:py-14">
          <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-8 px-4 lg:grid-cols-12">
            <div className="space-y-5 lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-primary-600/30 bg-primary-50/70 px-3 py-1 text-xs font-semibold text-primary-ink">
                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Eigener Server · GoBD-sicher · ArbZG-geprüft</span>
              </div>

              <h1
                data-testid="landing-hero-heading"
                className="text-3xl font-extrabold tracking-tight text-ink sm:text-4xl"
              >
                Arbeitszeit, Einsatzplanung &amp; Lohnübergabe — klar ohne Zettelchaos
              </h1>

              <p className="max-w-2xl text-sm leading-relaxed text-ink-muted sm:text-base">
                TimeStamps verbindet mobile Stempeluhr auf der Baustelle mit Kolonnenplanung,
                automatischer Pausen- und Ruhezeitprüfung, GoBD-Monatsabschluss und direktem
                DATEV-Export — datensicher auf Ihrem eigenen Server.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  to="/login"
                  data-testid="landing-cta-login"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-sm font-semibold text-primary-contrast transition-colors hover:bg-primary-700"
                >
                  <span>Live-Demo &amp; Login öffnen</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <a
                  href="/api-sandbox/"
                  data-testid="landing-cta-api-sandbox"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-md border border-ink-strong bg-surface-canvas px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-sunken"
                >
                  <Code2 className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                  <span>Schnittstellen-Test (ERP)</span>
                </a>
                <Link
                  to="/rechtskompass"
                  data-testid="landing-cta-legal"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-md border border-ink-border bg-surface px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-sunken"
                >
                  <Scale className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                  <span>Rechtskompass &amp; ArbZG</span>
                </Link>
              </div>
            </div>

            <div className="zr-schichtkante-akzent space-y-3 rounded-xl border border-ink-border bg-surface-canvas p-5 lg:col-span-5">
              <div className="text-xs font-bold text-ink">
                Getrennter Zugang nach Rolle
              </div>
              <div className="space-y-2.5 text-xs">
                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <div className="flex items-center justify-between font-bold text-ink">
                    <span className="inline-flex items-center gap-1.5">
                      <HardHat className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                      Firmen-Login &amp; Demo-Testbereich
                    </span>
                    <Link to="/login" className="text-primary-ink hover:underline">
                      Anmelden →
                    </Link>
                  </div>
                  <p className="mt-1 text-ink-muted">
                    Links der reguläre Firmen-Login; rechts daneben die isolierte 60-Min.-Testumgebung
                    für Monteur, Bauleiter und Lohnbüro.
                  </p>
                </div>

                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <div className="flex items-center justify-between font-bold text-ink">
                    <span className="inline-flex items-center gap-1.5">
                      <PlayCircle className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                      {DEMO_STEP_VIDEOS.length} Kurzanleitungen mit Ton (ohne Login)
                    </span>
                    {demoMode && (
                      <Link to="/demo-videos" className="text-primary-ink hover:underline">
                        Videos →
                      </Link>
                    )}
                  </div>
                  <p className="mt-1 text-ink-muted">
                    Schritt-für-Schritt-Videos für Stempeluhr, Einsatzplaner, Stundenzettel,
                    Rechtskompass und Monatsabschluss.
                  </p>
                </div>

                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <div className="flex items-center justify-between font-bold text-ink">
                    <span className="inline-flex items-center gap-1.5">
                      <GitBranch className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                      Offener Quellcode · Keine Cloud-Bindung
                    </span>
                    <a
                      href="https://github.com/Ralle1976/timestamps"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary-ink hover:underline"
                    >
                      GitHub →
                    </a>
                  </div>
                  <p className="mt-1 text-ink-muted">
                    Volle Datenhoheit im eigenen Betrieb mit offen dokumentierten Arbeitszeit-,
                    Pausen- und GoBD-Prüfregeln.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>


        {/* 4 Core Product Pillars */}
        <LandingPillars openingKey={openingKey} onOpen={handleOpenDemoTarget} />

        {/* Interactive Scenario Tabs */}
        <section id="praxis-szenarien" className="mx-auto max-w-6xl px-4 pb-10">
          <div className="rounded-xl border border-ink-border bg-surface p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink-border pb-4">
              <div>
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-ink">
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  <span>Einsatzbereiche in der Praxis</span>
                </div>
                <h2 className="text-lg font-bold text-ink">
                  Von der Baustelle über den Einsatzplaner bis zum Lohnbüro
                </h2>
              </div>
              <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Einsatzbereiche">
                {SCENARIO_TABS.map((tab) => {
                  const selected = tab.key === activeScenario;
                  return (
                    <button
                      key={tab.key}
                      type="button"
                      role="tab"
                      aria-selected={selected}
                      data-testid={`landing-tab-${tab.key}`}
                      onClick={() => setActiveScenario(tab.key)}
                      className={
                        selected
                          ? 'min-h-[38px] rounded-md bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast'
                          : 'min-h-[38px] rounded-md border border-ink-border bg-surface-canvas px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken'
                      }
                    >
                      {tab.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mt-5 grid grid-cols-1 items-center gap-6 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-8">
                <h3 className="text-base font-bold text-ink">{currentScenario.headline}</h3>
                <p className="text-sm leading-relaxed text-ink-muted">
                  {currentScenario.summary}
                </p>
                <ul className="space-y-1.5 text-xs text-ink">
                  {currentScenario.bullets.map((b) => (
                    <li key={b} className="flex items-start gap-2">
                      <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-600" />
                      <span>{b}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="flex flex-col gap-2 lg:col-span-4 lg:items-end">
                {currentScenario.isExternalPath ? (
                  <a
                    href={currentScenario.ctaTo}
                    data-testid="landing-scenario-cta"
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-xs font-semibold text-primary-contrast hover:bg-primary-700 lg:w-auto"
                  >
                    <span>{currentScenario.ctaLabel}</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </a>
                ) : currentScenario.demoRolle ? (
                  <button
                    type="button"
                    data-testid="landing-scenario-cta"
                    disabled={openingKey !== null}
                    onClick={() =>
                      void handleOpenDemoTarget(
                        `scenario-${currentScenario.key}`,
                        currentScenario.demoRolle!,
                        currentScenario.ctaTo
                      )
                    }
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-xs font-semibold text-primary-contrast hover:bg-primary-700 disabled:opacity-60 lg:w-auto"
                  >
                    <span>
                      {openingKey === `scenario-${currentScenario.key}`
                        ? 'Demo-Rolle wird angemeldet…'
                        : currentScenario.ctaLabel}
                    </span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </button>
                ) : (
                  <Link
                    to={currentScenario.ctaTo}
                    data-testid="landing-scenario-cta"
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-xs font-semibold text-primary-contrast hover:bg-primary-700 lg:w-auto"
                  >
                    <span>{currentScenario.ctaLabel}</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                )}
                {currentScenario.secondaryLoginTo && currentScenario.secondaryLoginLabel ? (
                  <Link
                    to={currentScenario.secondaryLoginTo}
                    className="inline-flex min-h-[34px] items-center gap-1 text-xs font-medium text-ink-muted hover:text-ink hover:underline"
                  >
                    <span>{currentScenario.secondaryLoginLabel} →</span>
                  </Link>
                ) : null}
                <Link
                  to="/rechtskompass"
                  className="inline-flex min-h-[38px] items-center gap-1 text-xs font-medium text-primary-ink hover:underline"
                >
                  <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Validierte Regeln &amp; Rechtslücken prüfen</span>
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Visual Variants + Legal Compliance Benchmark + Docker Setup Showcase */}
        <section className="mx-auto max-w-6xl px-4 pb-12">
          <DemoLandingGuide />
        </section>

        {/* Bottom Docker / API CTA Strip */}
        <section className="border-t border-ink-border bg-surface py-8">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4">
            <div className="flex items-start gap-3">
              <Container className="mt-0.5 h-5 w-5 text-primary-ink" aria-hidden="true" />
              <div>
                <h2 className="text-sm font-bold text-ink">
                  Bereit für den Testlauf im eigenen Betrieb?
                </h2>
                <p className="text-xs text-ink-muted">
                  Starten Sie direkt im Demo-Login oder prüfen Sie die Anbindung an Ihre
                  Buchhaltungs- und Auftragssoftware.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to="/login"
                className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md bg-primary-600 px-4 py-2 text-xs font-semibold text-primary-contrast hover:bg-primary-700"
              >
                <span>Zum Demo-Login</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
              {demoMode && (
                <Link
                  to="/demo-videos"
                  className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md border border-ink-border bg-surface-canvas px-4 py-2 text-xs font-semibold text-ink hover:bg-surface-sunken"
                >
                  <PlayCircle className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                  <span>Alle {DEMO_STEP_VIDEOS.length} Videos</span>
                </Link>
              )}
            </div>
          </div>
        </section>
      </main>

      <footer
        data-testid="app-build-version"
        className="border-t border-ink-border bg-surface/90 px-4 py-2.5 text-center text-xs tabular-nums text-ink-muted"
      >
        {BUILD_LABEL}
      </footer>
    </div>
  );
};
