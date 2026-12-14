/**
 * Ms13EinstellungenLinks (MS 13)
 * Einstiege in die Einstellungen ohne eigenen Tab in der Navigation:
 * Branche & Module sowie die Pausenautomatik.
 */
import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Building2, TimerReset } from 'lucide-react';

const einstiege = [
  {
    path: '/einstellungen/branchen',
    titel: 'Branche & Module',
    text: 'Branchen-Preset wählen und einzelne Module zu- oder abschalten.',
    icon: Building2,
  },
  {
    path: '/pausen-automatik',
    titel: 'Pausenautomatik',
    text: 'Fehlende Pflichtpause ab 6 Stunden automatisch ergänzen (ArbZG §4).',
    icon: TimerReset,
  },
  {
    path: '/merkmale',
    titel: 'Merkmale (Eigene Felder)',
    text: 'Individuelle Mitarbeiter- & Auftragsmerkmale definieren und für Tabellenfilter freischalten.',
    icon: Building2,
  },
  {
    path: '/kiosk/verwaltung',
    titel: 'Kiosk-Terminals',
    text: 'Baustellen- & Werkstatt-Terminals per Pairing-Code einrichten und überwachen.',
    icon: TimerReset,
  },
  {
    path: '/zertifikate',
    titel: 'Zertifikate & Nachweise',
    text: 'Führerscheine, Sicherheitsunterweisungen und Ablaufwarnungen pflegen.',
    icon: Building2,
  },
];

export const Ms13EinstellungenLinks: React.FC = () => (
  <div className="grid gap-3 sm:grid-cols-2">
    {einstiege.map(({ path, titel, text, icon: Icon }) => (
      <Link
        key={path}
        to={path}
        className="group flex items-start gap-3 rounded-lg border border-ink-border bg-surface p-4 transition-colors duration-150 hover:border-ink-strong"
      >
        <Icon className="h-5 w-5 shrink-0 text-ink-muted" aria-hidden="true" />
        <span className="min-w-0">
          <span className="flex items-center gap-1 text-sm font-semibold text-ink">
            {titel}
            <ArrowRight
              className="h-4 w-4 shrink-0 text-ink-muted transition-transform duration-150 group-hover:translate-x-0.5"
              aria-hidden="true"
            />
          </span>
          <span className="mt-0.5 block text-sm text-ink-muted">{text}</span>
        </span>
      </Link>
    ))}
  </div>
);
