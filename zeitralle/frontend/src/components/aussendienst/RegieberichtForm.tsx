/**
 * RegieberichtForm Component (MS 14 + Wave 3C ist_produktiv, uebernachtung, kilometer)
 * Bearbeitungsformular fuer Regieberichte im Status 'offen'.
 */

import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { Plus } from 'lucide-react';

import { Button } from '../common';
import { useI18n } from '../../i18n';
import { getErrorMessage, updateRegiebericht } from '../../services';
import type { Regiebericht, RegiePosition } from '../../types';

interface Props {
  bericht: Regiebericht;
  onGespeichert: (aktualisiert: Regiebericht) => void;
}

const LEERE_POSITION: RegiePosition = { beschreibung: '' };

export const RegieberichtForm: React.FC<Props> = ({ bericht, onGespeichert }) => {
  const { t } = useI18n();
  const [titel, setTitel] = useState(bericht.titel ?? '');
  const [positionen, setPositionen] = useState<RegiePosition[]>(
    bericht.positionen?.length ? bericht.positionen : [LEERE_POSITION]
  );
  const [notiz, setNotiz] = useState(bericht.material_notiz ?? '');
  const [istProduktiv, setIstProduktiv] = useState<boolean>(bericht.ist_produktiv ?? true);
  const [uebernachtung, setUebernachtung] = useState<boolean>(bericht.uebernachtung ?? false);
  const [kilometer, setKilometer] = useState<string>(bericht.kilometer ?? '');
  const [busy, setBusy] = useState(false);

  const aenderePosition = (index: number, teildaten: Partial<RegiePosition>) => {
    setPositionen((bisher) =>
      bisher.map((p, i) => (i === index ? { ...p, ...teildaten } : p))
    );
  };

  const speichere = async () => {
    setBusy(true);
    try {
      const aktualisiert = await updateRegiebericht(bericht.id, {
        titel: titel.trim(),
        positionen: positionen
          .filter((p) => p.beschreibung.trim() !== '')
          .map((p) => ({
            beschreibung: p.beschreibung.trim(),
            menge: p.menge || undefined,
            einheit: p.einheit || undefined,
            einzelpreis: p.einzelpreis || undefined,
          })),
        material_notiz: notiz.trim(),
        ist_produktiv: istProduktiv,
        uebernachtung,
        kilometer: kilometer.trim() ? kilometer.trim() : null,
      });
      onGespeichert(aktualisiert);
      toast.success('Regiebericht gespeichert.');
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <label htmlFor="rb-titel" className="block text-sm font-medium text-ink">
          Titel
        </label>
        <input
          id="rb-titel"
          type="text"
          value={titel}
          onChange={(e) => setTitel(e.target.value)}
          maxLength={200}
          className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
        />
      </div>

      {/* Wave 3C: Produktiv, Übernachtung & Kilometer */}
      <div className="grid grid-cols-1 gap-3 rounded-lg border border-ink-border bg-surface-canvas p-3 sm:grid-cols-3">
        <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            data-testid="rb-ist-produktiv"
            checked={istProduktiv}
            onChange={(e) => setIstProduktiv(e.target.checked)}
            className="h-4 w-4 rounded border-ink-strong"
          />
          <span>{t('aussendienst.productive')}</span>
        </label>
        <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            data-testid="rb-uebernachtung"
            checked={uebernachtung}
            onChange={(e) => setUebernachtung(e.target.checked)}
            className="h-4 w-4 rounded border-ink-strong"
          />
          <span>{t('aussendienst.overnight')}</span>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
          <span>{t('aussendienst.kilometer')}</span>
          <input
            type="number"
            min={0}
            step="0.1"
            data-testid="rb-kilometer"
            value={kilometer}
            onChange={(e) => setKilometer(e.target.value)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
          />
        </label>
      </div>

      <div>
        <p className="text-sm font-medium text-ink">Positionen</p>
        {positionen.map((position, index) => (
          <div key={index} className="mt-2 grid grid-cols-12 gap-2">
            <input
              type="text"
              aria-label={'Position ' + (index + 1) + ' Beschreibung'}
              placeholder="Beschreibung"
              value={position.beschreibung}
              onChange={(e) => { aenderePosition(index, { beschreibung: e.target.value }); }}
              className="col-span-12 min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink sm:col-span-5"
            />
            <input
              type="number"
              aria-label={'Position ' + (index + 1) + ' Menge'}
              placeholder="Menge"
              min={0}
              step="0.001"
              value={position.menge ?? ''}
              onChange={(e) => { aenderePosition(index, { menge: e.target.value || undefined }); }}
              className="col-span-4 min-h-[44px] rounded-md border border-ink-strong bg-surface px-2 py-2 text-sm tabular-nums text-ink sm:col-span-2"
            />
            <input
              type="text"
              aria-label={'Position ' + (index + 1) + ' Einheit'}
              placeholder="Einheit"
              value={position.einheit ?? ''}
              onChange={(e) => { aenderePosition(index, { einheit: e.target.value || undefined }); }}
              className="col-span-4 min-h-[44px] rounded-md border border-ink-strong bg-surface px-2 py-2 text-sm text-ink sm:col-span-2"
            />
            <input
              type="number"
              aria-label={'Position ' + (index + 1) + ' Einzelpreis'}
              placeholder="Einzelpreis"
              min={0}
              step="0.01"
              value={position.einzelpreis ?? ''}
              onChange={(e) => { aenderePosition(index, { einzelpreis: e.target.value || undefined }); }}
              className="col-span-4 min-h-[44px] rounded-md border border-ink-strong bg-surface px-2 py-2 text-sm tabular-nums text-ink sm:col-span-3"
            />
          </div>
        ))}
        <div className="mt-2">
          <Button variant="secondary" size="sm" onClick={() => setPositionen([...positionen, LEERE_POSITION])}>
            <Plus className="me-1 h-4 w-4" aria-hidden="true" />
            Position hinzufügen
          </Button>
        </div>
      </div>

      <div>
        <label htmlFor="rb-notiz" className="block text-sm font-medium text-ink">
          Material-/Foto-Notiz (optional)
        </label>
        <textarea
          id="rb-notiz"
          value={notiz}
          onChange={(e) => setNotiz(e.target.value)}
          maxLength={5000}
          rows={2}
          className="mt-1 w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
        />
      </div>

      <div>
        <Button onClick={() => void speichere()} disabled={busy} isLoading={busy}>
          {busy ? 'Speichert…' : 'Änderungen speichern'}
        </Button>
      </div>
    </div>
  );
};
