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
];

export const Ms13EinstellungenLinks: React.FC = () => (
  <div className="grid gap-3 sm:grid-cols-2">
    {einstiege.map(({ path, titel, text, icon: Icon }) => (
      <Link
        key={path}
        to={path}
        className="group flex items-start gap-3 rounded-lg border border-gray-200 bg-white p-4 transition-colors duration-150 hover:border-gray-300"
      >
        <Icon className="h-5 w-5 shrink-0 text-gray-500" aria-hidden="true" />
        <span className="min-w-0">
          <span className="flex items-center gap-1 text-sm font-semibold text-gray-900">
            {titel}
            <ArrowRight
              className="h-4 w-4 shrink-0 text-gray-400 transition-transform duration-150 group-hover:translate-x-0.5"
              aria-hidden="true"
            />
          </span>
          <span className="mt-0.5 block text-sm text-gray-600">{text}</span>
        </span>
      </Link>
    ))}
  </div>
);
