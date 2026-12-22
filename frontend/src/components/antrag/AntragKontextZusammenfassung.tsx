/**
 * Fakten eines Antrags (Status, Umfang, Resturlaub, Team-Kollisionen) als
 * Zusammenfassung im Genehmigungs-Dialog.
 */

import React from 'react';
import type { AntragPruefKontext, AntragResponse } from '../../types';
import { formatAntragTage, formatStunden } from './antragLabels';
import { resturlaubText } from './antragPruefKontext';

interface AntragKontextZusammenfassungProps {
  kontext: AntragPruefKontext | null;
  antrag: AntragResponse;
  statusLabel: string;
}

// Label links, Wert rechts: bleibt in jeder Breite ohne Umbruch lesbar, auch bei
// langen Statuswerten wie „Ausgeschieden zum 30.06.2026".
const ZUSAMMENFASSUNGSZEILE = 'flex items-baseline justify-between gap-3';

export const AntragKontextZusammenfassung: React.FC<AntragKontextZusammenfassungProps> = ({
  kontext,
  antrag,
  statusLabel,
}) => (
  <dl className="grid gap-2 rounded-md border border-ink-border bg-surface-canvas p-2.5">
    <div className={ZUSAMMENFASSUNGSZEILE}>
      <dt className="text-ink-muted">Status</dt>
      <dd className="font-semibold text-ink">{statusLabel}</dd>
    </div>
    <div className={ZUSAMMENFASSUNGSZEILE}>
      <dt className="text-ink-muted">Umfang</dt>
      <dd className="font-semibold tabular-nums text-ink">
        {kontext
          ? `${formatAntragTage(kontext.beantragte_arbeitstage)} · ${formatStunden(kontext.geschaetzte_stunden)}`
          : 'nicht geladen'}
      </dd>
    </div>
    <div className={ZUSAMMENFASSUNGSZEILE}>
      <dt className="text-ink-muted">Resturlaub</dt>
      <dd className="font-semibold tabular-nums text-ink">{resturlaubText(kontext, antrag.typ)}</dd>
    </div>
    <div className={ZUSAMMENFASSUNGSZEILE}>
      <dt className="text-ink-muted">Team-Kollisionen</dt>
      <dd className="font-semibold tabular-nums text-ink">
        {kontext ? `${kontext.kollisionen.length} im Zeitraum` : 'nicht geladen'}
      </dd>
    </div>
  </dl>
);
