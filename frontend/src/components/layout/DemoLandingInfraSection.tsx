import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Container,
  HardDriveDownload,
  RefreshCw,
  Scale,
  ShieldCheck,
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import { VideoGuidesSection } from '../common/VideoGuidesSection';
import { DEMO_TECH_STACK } from './demoLandingData';

export const DemoLandingInfraSection: React.FC = () => (
  <>
    {/* 3. Rechtssicherheit & Vergleich (EuGH / BAG / ArbZG / MiLoG / DSGVO / GoBD) */}
    <div
      data-testid="landing-compliance-benchmark"
      className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-center gap-2 border-b border-ink-border pb-3">
        <Scale className="h-5 w-5 text-primary-ink" aria-hidden="true" />
        <h3 className="text-base font-bold text-ink sm:text-lg">
          Rechtssicherheit im DACH-Vergleich: Urteile &amp; Normen sauber umgesetzt
        </h3>
      </div>
      <div className="mt-4 grid grid-cols-1 gap-3 text-xs md:grid-cols-3">
        <div className="space-y-1 rounded-lg border border-ink-border bg-surface-canvas p-3">
          <div className="font-bold text-ink">EuGH C-55/18 &amp; BAG 1 ABR 22/21</div>
          <p className="leading-relaxed text-ink-muted">
            Objektive, verlässliche und zugängliche Arbeitszeiterfassung (Beginn, Ende, Dauer,
            Pause) nach § 3 Abs. 2 Nr. 1 ArbSchG — per Web, App/PWA, Kiosk-Terminal und Kolonne.
          </p>
        </div>
        <div className="space-y-1 rounded-lg border border-ink-border bg-surface-canvas p-3">
          <div className="font-bold text-ink">ArbZG, § 17 MiLoG &amp; GoBD (HGB § 257)</div>
          <p className="leading-relaxed text-ink-muted">
            Pausen- &amp; Höchstarbeitszeit-Wächter, Auswertungszeitzone, Mindestlohn-Prüfung,
            SHA-256-Auditkette, Z1/Z2/Z3-Prüferexport und DATEV LODAS/LuG.
          </p>
        </div>
        <div className="space-y-1 rounded-lg border border-ink-border bg-surface-canvas p-3">
          <div className="font-bold text-ink">DSGVO &amp; optionale Profilfotos</div>
          <p className="leading-relaxed text-ink-muted">
            Volle Datenhoheit auf eigenem Server statt US-/Fremd-Cloud. Optionales Mitarbeiterfoto
            rein freiwillig (Art. 6 Abs. 1 lit. a), ohne Art.-9-Biometrie und mit EXIF-Bereinigung.
          </p>
        </div>
      </div>
    </div>

    {/* 4. Vertonte Video-Anleitungen */}
    <div id="landing-videos" className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
      <VideoGuidesSection />
    </div>

    {/* 5. Produkt-Verständnis: Synchronisierung, Stärken & ehrliche Grenzen (inkl. Backup) */}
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
            <RefreshCw className="mt-0.5 h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
            <p>
              <strong className="text-ink">Offline auf der Baustelle:</strong> Ohne Netz auf der
              Baustelle landen Stempelungen im lokalen Gerätespeicher und werden bei Verbindung
              automatisch in der richtigen Reihenfolge abgeglichen.
            </p>
          </div>
          <div className="flex items-start gap-2">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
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
            <HardDriveDownload
              className="mt-0.5 h-4 w-4 shrink-0 text-warning-600"
              aria-hidden="true"
            />
            <p>
              <strong className="text-ink">Kein verstecktes Hersteller-Cloud-Backup:</strong> Alle
              Zeiten, Auftragsakten und Fotos liegen ausschließlich lokal auf Ihrem eigenen
              Server. Deshalb gehört zum Betrieb eine geplante automatische Datensicherung auf ein
              externes Ziel.
            </p>
          </div>
          <div className="flex items-start gap-2">
            <AlertTriangle
              className="mt-0.5 h-4 w-4 shrink-0 text-warning-600"
              aria-hidden="true"
            />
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

    {/* 6. Einfache Installation über Docker-Container & Tech-Stack */}
    <div className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-ink">
            <Container className="h-4 w-4" aria-hidden="true" />
            <span>Einfache Einrichtung ohne Bastelaufwand</span>
          </div>
          <h3 className="text-base font-bold text-ink sm:text-lg">
            Installation auf dem eigenen Server — sicher &amp; wartungsarm
          </h3>
          <p className="text-sm text-ink-muted">
            TimeStamps startet als geschlossenes Server-Paket — ohne komplizierte
            Einzelinstallationen auf dem Server.
          </p>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="space-y-2 rounded-lg border border-ink-border bg-surface-canvas p-4 lg:col-span-5">
          <h4 className="text-xs font-bold uppercase tracking-wide text-ink">
            In 3 Schritten betriebsbereit
          </h4>
          <ol className="space-y-1.5 text-xs text-ink-muted">
            <li>
              <strong className="text-ink">1. Zugangsdaten hinterlegen:</strong> Domain und
              Start-Konfiguration einmalig für Ihren Betrieb festlegen.
            </li>
            <li>
              <strong className="text-ink">2. Server-Paket starten:</strong> Web-App,
              Berechnungs-Kern und Datenbank starten gemeinsam automatisch.
            </li>
            <li>
              <strong className="text-ink">3. Sicher betreiben:</strong> Geplante Datensicherung
              für Datenbank und Beleg-Anhänge einrichten — fertig.
            </li>
          </ol>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:col-span-7">
          {DEMO_TECH_STACK.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.name}
                className="flex items-start gap-2.5 rounded-lg border border-ink-border bg-surface-canvas p-3"
              >
                <Icon className="mt-0.5 h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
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
  </>
);
