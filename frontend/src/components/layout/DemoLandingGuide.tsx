import React from 'react';
import { Compass, HardHat, HelpCircle, ShieldCheck, Users } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import { VideoGuidesSection } from '../common/VideoGuidesSection';
import { useIsDemoMode } from './demoUtils';

const ROLE_CARDS = [
  {
    icon: HardHat,
    title: '1. Klick auf „Mitarbeiter“',
    routeHint: 'Startet auf Stempeln & Meine Zeit',
    points: [
      'Arbeit starten (Kommen), Pause & Dienstgang mit 1 Klick',
      'Schnellwahl-Stern (★) unten rechts für sekundenschnelle Wechsel',
      'Vergessenen Vortag nachholen & eigene Anträge einreichen',
    ],
  },
  {
    icon: Users,
    title: '2. Klick auf „Kolonnenführer“',
    routeHint: 'Team-Steuerung & Auftragsbuchung',
    points: [
      'Ganze Mannschaft unter „Kolonnen“ (/teams) geschlossen ein-/ausstempeln',
      'Aufträge & Bauakte aufrufen und per Multikolonne auf Baustellen buchen',
      'Anträge, Fahrtzeiten & Regieberichte unterwegs erfassen',
    ],
  },
  {
    icon: ShieldCheck,
    title: '3. Klick auf „Admin“',
    routeHint: 'Verwaltungs-Cockpit & Einrichtung',
    points: [
      'Links im Menü: Zeitmodelle (/zeitmodelle), Schichtplan & Mitarbeiter (/mitarbeiter)',
      'Inbox für Anträge, Branchen-Presets, Kunden-Branding & GoBD-/DATEV-Exporte',
      'Hinweis: Eigene Hilfe (/hilfe) ist unten links im Menü jederzeit abrufbar',
    ],
  },
];

export const DemoLandingGuide: React.FC = () => {
  const demoMode = useIsDemoMode();
  if (!demoMode) return null;

  return (
    <section
      aria-labelledby="demo-landing-guide-heading"
      data-testid="demo-landing-guide"
      className="mx-auto w-full max-w-6xl space-y-6 px-4 pb-10 pt-2"
    >
      <div className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-600">
              <Compass className="h-4 w-4" aria-hidden="true" />
              <span>Erklärbär &amp; Demo-Wegweiser</span>
            </div>
            <h2 id="demo-landing-guide-heading" className="text-lg font-bold text-ink sm:text-xl">
              So findest du dich nach dem Klick sofort zurecht
            </h2>
            <p className="text-sm text-ink-muted">
              Wähle oben eine Demo-Rolle — die Oberfläche öffnet sofort die passenden Bereiche. Alle Anleitungen findest du nach dem Login jederzeit unten links unter{' '}
              <strong className="text-ink">„Hilfe &amp; Videos“</strong> sowie im Demo-Banner unter{' '}
              <strong className="text-ink">„Szenario-Tutorial“</strong>.
            </p>
          </div>
          <div className="inline-flex items-center gap-2 rounded-lg border border-primary-600/30 bg-primary-50/60 px-3 py-2 text-xs font-medium text-primary-700">
            <HelpCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>In der App jederzeit über Menü → „Hilfe &amp; Videos“ (/hilfe)</span>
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
                        <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-600" />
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

      <div className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
        <VideoGuidesSection />
      </div>
    </section>
  );
};
