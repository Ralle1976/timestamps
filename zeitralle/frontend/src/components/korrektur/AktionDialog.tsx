/**
 * AktionDialog — ein kleiner Text-Dialog fuer Rueckfrage/Ablehnung/Freigabe.
 * Pflichttexte werden serverseitig nochmals geprueft; hier verhindert die
 * Mindestlaenge nur den offensichtlich leeren Klick.
 */

import React, { useEffect, useState } from 'react';
import { Button } from '../common';

interface AktionDialogProps {
  isOpen: boolean;
  title: string;
  beschreibung: string;
  feldLabel: string;
  platzhalter?: string;
  mindestLaenge?: number;
  pflicht?: boolean;
  bestaetigenLabel: string;
  variant?: 'primary' | 'secondary' | 'success' | 'danger' | 'ghost';
  isLoading?: boolean;
  onConfirm: (text: string) => void;
  onCancel: () => void;
}

export const AktionDialog: React.FC<AktionDialogProps> = ({
  isOpen,
  title,
  beschreibung,
  feldLabel,
  platzhalter,
  mindestLaenge = 5,
  pflicht = true,
  bestaetigenLabel,
  variant = 'primary',
  isLoading = false,
  onConfirm,
  onCancel,
}) => {
  const [text, setText] = useState('');

  useEffect(() => {
    if (isOpen) setText('');
  }, [isOpen]);

  if (!isOpen) return null;

  const gueltig = !pflicht || text.trim().length >= mindestLaenge;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 p-3"
      role="dialog"
      aria-modal="true"
      aria-labelledby="aktion-dialog-title"
    >
      <div className="w-full max-w-md rounded-lg border border-gray-200 bg-white p-5 shadow-md">
        <h2 id="aktion-dialog-title" className="text-lg font-semibold text-gray-900">
          {title}
        </h2>
        <p className="mt-1 text-sm text-gray-600">{beschreibung}</p>
        <label htmlFor="aktion-dialog-text" className="mt-3 block text-sm font-medium text-gray-700">
          {feldLabel} {pflicht && <span className="text-red-600">*</span>}
        </label>
        <textarea
          id="aktion-dialog-text"
          value={text}
          rows={3}
          maxLength={1000}
          placeholder={platzhalter}
          onChange={(e) => setText(e.target.value)}
          className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
        />
        {pflicht && (
          <p className="mt-1 text-xs text-gray-500">
            Mindestens {mindestLaenge} Zeichen (wird auditiert).
          </p>
        )}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={onCancel} disabled={isLoading}>
            Abbrechen
          </Button>
          <Button
            variant={variant}
            onClick={() => gueltig && onConfirm(text.trim())}
            disabled={!gueltig}
            isLoading={isLoading}
          >
            {bestaetigenLabel}
          </Button>
        </div>
      </div>
    </div>
  );
};
