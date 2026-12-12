/**
 * AuftragFormModal Component (MS 2)
 * Anlegen/Bearbeiten eines Auftrags im Backoffice. Der interne
 * Gemeinkosten-Sammelauftrag ist nur in Name/Beschreibung änderbar.
 */

import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { MapPin } from 'lucide-react';
import { Button } from '../common';
import { getErrorMessage } from '../../services/api';
import { createAuftrag, createAuftragStandort, updateAuftrag } from '../../services';
import type { Auftrag, AuftragCreatePayload } from '../../types';
import { useI18n } from '../../i18n';
import { OsmPinPickerModal, type OsmPinSelection } from './OsmPinPickerModal';

const FELD =
  'mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500';

interface FormState {
  name: string;
  nummer: string;
  beschreibung: string;
  kunde: string;
  adresse: string;
  start_datum: string;
  ende_datum: string;
  budget_stunden: string;
}

const LEER: FormState = {
  name: '',
  nummer: '',
  beschreibung: '',
  kunde: '',
  adresse: '',
  start_datum: '',
  ende_datum: '',
  budget_stunden: '',
};

interface AuftragFormModalProps {
  /** null = neu anlegen */
  auftrag: Auftrag | null;
  onClose: () => void;
  onSaved: () => void | Promise<void>;
}

export const AuftragFormModal: React.FC<AuftragFormModalProps> = ({ auftrag, onClose, onSaved }) => {
  const { t } = useI18n();
  const intern = auftrag?.typ === 'intern';
  const [form, setForm] = useState<FormState>(LEER);
  const [busy, setBusy] = useState(false);
  const [pinSelection, setPinSelection] = useState<OsmPinSelection | null>(null);
  const [mapOpen, setMapOpen] = useState(false);

  useEffect(() => {
    setPinSelection(null);
    if (auftrag) {
      setForm({
        name: auftrag.name,
        nummer: auftrag.nummer ?? '',
        beschreibung: auftrag.beschreibung ?? '',
        kunde: auftrag.kunde ?? '',
        adresse: auftrag.adresse ?? '',
        start_datum: auftrag.start_datum ?? '',
        ende_datum: auftrag.ende_datum ?? '',
        budget_stunden: auftrag.budget_stunden != null ? String(auftrag.budget_stunden) : '',
      });
    } else {
      setForm(LEER);
    }
  }, [auftrag]);

  const setze =
    (feld: keyof FormState) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setForm((prev) => ({ ...prev, [feld]: e.target.value }));

  const eintrag = (): Partial<AuftragCreatePayload> => {
    const daten: Partial<AuftragCreatePayload> = { name: form.name.trim() };
    if (intern) {
      // Der interne Auftrag verwaltet nur Name/Beschreibung im UI.
      daten.beschreibung = form.beschreibung.trim() || undefined;
      return daten;
    }
    daten.nummer = form.nummer.trim() || undefined;
    daten.beschreibung = form.beschreibung.trim() || undefined;
    daten.kunde = form.kunde.trim() || undefined;
    daten.adresse = form.adresse.trim() || undefined;
    daten.start_datum = form.start_datum || undefined;
    daten.ende_datum = form.ende_datum || undefined;
    daten.budget_stunden = form.budget_stunden ? Number(form.budget_stunden) : undefined;
    if (!auftrag && pinSelection) {
      daten.standort = {
        name: pinSelection.name || 'Haupteingang',
        adresse: pinSelection.adresse || daten.adresse || null,
        lat: pinSelection.lat,
        lng: pinSelection.lng,
        radius_green_m: pinSelection.radius_green_m,
        radius_yellow_m: pinSelection.radius_yellow_m,
        is_primary: true,
      };
    }
    return daten;
  };

  const speichere = async () => {
    if (!form.name.trim()) {
      toast.error('Name ist Pflichtfeld.');
      return;
    }
    setBusy(true);
    try {
      if (auftrag) {
        await updateAuftrag(auftrag.id, eintrag());
        if (!intern && pinSelection) {
          await createAuftragStandort(auftrag.id, {
            name: pinSelection.name || 'Standort',
            adresse: pinSelection.adresse || form.adresse.trim() || null,
            lat: pinSelection.lat,
            lng: pinSelection.lng,
            radius_green_m: pinSelection.radius_green_m,
            radius_yellow_m: pinSelection.radius_yellow_m,
            is_primary: pinSelection.is_primary,
          });
        }
        toast.success('Auftrag gespeichert.');
      } else {
        await createAuftrag(eintrag() as AuftragCreatePayload);
        toast.success('Auftrag angelegt.');
      }
      await onSaved();
      onClose();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auftrag-form-title"
    >
      <div className="mx-4 w-full max-w-lg rounded-lg border border-gray-200 bg-white p-6 shadow-md">
        <h2 id="auftrag-form-title" className="text-lg font-semibold text-gray-900">
          {auftrag ? (intern ? 'Interner Auftrag' : 'Auftrag bearbeiten') : 'Neuer Auftrag'}
        </h2>
        {intern && (
          <p className="mt-1 text-xs text-gray-500">
            Der interne Gemeinkosten-Sammelauftrag ist immer aktiv und nicht löschbar —
            nur Name und Beschreibung sind änderbar.
          </p>
        )}

        <div className="mt-4 space-y-3">
          <div>
            <label htmlFor="auf-name" className="block text-sm font-medium text-gray-700">
              Name <span className="text-red-500">*</span>
            </label>
            <input id="auf-name" type="text" value={form.name} onChange={setze('name')}
              className={FELD} maxLength={200} />
          </div>

          {!intern && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="auf-nummer" className="block text-sm font-medium text-gray-700">
                  Nummer
                </label>
                <input id="auf-nummer" type="text" value={form.nummer} onChange={setze('nummer')}
                  className={FELD} maxLength={50} placeholder="z.B. B-2026-014" />
              </div>
              <div>
                <label htmlFor="auf-kunde" className="block text-sm font-medium text-gray-700">
                  Kunde
                </label>
                <input id="auf-kunde" type="text" value={form.kunde} onChange={setze('kunde')}
                  className={FELD} maxLength={200} />
              </div>
            </div>
          )}

          {!intern && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="auf-start" className="block text-sm font-medium text-gray-700">
                  Start
                </label>
                <input id="auf-start" type="date" value={form.start_datum}
                  onChange={setze('start_datum')} className={FELD} />
              </div>
              <div>
                <label htmlFor="auf-ende" className="block text-sm font-medium text-gray-700">
                  Ende
                </label>
                <input id="auf-ende" type="date" value={form.ende_datum}
                  onChange={setze('ende_datum')} className={FELD} />
              </div>
            </div>
          )}

          {!intern && (
            <div className="space-y-1.5">
              <label htmlFor="auf-adresse" className="block text-sm font-medium text-gray-700">
                {t('gps.picker.addressLabel')}
              </label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  id="auf-adresse"
                  type="text"
                  value={form.adresse}
                  onChange={setze('adresse')}
                  className={FELD + ' mt-0 flex-1'}
                  maxLength={500}
                  placeholder={t('gps.picker.addressPlaceholder')}
                />
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  data-testid="auf-open-osm-picker"
                  onClick={() => setMapOpen(true)}
                  className="min-h-[40px] shrink-0"
                >
                  <MapPin className="me-1.5 h-4 w-4 text-primary-600" aria-hidden="true" />
                  {t('gps.picker.openBtn')}
                </Button>
              </div>
              {pinSelection && (
                <p className="text-xs tabular-nums text-success-600">
                  {t('gps.picker.pinSelectedSummary', {
                    name: pinSelection.name,
                    lat: pinSelection.lat.toFixed(5),
                    lng: pinSelection.lng.toFixed(5),
                  })}
                </p>
              )}
            </div>
          )}

          {!intern && (
            <div>
              <label htmlFor="auf-budget" className="block text-sm font-medium text-gray-700">
                Budget (Stunden)
              </label>
              <input id="auf-budget" type="number" min="0" step="0.5" value={form.budget_stunden}
                onChange={setze('budget_stunden')} className={FELD} />
            </div>
          )}

          <div>
            <label htmlFor="auf-beschreibung" className="block text-sm font-medium text-gray-700">
              Beschreibung
            </label>
            <textarea id="auf-beschreibung" rows={3} value={form.beschreibung}
              onChange={setze('beschreibung')} className={FELD} maxLength={2000} />
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={busy}>
            Abbrechen
          </Button>
          <Button onClick={speichere} isLoading={busy}>
            {auftrag ? 'Speichern' : 'Anlegen'}
          </Button>
        </div>
      </div>
      <OsmPinPickerModal
        isOpen={mapOpen}
        initial={{
          name: pinSelection?.name || 'Haupteingang',
          adresse: pinSelection?.adresse || form.adresse,
          lat: pinSelection?.lat,
          lng: pinSelection?.lng,
          radius_green_m: pinSelection?.radius_green_m ?? null,
          radius_yellow_m: pinSelection?.radius_yellow_m ?? null,
          is_primary: true,
        }}
        onClose={() => setMapOpen(false)}
        onConfirm={(sel) => {
          setPinSelection(sel);
          if (sel.adresse) {
            setForm((prev) => ({ ...prev, adresse: sel.adresse }));
          }
        }}
      />
    </div>
  );
};
