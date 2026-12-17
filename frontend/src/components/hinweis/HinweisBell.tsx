/**
 * HinweisBell (MS 13)
 * Die Glocke im Kopf zeigt die offenen Hinweise (kritisch zuerst). Ohne
 * Zaehlerstand erscheint nur die stumme Glocke - nie ein leerer Badge. Die
 * Zaehlung ist billig, deshalb fragt sie im Minutentakt nach; die Liste laedt
 * erst /hinweise.
 */
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { fetchHinweisZaehler } from '../../services';
import { cn } from '../../utils';
import type { HinweisZaehler } from '../../types';

const ABFRAGE_MS = 60_000;

export const HinweisBell: React.FC = () => {
  const [zaehler, setZaehler] = useState<HinweisZaehler | null>(null);

  useEffect(() => {
    let aktiv = true;
    let zeitgeber: ReturnType<typeof setInterval> | null = null;

    const laden = async () => {
      try {
        const neu = await fetchHinweisZaehler();
        if (aktiv) setZaehler(neu);
      } catch {
        // Ein stiller Fehler darf die Navigation nicht stoeren.
      }
    };

    void laden();
    zeitgeber = setInterval(() => void laden(), ABFRAGE_MS);
    return () => {
      aktiv = false;
      if (zeitgeber) clearInterval(zeitgeber);
    };
  }, []);

  const gesamt = zaehler ? zaehler.warnung + zaehler.kritisch : 0;
  const kritisch = (zaehler?.kritisch ?? 0) > 0;
  const linkLabel =
    gesamt > 0 ? `Hinweise: ${gesamt} offen (${zaehler?.kritisch ?? 0} kritisch)` : 'Hinweise';

  return (
    <Link
      to="/hinweise"
      aria-label={linkLabel}
      title={linkLabel}
      className="relative rounded-lg p-2 text-ink-muted transition-colors hover:bg-surface-sunken"
    >
      <Bell className="h-5 w-5" />
      {gesamt > 0 && (
        <span
          className={cn(
            'absolute -right-0.5 -top-0.5 flex h-5 min-w-[20px] items-center justify-center rounded-full px-1 text-[11px] font-semibold',
            kritisch
              ? 'bg-danger-600 text-[var(--zr-danger-contrast)]'
              : 'bg-warning-600 text-[var(--zr-warning-contrast)]',
          )}
        >
          {gesamt > 99 ? '99+' : gesamt}
        </span>
      )}
    </Link>
  );
};
