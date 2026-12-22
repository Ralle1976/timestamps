/**
 * KioskTerminal (MS 13)
 * Der Zustand nach der Anmeldung: offene Schicht, laufende Pause und die
 * erlaubten naechsten Schritte als grosse Tasten. Ein Auftrag kann dem
 * naechsten Stempel zugeordnet werden. Nach einem Stempel zeigt das Terminal
 * die Bestaetigung; die Seite setzt nach fuenf Sekunden zurueck.
 */
import React from 'react';
import { CheckCircle2, Coffee, LogOut, PlayCircle, Square } from 'lucide-react';
import { Button, EmployeeAvatar } from '../common';
import { cn, formatDateTime, formatTime } from '../../utils';
import type { KioskAuftrag, KioskNaechsterSchritt, KioskStatus } from '../../types';

const SCHRITT_TEXT: Record<KioskNaechsterSchritt, string> = {
  kommen: 'Kommen',
  gehen: 'Gehen',
  pause_start: 'Pause beginnen',
  pause_ende: 'Pause beenden',
};

const SCHRITT_ICON: Record<KioskNaechsterSchritt, React.ReactNode> = {
  kommen: <PlayCircle className="h-7 w-7" />,
  gehen: <Square className="h-6 w-6" />,
  pause_start: <Coffee className="h-7 w-7" />,
  pause_ende: <PlayCircle className="h-7 w-7" />,
};

const SCHRITT_KLASSE: Record<KioskNaechsterSchritt, string> = {
  kommen: 'bg-green-700 text-white hover:bg-green-800',
  gehen: 'bg-primary-700 text-primary-contrast hover:bg-primary-700',
  pause_start: 'bg-amber-700 text-white hover:bg-amber-800',
  pause_ende: 'bg-amber-700 text-white hover:bg-amber-800',
};

interface Props {
  status: KioskStatus;
  kioskToken?: string | null;
  auftraege: KioskAuftrag[];
  auftragId: string;
  busy: boolean;
  erfolg: string | null;
  warnungen: string[];
  onAuftrag: (id: string) => void;
  onStempeln: (typ: KioskNaechsterSchritt) => void;
  onAbmelden: () => void;
}

export const KioskTerminal: React.FC<Props> = ({
  status,
  kioskToken,
  auftraege,
  auftragId,
  busy,
  erfolg,
  warnungen,
  onAuftrag,
  onStempeln,
  onAbmelden,
}) => (
  <div className="mx-auto w-full max-w-xl space-y-5">
    <div className="flex items-start justify-between gap-4">
      <div className="flex items-center gap-3.5">
        <EmployeeAvatar
          mitarbeiterId={status.mitarbeiter.id}
          name={`${status.mitarbeiter.vorname} ${status.mitarbeiter.nachname}`}
          hatFoto={Boolean(status.mitarbeiter.hat_foto)}
          kioskToken={kioskToken}
          size="lg"
        />
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">
            {status.mitarbeiter.vorname} {status.mitarbeiter.nachname}
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            {status.offene_schicht
              ? `Schicht seit ${formatDateTime(status.offene_schicht.kommen_am)}`
              : 'Keine offene Schicht'}
            {status.laufende_pause && ` · Pause seit ${formatTime(status.laufende_pause.seit)}`}
          </p>
        </div>
      </div>
      <Button variant="ghost" size="sm" onClick={onAbmelden}>
        <LogOut className="me-2 h-4 w-4" />
        Abmelden
      </Button>
    </div>

    {erfolg && (
      <div
        role="status"
        className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm font-medium text-green-800"
      >
        <CheckCircle2 className="h-5 w-5" />
        {erfolg}
      </div>
    )}

    {warnungen.map((warnung) => (
      <div
        key={warnung}
        role="alert"
        className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"
      >
        {warnung}
      </div>
    ))}

    {auftraege.length > 0 && (
      <label className="block text-sm">
        <span className="font-medium text-ink">Auftrag für den nächsten Stempel</span>
        <select
          value={auftragId}
          onChange={(event) => onAuftrag(event.target.value)}
          disabled={busy}
          className="mt-1 w-full rounded-md border border-ink-border px-3 py-3 text-base"
        >
          <option value="">ohne Auftrag</option>
          {auftraege.map((auftrag) => (
            <option key={auftrag.id} value={auftrag.id}>
              {auftrag.nummer ? `${auftrag.nummer} · ` : ''}
              {auftrag.name}
            </option>
          ))}
        </select>
      </label>
    )}

    <div className="grid gap-3 sm:grid-cols-2">
      {status.erlaubte_schritte.map((schritt) => (
        <button
          key={schritt}
          type="button"
          disabled={busy}
          onClick={() => onStempeln(schritt)}
          className={cn(
            'flex min-h-[96px] items-center justify-center gap-3 rounded-lg px-4 text-lg font-semibold transition-colors disabled:opacity-50',
            SCHRITT_KLASSE[schritt],
          )}
        >
          {SCHRITT_ICON[schritt]}
          {SCHRITT_TEXT[schritt]}
        </button>
      ))}
    </div>

    {status.letzter_stempel && (
      <p className="text-center text-xs text-ink-muted">
        Letzter Stempel: {status.letzter_stempel.typ} am{' '}
        {formatDateTime(status.letzter_stempel.timestamp)}
        {status.letzter_stempel.auftrag_name && ` · ${status.letzter_stempel.auftrag_name}`}
      </p>
    )}
  </div>
);
