/**
 * AktivBuchungBanner Component (MS 2)
 * Zeigt die offene Auftragsbuchung mit Startzeit/Notiz und den Aktionen
 * Beenden, Notiz-Korrektur und GoBD-Storno (nur admin/kolonnenführer).
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../common';
import type { Zeitbuchung } from '../../types';
import { BuchungNotizEditor } from './BuchungNotizEditor';

interface AktivBuchungBannerProps {
  aktive: Zeitbuchung;
  busy: boolean;
  kannStornieren: boolean;
  onBeenden: () => void;
  onStorno: () => void;
  /** Persistiert die Korrektur und aktualisiert die Anzeige. */
  onNotizSpeichern: (
    wert: string | { intern_notiz?: string; kunden_leistungsbeschreibung?: string }
  ) => Promise<Zeitbuchung>;
}

export const AktivBuchungBanner: React.FC<AktivBuchungBannerProps> = ({
  aktive,
  busy,
  kannStornieren,
  onBeenden,
  onStorno,
  onNotizSpeichern,
}) => {
  const [notizEdit, setNotizEdit] = useState(false);

  const zeit = new Date(aktive.start_zeit).toLocaleTimeString('de-DE', {
    hour: '2-digit',
    minute: '2-digit',
  });
  const internText = aktive.intern_notiz ?? aktive.notiz;
  const kundenText = aktive.kunden_leistungsbeschreibung;

  return (
    <div className="zr-schichtkante-laeuft mb-4 rounded-lg border border-success-600/30 bg-success-50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <p className="truncate text-sm font-semibold text-ink">
              {aktive.auftrag_name ?? 'Auftrag'}
              {aktive.leistung_name ? ' · ' + aktive.leistung_name : ''}
            </p>
            {aktive.ist_produktiv === false && (
              <span className="rounded border border-warning-600/40 bg-warning-50 px-2 py-0.5 text-xs font-medium text-warning-600">
                Unproduktiv{aktive.unproduktiv_grund ? `: ${aktive.unproduktiv_grund}` : ''}
              </span>
            )}
          </div>
          <p className="text-xs tabular-nums text-ink-muted">
            Offen seit {zeit}
            {internText ? ' · Intern: ' + internText : ''}
            {kundenText ? ' · Kunde: ' + kundenText : ''}
          </p>
          {aktive.auftrag_id && (
            <Link
              to={`/auftraege/${aktive.auftrag_id}`}
              className="mt-1 inline-block text-xs font-semibold text-primary-ink hover:underline"
            >
              Auftrags-Bauakte &amp; Fotos öffnen →
            </Link>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="ghost" size="sm" onClick={() => setNotizEdit((prev) => !prev)}>
            Notiz
          </Button>
          <Button variant="secondary" size="sm" onClick={onBeenden} disabled={busy} isLoading={busy}>
            Beenden
          </Button>
          {kannStornieren && (
            <Button variant="danger" size="sm" onClick={onStorno} disabled={busy}>
              Storno
            </Button>
          )}
        </div>
      </div>
      {/* key: Ein offener Editor gehört zu genau dieser Buchung — nach einem Wechsel öffnet er mit deren Notiz. */}
      {notizEdit && (
        <BuchungNotizEditor
          key={aktive.id}
          aktive={aktive}
          busy={busy}
          onSpeichern={onNotizSpeichern}
          onSchliessen={() => setNotizEdit(false)}
        />
      )}
    </div>
  );
};
