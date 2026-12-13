import React from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, Calculator, Cpu, HardHat, Scale, ShieldCheck, Users } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';

const PORTFOLIO_GROUPS = [
  {
    icon: Users,
    rolle: 'Personal & Lohnabrechnung',
    fokus: 'Zeitkarten, Arbeitsnachweis & Fehlzeitenstatistik',
    mehrwert:
      'Trennung von bezahltem Urlaub (U), Krank mit LFZ (K), Krankengeld >6 W. (K0) und ÜA-Abbau plus Netto-Zuschlägen (Nacht/Sonntag/Feiertag) und direktem CSV/XLSX/DATEV/PDF-Export.',
    to: '/auswertung',
    cta: 'Zu Zeitkarten & Fehlzeiten',
  },
  {
    icon: Briefcase,
    rolle: 'Planung & Bauleitung',
    fokus: 'Auftrags-Leistungsnachweis (Kompakt/Detail) & Bautagesberichte',
    mehrwert:
      'Soll-Budget vs. Produktive/Unproduktive Ist-Stunden pro Projekt, Kolonne, Leistung und Mitarbeiter — direkt aus „Aufträge“ steuerbar inkl. digital signierter Regieberichte & GPS-Routen.',
    to: '/auftraege',
    cta: 'Zu Aufträgen & Leistungsnachweis',
  },
  {
    icon: Calculator,
    rolle: 'Controlling & Geschäftsführung',
    fokus: 'Vor- vs. Nachkalkulation, Deckungsbeitrag & BMF-Reisekosten',
    mehrwert:
      'Rechnet Buchungen exakt mit den zum Buchungsdatum gültigen Lohn-, Kosten- und Verrechnungssätzen ab, warnt bei veralteten BMF-VMA-/Übernachtungspauschalen und verhindert Budgetüberschreitungen früh.',
    to: '/saetze',
    cta: 'Zu Sätze & Nachkalkulation',
  },
  {
    icon: ShieldCheck,
    rolle: 'Betriebsrat & GoBD-Prüfer',
    fokus: 'Revisionssichere Historie, Zeitbereichssuche & GoBD Z1/Z2/Z3',
    mehrwert:
      'Lückenlose SHA-256-Hashkette, Suche nach Zeitraum & geänderten Modulen („Wann wurde welches Zeitmodell/Satz geändert?“), 1-Klick GoBD-GDPdU-Prüfpaket und ArbZG-/JArbSchG-Compliance.',
    to: '/audit',
    cta: 'Zu Audit & GoBD-Suche',
  },
];

export const ZielgruppenPortfolioCard: React.FC = () => (
  <div className="space-y-4" data-testid="zielgruppen-portfolio-card">
    <Card variant="elevated">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Scale className="h-4 w-4 text-primary-600" aria-hidden="true" />
          Auswertungs-Portfolio nach Unternehmens-Perspektive
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {PORTFOLIO_GROUPS.map((g) => {
            const Icon = g.icon;
            return (
              <div
                key={g.rolle}
                className="flex flex-col justify-between rounded-lg border border-ink-border bg-surface-canvas p-4"
              >
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2 text-sm font-bold text-ink">
                    <Icon className="h-4 w-4 text-primary-600" aria-hidden="true" />
                    <span>{g.rolle}</span>
                  </div>
                  <div className="text-xs font-semibold text-primary-700">{g.fokus}</div>
                  <p className="text-xs leading-relaxed text-ink-muted">{g.mehrwert}</p>
                </div>
                <div className="pt-3">
                  <Link
                    to={g.to}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-primary-700 hover:underline"
                  >
                    <HardHat className="h-3.5 w-3.5" aria-hidden="true" />
                    {g.cta} →
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>

    <Card variant="bordered">
      <CardContent className="flex flex-col gap-2 py-4 text-xs text-ink-muted sm:flex-row sm:items-start sm:gap-3">
        <Cpu className="mt-0.5 h-5 w-5 shrink-0 text-primary-600" aria-hidden="true" />
        <div className="space-y-1">
          <div className="font-semibold text-ink">
            Offene REST-API &amp; KI-/BI-Architektur (Deterministisch vor Halluzination)
          </div>
          <p>
            Alle Berichts- und Rohdaten stehen über rollen- &amp; mandantengesicherte REST-Endpunkte (
            <code>/api/v1/analytics/*</code>, <code>/api/v1/integrations/*/export</code>,{' '}
            <code>/api/v1/audit/suche</code>) als JSON, CSV, XLSX, DATEV und PDF bereit. Standard-Auswertungen
            rechnen deterministisch im Backend; ein leichtgewichtiges lokales Modell (z. B. Gemma 3 4B/12B via
            Ollama auf ~8–16 GB RAM) kann bei Bedarf schreibgeschützt auf die JSON-Schnittstellen zugreifen,
            ohne je direkt ungeprüftes SQL auf GoBD-Tabellen abzusetzen.
          </p>
        </div>
      </CardContent>
    </Card>
  </div>
);
