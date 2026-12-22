/**
 * SitzungNichtGeprueft Component
 * Stand einer geschützten Route, solange die Sitzungsprüfung weder die Sitzung
 * bestätigt noch mit 401 beendet hat (#237): Netzwerk, 5xx oder Rate-Limit
 * sagen nichts über die Anmeldung. Tokens und gespeicherter Nutzer bleiben,
 * die Person wird nicht ins Login geschickt, sondern prüft erneut.
 */

import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { Button } from '../common';

interface SitzungNichtGeprueftProps {
  /** Meldung der fehlgeschlagenen Prüfung (getErrorMessage). */
  meldung: string;
  /** Wiederholte Sitzungsprüfung (checkAuth). */
  erneut: () => Promise<void>;
}

export const SitzungNichtGeprueft: React.FC<SitzungNichtGeprueftProps> = ({ meldung, erneut }) => (
  <div className="flex min-h-screen items-center justify-center bg-canvas px-4 py-10 text-ink">
    <div
      role="alert"
      data-testid="sitzungspruefung-hinweis"
      className="w-full max-w-md rounded-xl border border-ink-border bg-surface p-6 text-center shadow-sm"
    >
      <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-warning-50 text-warning-600">
        <ShieldAlert className="h-6 w-6" aria-hidden="true" />
      </div>
      <h1 className="text-2xl font-bold text-ink [text-wrap:balance]">
        Anmeldung konnte nicht geprüft werden
      </h1>
      <p className="mt-2 text-sm text-ink-muted">{meldung}</p>
      <p className="mt-2 text-sm font-medium text-ink">
        Ihre Anmeldung bleibt erhalten, ein neuer Login ist nicht nötig.
      </p>
      <div className="mt-6 flex justify-center">
        <Button className="w-full sm:w-auto" onClick={() => void erneut()}>
          Erneut versuchen
        </Button>
      </div>
    </div>
  </div>
);
