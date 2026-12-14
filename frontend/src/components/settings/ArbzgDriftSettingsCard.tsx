/**
 * ArbzgDriftSettingsCard (Wave 6)
 * Mandanten-Regeln fuer die Arbeitszeit-Auswertung: ArbZG-Zeitzone
 * (PUT /settings/arbzg) und Clock-Drift-Policy (PUT /settings/clock-drift).
 * Zeitzone = wo die ArbZG-Tagesgrenzen (SS3/SS4) gezogen werden - wichtig
 * bei Auslandseinsaetzen; Drift-Schwellen in Minuten, leer = Stufe aus.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Clock, AlertCircle } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../common';
import {
  fetchArbzgZeitzone,
  saveArbzgZeitzone,
  fetchClockDrift,
  saveClockDrift,
  getErrorMessage,
} from '../../services';

/** Gangige Zonen fur die Vorschlags-Liste (freier IANA-Text bleibt erlaubt). */
const ZONEN_VORSCHLAEGE = [
  'Europe/Berlin',
  'Europe/London',
  'Europe/Zurich',
  'Europe/Vienna',
  'Europe/Amsterdam',
  'America/New_York',
  'America/Chicago',
  'America/Los_Angeles',
  'Asia/Dubai',
];

/** IANA-Prufung ohne Dependency: Intl kennt die Browser-Zonenbank. */
function istGueltigeZeitzone(name: string): boolean {
  const gekuerzt = name.trim();
  if (!gekuerzt) return false;
  try {
    Intl.DateTimeFormat('de', { timeZone: gekuerzt });
    return true;
  } catch {
    return false;
  }
}

export const ArbzgDriftSettingsCard: React.FC = () => {
  const [tzInput, setTzInput] = useState('');
  const [warnMin, setWarnMin] = useState('');
  const [blockMin, setBlockMin] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const lade = useCallback(async () => {
    setError(null);
    try {
      const [tz, drift] = await Promise.all([fetchArbzgZeitzone(), fetchClockDrift()]);
      setTzInput(tz.arbzg_zeitzone);
      setWarnMin(drift.clock_drift_warn_sec != null ? String(drift.clock_drift_warn_sec / 60) : '');
      setBlockMin(drift.clock_drift_block_sec != null ? String(drift.clock_drift_block_sec / 60) : '');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    void lade();
  }, [lade]);

  const speichern = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const tz = tzInput.trim();
    const warn = warnMin.trim() ? Number.parseInt(warnMin, 10) : null;
    const block = blockMin.trim() ? Number.parseInt(blockMin, 10) : null;

    if (!istGueltigeZeitzone(tz)) {
      setError('Bitte eine gueltige IANA-Zeitzone angeben, z. B. Europe/Berlin.');
      return;
    }
    if (warn !== null && (!Number.isInteger(warn) || warn < 1)) {
      setError('Drift-Warnung: Bitte ganze Minuten ab 1 angeben.');
      return;
    }
    if (block !== null && (!Number.isInteger(block) || block < 1)) {
      setError('Drift-Block: Bitte ganze Minuten ab 1 angeben.');
      return;
    }
    if (warn !== null && block !== null && warn >= block) {
      setError('Die Warn-Stufe muss unterhalb der Block-Stufe liegen.');
      return;
    }

    setIsSaving(true);
    try {
      await Promise.all([
        saveArbzgZeitzone({ arbzg_zeitzone: tz }),
        saveClockDrift({
          clock_drift_warn_sec: warn === null ? null : warn * 60,
          clock_drift_block_sec: block === null ? null : block * 60,
        }),
      ]);
      toast.success('ArbZG-Zeitzone und Clock-Drift-Policy gespeichert');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsSaving(false);
    }
  };

  const inputClass =
    'w-full rounded-lg border border-ink-border px-4 py-2 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200';

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Clock className="h-5 w-5 text-primary-600" />
          <CardTitle>Arbeitszeit-Auswertung (ArbZG-Zeitzone &amp; Uhrabweichung)</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <p className="mb-4 text-sm text-ink-muted">
          Die ArbZG-Zeitzone legt fest, in welcher Zeitzone die Tagesgrenzen fuer die
          Arbeitszeitgesetz-Auswertung gezogen werden (Standard: Europe/Berlin) - relevant bei
          Auslandseinsaetzen mit Zeitverschiebung. Die Uhrabweichungs-Schwellen regeln, wann
          gestempelten Zeiten bei abweichender Geraeteuhr eine Warnung beigelegt wird bzw. der
          Stempel blockiert wird. Leeres Feld = Stufe deaktiviert.
        </p>

        {error && (
          <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{error}</p>
            </div>
          </div>
        )}

        <form onSubmit={(e) => void speichern(e)} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-ink" htmlFor="arbzg-zeitzone">
              Auswertungs-Zeitzone (IANA-Name)
            </label>
            <input
              id="arbzg-zeitzone"
              list="arbzg-zeitzone-vorschlaege"
              className={inputClass}
              value={tzInput}
              onChange={(e) => setTzInput(e.target.value)}
              placeholder="Europe/Berlin"
            />
            <datalist id="arbzg-zeitzone-vorschlaege">
              {ZONEN_VORSCHLAEGE.map((zone) => (
                <option key={zone} value={zone} />
              ))}
            </datalist>
            <p className="mt-1 text-xs text-ink-muted">
              Pro Auftrag ueberschreibbar (Auftragsformular, Feld &quot;ArbZG-Zeitzone&quot;).
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-ink" htmlFor="drift-warn">
                Uhrabweichung: Warnen ab (Minuten)
              </label>
              <input
                id="drift-warn"
                type="number"
                min={1}
                className={inputClass}
                value={warnMin}
                onChange={(e) => setWarnMin(e.target.value)}
                placeholder="2"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-ink" htmlFor="drift-block">
                Uhrabweichung: Blockieren ab (Minuten)
              </label>
              <input
                id="drift-block"
                type="number"
                min={1}
                className={inputClass}
                value={blockMin}
                onChange={(e) => setBlockMin(e.target.value)}
                placeholder="10"
              />
            </div>
          </div>

          <Button type="submit" disabled={isSaving}>
            {isSaving ? 'Speichern...' : 'Speichern'}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
};
