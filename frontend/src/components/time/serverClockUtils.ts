import type { ServerZeitInfo } from '../../types';

export interface FormattedServerClock {
  weekdayShort: string;
  weekdayLong: string;
  dateShort: string;
  dateLong: string;
  timeHm: string;
  timeHms: string;
  sommerzeit: boolean;
  kuerzel: string;
  jahreszeitKurz: 'Sommerzeit' | 'Winterzeit' | 'Keine Umstellung';
  jahreszeitLabel: string;
  zeitzone: string;
}

function getTimezoneParts(
  now: Date,
  timeZone: string
): { isDst: boolean; hasDst: boolean; abbr: string; utcLabel: string } {
  let offsetMinutes = 60;
  let tzToken = '';
  try {
    const parts = new Intl.DateTimeFormat('en-GB', {
      timeZone,
      timeZoneName: 'shortOffset',
    }).formatToParts(now);
    const offsetRaw = parts.find((p) => p.type === 'timeZoneName')?.value ?? '';
    const match = /^GMT([+-])(\d{1,2})(?::(\d{2}))?$/.exec(offsetRaw);
    if (match) {
      const sign = match[1] === '-' ? -1 : 1;
      offsetMinutes = sign * (Number(match[2]) * 60 + Number(match[3] ?? '0'));
    }
    const shortParts = new Intl.DateTimeFormat('de-DE', {
      timeZone,
      timeZoneName: 'short',
    }).formatToParts(now);
    tzToken = shortParts.find((p) => p.type === 'timeZoneName')?.value ?? '';
  } catch {
    offsetMinutes = -now.getTimezoneOffset();
  }

  let janOffset = offsetMinutes;
  let julOffset = offsetMinutes;
  try {
    const year = now.getUTCFullYear();
    const parseGmt = (d: Date) => {
      const val = new Intl.DateTimeFormat('en-GB', {
        timeZone,
        timeZoneName: 'shortOffset',
      })
        .formatToParts(d)
        .find((p) => p.type === 'timeZoneName')?.value;
      const m = val ? /^GMT([+-])(\d{1,2})(?::(\d{2}))?$/.exec(val) : null;
      if (!m) return offsetMinutes;
      return (m[1] === '-' ? -1 : 1) * (Number(m[2]) * 60 + Number(m[3] ?? '0'));
    };
    janOffset = parseGmt(new Date(Date.UTC(year, 0, 15, 12, 0, 0)));
    julOffset = parseGmt(new Date(Date.UTC(year, 6, 15, 12, 0, 0)));
  } catch {
    // Fallback
  }

  const stdOffset = Math.min(janOffset, julOffset);
  const hasDst = janOffset !== julOffset;
  const isDst = hasDst && offsetMinutes > stdOffset;
  const sign = offsetMinutes >= 0 ? '+' : '-';
  const absMin = Math.abs(offsetMinutes);
  const hrs = Math.floor(absMin / 60);
  const mins = absMin % 60;
  const utcLabel = mins === 0 ? `UTC${sign}${hrs}` : `UTC${sign}${hrs}:${String(mins).padStart(2, '0')}`;
  const abbr =
    timeZone === 'Europe/Berlin' || tzToken === 'CET' || tzToken === 'CEST' || tzToken === 'MEZ' || tzToken === 'MESZ'
      ? isDst
        ? 'MESZ'
        : 'MEZ'
      : tzToken || utcLabel;

  return { isDst, hasDst, abbr, utcLabel };
}

export function computeClockOffsetMs(
  serverUtcIso: string,
  sentAtMs: number,
  receivedAtMs: number
): number | null {
  const parsed = Date.parse(serverUtcIso);
  if (Number.isNaN(parsed)) return null;
  const rttMs = Math.max(0, receivedAtMs - sentAtMs);
  return parsed - (sentAtMs + rttMs / 2);
}

export function formatServerClockParts(
  now: Date,
  timeZone: string = 'Europe/Berlin',
  serverInfo?: Pick<ServerZeitInfo, 'sommerzeit' | 'zeitzonen_kuerzel' | 'jahreszeit_label'> | null
): FormattedServerClock {
  const safeTz = timeZone.trim() || 'Europe/Berlin';
  let weekdayShort = '';
  let weekdayLong = '';
  let dateShort = '';
  let dateLong = '';
  let timeHm = '';
  let timeHms = '';

  try {
    weekdayShort = new Intl.DateTimeFormat('de-DE', { timeZone: safeTz, weekday: 'short' })
      .format(now)
      .replace(/\.$/, '');
    weekdayLong = new Intl.DateTimeFormat('de-DE', { timeZone: safeTz, weekday: 'long' }).format(now);
    dateShort = new Intl.DateTimeFormat('de-DE', {
      timeZone: safeTz,
      day: '2-digit',
      month: '2-digit',
    }).format(now);
    dateLong = new Intl.DateTimeFormat('de-DE', {
      timeZone: safeTz,
      day: '2-digit',
      month: 'long',
      year: 'numeric',
    }).format(now);
    timeHm = new Intl.DateTimeFormat('de-DE', {
      timeZone: safeTz,
      hour: '2-digit',
      minute: '2-digit',
    }).format(now);
    timeHms = new Intl.DateTimeFormat('de-DE', {
      timeZone: safeTz,
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }).format(now);
  } catch {
    weekdayShort = 'Heute';
    weekdayLong = 'Heute';
    dateShort = now.toISOString().slice(5, 10);
    dateLong = now.toISOString().slice(0, 10);
    timeHm = now.toISOString().slice(11, 16);
    timeHms = now.toISOString().slice(11, 19);
  }

  const computed = getTimezoneParts(now, safeTz);
  const sommerzeit = serverInfo?.sommerzeit ?? computed.isDst;
  const kuerzel = serverInfo?.zeitzonen_kuerzel || computed.abbr;
  const hatUmstellung = serverInfo?.jahreszeit_label
    ? !serverInfo.jahreszeit_label.startsWith('Keine Umstellung')
    : computed.hasDst;
  const jahreszeitKurz: FormattedServerClock['jahreszeitKurz'] = !hatUmstellung
    ? 'Keine Umstellung'
    : sommerzeit
      ? 'Sommerzeit'
      : 'Winterzeit';
  const jahreszeitLabel =
    serverInfo?.jahreszeit_label || `${jahreszeitKurz} (${kuerzel}, ${computed.utcLabel})`;

  return {
    weekdayShort,
    weekdayLong,
    dateShort,
    dateLong,
    timeHm,
    timeHms,
    sommerzeit,
    kuerzel,
    jahreszeitKurz,
    jahreszeitLabel,
    zeitzone: safeTz,
  };
}

export type ZeitquelleStatusState = 'ok' | 'fallback' | 'offline';

export interface ZeitquelleStatus {
  state: ZeitquelleStatusState;
  label: string;
}

export function resolveZeitquelleStatus(
  serverInfo: ServerZeitInfo | null
): ZeitquelleStatus {
  if (!serverInfo) {
    return {
      state: 'offline',
      label: 'Geräteuhr (Offline-Fallback)',
    };
  }
  if (serverInfo.zeitquelle_modus === 'ntp_abgleich') {
    if (serverInfo.abgleich_ok && serverInfo.abgleich_quelle) {
      return {
        state: 'ok',
        label: `NTP (${serverInfo.abgleich_quelle}, ${serverInfo.abgleich_drift_ms ?? 0} ms)`,
      };
    }
    return {
      state: 'fallback',
      label: 'Zeitserver nicht erreichbar – Systemuhr wird verwendet',
    };
  }
  return {
    state: 'ok',
    label: 'Server-Systemuhr (OS / NTP)',
  };
}
