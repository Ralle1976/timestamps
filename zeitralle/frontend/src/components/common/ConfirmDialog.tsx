/**
 * ConfirmDialog Component
 * Bestätigungs-Dialog, optional mit Pflicht-Begründung (z.B. Storno von
 * Zeiteinträgen — GoBD verlangt einen nachvollziehbaren Grund).
 */

import React, { useEffect, useState } from 'react';
import { Button } from './Button';

interface ConfirmDialogProps {
  isOpen: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  isLoading?: boolean;
  onConfirm: (reason?: string) => void;
  onCancel: () => void;
  /** Wenn gesetzt: Begründungs-Eingabe erforderlich, onConfirm erhält den Grund. */
  reasonRequired?: boolean;
  reasonLabel?: string;
  reasonPlaceholder?: string;
  minReasonLength?: number;
}

export const ConfirmDialog: React.FC<ConfirmDialogProps> = ({
  isOpen,
  title,
  message,
  confirmLabel = 'Bestätigen',
  cancelLabel = 'Abbrechen',
  isLoading = false,
  onConfirm,
  onCancel,
  reasonRequired = false,
  reasonLabel = 'Begründung',
  reasonPlaceholder = 'Bitte Grund angeben…',
  minReasonLength = 5,
}) => {
  const [reason, setReason] = useState('');

  // Beim Öffnen leeren: bricht der Aufrufer den Dialog ab, ohne
  // onCancel zu rufen (z.B. nach einem fehlgeschlagenen Storno), bleibt
  // der alte Grund im Feld stehen - und kann ungeprüft erneut abgeschickt
  // werden. Der Grund wird auditiert, er darf nicht vorbelegt sein.
  useEffect(() => {
    if (isOpen) setReason('');
  }, [isOpen]);

  if (!isOpen) return null;

  const trimmed = reason.trim();
  const reasonValid = !reasonRequired || trimmed.length >= minReasonLength;

  const handleConfirm = () => {
    if (!reasonValid) return;
    onConfirm(reasonRequired ? trimmed : undefined);
  };

  const handleClose = () => {
    setReason('');
    onCancel();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="mx-4 w-full max-w-md rounded-lg border border-gray-200 bg-white p-6 shadow-md">
        <h2 id="confirm-dialog-title" className="text-lg font-semibold text-gray-900">
          {title}
        </h2>
        <p className="mt-2 text-sm text-gray-600">{message}</p>

        {reasonRequired && (
          <div className="mt-4">
            <label htmlFor="confirm-reason" className="block text-sm font-medium text-gray-700">
              {reasonLabel} <span className="text-red-500">*</span>
            </label>
            <textarea
              id="confirm-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={reasonPlaceholder}
              rows={2}
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
            <p className="mt-1 text-xs text-gray-500">
              Mindestens {minReasonLength} Zeichen (wird auditiert).
            </p>
          </div>
        )}

        <div className="mt-6 flex justify-end gap-2">
          <Button variant="ghost" onClick={handleClose} disabled={isLoading}>
            {cancelLabel}
          </Button>
          <Button
            variant="danger"
            onClick={handleConfirm}
            isLoading={isLoading}
            disabled={!reasonValid}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
};
