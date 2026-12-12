/**
 * KioskBadgeDialog (MS 13)
 * Zeigt den frisch ausgestellten Badge genau einmal: QR-Code (Inhalt ZR1:…)
 * und der Token als Kopie fuer ein Etikett. Danach existiert nur noch der
 * Hash auf dem Server.
 */
import React, { useEffect, useState } from 'react';
import QRCode from 'qrcode';
import { Printer, X } from 'lucide-react';
import { Button } from '../common';
import type { KioskBadgeResponse } from '../../types';

interface Props {
  mitarbeiterName: string;
  badge: KioskBadgeResponse;
  onClose: () => void;
}

export const KioskBadgeDialog: React.FC<Props> = ({ mitarbeiterName, badge, onClose }) => {
  const [datenUrl, setDatenUrl] = useState<string | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);

  useEffect(() => {
    let abgebrochen = false;
    void QRCode.toDataURL(badge.qr_inhalt, { width: 320, margin: 1 })
      .then((url) => {
        if (!abgebrochen) setDatenUrl(url);
      })
      .catch(() => {
        if (!abgebrochen) setFehler('Der QR-Code konnte nicht erzeugt werden.');
      });
    return () => {
      abgebrochen = true;
    };
  }, [badge.qr_inhalt]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/50 p-4">
      <div role="dialog" aria-modal="true" className="w-full max-w-md rounded-lg bg-white p-6">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">Badge für {mitarbeiterName}</h2>
            <p className="mt-1 text-sm text-gray-600">
              Dieser Code wird nur jetzt angezeigt. Drucken oder kopieren Sie ihn sofort.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Dialog schließen"
            className="rounded p-1 text-gray-500 hover:bg-gray-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 flex justify-center">
          {datenUrl ? (
            <img src={datenUrl} alt={`QR-Code für ${mitarbeiterName}`} className="h-64 w-64" />
          ) : (
            <div className="flex h-64 w-64 items-center justify-center rounded border border-dashed border-gray-300 text-sm text-gray-500">
              {fehler ?? 'QR-Code wird erzeugt …'}
            </div>
          )}
        </div>

        <label className="mt-4 block text-sm">
          <span className="font-medium text-gray-700">Badge-Token</span>
          <input
            readOnly
            value={badge.badge_token}
            onFocus={(event) => event.currentTarget.select()}
            className="mt-1 w-full rounded-md border border-gray-300 bg-gray-50 px-3 py-2 font-mono text-xs"
          />
        </label>

        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" size="sm" onClick={() => window.print()}>
            <Printer className="mr-2 h-4 w-4" />
            Drucken
          </Button>
          <Button size="sm" onClick={onClose}>
            Fertig
          </Button>
        </div>
      </div>
    </div>
  );
};
