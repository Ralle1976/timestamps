/**
 * KioskIdentifikation (MS 13)
 * Wer steht am Terminal? Vierstellige PIN ueber ein grosses Tastenfeld oder ein
 * Badge (QR-Inhalt scannen/eintippen). Der PIN bleibt im Speicher und wird nie
 * angezeigt; nach fuenf Fehlversuchen sperrt der Server den Mandanten 60 s.
 */
import React, { useRef, useState } from 'react';
import { Delete, QrCode, ShieldAlert } from 'lucide-react';
import { Button } from '../common';
import { cn } from '../../utils';

interface Props {
  busy: boolean;
  fehler: string | null;
  onPin: (pin: string) => void;
  onBadge: (inhalt: string) => void;
}

const TASTEN = ['1', '2', '3', '4', '5', '6', '7', '8', '9'];

export const KioskIdentifikation: React.FC<Props> = ({ busy, fehler, onPin, onBadge }) => {
  const [pin, setPin] = useState('');
  const [badgeOffen, setBadgeOffen] = useState(false);
  const [badge, setBadge] = useState('');
  const badgeRef = useRef<HTMLInputElement>(null);

  const tippen = (ziffer: string) => {
    if (busy || pin.length >= 4) return;
    const neu = pin + ziffer;
    setPin(neu);
    if (neu.length === 4) {
      onPin(neu);
      setPin('');
    }
  };

  return (
    <div className="mx-auto w-full max-w-md space-y-6">
      <div className="text-center">
        <h1 className="text-2xl font-bold tracking-tight text-ink">Anmeldung am Terminal</h1>
        <p className="mt-1 text-sm text-ink-muted">PIN eingeben oder Badge scannen.</p>
      </div>

      <div className="flex justify-center gap-3" aria-label="PIN-Eingabe" role="group">
        {[0, 1, 2, 3].map((stelle) => (
          <span
            key={stelle}
            aria-hidden="true"
            className={cn(
              'h-14 w-10 rounded-md border-2',
              pin.length > stelle ? 'border-primary-600 bg-primary-600' : 'border-ink-border bg-surface',
            )}
          />
        ))}
      </div>

      {fehler && (
        <p
          role="alert"
          className="flex items-center justify-center gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
        >
          <ShieldAlert className="h-4 w-4" />
          {fehler}
        </p>
      )}

      <div className="grid grid-cols-3 gap-2">
        {TASTEN.map((ziffer) => (
          <button
            key={ziffer}
            type="button"
            disabled={busy}
            onClick={() => tippen(ziffer)}
            className="min-h-[64px] rounded-lg border border-ink-border bg-surface text-2xl font-semibold text-ink transition-colors hover:bg-surface-sunken disabled:opacity-50"
          >
            {ziffer}
          </button>
        ))}
        <button
          type="button"
          onClick={() => setPin('')}
          disabled={busy || pin.length === 0}
          className="min-h-[64px] rounded-lg border border-ink-border bg-surface text-sm font-medium text-ink-muted transition-colors hover:bg-surface-sunken disabled:opacity-50"
        >
          Löschen
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => tippen('0')}
          className="min-h-[64px] rounded-lg border border-ink-border bg-surface text-2xl font-semibold text-ink transition-colors hover:bg-surface-sunken disabled:opacity-50"
        >
          0
        </button>
        <button
          type="button"
          onClick={() => setPin((alt) => alt.slice(0, -1))}
          disabled={busy || pin.length === 0}
          aria-label="Letzte Ziffer löschen"
          className="flex min-h-[64px] items-center justify-center rounded-lg border border-ink-border bg-surface text-ink-muted transition-colors hover:bg-surface-sunken disabled:opacity-50"
        >
          <Delete className="h-5 w-5" />
        </button>
      </div>

      <div className="border-t border-ink-border pt-4">
        {badgeOffen ? (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              onBadge(badge);
              setBadge('');
              badgeRef.current?.focus();
            }}
            className="space-y-2"
          >
            <label htmlFor="badge" className="block text-sm font-medium text-ink">
              Badge-Code scannen oder einfügen
            </label>
            <input
              id="badge"
              ref={badgeRef}
              autoFocus
              value={badge}
              onChange={(event) => setBadge(event.target.value)}
              placeholder="ZR1:…"
              className="w-full rounded-md border border-ink-border px-3 py-3 font-mono text-sm"
            />
            <div className="flex gap-2">
              <Button type="submit" size="sm" disabled={!badge.trim()} isLoading={busy}>
                Anmelden
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setBadgeOffen(false)}
              >
                Abbrechen
              </Button>
            </div>
          </form>
        ) : (
          <Button variant="secondary" fullWidth onClick={() => setBadgeOffen(true)} disabled={busy}>
            <QrCode className="me-2 h-5 w-5" />
            Mit Badge anmelden
          </Button>
        )}
      </div>
    </div>
  );
};
