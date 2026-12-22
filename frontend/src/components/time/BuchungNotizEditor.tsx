/**
 * BuchungNotizEditor Component
 */

import React, { useState } from 'react';
import { Button } from '../common';
import type { NotizSichtbarkeit, Zeitbuchung } from '../../types';
import { getErrorMessage } from '../../services';
import { notizPatch } from './notizPatch';
import toast from 'react-hot-toast';

interface BuchungNotizEditorProps {
  aktive: Zeitbuchung;
  busy: boolean;
  onSpeichern: (
    wert: string | { intern_notiz?: string; kunden_leistungsbeschreibung?: string }
  ) => Promise<Zeitbuchung>;
  onSchliessen: () => void;
}

/**
 * Notiz-Korrektur an der laufenden Auftragsbuchung (öffnet im AktivBuchungBanner).
 * Sichtbarkeit und Text werden beim Mounten aus der Buchung abgeleitet: Hat sie eine
 * Kundennotiz, öffnet der Editor auf „Kundenrelevant“ und legt diesen Text vor — sonst
 * landet die Korrektur als interne Notiz daneben und erreicht das Kunden-PDF nie (#95).
 * Der Aufrufer mountet ihn mit `key={aktive.id}`, damit ein Buchungswechsel nicht den
 * Stand der vorigen Buchung übernimmt.
 */
export const BuchungNotizEditor: React.FC<BuchungNotizEditorProps> = ({
  aktive,
  busy,
  onSpeichern,
  onSchliessen,
}) => {
  const internText = aktive.intern_notiz || aktive.notiz;
  const kundenText = aktive.kunden_leistungsbeschreibung;
  const [sichtbarkeit, setSichtbarkeit] = useState<NotizSichtbarkeit>(
    kundenText ? 'kundenrelevant' : 'intern'
  );
  const [entwurf, setEntwurf] = useState(kundenText || internText || '');

  const speichereNotiz = async () => {
    const wert = entwurf.trim();
    if (!wert) return;
    try {
      await onSpeichern(notizPatch(sichtbarkeit, wert));
      onSchliessen();
    } catch (err) {
      // Bei einem Fehler (z. B. GoBD-Sperre, offline) bleibt der Entwurf zur Korrektur offen.
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="mt-2 space-y-2">
      <div
        role="group"
        aria-label="Sichtbarkeit der Notiz"
        className="flex items-center gap-1.5 text-xs"
      >
        <button
          type="button"
          aria-pressed={sichtbarkeit === 'intern'}
          onClick={() => {
            setSichtbarkeit('intern');
            setEntwurf(internText || '');
          }}
          className={
            sichtbarkeit === 'intern'
              ? 'min-h-[44px] rounded bg-ink px-3 py-1 font-semibold text-surface'
              : 'min-h-[44px] rounded border border-ink-strong bg-surface px-3 py-1 text-ink'
          }
        >
          Intern (Standard)
        </button>
        <button
          type="button"
          aria-pressed={sichtbarkeit === 'kundenrelevant'}
          onClick={() => {
            setSichtbarkeit('kundenrelevant');
            setEntwurf(kundenText || '');
          }}
          className={
            sichtbarkeit === 'kundenrelevant'
              ? 'min-h-[44px] rounded bg-primary-600 px-3 py-1 font-semibold text-primary-contrast'
              : 'min-h-[44px] rounded border border-ink-strong bg-surface px-3 py-1 text-ink'
          }
        >
          Kundenrelevant
        </button>
      </div>
      <div className="flex gap-2">
        <input
          type="text"
          aria-label="Notiz bearbeiten"
          value={entwurf}
          onChange={(e) => setEntwurf(e.target.value)}
          maxLength={1000}
          placeholder={
            sichtbarkeit === 'kundenrelevant'
              ? 'Kundenrelevante Leistungsbeschreibung…'
              : 'Interne Notiz (nicht im Kunden-PDF)…'
          }
          className="min-h-[44px] flex-1 rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
        />
        <Button size="sm" onClick={speichereNotiz} disabled={busy || !entwurf.trim()}>
          Speichern
        </Button>
      </div>
    </div>
  );
};
