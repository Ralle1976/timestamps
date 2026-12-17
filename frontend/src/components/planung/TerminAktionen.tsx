/**
 * Planung: Statuskette, Entfallen und Ersatzvorschläge (MS 9)
 * Nur erlaubte Übergänge werden angeboten; Entfallen verlangt einen Grund.
 */

import React from 'react';
import { Button } from '../common';
import type { PlanStatus, Ressource, Termin } from '../../types';

const NAECHSTE_STATUS: Record<PlanStatus, PlanStatus[]> = {
  entwurf: ['vorgemerkt', 'freigegeben', 'entfallen'],
  vorgemerkt: ['entwurf', 'freigegeben', 'entfallen'],
  freigegeben: ['vorgemerkt', 'entwurf', 'bestaetigt', 'entfallen'],
  bestaetigt: ['abgeschlossen', 'entfallen'],
  abgeschlossen: [],
  entfallen: [],
};

const STATUS_TEXT: Record<PlanStatus, string> = {
  entwurf: '→ Entwurf',
  vorgemerkt: '→ Vorgemerkt',
  freigegeben: '→ Freigeben',
  bestaetigt: '→ Bestätigt',
  abgeschlossen: '→ Abschließen',
  entfallen: 'Entfallen',
};

export interface TerminAktionenProps {
  termin: Termin;
  speichert: boolean;
  onStatus: (status: PlanStatus) => void;
  onErsatzLaden: (ressourceId: string) => void;
  ersatzFuer: string | null;
  ersatzListe: Ressource[];
  onErsetzen: (ressourceId: string, ersatzId: string) => void;
  onErsatzSchliessen: () => void;
}

export const TerminAktionen: React.FC<TerminAktionenProps> = ({
  termin,
  speichert,
  onStatus,
  onErsatzLaden,
  ersatzFuer,
  ersatzListe,
  onErsetzen,
  onErsatzSchliessen,
}) => (
  <>
    <div className="mt-3 flex flex-wrap gap-1.5 border-t border-ink-border/70 pt-3">
      {termin.ressourcen.map((ressource) => (
        <Button key={ressource.id} size="sm" variant="ghost" onClick={() => onErsatzLaden(ressource.id)}>
          Ersatz für {ressource.name}
        </Button>
      ))}
      {NAECHSTE_STATUS[termin.status].map((status) => (
        <Button
          key={status}
          size="sm"
          variant={status === 'entfallen' ? 'ghost' : status === 'freigegeben' ? 'primary' : 'secondary'}
          onClick={() => onStatus(status)}
          isLoading={speichert}
        >
          {STATUS_TEXT[status]}
        </Button>
      ))}
    </div>

    {ersatzFuer && (
      <div className="mt-2 rounded-md border border-primary-200 bg-primary-50 p-2 text-sm">
        <div className="flex items-center justify-between">
          <span className="font-medium text-primary-ink">Ersatzvorschläge</span>
          <button type="button" className="text-xs text-primary-ink underline" onClick={onErsatzSchliessen}>
            schließen
          </button>
        </div>
        {ersatzListe.length === 0 ? (
          <p className="text-xs text-primary-ink">Kein freier qualifizierter Ersatz gefunden.</p>
        ) : (
          <ul className="mt-1 flex flex-wrap gap-1">
            {ersatzListe.map((ressource) => (
              <li key={ressource.id}>
                <Button size="sm" variant="secondary" onClick={() => onErsetzen(ersatzFuer, ressource.id)}>
                  {ressource.name}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
    )}
  </>
);
