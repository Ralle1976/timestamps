/**
 * Lade- und Speicherlogik fuer ArbzgDriftSettingsCard (#50):
 * haelt pro Teilbereich fest, ob der initial geladene Stand vorliegt, damit
 * fehlgeschlagene GETs niemals beim naechsten Speichern still mit Defaults
 * ueberschrieben werden.
 */
import {
  fetchArbzgZeitzone,
  fetchClockDrift,
  fetchZeitquelle,
  getErrorMessage,
  saveArbzgZeitzone,
  saveClockDrift,
  saveZeitquelle,
} from '../../services';
import type { ZeitquelleModus, ZeitquelleSettings } from '../../types';

export interface ArbzgCardLoadedState {
  arbzgLoaded: boolean;
  arbzgZeitzone: string | null;
  driftLoaded: boolean;
  warnMin: string;
  blockMin: string;
  zeitquelleLoaded: boolean;
  zeitquelleModus: ZeitquelleModus | null;
  zeitserverHosts: string | null;
  generalError: string | null;
  zeitquelleLoadError: string | null;
}

export interface ArbzgCardSaveDeps {
  saveArbzg?: typeof saveArbzgZeitzone;
  saveDrift?: typeof saveClockDrift;
  saveQuelle?: typeof saveZeitquelle;
}

export interface ArbzgCardLoadDeps {
  loadArbzg?: typeof fetchArbzgZeitzone;
  loadDrift?: typeof fetchClockDrift;
  loadQuelle?: typeof fetchZeitquelle;
}

export async function ladeArbzgEinstellungen(
  deps: ArbzgCardLoadDeps = {}
): Promise<ArbzgCardLoadedState> {
  const loadArbzg = deps.loadArbzg ?? fetchArbzgZeitzone;
  const loadDrift = deps.loadDrift ?? fetchClockDrift;
  const loadQuelle = deps.loadQuelle ?? fetchZeitquelle;

  const [tzRes, driftRes, quelleRes] = await Promise.allSettled([
    loadArbzg(),
    loadDrift(),
    loadQuelle(),
  ]);

  const fehlerMeldungen: string[] = [];
  let arbzgLoaded = false;
  let arbzgZeitzone: string | null = null;
  if (tzRes.status === 'fulfilled') {
    arbzgLoaded = true;
    arbzgZeitzone = tzRes.value.arbzg_zeitzone;
  } else {
    fehlerMeldungen.push(`Zeitzone: ${getErrorMessage(tzRes.reason)}`);
  }

  let driftLoaded = false;
  let warnMin = '';
  let blockMin = '';
  if (driftRes.status === 'fulfilled') {
    driftLoaded = true;
    warnMin =
      driftRes.value.clock_drift_warn_sec != null
        ? String(driftRes.value.clock_drift_warn_sec / 60)
        : '';
    blockMin =
      driftRes.value.clock_drift_block_sec != null
        ? String(driftRes.value.clock_drift_block_sec / 60)
        : '';
  } else {
    fehlerMeldungen.push(`Clock-Drift: ${getErrorMessage(driftRes.reason)}`);
  }

  let zeitquelleLoaded = false;
  let zeitquelleModus: ZeitquelleModus | null = null;
  let zeitserverHosts: string | null = null;
  let zeitquelleLoadError: string | null = null;
  if (quelleRes.status === 'fulfilled') {
    zeitquelleLoaded = true;
    zeitquelleModus = quelleRes.value.zeitquelle_modus;
    zeitserverHosts = quelleRes.value.zeitserver_hosts;
  } else {
    zeitquelleLoadError = getErrorMessage(quelleRes.reason);
  }

  return {
    arbzgLoaded,
    arbzgZeitzone,
    driftLoaded,
    warnMin,
    blockMin,
    zeitquelleLoaded,
    zeitquelleModus,
    zeitserverHosts,
    generalError: fehlerMeldungen.length > 0 ? fehlerMeldungen.join(' | ') : null,
    zeitquelleLoadError,
  };
}

export interface ArbzgSaveInput {
  arbzgLoaded: boolean;
  driftLoaded: boolean;
  zeitquelleLoaded: boolean;
  tzInput: string;
  warnMin: string;
  blockMin: string;
  zeitquelleModus: ZeitquelleModus;
  zeitserverHosts: string;
  istGueltigeZeitzone: (name: string) => boolean;
}

export interface ArbzgSaveResult {
  ok: boolean;
  error: string | null;
  toastText: string | null;
  savedZeitquelle: ZeitquelleSettings | null;
}

export async function speichereArbzgEinstellungen(
  input: ArbzgSaveInput,
  deps: ArbzgCardSaveDeps = {}
): Promise<ArbzgSaveResult> {
  const saveArbzg = deps.saveArbzg ?? saveArbzgZeitzone;
  const saveDrift = deps.saveDrift ?? saveClockDrift;
  const saveQuelle = deps.saveQuelle ?? saveZeitquelle;

  const tz = input.tzInput.trim();
  const warn = input.warnMin.trim() ? Number.parseInt(input.warnMin, 10) : null;
  const block = input.blockMin.trim() ? Number.parseInt(input.blockMin, 10) : null;
  const hostsTrimmed = input.zeitserverHosts.trim();

  if (input.arbzgLoaded && !input.istGueltigeZeitzone(tz)) {
    return {
      ok: false,
      error: 'Bitte eine gueltige IANA-Zeitzone angeben, z. B. Europe/Berlin.',
      toastText: null,
      savedZeitquelle: null,
    };
  }
  if (input.driftLoaded) {
    if (warn !== null && (!Number.isInteger(warn) || warn < 1)) {
      return {
        ok: false,
        error: 'Drift-Warnung: Bitte ganze Minuten ab 1 angeben.',
        toastText: null,
        savedZeitquelle: null,
      };
    }
    if (block !== null && (!Number.isInteger(block) || block < 1)) {
      return {
        ok: false,
        error: 'Drift-Block: Bitte ganze Minuten ab 1 angeben.',
        toastText: null,
        savedZeitquelle: null,
      };
    }
    if (warn !== null && block !== null && warn >= block) {
      return {
        ok: false,
        error: 'Die Warn-Stufe muss unterhalb der Block-Stufe liegen.',
        toastText: null,
        savedZeitquelle: null,
      };
    }
  }
  if (input.zeitquelleLoaded && !hostsTrimmed) {
    return {
      ok: false,
      error: 'Bitte mindestens einen öffentlichen NTP-Zeitserver angeben.',
      toastText: null,
      savedZeitquelle: null,
    };
  }

  const schritte: { label: string; run: () => Promise<unknown> }[] = [];
  if (input.arbzgLoaded) {
    schritte.push({ label: 'Zeitzone', run: () => saveArbzg({ arbzg_zeitzone: tz }) });
  }
  if (input.driftLoaded) {
    schritte.push({
      label: 'Clock-Drift',
      run: () =>
        saveDrift({
          clock_drift_warn_sec: warn === null ? null : warn * 60,
          clock_drift_block_sec: block === null ? null : block * 60,
        }),
    });
  }
  let savedZeitquelle: ZeitquelleSettings | null = null;
  if (input.zeitquelleLoaded) {
    schritte.push({
      label: 'Zeitquelle',
      run: async () => {
        savedZeitquelle = await saveQuelle({
          zeitquelle_modus: input.zeitquelleModus,
          zeitserver_hosts: hostsTrimmed,
        });
      },
    });
  }

  if (schritte.length === 0) {
    return { ok: false, error: null, toastText: null, savedZeitquelle: null };
  }

  const results = await Promise.allSettled(schritte.map((s) => s.run()));
  const fehlgeschlagen = results
    .map((res, idx) =>
      res.status === 'rejected'
        ? `${schritte[idx].label}: ${getErrorMessage(res.reason)}`
        : null
    )
    .filter((msg): msg is string => msg !== null);

  if (fehlgeschlagen.length > 0) {
    return {
      ok: false,
      error: `Teilweise nicht gespeichert (${fehlgeschlagen.join('; ')})`,
      toastText: null,
      savedZeitquelle,
    };
  }

  return {
    ok: true,
    error: null,
    toastText: input.zeitquelleLoaded
      ? 'ArbZG-Zeitzone, Clock-Drift-Policy und Zeitquelle gespeichert'
      : 'ArbZG-Zeitzone und Clock-Drift-Policy gespeichert (Zeitquelle unverändert)',
    savedZeitquelle,
  };
}
