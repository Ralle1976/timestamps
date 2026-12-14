import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Compass,
  Container,
  Cpu,
  Database,
  HardDriveDownload,
  HardHat,
  HelpCircle,
  Layers,
  Moon,
  Palette,
  RefreshCw,
  Scale,
  ShieldCheck,
  Sun,
  Users,
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import { VideoGuidesSection } from '../common/VideoGuidesSection';
import {
  DEFAULT_UI_VARIANT,
  THEME_PRESET_LIST,
  UI_VARIANT_LIST,
  useTenantTheme,
} from '../../theme';
import { useIsDemoMode } from './demoUtils';

const ROLE_CARDS = [
  {
    icon: HardHat,
    title: '1. Kommen/Gehen & Auftrag (Einzelrollen)',
    routeHint: 'Mitarbeiter (Lukas) oder Monteur (Anna)',
    points: [
      'Lukas (Kommen/Gehen): Einstempeln, Pause, Dienstgang & Schnellwahl-Stern (★)',
      'Anna (Auftragsbezogen): Direkt auf Projekte buchen, Vortag & Bautagesbericht erfassen',
      'Jeder Mitarbeiter sieht strikt nur seinen freigeschalteten Erfassungsmodus',
    ],
  },
  {
    icon: Users,
    title: '2. Kolonne & Bauleiter (Multikolonne)',
    routeHint: 'Kolonnenführer (Markus) oder Bauleiter (Jan)',
    points: [
      'Markus (Kolonne): Eigene Kolonne mit allen Mitgliedern geschlossen buchen',
      'Jan (Multikolonne): Mehrere Kolonnen parallel steuern & Leistungsnachweise prüfen',
      'Fahrtzeiten, VMA (inkl. BMF-Auslandspauschalen) & Regieberichte unterwegs erfassen',
    ],
  },
  {
    icon: ShieldCheck,
    title: '3. Klick auf „Admin“',
    routeHint: 'Verwaltungs-Cockpit, Auswertungen & GoBD-Audit',
    points: [
      'Links im Menü: Mitarbeiter (/mitarbeiter, Erfassungsmodus), Zeitmodelle & Schichtplan',
      'Auswertungen (/auswertung): Arbeitsnachweis, Auftrags-Leistungsnachweis & Fehlzeiten-Diagramme',
      'Revisionssichere Ereignis-Suche, GoBD Z1/Z2/Z3-ZIP (/audit) & Hilfe (/hilfe)',
    ],
  },
];

const TECH_STACK = [
  {
    name: 'Frontend & Offline-PWA',
    detail: 'React 18 · TypeScript · Vite · Tailwind CSS · IndexedDB Outbox',
    icon: Layers,
  },
  {
    name: 'Backend-API',
    detail: 'FastAPI (Python 3.12) · SQLAlchemy 2.0 async · Alembic · Pydantic',
    icon: Cpu,
  },
  {
    name: 'Datenbank & Rate-Limit',
    detail: 'PostgreSQL 16 (Row-Level-Security) · Redis 7 · SHA-256 Audit-Chain',
    icon: Database,
  },
  {
    name: 'Container-Deployment',
    detail: 'Docker Compose · Nginx Reverse Proxy · TLS-bereit · Kein Cloud-Zwang',
    icon: Container,
  },
];

export const DemoLandingGuide: React.FC = () => {
  const demoMode = useIsDemoMode();
  const { activeBranding, colorMode, setColorMode, previewBranding } = useTenantTheme();
  if (!demoMode) return null;

  const currentVariant = activeBranding.ui_variant ?? DEFAULT_UI_VARIANT;

  return (
    <section
      aria-labelledby="demo-landing-guide-heading"
      data-testid="demo-landing-guide"
      className="mx-auto w-full max-w-6xl space-y-6 pb-10"
    >
      {/* 1. Demo-Einstieg & Rollen-Wegweiser */}
      <div className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-600">
              <Compass className="h-4 w-4" aria-hidden="true" />
              <span>Erklärbär &amp; Demo-Wegweiser</span>
            </div>
            <h2 id="demo-landing-guide-heading" className="text-lg font-bold text-ink sm:text-xl">
              So loggst du dich ein &amp; findest dich sofort zurecht
            </h2>
            <p className="text-sm text-ink-muted">
              Starte optional eine isolierte <strong className="text-ink">60-Minuten-Sandbox</strong>{' '}
              und klicke auf eine der drei Demo-Rollen. Alle Schritt-für-Schritt-Hilfen bleiben
              zusätzlich jederzeit nach dem Login über{' '}
              <strong className="text-ink">Menü → „Hilfe &amp; Videos“ (/hilfe)</strong> und im
              Demo-Banner abrufbar.
            </p>
          </div>
          <div className="inline-flex items-center gap-2 rounded-lg border border-primary-600/30 bg-primary-50/60 px-3 py-2 text-xs font-medium text-primary-700">
            <HelpCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Hilfe hier auf der Startseite &amp; dauerhaft in der App</span>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
          {ROLE_CARDS.map((role) => {
            const Icon = role.icon;
            return (
              <Card key={role.title} className="border border-ink-border bg-surface-canvas">
                <CardHeader className="pb-2">
                  <div className="flex items-center gap-2 text-primary-600">
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className="text-[11px] font-semibold uppercase tracking-wide">
                      {role.routeHint}
                    </span>
                  </div>
                  <CardTitle className="text-sm font-bold text-ink">{role.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-1.5 text-xs text-ink-muted">
                    {role.points.map((pt) => (
                      <li key={pt} className="flex items-start gap-1.5">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-600" />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>

      {/* 2. Interaktiver Optik- & Varianten-Umschalter */}
      <div
        data-testid="landing-design-showcase"
        className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6"
      >
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-600">
              <Palette className="h-4 w-4" aria-hidden="true" />
              <span>Individuelle Oberfläche nach Maß</span>
            </div>
            <h3 className="text-base font-bold text-ink sm:text-lg">
              4 optische Stil-Varianten × 5 Branchen-Farbwelten × Hell/Dunkel live testen
            </h3>
            <p className="text-xs text-ink-muted sm:text-sm">
              Wähle direkt hier auf der Startseite deinen Look — nach dem Admin-Login speicherst du das Design unter „Einstellungen → Design &amp; Branding“ mandantenweit.
            </p>
          </div>
          <div className="inline-flex rounded-md border border-ink-strong bg-surface-canvas p-1">
            <button
              type="button"
              onClick={() => setColorMode('light')}
              className={`inline-flex min-h-[38px] items-center gap-1.5 rounded px-2.5 text-xs font-semibold ${
                colorMode === 'light' ? 'bg-primary-600 text-white' : 'text-ink hover:bg-surface-sunken'
              }`}
            >
              <Sun className="h-3.5 w-3.5" aria-hidden="true" />
              Hell
            </button>
            <button
              type="button"
              onClick={() => setColorMode('dark')}
              className={`inline-flex min-h-[38px] items-center gap-1.5 rounded px-2.5 text-xs font-semibold ${
                colorMode === 'dark' ? 'bg-primary-600 text-white' : 'text-ink hover:bg-surface-sunken'
              }`}
            >
              <Moon className="h-3.5 w-3.5" aria-hidden="true" />
              Dunkel
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {UI_VARIANT_LIST.map((v) => {
            const active = currentVariant === v.key;
            return (
              <button
                key={v.key}
                type="button"
                data-testid={`landing-variant-${v.key}`}
                aria-pressed={active}
                onClick={() =>
                  previewBranding({
                    theme_preset: activeBranding.theme_preset,
                    brand_accent_hex: activeBranding.brand_accent_hex,
                    brand_name_override: activeBranding.brand_name_override,
                    ui_variant: v.key,
                  })
                }
                className={`flex flex-col justify-between gap-2 rounded-lg p-3 text-left transition-colors ${
                  active
                    ? 'border-2 border-primary-600 bg-primary-50'
                    : 'border border-ink-border bg-surface-canvas hover:border-ink-strong'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-ink">{v.label}</span>
                  <span className="rounded bg-surface px-1.5 py-0.5 text-[10px] font-semibold text-primary-700 border border-ink-border">
                    {v.badge}
                  </span>
                </div>
                <p className="text-[11px] leading-snug text-ink-muted">{v.description}</p>
              </button>
            );
          })}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2 pt-2 border-t border-ink-border">
          <span className="text-xs font-semibold text-ink">Farbschema:</span>
          {THEME_PRESET_LIST.map((p) => {
            const active = activeBranding.theme_preset === p.key;
            const pal = colorMode === 'dark' ? p.dark : p.light;
            return (
              <button
                key={p.key}
                type="button"
                data-testid={`landing-preset-${p.key}`}
                aria-pressed={active}
                onClick={() =>
                  previewBranding({
                    theme_preset: p.key,
                    brand_accent_hex: null,
                    brand_name_override: activeBranding.brand_name_override,
                    ui_variant: currentVariant,
                  })
                }
                className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-colors ${
                  active
                    ? 'border-2 border-primary-600 bg-primary-50 text-ink font-semibold'
                    : 'border border-ink-border bg-surface-canvas text-ink hover:border-ink-strong'
                }`}
              >
                <span
                  className="h-3 w-3 rounded-full border border-ink-strong"
                  style={{ backgroundColor: pal.accent }}
                  aria-hidden="true"
                />
                <span>{p.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 3. Rechtssicherheit & Vergleich (EuGH / BAG / ArbZG / MiLoG / DSGVO / GoBD) */}
      <div
        data-testid="landing-compliance-benchmark"
        className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6"
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-ink-border pb-3">
          <Scale className="h-5 w-5 text-primary-600" aria-hidden="true" />
          <h3 className="text-base font-bold text-ink sm:text-lg">
            Rechtssicherheit im DACH-Vergleich: Urteile &amp; Normen sauber umgesetzt
          </h3>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
          <div className="rounded-lg border border-ink-border bg-surface-canvas p-3 space-y-1">
            <div className="font-bold text-ink">EuGH C-55/18 &amp; BAG 1 ABR 22/21</div>
            <p className="text-ink-muted leading-relaxed">
              Objektive, verlässliche und zugängliche Arbeitszeiterfassung (Beginn, Ende, Dauer, Pause) nach § 3 Abs. 2 Nr. 1 ArbSchG — per Web, App/PWA, Kiosk-Terminal und Kolonne.
            </p>
          </div>
          <div className="rounded-lg border border-ink-border bg-surface-canvas p-3 space-y-1">
            <div className="font-bold text-ink">ArbZG, § 17 MiLoG &amp; GoBD (HGB § 257)</div>
            <p className="text-ink-muted leading-relaxed">
              Pausen- &amp; Höchstarbeitszeit-Wächter, Auswertungszeitzone, Mindestlohn-Prüfung, SHA-256-Auditkette, Z1/Z2/Z3-Prüferexport und DATEV LODAS/LuG.
            </p>
          </div>
          <div className="rounded-lg border border-ink-border bg-surface-canvas p-3 space-y-1">
            <div className="font-bold text-ink">DSGVO &amp; optionale Profilfotos</div>
            <p className="text-ink-muted leading-relaxed">
              Volle Datenhoheit auf eigenem Server statt US-/Fremd-Cloud. Optionales Mitarbeiterfoto rein freiwillig (Art. 6 Abs. 1 lit. a), ohne Art.-9-Biometrie und mit EXIF-Bereinigung.
            </p>
          </div>
        </div>
      </div>

      {/* 4. Vertonte Video-Anleitungen */}
      <div id="landing-videos" className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
        <VideoGuidesSection />
      </div>

      {/* 3. Produkt-Verständnis: Synchronisierung, Stärken & ehrliche Grenzen (inkl. Backup) */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card className="border border-ink-border bg-surface">
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2 text-success-600">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="text-xs font-semibold uppercase tracking-wide">
                Stärken &amp; Offline-Synchronisierung
              </span>
            </div>
            <CardTitle className="text-base font-bold text-ink">
              Revisionssicher, offline-fähig &amp; volle Datenhoheit
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs leading-relaxed text-ink-muted">
            <div className="flex items-start gap-2">
              <RefreshCw className="mt-0.5 h-4 w-4 shrink-0 text-primary-600" aria-hidden="true" />
              <p>
                <strong className="text-ink">Offline-PWA mit FIFO-Sync:</strong> Ohne Netz auf der
                Baustelle landen Stempelungen in einer lokalen IndexedDB-Warteschlange und werden
                bei Verbindung exakt chronologisch mit Geräte-Zeitstempel und Server-Eingang
                abgeglichen.
              </p>
            </div>
            <div className="flex items-start gap-2">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary-600" aria-hidden="true" />
              <p>
                <strong className="text-ink">Gesetzlicher &amp; GoBD-Schutz:</strong> ArbZG-Pausen,
                Höchstarbeitszeiten, Zeitzonen-Schutz bei Auslandseinsätzen sowie unveränderliche
                SHA-256-Hash-Chain und Storno statt Löschen laufen fest auf dem Server.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card className="border border-ink-border bg-surface">
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2 text-warning-600">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="text-xs font-semibold uppercase tracking-wide">
                Ehrliche Grenzen &amp; Backup-Pflicht
              </span>
            </div>
            <CardTitle className="text-base font-bold text-ink">
              Self-Hosted heißt: lokale Ablage &amp; eigene Datensicherung
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs leading-relaxed text-ink-muted">
            <div className="flex items-start gap-2">
              <HardDriveDownload className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
              <p>
                <strong className="text-ink">Kein verstecktes Hersteller-Cloud-Backup:</strong>{' '}
                Alle Zeiten, Auftragsakten und Fotos liegen ausschließlich lokal in deinem eigenen
                Docker-Volume bzw. PostgreSQL-Container. Deshalb gehört zum Betrieb ein geplantes
                Backup (<code className="rounded bg-surface-sunken px-1">pg_dump</code> +
                Volume-Sicherung auf externes Ziel).
              </p>
            </div>
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
              <p>
                <strong className="text-ink">Aktueller Reifegrad:</strong> Automatisierte Unit-,
                Contract-, Sicherheits- und Playwright-Demo-Prüfungen sind grün; vor produktiven
                Lohnabrechnungen empfiehlt sich ein begleiteter Parallelbetrieb inkl. eigener
                Backup-Probe.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* 4. Einfache Installation über Docker-Container & Tech-Stack */}
      <div className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-600">
              <Container className="h-4 w-4" aria-hidden="true" />
              <span>Einfache Einrichtung ohne Bastelaufwand</span>
            </div>
            <h3 className="text-base font-bold text-ink sm:text-lg">
              Installation per Docker-Container &amp; Tech-Stack im Überblick
            </h3>
            <p className="text-sm text-ink-muted">
              TimeStamps ist bewusst so gebaut, dass der komplette Betrieb in sauber getrennten
              Docker-Containern startet — ohne komplizierte Einzelinstallationen auf dem Server.
            </p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-4 lg:col-span-5">
            <h4 className="text-xs font-bold uppercase tracking-wide text-ink">
              In 3 Schritten selbst gehostet
            </h4>
            <ol className="space-y-1.5 text-xs text-ink-muted">
              <li>
                <strong className="text-ink">1. Vorlage übernehmen:</strong> Repository klonen und{' '}
                <code className="rounded bg-surface-sunken px-1">.env.example</code> mit eigenen
                Passwörtern/Domain kopieren.
              </li>
              <li>
                <strong className="text-ink">2. Container starten:</strong> Ein Befehl{' '}
                <code className="rounded bg-surface-sunken px-1">docker compose up -d</code>{' '}
                startet Web-App, FastAPI-Backend, PostgreSQL und Redis.
              </li>
              <li>
                <strong className="text-ink">3. Sicher betreiben:</strong> Migrationen laufen beim
                Start; Backups sichern gezielt DB (<code className="rounded bg-surface-sunken px-1">pg_dump</code>)
                und Upload-Volume.
              </li>
            </ol>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:col-span-7">
            {TECH_STACK.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.name}
                  className="flex items-start gap-2.5 rounded-lg border border-ink-border bg-surface-canvas p-3"
                >
                  <Icon className="mt-0.5 h-4 w-4 shrink-0 text-primary-600" aria-hidden="true" />
                  <div>
                    <div className="text-xs font-bold text-ink">{item.name}</div>
                    <div className="mt-0.5 text-[11px] leading-snug text-ink-muted">{item.detail}</div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
};
