/**
 * 2D-Zwilling der Konflikt-Inbox (S-VR-Planer): dieselbe Reihenfolge wie die In-World-Liste;
 * ein Eintrag öffnet die Konfliktzelle in der Schichtplanwand.
 */
import React from 'react';
import type { Slot } from '../../services/planungstafelService';
import { EmptyState } from '../common';
import { cn } from '../../utils/cn';
import { inboxListe } from './vrBoardAuswahl';
import { tagLabel, wocheLabel } from './vrKalender';
import { useVrRaum } from './vrRaumKontext';
import { SLOT_LABEL } from './vrWallLayout';

export const VrInboxListe: React.FC = () => {
  const { stand, raum } = useVrRaum();
  const woche = wocheLabel(stand.von, stand.bis);

  if (stand.boardFehler) {
    return (
      <p role="alert" className="rounded-lg border border-danger-600 bg-danger-50 px-3 py-2 text-xs text-ink">
        Fehler beim Laden der Konflikte: {stand.boardFehler}
      </p>
    );
  }
  if (!stand.board) {
    return (
      <p role="status" className="px-1 py-2 text-xs text-ink-muted">
        Lade Konflikte …
      </p>
    );
  }
  const liste = inboxListe(stand.board);
  if (liste.length === 0) {
    return <EmptyState title="Keine Konflikte" description={`In der Woche ${woche} meldet die Planungstafel keine Konflikte.`} />;
  }
  const hart = liste.filter((e) => e.konflikt.hart !== false).length;

  return (
    <div className="rounded-lg border border-ink-border bg-surface" data-testid="vr-inbox-liste">
      <div className="border-b border-ink-border px-3 py-2 text-xs text-ink">
        <span className="font-bold">Konflikt-Inbox (D1)</span>
        <span className="ms-2 text-ink-muted">
          {liste.length} {liste.length === 1 ? 'Konflikt' : 'Konflikte'} · {hart} hart · {woche}
        </span>
      </div>
      <ol className="divide-y divide-ink-border">
        {liste.map(({ zeile, konflikt }, index) => {
          const schwer = konflikt.hart !== false;
          const schicht = SLOT_LABEL[konflikt.slot as Slot] ?? konflikt.slot;
          const label = `${schwer ? 'Konflikt' : 'Hinweis'}: ${zeile.name}, ${tagLabel(konflikt.datum)}, ${schicht} — ${konflikt.text}`;
          return (
            <li key={`${zeile.zeile_id}-${konflikt.datum}-${konflikt.slot}`}>
              <button
                type="button"
                title={label}
                aria-label={label}
                disabled={stand.busy || !!stand.umlegen}
                onClick={() => raum.inboxEintragWaehlen(index)}
                className="flex min-h-[44px] w-full flex-wrap items-center gap-x-3 gap-y-0.5 px-3 py-2 text-left text-xs transition-colors hover:bg-primary-50/40"
              >
                <span aria-hidden="true" className={cn('w-4 shrink-0 text-sm font-bold leading-none', schwer ? 'text-danger-600' : 'text-warning-600')}>
                  {schwer ? '▲' : '◆'}
                </span>
                <span className="font-semibold text-ink">{zeile.name}</span>
                <span className="text-ink-muted">
                  {tagLabel(konflikt.datum)} · {schicht}
                </span>
                <span className="basis-full text-ink sm:basis-auto sm:flex-1">{konflikt.text}</span>
              </button>
            </li>
          );
        })}
      </ol>
      <p className="border-t border-ink-border px-3 py-2 text-[11px] text-ink-muted">Eintrag antippen: öffnet die Zelle in der Schichtplanwand.</p>
    </div>
  );
};
