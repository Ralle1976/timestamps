/**
 * LandingPage
 * Strukturierte Produkt-Landingpage vor dem Login/Demo-Einstieg (/ und /landing im Demo-Modus).
 * Trennt Produktübersicht, Rechtskompass-Transparenz, Ressourcenplaner/VR-Highlights,
 * REST-API-Sandbox und Video-Guides sauber vom eigentlichen Anmeldeformular.
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Boxes,
  Clock,
  Code2,
  Container,
  GitBranch,
  HardHat,
  Layers,
  PlayCircle,
  Scale,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react';
import { DemoBanner } from '../components/layout/DemoBanner';
import { DemoLandingGuide } from '../components/layout/DemoLandingGuide';
import { BUILD_LABEL } from '../utils/buildInfo';

type ScenarioKey = 'handwerk' | 'buero' | 'vr_admin' | 'api';

const SCENARIO_TABS: ReadonlyArray<{
  key: ScenarioKey;
  label: string;
  headline: string;
  summary: string;
  bullets: string[];
  ctaLabel: string;
  ctaTo: string;
  isExternalPath?: boolean;
}> = [
  {
    key: 'handwerk',
    label: 'Bau & Kolonnen',
    headline: 'Schnelle Baustellen- & Kolonnen-Erfassung auch ohne Mobilfunk',
    summary:
      'Mitarbeiter, Monteure und Kolonnenführer stempeln Arbeitszeit, Pause, Fahrtzeit und Aufträge in Sekunden — inkl. Offline-FIFO-Sync und Bautagebuch-Services.',
    bullets: [
      'Eigene 60-Min.-DSGVO-Sandbox direkt im Login wählbar',
      'JArbSchG-Alters- & bundesweite Feiertagsprüfung',
      'Kolonnen- & Multikolonnen-Erfassung mit Kiosk-PIN',
    ],
    ctaLabel: 'Als Team in der Demo testen',
    ctaTo: '/login',
  },
  {
    key: 'buero',
    label: 'Ressourcenplaner Pro',
    headline: 'Aufträge, Fahrzeuge, Maschinen & Wochen-/Quartalslast auf einen Blick',
    summary:
      'Grafischer Auslastungsmonitor mit Ziel-Auslastungsregler, Auftragsplaner-Matrix, Quartal-Grobplanung und 100 % eigens erstellten Sculta-Assets.',
    bullets: [
      '4 Ansichten: Plantafel, Auftragsplaner, Auslastungsmonitor, Arbeitspläne',
      'Interaktiver Ziel-Schwellenregler für Engpass-Früherkennung',
      'Transparente Pausenautomatik mit BAG-5-AZR-51/24-Hinweisen',
    ],
    ctaLabel: 'Planer im Login-Bereich ansehen',
    ctaTo: '/login',
  },
  {
    key: 'vr_admin',
    label: 'VR / AR Admin-Zentrale',
    headline: 'Räumliche Backoffice-Schaltzentrale per WebXR, Passthrough oder Desktop-3D',
    summary:
      'Unter /cockpit/vr stehen Live-KPIs, Ressourcen-3D-Kuben (Sculta GLB) und Status-Tafeln direkt für VR-Brillen, AR-Passthrough und jeden Desktop-Browser bereit.',
    bullets: [
      '100 % eigene Sculta-.glb-Modelle ohne externe Cliparts',
      'Umschaltbar: immersive-vr, immersive-ar und 3D-Orbit-Modus',
      'Diskret im separaten Admin-Portal geschützt',
    ],
    ctaLabel: 'Separates Admin-Demo-Portal',
    ctaTo: '/admin/login',
  },
  {
    key: 'api',
    label: 'REST-API & Docker-Sandbox',
    headline: 'Eigenständiger API-Sandbox-Container zum Ein- & Auslesen von Testdaten',
    summary:
      'Separat laufender FastAPI-Container gegen den Demo-Mandanten: 60-Min.-API-Key erzeugen, Aufträge per Idempotency-Key einspielen, Zeiten lesen und per 1-Klick DSGVO-löschen.',
    bullets: [
      'Kommuniziert ausschließlich über dokumentierte HTTP-API-Endpunkte',
      'PII-Schutz-Warnung gegen versehentliche Echtdaten',
      'Live HTTP-Request- & Response-Inspektor direkt im Browser',
    ],
    ctaLabel: 'REST-API-Sandbox öffnen',
    ctaTo: '/api-sandbox/',
    isExternalPath: true,
  },
];

export const LandingPage: React.FC = () => {
  const [activeScenario, setActiveScenario] = useState<ScenarioKey>('handwerk');
  const currentScenario =
    SCENARIO_TABS.find((item) => item.key === activeScenario) ?? SCENARIO_TABS[0];

  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas text-ink">
      <DemoBanner />

      {/* Top Navigation */}
      <header className="sticky top-0 z-20 border-b border-ink-border bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <Link to="/landing" className="flex items-center gap-2.5 text-ink">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#161513] text-xs font-extrabold tracking-tight text-[#ECEBE6]">
              TS
            </span>
            <div>
              <div className="text-sm font-bold leading-none">TimeStamps</div>
              <div className="text-[11px] text-ink-muted">Open-Source Zeiterfassung</div>
            </div>
          </Link>

          <nav
            aria-label="Produktbereiche"
            className="hidden items-center gap-5 text-xs font-semibold text-ink-muted md:flex"
          >
            <a href="#funktionen" className="hover:text-ink">
              Funktionen
            </a>
            <a href="#praxis-szenarien" className="hover:text-ink">
              Planer &amp; VR
            </a>
            <Link to="/rechtskompass" className="hover:text-ink">
              Rechtskompass
            </Link>
            <a href="/api-sandbox/" className="hover:text-ink">
              API-Sandbox
            </a>
            <Link to="/demo-videos" className="hover:text-ink">
              Videos
            </Link>
          </nav>

          <div className="flex items-center gap-2">
            <Link
              to="/login"
              data-testid="landing-to-login-btn"
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md bg-primary-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-primary-700"
            >
              <span>Zur Demo &amp; Login</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="border-b border-ink-border bg-surface px-4 py-10 sm:py-14">
          <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-8 lg:grid-cols-12">
            <div className="space-y-5 lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-primary-600/30 bg-primary-50/70 px-3 py-1 text-xs font-semibold text-primary-700">
                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Self-Hosted · GoBD-Protokolliert · EU-Rechtstransparent</span>
              </div>

              <h1
                data-testid="landing-hero-heading"
                className="text-3xl font-extrabold tracking-tight text-ink sm:text-4xl"
              >
                Arbeitszeit, Ressourcen &amp; Compliance — nachvollziehbar ohne Blackbox
              </h1>

              <p className="max-w-2xl text-sm leading-relaxed text-ink-muted sm:text-base">
                TimeStamps verbindet mobile Stempelzeiten, Kolonnen- und Auftragsplanung,
                Rechtskompass mit echten Gesetzesgrenzen, WebXR-Admin-Cockpit und eine
                isolierte REST-API-Sandbox auf Ihrem eigenen Docker-Server.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  to="/login"
                  data-testid="landing-cta-login"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-primary-700"
                >
                  <span>Live-Demo &amp; Login öffnen</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <a
                  href="/api-sandbox/"
                  data-testid="landing-cta-api-sandbox"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-md border border-ink-strong bg-surface-canvas px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-sunken"
                >
                  <Code2 className="h-4 w-4 text-primary-600" aria-hidden="true" />
                  <span>REST-API-Sandbox</span>
                </a>
                <Link
                  to="/rechtskompass"
                  data-testid="landing-cta-legal"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-md border border-ink-border bg-surface px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-surface-sunken"
                >
                  <Scale className="h-4 w-4 text-primary-600" aria-hidden="true" />
                  <span>EU/DACH-Rechtskompass</span>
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
                      <HardHat className="h-4 w-4 text-primary-600" aria-hidden="true" />
                      Original-Login + Demo-Schnellstart
                    </span>
                    <Link to="/login" className="text-primary-700 hover:underline">
                      /login →
                    </Link>
                  </div>
                  <p className="mt-1 text-ink-muted">
                    Unverfälschtes Login-Formular links; isolierte 60-Min.-Sandbox und 4
                    Praxis-Rollen sauber getrennt daneben.
                  </p>
                </div>

                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <div className="flex items-center justify-between font-bold text-ink">
                    <span className="inline-flex items-center gap-1.5">
                      <PlayCircle className="h-4 w-4 text-primary-600" aria-hidden="true" />
                      15 vertonte Erklärvideos (ohne Login)
                    </span>
                    <Link to="/demo-videos" className="text-primary-700 hover:underline">
                      Videos →
                    </Link>
                  </div>
                  <p className="mt-1 text-ink-muted">
                    Durchgängige Studio-Stimme für Stempeln, Planer Pro, VR-Zentrale,
                    Rechtskompass, GoBD &amp; API-Sandbox.
                  </p>
                </div>

                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <div className="flex items-center justify-between font-bold text-ink">
                    <span className="inline-flex items-center gap-1.5">
                      <GitBranch className="h-4 w-4 text-primary-600" aria-hidden="true" />
                      Open Source (ELv2) · Mitwirkung erwünscht
                    </span>
                    <a
                      href="https://github.com/Ralle1976/timestamps"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary-700 hover:underline"
                    >
                      GitHub →
                    </a>
                  </div>
                  <p className="mt-1 text-ink-muted">
                    Offene Benennung ungeklärter Rechtsfragen (z. B. § 16 ArbZG-RefE, BAG 5
                    AZR 51/24) — Fach-PRs ausdrücklich willkommen.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 4 Core Product Pillars */}
        <section id="funktionen" className="mx-auto max-w-6xl px-4 py-10">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold text-ink sm:text-2xl">
                Vier tragende Module — technisch im Code verifiziert
              </h2>
              <p className="text-sm text-ink-muted">
                Keine unvalidierten Versprechen: Jedes Modul verweist auf überprüfbare Endpunkte,
                Tests oder öffentliche Dokumentation.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <article className="rounded-xl border border-ink-border bg-surface p-4">
              <Users className="h-5 w-5 text-primary-600" aria-hidden="true" />
              <h3 className="mt-2 text-sm font-bold text-ink">Erfassung &amp; Kolonnen</h3>
              <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                Mitarbeiter, Monteure, Kolonnen &amp; Kiosk. JArbSchG inkl. Feiertage sowie
                Offline-PWA-FIFO-Warteschlange.
              </p>
            </article>

            <article className="rounded-xl border border-ink-border bg-surface p-4">
              <Layers className="h-5 w-5 text-primary-600" aria-hidden="true" />
              <h3 className="mt-2 text-sm font-bold text-ink">Ressourcenplaner Pro</h3>
              <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                Plantafel, Auftragsplaner, Auslastungsmonitor mit Ziel-Schwellenregler,
                Quartal-Grobplanung und eigene Sculta-Icons.
              </p>
            </article>

            <article className="rounded-xl border border-ink-border bg-surface p-4">
              <Boxes className="h-5 w-5 text-primary-600" aria-hidden="true" />
              <h3 className="mt-2 text-sm font-bold text-ink">VR / AR Admin-Zentrale</h3>
              <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                Räumliche Steuerzentrale (/cockpit/vr) mit Live-KPIs, Sculta-3D-Modellen, WebXR
                VR/AR und Desktop-Orbit-Ansicht.
              </p>
            </article>

            <article className="rounded-xl border border-ink-border bg-surface p-4">
              <ShieldCheck className="h-5 w-5 text-primary-600" aria-hidden="true" />
              <h3 className="mt-2 text-sm font-bold text-ink">GoBD, Recht &amp; REST-API</h3>
              <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                SHA-256 Hash-Chain, Live-Verfahrensdokumentation, MiLoG-/VMA-Rechner und
                isolierter API-Sandbox-Container.
              </p>
            </article>
          </div>
        </section>

        {/* Interactive Scenario Tabs */}
        <section id="praxis-szenarien" className="mx-auto max-w-6xl px-4 pb-10">
          <div className="rounded-xl border border-ink-border bg-surface p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink-border pb-4">
              <div>
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-600">
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  <span>Einsatzbereiche &amp; Architektur im Detail</span>
                </div>
                <h2 className="text-lg font-bold text-ink">
                  Von der Baustelle bis zur WebXR-Schaltzentrale und REST-API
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
                          ? 'min-h-[38px] rounded-md bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white'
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
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-primary-700 lg:w-auto"
                  >
                    <span>{currentScenario.ctaLabel}</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </a>
                ) : (
                  <Link
                    to={currentScenario.ctaTo}
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md bg-primary-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-primary-700 lg:w-auto"
                  >
                    <span>{currentScenario.ctaLabel}</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                )}
                <Link
                  to="/rechtskompass"
                  className="inline-flex min-h-[38px] items-center gap-1 text-xs font-medium text-primary-700 hover:underline"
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
        <section className="border-t border-ink-border bg-surface px-4 py-8">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <Container className="mt-0.5 h-5 w-5 text-primary-600" aria-hidden="true" />
              <div>
                <h2 className="text-sm font-bold text-ink">
                  Bereit für den Testlauf oder den eigenen Docker-Server?
                </h2>
                <p className="text-xs text-ink-muted">
                  Starten Sie direkt im sauber getrennten Login-Portal oder testen Sie Push/Pull
                  in der REST-API-Sandbox.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to="/login"
                className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md bg-primary-600 px-4 py-2 text-xs font-semibold text-white hover:bg-primary-700"
              >
                <span>Zum Demo-Login</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
              <Link
                to="/demo-videos"
                className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md border border-ink-border bg-surface-canvas px-4 py-2 text-xs font-semibold text-ink hover:bg-surface-sunken"
              >
                <PlayCircle className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
                <span>Alle 15 Videos</span>
              </Link>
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
