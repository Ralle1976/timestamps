/**
 * AktivBuchungBanner Component (MS 2)
 * Zeigt die offene Auftragsbuchung mit Startzeit/Notiz und den Aktionen
 * Beenden, Notiz-Korrektur und GoBD-Storno (nur admin/kolonnenführer).
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../common';
import type { NotizSichtbarkeit, Zeitbuchung } from '../../types';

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
  const [notizEntwurf, setNotizEntwurf] = useState('');
  const [sichtbarkeit, setSichtbarkeit] = useState<NotizSichtbarkeit>('intern');

  const speichereNotiz = async () => {
    const wert = notizEntwurf.trim();
    if (!wert) return;
    await onNotizSpeichern(
      sichtbarkeit === 'kundenrelevant'
        ? { kunden_leistungsbeschreibung: wert }
        : { intern_notiz: wert }
    );
    setNotizEdit(false);
  };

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
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setNotizEntwurf(
                sichtbarkeit === 'kundenrelevant'
                  ? (aktive.kunden_leistungsbeschreibung ?? '')
                  : (internText ?? '')
              );
              setNotizEdit((prev) => !prev);
            }}
          >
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
      {notizEdit && (
        <div className="mt-2 space-y-2">
          <div className="flex items-center gap-1.5 text-xs">
            <button
              type="button"
              onClick={() => {
                setSichtbarkeit('intern');
                setNotizEntwurf(internText ?? '');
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
              onClick={() => {
                setSichtbarkeit('kundenrelevant');
                setNotizEntwurf(kundenText ?? '');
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
              value={notizEntwurf}
              onChange={(e) => setNotizEntwurf(e.target.value)}
              maxLength={1000}
              placeholder={
                sichtbarkeit === 'kundenrelevant'
                  ? 'Kundenrelevante Leistungsbeschreibung…'
                  : 'Interne Notiz (nicht im Kunden-PDF)…'
              }
              className="min-h-[44px] flex-1 rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
            />
            <Button size="sm" onClick={speichereNotiz} disabled={busy || !notizEntwurf.trim()}>
              Speichern
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
