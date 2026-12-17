/**
 * LoginFehler Component
 * Fehlermeldung des Logins (Passwort wie Passkey). Gehoert das Konto ins
 * andere Portal, steht der Weg dorthin gleich dabei (Issue #28).
 */

import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle } from 'lucide-react';

/** Wegweiser ins andere Login-Portal; nimmt die Deep-Link-Rueckkehr (state) mit. */
export const PortalLink: React.FC<{ ziel: string; state: unknown; className: string }> = ({ ziel, state, className }) => (
  <Link to={ziel} state={state} className={className}>
    {ziel === '/login' ? 'Zum Mitarbeiter-Portal' : 'Zum Admin-Portal'}
  </Link>
);

export const LoginFehler: React.FC<{ meldung: string; wechsel: string | null; state: unknown }> = ({
  meldung,
  wechsel,
  state,
}) => (
  <div
    role="alert"
    className="zr-schichtkante-blockiert flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600"
  >
    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
    <div>
      <span>{meldung}</span>
      {wechsel && (
        <PortalLink
          ziel={wechsel}
          state={state}
          className="mt-1 flex min-h-[44px] items-center font-semibold underline underline-offset-2"
        />
      )}
    </div>
  </div>
);
