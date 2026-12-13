const ZEIT_DIFF_LABELS: Record<string, string> = {
  start: 'Beginn',
  end: 'Ende',
  break_start: 'Pausenbeginn',
  break_end: 'Pausenende',
  break_min: 'Pause (Min.)',
  pause_min: 'Pause (Min.)',
};

const PREFERRED_ORDER = ['start', 'end', 'break_start', 'break_end', 'break_min', 'pause_min'];

export function formatZeitDiff(obj: Record<string, unknown> | null | undefined): string {
  if (!obj || Object.keys(obj).length === 0) return '—';
  const entries = Object.entries(obj).sort(([a], [b]) => {
    const ia = PREFERRED_ORDER.indexOf(a);
    const ib = PREFERRED_ORDER.indexOf(b);
    if (ia !== -1 && ib !== -1) return ia - ib;
    if (ia !== -1) return -1;
    if (ib !== -1) return 1;
    return a.localeCompare(b);
  });
  return entries
    .map(([k, v]) => `${ZEIT_DIFF_LABELS[k] ?? k}: ${String(v ?? '—')}`)
    .join(' · ');
}
