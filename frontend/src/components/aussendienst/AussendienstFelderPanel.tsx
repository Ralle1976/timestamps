/**
 * AussendienstFelderPanel Component (MS 14 + Wave 3C Übernachtung)
 * Fahrtzeit (bezahlt/unbezahlt), Kilometer, VMA (R 9.11), Auslöse,
 * Übernachtung (Toggle + Pauschale + Ort) und Material-/Foto-Notiz.
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { BedDouble, Car } from 'lucide-react';

import { Card, CardHeader, CardTitle, CardContent, Button, InlineAlert, Spinner } from '../common';
import { useI18n } from '../../i18n';
import {
  fetchAussendienstFelder,
  fetchAussendienstStatus,
  fetchVorschlag,
  saveAussendienstFelder,
  getErrorMessage,
} from '../../services';
import type { AussendienstFelder, AussendienstFelderPut, Vorschlag } from '../../types';

interface Props {
  /** ID der aktiven Auftragsbuchung. */
  zeitbuchungId: string;
}

const EMPTY_INPUTS = {
  fahrtzeit: '',
  bezahlt: false,
  kilometer: '',
  ausloese: '',
  uebernachtung: false,
  uebernachtungPauschale: '',
  uebernachtungOrt: '',
  notiz: '',
};

export const AussendienstFelderPanel: React.FC<Props> = ({ zeitbuchungId }) => {
  const { t } = useI18n();
  const [modulAktiv, setModulAktiv] = useState<boolean | null>(null);
  const [inputs, setInputs] = useState(EMPTY_INPUTS);
  const [vorschlag, setVorschlag] = useState<Vorschlag | null>(null);
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  useEffect(() => {
    let abgebrochen = false;
    fetchAussendienstStatus()
      .then((status) => {
        if (!abgebrochen) setModulAktiv(status.aktiv);
      })
      .catch(() => {
        if (!abgebrochen) setModulAktiv(false);
      });
    return () => {
      abgebrochen = true;
    };
  }, []);

  const ladeFelder = useCallback(async () => {
    try {
      setFehler(null);
      const felder: AussendienstFelder | null = await fetchAussendienstFelder(zeitbuchungId);
      setInputs({
        fahrtzeit: felder?.fahrtzeit_minuten != null ? String(felder.fahrtzeit_minuten) : '',
        bezahlt: felder?.fahrtzeit_bezahlt === true,
        kilometer: felder?.kilometer ?? '',
        ausloese: felder?.ausloese_eur ?? '',
        uebernachtung: felder?.uebernachtung === true,
        uebernachtungPauschale: felder?.uebernachtung_pauschale_eur ?? '',
        uebernachtungOrt: felder?.uebernachtung_ort ?? '',
        notiz: felder?.material_notiz ?? '',
      });
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  }, [zeitbuchungId]);

  useEffect(() => {
    if (modulAktiv) void ladeFelder();
  }, [modulAktiv, ladeFelder]);

  const holeVorschlag = async () => {
    try {
      setVorschlag(await fetchVorschlag(zeitbuchungId));
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const speichern = async () => {
    setBusy(true);
    try {
      const felder: AussendienstFelderPut = {};
      if (inputs.fahrtzeit !== '') felder.fahrtzeit_minuten = Number(inputs.fahrtzeit);
      felder.fahrtzeit_bezahlt = inputs.bezahlt;
      if (inputs.kilometer !== '') felder.kilometer = inputs.kilometer;
      if (inputs.ausloese !== '') felder.ausloese_eur = inputs.ausloese;
      felder.uebernachtung = inputs.uebernachtung;
      if (inputs.uebernachtung) {
        felder.uebernachtung_pauschale_eur = inputs.uebernachtungPauschale.trim() || null;
        felder.uebernachtung_ort = inputs.uebernachtungOrt.trim() || null;
      } else {
        felder.uebernachtung_pauschale_eur = null;
        felder.uebernachtung_ort = null;
      }
      felder.material_notiz = inputs.notiz.trim();
      if (vorschlag) felder.vorschlag = true;
      await saveAussendienstFelder(zeitbuchungId, felder);
      toast.success('Aussendienst-Felder gespeichert.');
      setVorschlag(null);
      await ladeFelder();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (modulAktiv === null) {
    return (
      <Card>
        <CardContent>
          <Spinner size="sm" />
        </CardContent>
      </Card>
    );
  }
  if (!modulAktiv) return null;

  return (
    <Card data-testid="aussendienst-felder" className="mt-4">
      <CardHeader>
        <div className="flex items-center gap-2">
          <Car className="h-5 w-5 text-primary-600" aria-hidden="true" />
          <CardTitle>Aussendienst (Fahrt, VMA &amp; {t('aussendienst.overnight')})</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="ad-fahrtzeit" className="block text-sm font-medium text-ink">
              Fahrtzeit (Minuten)
            </label>
            <input
              id="ad-fahrtzeit"
              type="number"
              min={0}
              max={1440}
              value={inputs.fahrtzeit}
              onChange={(e) => setInputs({ ...inputs, fahrtzeit: e.target.value })}
              className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
            />
          </div>
          <div>
            <label htmlFor="ad-kilometer" className="block text-sm font-medium text-ink">
              {t('aussendienst.kilometer')}
            </label>
            <input
              id="ad-kilometer"
              type="number"
              min={0}
              step="0.1"
              value={inputs.kilometer}
              onChange={(e) => setInputs({ ...inputs, kilometer: e.target.value })}
              className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
            />
          </div>
          <div>
            <label htmlFor="ad-ausloese" className="block text-sm font-medium text-ink">
              Auslöse (EUR)
            </label>
            <input
              id="ad-ausloese"
              type="number"
              min={0}
              step="0.01"
              value={inputs.ausloese}
              onChange={(e) => setInputs({ ...inputs, ausloese: e.target.value })}
              className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
            />
          </div>
          <div className="flex flex-wrap items-end gap-4">
            <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={inputs.bezahlt}
                onChange={(e) => setInputs({ ...inputs, bezahlt: e.target.checked })}
                className="h-4 w-4 rounded border-ink-strong"
              />
              Fahrtzeit bezahlt
            </label>
            <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                data-testid="ad-uebernachtung-toggle"
                checked={inputs.uebernachtung}
                onChange={(e) => setInputs({ ...inputs, uebernachtung: e.target.checked })}
                className="h-4 w-4 rounded border-ink-strong"
              />
              <BedDouble className="h-4 w-4 text-primary-600" aria-hidden="true" />
              <span>{t('aussendienst.overnight')}</span>
            </label>
          </div>
        </div>

        {inputs.uebernachtung && (
          <div
            data-testid="ad-uebernachtung-fields"
            className="zr-schichtkante-akzent mt-3 grid grid-cols-1 gap-3 rounded-lg border border-ink-border bg-surface-canvas p-3 sm:grid-cols-2"
          >
            <div>
              <label htmlFor="ad-uebernachtung-pauschale" className="block text-xs font-medium text-ink-muted">
                {t('aussendienst.overnightRate')}
              </label>
              <input
                id="ad-uebernachtung-pauschale"
                type="number"
                min={0}
                step="0.01"
                placeholder="z. B. 20.00"
                value={inputs.uebernachtungPauschale}
                onChange={(e) =>
                  setInputs({ ...inputs, uebernachtungPauschale: e.target.value })
                }
                className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm tabular-nums text-ink"
              />
            </div>
            <div>
              <label htmlFor="ad-uebernachtung-ort" className="block text-xs font-medium text-ink-muted">
                {t('aussendienst.overnightCity')}
              </label>
              <input
                id="ad-uebernachtung-ort"
                type="text"
                maxLength={120}
                placeholder="z. B. München"
                value={inputs.uebernachtungOrt}
                onChange={(e) => setInputs({ ...inputs, uebernachtungOrt: e.target.value })}
                className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
              />
            </div>
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => void holeVorschlag()}>
            VMA-Vorschlag
          </Button>
          {vorschlag && (
            <span data-testid="vma-vorschlag" className="text-sm tabular-nums text-ink">
              {vorschlag.dauer_minuten} min → {vorschlag.vma_typ}: {vorschlag.vma_eur} €
            </span>
          )}
        </div>

        <div className="mt-3">
          <label htmlFor="ad-notiz" className="block text-sm font-medium text-ink">
            Material-/Foto-Notiz (optional)
          </label>
          <textarea
            id="ad-notiz"
            value={inputs.notiz}
            onChange={(e) => setInputs({ ...inputs, notiz: e.target.value })}
            maxLength={5000}
            rows={2}
            className="mt-1 w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
          />
        </div>

        <div className="mt-4">
          <Button onClick={() => void speichern()} disabled={busy} isLoading={busy}>
            {busy ? 'Speichert…' : t('common.save')}
          </Button>
        </div>
        {fehler && <InlineAlert variant="danger" className="mt-3">{fehler}</InlineAlert>}
      </CardContent>
    </Card>
  );
};
