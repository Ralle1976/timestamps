/**
 * TeamForm Component
 * Anlegen/Bearbeiten einer Kolonne (POST/PATCH /kolonnen).
 * Name: alphanumerisch inkl. Leerzeichen/Bindestrich/Unterstrich (Backend-Validierung).
 */

import React, { useEffect, useState } from 'react';
import { Card, CardHeader, CardTitle, CardContent, Button } from '../common';
import { useAuth, useTeam } from '../../hooks';
import { getErrorMessage, getMitarbeiterListe, type MitarbeiterSummary } from '../../services';
import toast from 'react-hot-toast';
import { ROLE_LABELS, type KolonneResponse } from '../../types';

interface TeamFormProps {
  team?: KolonneResponse;
  onDone?: () => void;
  onCancel?: () => void;
}

export const TeamForm: React.FC<TeamFormProps> = ({ team, onDone, onCancel }) => {
  const { isAdmin } = useAuth();
  const { create, update, isMutating } = useTeam();
  const [name, setName] = useState(team?.name ?? '');
  const [beschreibung, setBeschreibung] = useState(team?.beschreibung ?? '');
  const [kolonnenführerId, setKolonnenführerId] = useState(team?.kolonnenführer_id ?? '');
  const [staff, setStaff] = useState<MitarbeiterSummary[]>([]);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!isAdmin) return;
    let active = true;
    void getMitarbeiterListe()
      .then((list) => {
        if (active) setStaff(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [isAdmin]);

  const isEdit = Boolean(team);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    if (!name.trim()) {
      setFormError('Name ist erforderlich.');
      return;
    }

    const data = {
      name: name.trim(),
      beschreibung: beschreibung.trim() || undefined,
      kolonnenführer_id: kolonnenführerId.trim() || undefined,
    };

    try {
      if (isEdit && team) {
        await update(team.id, data);
        toast.success('Kolonne aktualisiert');
      } else {
        await create(data);
        toast.success('Kolonne angelegt');
        setName('');
        setBeschreibung('');
        setKolonnenführerId('');
      }
      onDone?.();
    } catch (error) {
      setFormError(getErrorMessage(error));
    }
  };

  return (
    <Card variant="elevated">
      <CardHeader>
        <CardTitle>{isEdit ? `Kolonne bearbeiten: ${team?.name}` : 'Neue Kolonne anlegen'}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="kolonne-name" className="mb-1 block text-sm font-medium text-ink">
              Name
            </label>
            <input
              id="kolonne-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={100}
              required
              className="w-full rounded-lg border border-ink-border px-3 py-2 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
            <p className="mt-1 text-xs text-ink-muted">
              Buchstaben (inkl. Umlaute), Zahlen, Leerzeichen, Bindestriche, Unterstriche
            </p>
          </div>

          <div>
            <label htmlFor="kolonne-beschreibung" className="mb-1 block text-sm font-medium text-ink">
              Beschreibung (optional)
            </label>
            <textarea
              id="kolonne-beschreibung"
              value={beschreibung}
              onChange={(e) => setBeschreibung(e.target.value)}
              maxLength={500}
              rows={2}
              className="w-full rounded-lg border border-ink-border bg-surface px-3 py-2 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
          </div>

          <div>
            <label htmlFor="kolonne-fuehrer" className="mb-1 block text-sm font-medium text-ink">
              Verantwortlicher Kolonnenführer (optional)
            </label>
            <select
              id="kolonne-fuehrer"
              value={kolonnenführerId}
              onChange={(e) => setKolonnenführerId(e.target.value)}
              className="min-h-[44px] w-full rounded-lg border border-ink-border bg-surface px-3 py-2 text-sm text-ink focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            >
              <option value="">Noch keinen Kolonnenführer zuweisen</option>
              {staff
                .slice()
                .sort((a, b) =>
                  a.rolle === 'kolonnenführer'
                    ? -1
                    : b.rolle === 'kolonnenführer'
                      ? 1
                      : a.name.localeCompare(b.name)
                )
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                    {s.personalnummer ? ` (#${s.personalnummer})` : ''} · {ROLE_LABELS[s.rolle] ?? s.rolle}
                  </option>
                ))}
            </select>
          </div>

          {formError && (
            <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700" role="alert">
              {formError}
            </p>
          )}

          <div className="flex gap-2">
            <Button type="submit" isLoading={isMutating} disabled={isMutating}>
              {isEdit ? 'Änderungen speichern' : 'Kolonne anlegen'}
            </Button>
            {onCancel && (
              <Button type="button" variant="ghost" onClick={onCancel}>
                Abbrechen
              </Button>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  );
};
