/**
 * ArbzgDriftSettingsCard (Wave 6)
 * Mandanten-Regeln fuer die Arbeitszeit-Auswertung: ArbZG-Zeitzone
 * (PUT /settings/arbzg) und Clock-Drift-Policy (PUT /settings/clock-drift).
 * Zeitzone = wo die ArbZG-Tagesgrenzen (SS3/SS4) gezogen werden - wichtig
 * bei Auslandseinsaetzen; Drift-Schwellen in Minuten, leer = Stufe aus.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Clock, AlertCircle, CheckCircle2, RefreshCw } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../common';
import {
  testZeitquelle,
  getErrorMessage,
} from '../../services';
import type { ZeitquelleModus, ZeitquelleTestResponse } from '../../types';
import { ladeArbzgEinstellungen, speichereArbzgEinstellungen } from './arbzgSettingsLogic';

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
  const [zeitquelleModus, setZeitquelleModus] = useState<ZeitquelleModus>('system_ntp');
  const [zeitserverHosts, setZeitserverHosts] = useState(
    'ptbtime1.ptb.de, ptbtime2.ptb.de, de.pool.ntp.org'
  );
  const [isLoading, setIsLoading] = useState(true);
  const [arbzgLoaded, setArbzgLoaded] = useState(false);
  const [driftLoaded, setDriftLoaded] = useState(false);
  const [zeitquelleLoaded, setZeitquelleLoaded] = useState(false);
  const [zeitquelleLoadError, setZeitquelleLoadError] = useState<string | null>(null);
  const [isTestingNtp, setIsTestingNtp] = useState(false);
  const [ntpTestResult, setNtpTestResult] = useState<ZeitquelleTestResponse | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const lade = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    setZeitquelleLoadError(null);
    try {
      const stand = await ladeArbzgEinstellungen();
      setArbzgLoaded(stand.arbzgLoaded);
      if (stand.arbzgZeitzone !== null) setTzInput(stand.arbzgZeitzone);
      setDriftLoaded(stand.driftLoaded);
      if (stand.driftLoaded) {
        setWarnMin(stand.warnMin);
        setBlockMin(stand.blockMin);
      }
      setZeitquelleLoaded(stand.zeitquelleLoaded);
      if (stand.zeitquelleModus !== null) setZeitquelleModus(stand.zeitquelleModus);
      if (stand.zeitserverHosts !== null) setZeitserverHosts(stand.zeitserverHosts);
      if (stand.generalError) setError(stand.generalError);
      if (stand.zeitquelleLoadError) setZeitquelleLoadError(stand.zeitquelleLoadError);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void lade();
  }, [lade]);

  const speichern = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isLoading || (!arbzgLoaded && !driftLoaded && !zeitquelleLoaded)) return;
    setError(null);
    setIsSaving(true);
    try {
      const res = await speichereArbzgEinstellungen({
        arbzgLoaded,
        driftLoaded,
        zeitquelleLoaded,
        tzInput,
        warnMin,
        blockMin,
        zeitquelleModus,
        zeitserverHosts,
        istGueltigeZeitzone,
      });
      if (res.savedZeitquelle) {
        setZeitquelleModus(res.savedZeitquelle.zeitquelle_modus);
        setZeitserverHosts(res.savedZeitquelle.zeitserver_hosts);
      }
      if (!res.ok) {
        if (res.error) setError(res.error);
        return;
      }
      if (res.toastText) toast.success(res.toastText);
      // Sonst zeigt die ServerLiveClock im Header den alten Stand bis zum naechsten 300-s-Poll
      window.dispatchEvent(new CustomEvent('timestamps:serverzeit-changed'));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsSaving(false);
    }
  };

  const pruefeZeitserver = async () => {
    setIsTestingNtp(true);
    setError(null);
    try {
      const erg = await testZeitquelle(zeitserverHosts.trim());
      setNtpTestResult(erg);
      if (erg.erreichbar) {
        toast.success(
          `Zeitserver erreichbar (${erg.abgleich_quelle}, Abweichung ${erg.drift_ms ?? 0} ms)`
        );
      } else {
        toast.error(erg.fehler || 'Kein Zeitserver erreichbar');
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsTestingNtp(false);
    }
  };

  const inputClass =
    'w-full rounded-lg border border-ink-border px-4 py-2 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200';

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Clock className="h-5 w-5 text-primary-ink" />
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
              disabled={isLoading || isSaving || !arbzgLoaded}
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
                disabled={isLoading || isSaving || !driftLoaded}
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
                disabled={isLoading || isSaving || !driftLoaded}
                value={blockMin}
                onChange={(e) => setBlockMin(e.target.value)}
                placeholder="10"
              />
            </div>
          </div>

          <div className="space-y-3 rounded-lg border border-ink-border bg-surface-sunken/60 p-4">
            <div>
              <h3 className="text-sm font-semibold text-ink">
                Zeitquelle &amp; öffentlicher Zeitserver-Abgleich (NTP / Sommer- &amp; Winterzeit)
              </h3>
              <p className="mt-0.5 text-xs text-ink-muted">
                Die Sommer-/Winterzeit-Umschaltung (MEZ/MESZ) erfolgt automatisch über die
                gewählte IANA-Zeitzone. Optional gleicht das Backend die Systemzeit zusätzlich mit
                öffentlichen NTP-Zeitservern (z. B. PTB Braunschweig) ab.
              </p>
            </div>

            {zeitquelleLoadError && (
              <div
                role="alert"
                data-testid="zeitquelle-load-error"
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-warning-600/40 bg-warning-50 px-3 py-2 text-xs text-ink"
              >
                <div className="flex items-start gap-2">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" />
                  <p>
                    Zeitquelle konnte nicht geladen werden ({zeitquelleLoadError}). Die gespeicherte
                    Zeitquelle bleibt beim Speichern unverändert und ist zum Schutz vor Überschreiben
                    gesperrt.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void lade()}
                  disabled={isLoading}
                  className="rounded border border-ink-border bg-surface px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-sunken disabled:opacity-50"
                >
                  Erneut laden
                </button>
              </div>
            )}

            <div>
              <label className="mb-1 block text-sm font-medium text-ink" htmlFor="zeitquelle-modus">
                Zeitquelle
              </label>
              <select
                id="zeitquelle-modus"
                className={inputClass}
                disabled={isLoading || isSaving || !zeitquelleLoaded}
                value={zeitquelleModus}
                onChange={(e) => setZeitquelleModus(e.target.value as ZeitquelleModus)}
              >
                <option value="system_ntp">Server-Systemuhr (OS / NTP, Standard)</option>
                <option value="ntp_abgleich">
                  Öffentlicher Zeitserver-Abgleich (PTB / NTP-Pool prüfen)
                </option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-ink" htmlFor="zeitserver-hosts">
                Öffentliche NTP-Zeitserver (kommagetrennte Hostnamen)
              </label>
              <input
                id="zeitserver-hosts"
                type="text"
                className={inputClass}
                disabled={isLoading || isSaving || !zeitquelleLoaded}
                value={zeitserverHosts}
                onChange={(e) => setZeitserverHosts(e.target.value)}
                placeholder="ptbtime1.ptb.de, ptbtime2.ptb.de, de.pool.ntp.org"
              />
              <div className="mt-2 flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={isLoading || isSaving || !zeitquelleLoaded}
                  onClick={() =>
                    setZeitserverHosts('ptbtime1.ptb.de, ptbtime2.ptb.de, de.pool.ntp.org')
                  }
                  className="rounded border border-ink-border bg-surface px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-sunken disabled:opacity-50"
                >
                  PTB Braunschweig + DE-Pool
                </button>
                <button
                  type="button"
                  disabled={isLoading || isSaving || !zeitquelleLoaded}
                  onClick={() => setZeitserverHosts('time.cloudflare.com, pool.ntp.org')}
                  className="rounded border border-ink-border bg-surface px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-sunken disabled:opacity-50"
                >
                  Cloudflare + NTP-Pool
                </button>
                <button
                  type="button"
                  onClick={() => void pruefeZeitserver()}
                  disabled={isLoading || isTestingNtp || !zeitquelleLoaded}
                  data-testid="zeitquelle-test-btn"
                  className="inline-flex items-center gap-1.5 rounded border border-primary-600/40 bg-primary-50 px-2.5 py-1 text-xs font-semibold text-primary-ink hover:bg-primary-100 disabled:opacity-50"
                >
                  <RefreshCw className={isTestingNtp ? 'h-3.5 w-3.5 animate-spin' : 'h-3.5 w-3.5'} aria-hidden="true" />
                  <span>{isTestingNtp ? 'Prüfe…' : 'Zeitserver jetzt prüfen'}</span>
                </button>
              </div>
            </div>

            {ntpTestResult && (
              <div
                data-testid="zeitquelle-test-result"
                className={
                  ntpTestResult.erreichbar
                    ? 'flex items-start gap-2 rounded border border-success-600/30 bg-success-50 px-3 py-2 text-xs text-ink'
                    : 'flex items-start gap-2 rounded border border-warning-600/40 bg-warning-50 px-3 py-2 text-xs text-ink'
                }
              >
                {ntpTestResult.erreichbar ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success-600" />
                ) : (
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" />
                )}
                <div>
                  {ntpTestResult.erreichbar ? (
                    <p>
                      Synchron mit <strong>{ntpTestResult.abgleich_quelle}</strong> (Abweichung:{' '}
                      <strong>{ntpTestResult.drift_ms ?? 0} ms</strong>)
                    </p>
                  ) : (
                    <p>Abgleich fehlgeschlagen: {ntpTestResult.fehler}</p>
                  )}
                </div>
              </div>
            )}
          </div>

          <Button
            type="submit"
            disabled={isLoading || isSaving || (!arbzgLoaded && !driftLoaded && !zeitquelleLoaded)}
          >
            {isLoading ? 'Lade…' : isSaving ? 'Speichern...' : 'Speichern'}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
};
