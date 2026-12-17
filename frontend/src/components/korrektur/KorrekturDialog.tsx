/**
 * KorrekturDialog — Mitarbeiter stellt einen Nachkorrektur-Antrag.
 *
 * Der Original-Stempel wird nicht angefasst: der Antrag geht an die
 * Sachbearbeiter-Inbox, erst die Freigabe erzeugt einen neuen Eintrag.
 * Der Grund ist Pflicht (GoBD) und wird auditiert.
 */

import React, { useEffect, useState } from 'react';
import { ArrowRight, FileEdit } from 'lucide-react';
import { Button } from '../common';
import { formatDateTime } from '../../utils';
import { createKorrektur, getErrorMessage } from '../../services';
import toast from 'react-hot-toast';
import { TimezoneBadge } from '../time/TimezoneBadge';
import type { KorrekturFeld, ZeitEntry } from '../../types';

interface KorrekturDialogProps {
  entry: ZeitEntry;
  isOpen: boolean;
  onClose: () => void;
  onCreated?: () => void;
}

function toLocalInput(iso: string): string {
  const datum = new Date(iso);
  const pad = (wert: number) => String(wert).padStart(2, '0');
  return `${datum.getFullYear()}-${pad(datum.getMonth() + 1)}-${pad(
    datum.getDate()
  )}T${pad(datum.getHours())}:${pad(datum.getMinutes())}`;
}

export const KorrekturDialog: React.FC<KorrekturDialogProps> = ({
  entry,
  isOpen,
  onClose,
  onCreated,
}) => {
  const [feld, setFeld] = useState<KorrekturFeld>('timestamp');
  // Direkt aus dem Eintrag initialisieren: der Effect laeuft erst NACH dem
  // ersten Render. Mit '' wuerde `new Date('')` dort bereits werfen
  // ("Invalid time value") und der Dialog kaeme nie zum Vorschein.
  const [zeitpunkt, setZeitpunkt] = useState(() => toLocalInput(entry.timestamp));
  const [notiz, setNotiz] = useState(entry.notiz ?? '');
  const [grund, setGrund] = useState('');
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setFeld('timestamp');
    setZeitpunkt(toLocalInput(entry.timestamp));
    setNotiz(entry.notiz ?? '');
    setGrund('');
    setFehler(null);
  }, [isOpen, entry]);

  if (!isOpen) return null;

  const grundOk = grund.trim().length >= 5;
  const zeitpunktGueltig = feld !== 'timestamp' || Boolean(zeitpunkt);
  const neuerWert =
    feld === 'timestamp'
      ? zeitpunktGueltig
        ? new Date(zeitpunkt).toISOString()
        : ''
      : notiz.trim();
  const altWert =
    feld === 'timestamp' ? new Date(entry.timestamp).toISOString() : (entry.notiz ?? '');
  const geaendert = Boolean(neuerWert) && neuerWert !== altWert;
  const gueltig = grundOk && geaendert && zeitpunktGueltig;

  const absenden = async () => {
    if (!gueltig) return;
    setBusy(true);
    setFehler(null);
    try {
      await createKorrektur({
        zeiteintrag_id: entry.id,
        feld,
        neuer_wert: neuerWert,
        grund: grund.trim(),
      });
      toast.success('Korrekturantrag gestellt — er liegt jetzt in der Sachbearbeiter-Inbox');
      onCreated?.();
      onClose();
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 p-3"
      role="dialog"
      aria-modal="true"
      aria-labelledby="korrektur-dialog-title"
    >
      <div className="w-full max-w-lg rounded-lg border border-ink-border bg-surface p-5 shadow-md">
        <h2
          id="korrektur-dialog-title"
          className="flex items-center gap-2 text-lg font-semibold text-ink"
        >
          <FileEdit className="h-5 w-5 text-primary-ink" aria-hidden />
          Korrektur beantragen
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Der Original-Stempel bleibt unverändert. Ein Sachbearbeiter prüft den Antrag und
          gibt ihn frei oder lehnt ihn mit Begründung ab.
        </p>
        {entry.event_timezone && (
          <div className="mt-2">
            <TimezoneBadge
              timezone={entry.event_timezone}
              timestamp={entry.timestamp}
              showDomestic
              compact
            />
          </div>
        )}

        <div className="mt-4 space-y-3">
          <div>
            <label htmlFor="korrektur-feld" className="block text-sm font-medium text-ink">
              Was soll korrigiert werden?
            </label>
            <select
              id="korrektur-feld"
              value={feld}
              onChange={(e) => setFeld(e.target.value as KorrekturFeld)}
              className="mt-1 min-h-[44px] w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            >
              <option value="timestamp">Zeitpunkt (z. B. Pause 12:06 statt 12:10)</option>
              <option value="notiz">Notiz</option>
            </select>
          </div>

          {feld === 'timestamp' ? (
            <div>
              <label
                htmlFor="korrektur-zeitpunkt"
                className="block text-sm font-medium text-ink"
              >
                Neuer Zeitpunkt
              </label>
              <input
                id="korrektur-zeitpunkt"
                type="datetime-local"
                value={zeitpunkt}
                onChange={(e) => setZeitpunkt(e.target.value)}
                className="mt-1 min-h-[44px] w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
              />
            </div>
          ) : (
            <div>
              <label
                htmlFor="korrektur-notiz"
                className="block text-sm font-medium text-ink"
              >
                Neue Notiz
              </label>
              <textarea
                id="korrektur-notiz"
                value={notiz}
                onChange={(e) => setNotiz(e.target.value)}
                rows={2}
                maxLength={500}
                className="mt-1 w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
              />
            </div>
          )}

          <div className="rounded-lg border border-ink-border bg-surface-sunken p-3 text-sm">
            <div className="flex flex-wrap items-center gap-2 text-ink">
              <span className="font-medium">Alt:</span>
              <span>
                {feld === 'timestamp'
                  ? formatDateTime(entry.timestamp, 'dd.MM.yyyy HH:mm')
                  : entry.notiz || '—'}
              </span>
              <ArrowRight className="h-4 w-4 text-ink-muted" aria-hidden />
              <span className="font-medium">Neu:</span>
              <span className="font-semibold text-primary-ink">
                {feld === 'timestamp'
                  ? zeitpunkt
                    ? formatDateTime(new Date(zeitpunkt).toISOString(), 'dd.MM.yyyy HH:mm')
                    : '—'
                  : notiz || '—'}
              </span>
            </div>
          </div>

          <div>
            <label htmlFor="korrektur-grund" className="block text-sm font-medium text-ink">
              Begründung <span className="text-red-600">*</span>
            </label>
            <textarea
              id="korrektur-grund"
              value={grund}
              onChange={(e) => setGrund(e.target.value)}
              rows={3}
              maxLength={1000}
              placeholder="z. B. Pause begann tatsächlich um 12:06, Stempel wurde zu spät gedrückt"
              className="mt-1 w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
            <p className="mt-1 text-xs text-ink-muted">
              Mindestens 5 Zeichen — die Begründung wird unveränderlich auditiert.
            </p>
          </div>

          {fehler && (
            <p role="alert" className="rounded border border-red-200 bg-red-50 p-2 text-sm text-red-800">
              {fehler}
            </p>
          )}
        </div>

        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={busy}>
            Abbrechen
          </Button>
          <Button onClick={absenden} isLoading={busy} disabled={!gueltig}>
            Antrag stellen
          </Button>
        </div>
      </div>
    </div>
  );
};
