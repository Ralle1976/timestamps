/**
 * BranchenGrundsaetzeCard (MS 13 UX-Klärung — DESIGN.md v2)
 * Erklaert transparent die Grundsaetze hinter den Branchen-Presets und welche
 * Pflichtbereiche unabhängig von der Branchenwahl aktiv bleiben.
 */
import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Info, ShieldCheck } from 'lucide-react';
import { Card, CardContent } from '../common';

export const BranchenGrundsaetzeCard: React.FC = () => {
  const [offen, setOffen] = useState(true);

  return (
    <Card variant="bordered" className="zr-schichtkante-ruht border-ink-border bg-surface">
      <CardContent className="pt-1">
        <button
          type="button"
          onClick={() => setOffen((prev) => !prev)}
          aria-expanded={offen}
          className="flex min-h-[44px] w-full items-center justify-between gap-3 text-left"
        >
          <span className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Info className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
            Nach welchen Grundsätzen funktioniert die Branchenauswahl?
          </span>
          {offen ? (
            <ChevronUp className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
          )}
        </button>

        {offen && (
          <div className="mt-2 space-y-2.5 border-t border-ink-border pt-3 text-xs leading-relaxed text-ink">
            <p>
              <strong>1. Zeiterfassungs-Modus (Live-Stempeluhr vs. Stundenzettel):</strong>{' '}
              Handwerk, Industrie und Gastro arbeiten mit Echtzeit-Stempeln (inkl. Kiosk,
              Kolonnen &amp; Schichtplan). Büro &amp; Agentur erfassen Projektstunden
              wochenweise als Netto-Summen im <em>Stundenzettel</em> ohne Stoppuhr-Zwang.
              Einzelbetriebe können beide Wege ohne Team-Overhead nutzen.
            </p>
            <p>
              <strong>2. Oberfläche aufräumen, keine Rechte-Sperre:</strong> Ein Preset
              blendet nicht benötigte Module in Navigation und Hilfe aus, damit Mitarbeiter
              nur das sehen, was der Betrieb braucht. Es schränkt keine Benutzerrechte ein
              und kann jederzeit pro Modul angepasst oder rückgängig gemacht werden.
            </p>
            <p className="flex items-start gap-1.5 text-ink-muted">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-success-600" aria-hidden="true" />
              <span>
                <strong className="text-ink">3. Immer aktiv (gesetzliche Pflichtmodule):</strong>{' '}
                Cockpit, Kalender, Auswertung/DATEV, Anträge, Abwesenheiten, Urlaubskonto,
                Monatsabschluss, Arbeitsunfälle (SGB VII §193) und das GoBD-Audit bleiben in
                jeder Branche aktiv. Fahrtzeit/Auslöse &amp; Regieberichte steuern Sie ergänzend
                unter <em>Einstellungen → Aussendienst Pro</em>.
              </span>
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
