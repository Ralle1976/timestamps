/**
 * ConfirmDialog Component
 * Bestätigungs-Dialog, optional mit Pflicht-Begründung (z.B. Storno von
 * Zeiteinträgen — GoBD verlangt einen nachvollziehbaren Grund).
 */

import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Button } from './Button';

const FOKUSIERBAR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

/** The modal dialog that comes last in the document is the one on top; the ones below leave it the keys. */
function istObersterDialog(dialog: HTMLElement): boolean {
  const offene = document.querySelectorAll('[role="dialog"][aria-modal="true"]');
  return offene[offene.length - 1] === dialog;
}

interface ConfirmDialogProps {
  isOpen: boolean;
  title: string;
  /** Text oder gegliederte Knoten, etwa ein Datumsbereich, der nicht umbrechen soll. */
  message: React.ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  confirmVariant?: 'danger' | 'success' | 'primary';
  isLoading?: boolean;
  onConfirm: (reason?: string) => void;
  onCancel: () => void;
  /** Optionaler strukturierter Zusatz-Kontext im Dialog (z. B. Antragsprüfung). */
  children?: React.ReactNode;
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
  confirmVariant = 'danger',
  isLoading = false,
  onConfirm,
  onCancel,
  children,
  reasonRequired = false,
  reasonLabel = 'Begründung',
  reasonPlaceholder = 'Bitte Grund angeben…',
  minReasonLength = 5,
}) => {
  const [reason, setReason] = useState('');
  const overlayRef = useRef<HTMLDivElement>(null);
  const rueckFokus = useRef<HTMLElement | null>(null);

  // Beim Öffnen leeren: bricht der Aufrufer den Dialog ab, ohne
  // onCancel zu rufen (z.B. nach einem fehlgeschlagenen Storno), bleibt
  // der alte Grund im Feld stehen - und kann ungeprüft erneut abgeschickt
  // werden. Der Grund wird auditiert, er darf nicht vorbelegt sein.
  useEffect(() => {
    if (isOpen) setReason('');
  }, [isOpen]);

  // Focus, Tab circle and scroll lock follow the opening only: a new isLoading or
  // onConfirm of the caller must not put the focus back on the page behind the dialog.
  useEffect(() => {
    if (!isOpen) return;
    const overlay = overlayRef.current;
    if (!overlay) return;
    // StrictMode runs the effect twice in dev. On the second run the focus already
    // stands on the overlay; the element to return to is the one from the first run.
    const aktiv = document.activeElement;
    if (aktiv instanceof HTMLElement && !overlay.contains(aktiv)) rueckFokus.current = aktiv;
    const vorher = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    overlay.focus({ preventScroll: true });

    const onKeyDown = (e: KeyboardEvent) => {
      // A modal opened on top of this one (e.g. the GPS consent while a request waits) keeps Tab for itself.
      if (e.key !== 'Tab' || !istObersterDialog(overlay)) return;
      const elemente = Array.from(overlay.querySelectorAll<HTMLElement>(FOKUSIERBAR));
      const erster = elemente[0];
      const letzter = elemente[elemente.length - 1];
      if (!erster || !letzter) {
        e.preventDefault();
        overlay.focus();
        return;
      }
      const focus = document.activeElement;
      const vorErstem = focus === overlay || !overlay.contains(focus);
      if (e.shiftKey && (vorErstem || focus === erster)) {
        e.preventDefault();
        letzter.focus();
      } else if (!e.shiftKey && (focus === letzter || !overlay.contains(focus))) {
        e.preventDefault();
        erster.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = vorher;
      // Is the overlay still in the document, React only cleared effects (StrictMode): the dialog stays open.
      if (!overlay.isConnected) rueckFokus.current?.focus({ preventScroll: true });
    };
  }, [isOpen]);

  // A button that is disabled while its request runs gives up the focus: back to the overlay,
  // otherwise Tab would reach the page behind the dialog.
  useEffect(() => {
    const overlay = overlayRef.current;
    if (isOpen && isLoading && overlay && istObersterDialog(overlay)) {
      overlay.focus({ preventScroll: true });
    }
  }, [isOpen, isLoading]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || isLoading) return;
      // A modal on top closes first: its Escape must not take the dialog below along.
      const overlay = overlayRef.current;
      if (overlay && !istObersterDialog(overlay)) return;
      setReason('');
      onCancel();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, isLoading, onCancel]);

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

  const dialog = (
    <div
      ref={overlayRef}
      tabIndex={-1}
      className="fixed inset-0 z-50 flex items-center justify-center bg-scrim p-4 outline-none"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="max-h-[90vh] w-full max-w-md overflow-y-auto rounded-lg border border-ink-border bg-surface p-6 shadow-md">
        <h2
          id="confirm-dialog-title"
          className="text-lg font-semibold text-ink [text-wrap:balance]"
        >
          {title}
        </h2>
        <p className="mt-2 text-sm text-ink-muted">{message}</p>

        {children && <div className="mt-3">{children}</div>}

        {reasonRequired && (
          <div className="mt-4">
            <label htmlFor="confirm-reason" className="block text-sm font-medium text-ink">
              {reasonLabel} <span className="text-red-500">*</span>
            </label>
            <textarea
              id="confirm-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={reasonPlaceholder}
              rows={2}
              className="mt-1 w-full rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink focus:border-primary-600 focus:outline-none focus:ring-1 focus:ring-primary-500"
            />
            <p className="mt-1 text-xs text-ink-muted">
              Mindestens {minReasonLength} Zeichen (wird auditiert).
            </p>
          </div>
        )}

        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onClick={handleClose} disabled={isLoading}>
            {cancelLabel}
          </Button>
          <Button
            variant={confirmVariant}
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

  // The glass rule of the default design (uiVariants.css) gives every bg-surface area a
  // backdrop-filter; such an area is the frame of its fixed descendants. Rendered at the
  // call site, inset-0 meant the caller's card (#218) - under <body> it means the window.
  // There is no document on the server; there the dialog renders in place.
  return typeof document !== 'undefined' ? createPortal(dialog, document.body) : dialog;
};
