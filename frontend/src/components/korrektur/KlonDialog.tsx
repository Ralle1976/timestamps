/**
 * KlonDialog — GoBD-konformes Kopieren eines Eintrags auf einen Kollegen
 * oder einen anderen Tag. Zeigt Pflicht-Vorschau mit Konflikten; blockierende
 * Konflikte verhindern das Schreiben (Server antwortet zusaetzlich mit 409).
 */

import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Copy, Info } from 'lucide-react';
import { Button } from '../common';
import { formatDateTime } from '../../utils';
import { toIsoDate } from '../../utils/kalender';
import {
  getKlonVorschau,
  getMitarbeiterOptionen,
  getErrorMessage,
  kloneZeiteintrag,
  type MitarbeiterOption,
} from '../../services';
import toast from 'react-hot-toast';
import { TimezoneBadge } from '../time/TimezoneBadge';
import type { KlonVorschau, ZeitEntry } from '../../types';

interface KlonDialogProps {
  entry: ZeitEntry;
  isOpen: boolean;
  onClose: () => void;
  onCloned?: () => void;
}

export const KlonDialog: React.FC<KlonDialogProps> = ({
  entry,
  isOpen,
  onClose,
  onCloned,
}) => {
  const [mitarbeiter, setMitarbeiter] = useState<MitarbeiterOption[]>([]);
  const [zielUserId, setZielUserId] = useState('');
  const [datum, setDatum] = useState(toIsoDate(new Date()));
  const [grund, setGrund] = useState('');
  const [vorschau, setVorschau] = useState<KlonVorschau | null>(null);
  const [busy, setBusy] = useState(false);
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setZielUserId('');
    setDatum(toIsoDate(new Date()));
    setGrund('');
    setVorschau(null);
    setFehler(null);
    setLaedt(true);
    getMitarbeiterOptionen()
      .then(setMitarbeiter)
      .catch((error) => setFehler(getErrorMessage(error)))
      .finally(() => setLaedt(false));
  }, [isOpen]);

  if (!isOpen) return null;

  const grundOk = grund.trim().length >= 10;

  const vorschauLaden = async () => {
    if (!grundOk) return;
    setBusy(true);
    setFehler(null);
    try {
      const ergebnis = await getKlonVorschau(entry.id, {
        ziel_user_id: zielUserId || undefined,
        ziel_datum: datum,
        grund: grund.trim(),
      });
      setVorschau(ergebnis);
    } catch (error) {
      setFehler(getErrorMessage(error));
      setVorschau(null);
    } finally {
      setBusy(false);
    }
  };

  const klonen = async () => {
    if (!vorschau || vorschau.blockiert) return;
    setBusy(true);
    setFehler(null);
    try {
      await kloneZeiteintrag(entry.id, {
        ziel_user_id: zielUserId || undefined,
        ziel_datum: datum,
        grund: grund.trim(),
      });
      toast.success('Eintrag geklont — Herkunft und Grund sind auditiert');
      onCloned?.();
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
      aria-labelledby="klon-dialog-title"
    >
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg border border-ink-border bg-surface p-5 shadow-md">
        <h2
          id="klon-dialog-title"
          className="flex items-center gap-2 text-lg font-semibold text-ink"
        >
          <Copy className="h-5 w-5 text-primary-ink" aria-hidden />
          Eintrag klonen
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Quelle: {entry.typ} vom {formatDateTime(entry.timestamp, 'dd.MM.yyyy HH:mm')}. Der Klon
          ist ein neuer Eintrag mit Herkunft „geklont“; das Original bleibt unverändert.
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
            <label htmlFor="klon-ziel" className="block text-sm font-medium text-ink">
              Ziel-Mitarbeiter
            </label>
            <select
              id="klon-ziel"
              value={zielUserId}
              disabled={laedt}
              onChange={(e) => {
                setZielUserId(e.target.value);
                setVorschau(null);
              }}
              className="mt-1 min-h-[44px] w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            >
              <option value="">— Ich selbst —</option>
              {mitarbeiter.map((person) => (
                <option key={person.id} value={person.id}>
                  {person.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="klon-datum" className="block text-sm font-medium text-ink">
              Zieldatum
            </label>
            <input
              id="klon-datum"
              type="date"
              value={datum}
              max={toIsoDate(new Date())}
              onChange={(e) => {
                setDatum(e.target.value);
                setVorschau(null);
              }}
              className="mt-1 min-h-[44px] w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
          </div>

          <div>
            <label htmlFor="klon-grund" className="block text-sm font-medium text-ink">
              Grund <span className="text-red-600">*</span>
            </label>
            <textarea
              id="klon-grund"
              value={grund}
              rows={2}
              maxLength={1000}
              onChange={(e) => {
                setGrund(e.target.value);
                setVorschau(null);
              }}
              placeholder="z. B. Kollege hat am Zieldatum am selben Auftrag gearbeitet, Stempel fehlt"
              className="mt-1 w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
            <p className="mt-1 text-xs text-ink-muted">
              Mindestens 10 Zeichen — der Grund wird am Klon und im Audit-Log gespeichert.
            </p>
          </div>

          {vorschau && (
            <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
              <p className="text-sm font-medium text-ink">
                Ziel: {vorschau.ziel_user_name ?? 'Ich selbst'} am {vorschau.ziel_datum},{' '}
                {formatDateTime(vorschau.neuer_timestamp, 'HH:mm')} Uhr
              </p>
              {vorschau.konflikte.length === 0 ? (
                <p className="mt-2 flex items-center gap-1.5 text-sm text-green-800">
                  <CheckCircle2 className="h-4 w-4" aria-hidden />
                  Keine Konflikte gefunden.
                </p>
              ) : (
                <ul className="mt-2 space-y-1.5">
                  {vorschau.konflikte.map((konflikt) => (
                    <li
                      key={`${konflikt.code}-${konflikt.text}`}
                      className={
                        konflikt.schwere === 'blockierend'
                          ? 'flex items-start gap-1.5 text-sm text-red-800'
                          : 'flex items-start gap-1.5 text-sm text-amber-900'
                      }
                    >
                      {konflikt.schwere === 'blockierend' ? (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                      ) : (
                        <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                      )}
                      <span>
                        <span className="font-medium">
                          {konflikt.schwere === 'blockierend' ? 'Blockierend' : 'Hinweis'}:
                        </span>{' '}
                        {konflikt.text}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {fehler && (
            <p role="alert" className="rounded border border-red-200 bg-red-50 p-2 text-sm text-red-800">
              {fehler}
            </p>
          )}
        </div>

        <div className="mt-5 flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={busy}>
            Abbrechen
          </Button>
          <Button
            variant="secondary"
            onClick={vorschauLaden}
            disabled={!grundOk || busy}
            isLoading={busy && !vorschau}
          >
            Vorschau prüfen
          </Button>
          <Button onClick={klonen} disabled={!vorschau || vorschau.blockiert || busy} isLoading={busy && Boolean(vorschau)}>
            Klonen
          </Button>
        </div>
      </div>
    </div>
  );
};
