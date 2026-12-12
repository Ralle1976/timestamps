/**
 * BalkenDiagramm
 * Gruppierte Ist/Soll-Balken als reines SVG (keine Chart-Bibliothek).
 */

import React from 'react';
import { buildBarGeometry, formatStunden, kurzLabel } from '../../utils/analytics';
import type { AnalyticsSerienPunkt } from '../../types/analytics';

interface BalkenDiagrammProps {
  serie: AnalyticsSerienPunkt[];
  ariaLabel?: string;
}

const BREITE = 640;
const HOEHE = 220;
const Y_ACHSE_BREITE = 46;

export const BalkenDiagramm: React.FC<BalkenDiagrammProps> = ({
  serie,
  ariaLabel = 'Ist- und Soll-Stunden im Zeitverlauf',
}) => {
  const punkte = serie.map((p) => ({
    label: p.label,
    ist_stunden: p.ist_stunden,
    soll_stunden: p.soll_stunden,
  }));
  const { bars, baseline, max } = buildBarGeometry(punkte, {
    width: BREITE,
    height: HOEHE,
  });
  const labels = Array.from(new Set(bars.map((b) => b.label)));
  const labelX = new Map<string, number>();
  bars.forEach((b) => {
    if (!labelX.has(b.label)) labelX.set(b.label, b.centerX);
  });

  return (
    <div className="w-full">
      <div className="mb-3 flex flex-wrap items-center gap-4 text-xs text-gray-600">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm bg-gray-300" aria-hidden="true" />
          Soll
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm bg-blue-600" aria-hidden="true" />
          Ist
        </span>
        <span className="ml-auto text-gray-400">Maximum: {formatStunden(max)}</span>
      </div>

      <svg
        role="img"
        aria-label={ariaLabel}
        viewBox={`-${Y_ACHSE_BREITE} 0 ${BREITE + Y_ACHSE_BREITE} ${HOEHE}`}
        className="h-auto w-full"
        preserveAspectRatio="xMidYMid meet"
      >
        <title>{ariaLabel}</title>
        {[0.25, 0.5, 0.75, 1].map((anteil) => {
          const y = baseline - (baseline - 12) * anteil;
          return (
            <g key={anteil}>
              <line
                x1={0}
                x2={BREITE}
                y1={y}
                y2={y}
                stroke="#e5e7eb"
                strokeWidth={1}
                strokeDasharray={anteil < 1 ? '3 3' : undefined}
              />
              {(anteil === 0.5 || anteil === 1) && (
                <text
                  x={-8}
                  y={y + 4}
                  textAnchor="end"
                  fontSize={11}
                  fill="#6b7280"
                >
                  {Math.round(max * anteil)} Std
                </text>
              )}
            </g>
          );
        })}
        <line
          x1={0}
          x2={BREITE}
          y1={baseline}
          y2={baseline}
          stroke="#9ca3af"
          strokeWidth={1}
        />

        {bars.map((balken, index) => (
          <rect
            key={`${balken.label}-${balken.art}-${index}`}
            x={balken.x}
            y={balken.y}
            width={balken.width}
            height={balken.height}
            rx={2}
            fill={balken.art === 'ist' ? '#2563eb' : '#d1d5db'}
          >
            <title>
              {`${balken.label} ${balken.art === 'ist' ? 'Ist' : 'Soll'}: ${formatStunden(balken.value)}`}
            </title>
          </rect>
        ))}

        {labels.map((label) => (
          <text
            key={label}
            x={labelX.get(label)}
            y={HOEHE - 10}
            textAnchor="middle"
            fontSize={13}
            fill="#4b5563"
          >
            {kurzLabel(label)}
          </text>
        ))}
      </svg>

      {serie.length === 0 && (
        <p className="py-8 text-center text-sm text-gray-500">
          Keine Verlaufsdaten im gewählten Zeitraum.
        </p>
      )}
    </div>
  );
};
