/**
 * AntragStornoBox Component
 * Pflichtbegründungs-Formular für das Stornieren / Aufheben eines genehmigten Antrags (GoBD).
 */

import React from 'react';
import { Ban } from 'lucide-react';
import { Button } from '../common';

interface AntragStornoBoxProps {
  antragId: string;
  grund: string;
  isProcessing: boolean;
  onChangeGrund: (value: string) => void;
  onConfirm: () => void;
  onCancel: () => void;
  confirmLabel?: string;
  title?: string;
}

export const AntragStornoBox: React.FC<AntragStornoBoxProps> = ({
  antragId,
  grund,
  isProcessing,
  onChangeGrund,
  onConfirm,
  onCancel,
  confirmLabel = 'Endgültig stornieren',
  title = 'Stornierungsbegründung (Pflicht, mind. 5 Zeichen)',
}) => {
  const trimmedLen = grund.trim().length;
  const inputId = `stornogrund-${antragId}`;

  return (
    <div
      data-testid={`antrag-storno-box-${antragId}`}
      className="mt-3 space-y-2 rounded-lg border border-danger-600/30 bg-surface-canvas p-3"
    >
      <label htmlFor={inputId} className="block text-sm font-medium text-ink">
        {title}
      </label>
      <textarea
        id={inputId}
        data-testid={`antrag-storno-grund-${antragId}`}
        value={grund}
        onChange={(e) => onChangeGrund(e.target.value)}
        minLength={5}
        maxLength={500}
        rows={2}
        placeholder="z. B. Urlaub verschoben, betrieblicher Bedarf oder Fehlbuchung"
        className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
      />
      {trimmedLen > 0 && trimmedLen < 5 && (
        <p className="text-xs text-danger-600">Bitte mindestens 5 Zeichen Begründung eingeben.</p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="danger"
          size="sm"
          data-testid={`antrag-storno-confirm-${antragId}`}
          isLoading={isProcessing}
          disabled={trimmedLen < 5}
          onClick={onConfirm}
        >
          <Ban className="me-1.5 h-4 w-4" aria-hidden="true" />
          {confirmLabel}
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
          Abbrechen
        </Button>
      </div>
    </div>
  );
};
