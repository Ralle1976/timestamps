export const STANDARD_IANA_TIMEZONES: ReadonlyArray<{ value: string; label: string }> = [
  { value: 'Europe/Berlin', label: 'Europe/Berlin (MEZ/MESZ)' },
  { value: 'Europe/Zurich', label: 'Europe/Zurich (Schweiz)' },
  { value: 'Europe/Warsaw', label: 'Europe/Warsaw (Polen)' },
  { value: 'Europe/Athens', label: 'Europe/Athens (Griechenland)' },
  { value: 'Europe/Istanbul', label: 'Europe/Istanbul (Türkei)' },
  { value: 'Asia/Dubai', label: 'Asia/Dubai (VAE · GST)' },
  { value: 'Asia/Makassar', label: 'Asia/Makassar (Bali · WITA)' },
  { value: 'America/New_York', label: 'America/New_York (USA Ost)' },
  { value: 'UTC', label: 'UTC (Weltzeit)' },
];

export function detectDeviceTimezone(): string {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    return tz && tz.trim() ? tz.trim() : 'Europe/Berlin';
  } catch {
    return 'Europe/Berlin';
  }
}

export function formatHhMmInTimezone(
  isoTimestamp: string | null | undefined,
  timeZone: string
): string | null {
  if (!isoTimestamp) return null;
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) return null;
  try {
    return new Intl.DateTimeFormat('de-DE', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZone,
    }).format(parsed);
  } catch {
    return null;
  }
}
