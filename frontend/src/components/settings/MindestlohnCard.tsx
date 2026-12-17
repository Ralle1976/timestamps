/**
 * MindestlohnCard
 * Mandanten-Mindestlohn (MiLoG) pflegen (PUT /settings/mindestlohn).
 * Leeres Feld = Server-Voreinstellung verwenden (null).
 */

import React, { useState } from 'react';
import { Euro, AlertCircle } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardHeader, CardTitle, CardContent, InfoTooltip } from '../common';
import { DOMAIN_TOOLTIPS } from '../../data/helpContent';
import { saveMindestlohn, getErrorMessage } from '../../services';
import type { MindestlohnSettings } from '../../types';

/** Dezimal-String der API ("13.90") zur Anzeige/Eingabe im deutschen Format. */
function toGermanDecimal(value: string): string {
  return value.replace('.', ',');
}

interface MindestlohnCardProps {
  initialSettings: MindestlohnSettings;
}

export const MindestlohnCard: React.FC<MindestlohnCardProps> = ({ initialSettings }) => {
  const [settings, setSettings] = useState<MindestlohnSettings>(initialSettings);
  const [value, setValue] = useState(initialSettings.mindestlohn_eur ? toGermanDecimal(initialSettings.mindestlohn_eur) : '');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const applySettings = (next: MindestlohnSettings) => {
    setSettings(next);
    setValue(next.mindestlohn_eur ? toGermanDecimal(next.mindestlohn_eur) : '');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const trimmed = value.trim();
    if (!trimmed) {
      // Leer = Server-Voreinstellung verwenden.
      await persist(null);
      return;
    }
    if (!/^\d{1,3}([.,]\d{1,2})?$/.test(trimmed)) {
      setError('Bitte den Mindestlohn als Betrag eingeben, z. B. 13,90 (maximal zwei Nachkommastellen).');
      return;
    }
    const amount = Number.parseFloat(trimmed.replace(',', '.'));
    if (amount < 1 || amount > 100) {
      setError('Der Mindestlohn muss zwischen 1,00 und 100,00 EUR liegen.');
      return;
    }
    await persist(amount.toFixed(2));
  };

  const persist = async (mindestlohnEur: string | null) => {
    setIsSaving(true);
    try {
      const updated = await saveMindestlohn({ mindestlohn_eur: mindestlohnEur });
      applySettings(updated);
      toast.success(
        mindestlohnEur === null ? 'Server-Voreinstellung wird verwendet' : 'Mindestlohn gespeichert'
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsSaving(false);
    }
  };

  const inputClass =
    'w-full rounded-lg border border-ink-border px-4 py-2 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200';

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Euro className="h-5 w-5 text-primary-ink" />
          <CardTitle>Mindestlohn (MiLoG)</CardTitle>
          <InfoTooltip
            title={DOMAIN_TOOLTIPS.mindestlohn.title}
            text={DOMAIN_TOOLTIPS.mindestlohn.text}
            align="left"
          />
        </div>
      </CardHeader>
      <CardContent>
        <p className="mb-4 text-sm text-ink-muted">
          Wirksam: {toGermanDecimal(settings.wirksam_eur)} EUR –{' '}
          {settings.quelle === 'mandant' ? 'Mandant' : 'Server-Voreinstellung'}
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="mindestlohn_eur" className="block text-sm font-medium text-ink mb-1">
              Mindestlohn pro Stunde in EUR
            </label>
            <input
              id="mindestlohn_eur"
              type="text"
              inputMode="decimal"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              className={inputClass}
              placeholder="z. B. 13,90"
              disabled={isSaving}
              autoComplete="off"
            />
            <p className="mt-1 text-xs text-ink-muted">
              Leer lassen, um die Server-Voreinstellung zu verwenden.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <Button type="submit" variant="primary" isLoading={isSaving}>
            Speichern
          </Button>
        </form>
      </CardContent>
    </Card>
  );
};
