/**
 * Card in the employee drawer: exit with a date, re-entry.
 *
 * The form offers the exit of the master data; an employee without one gets
 * today. A return starts a new employment without an exit, so the form then
 * offers today again instead of the exit before the return.
 */
import React, { useState } from 'react';
import { UserCheck, UserX } from 'lucide-react';
import { Button } from '../common';
import { getErrorMessage, updateMitarbeiter } from '../../services';
import type { MitarbeiterSummary } from '../../services';
import { toIsoDate } from '../../utils/kalender';

interface Props {
  employee: MitarbeiterSummary;
  onUpdated: (updated: MitarbeiterSummary) => void;
  onFehler: (fehler: string | null) => void;
  onHinweis: (hinweis: string | null) => void;
}

/** Date the exit form offers: the exit on the master, otherwise today. */
function angebotenesAustrittsdatum(mitarbeiter: MitarbeiterSummary): string {
  return mitarbeiter.austrittsdatum ?? toIsoDate(new Date());
}

export function MitarbeiterLebenszyklusKarte({
  employee,
  onUpdated,
  onFehler,
  onHinweis,
}: Props) {
  const [austrittsdatum, setAustrittsdatum] = useState(() => angebotenesAustrittsdatum(employee));
  const [saving, setSaving] = useState(false);

  const handleLifecycleChange = async (aktiv: boolean) => {
    setSaving(true);
    onFehler(null);
    onHinweis(null);
    try {
      const updated = await updateMitarbeiter(employee.id, {
        is_active: aktiv,
        ...(!aktiv ? { austrittsdatum: austrittsdatum || angebotenesAustrittsdatum(employee) } : {}),
      });
      onUpdated(updated);
      // The answer describes the employment that applies from now on.
      setAustrittsdatum(angebotenesAustrittsdatum(updated));
      onHinweis(
        aktiv
          ? 'Wiedereintritt aktiviert.'
          : 'Mitarbeiter deaktiviert; offene Zeitmodelle wurden automatisch zum Austrittsdatum beendet.'
      );
    } catch (err) {
      onFehler(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="rounded-lg border border-ink-border p-4">
      <h3 className="flex items-center gap-2 font-semibold text-ink">
        {employee.is_active ? (
          <>
            <UserX className="h-4 w-4 text-red-600" aria-hidden="true" />
            Ausscheiden erfassen (GoBD-sicher statt Löschen)
          </>
        ) : (
          <>
            <UserCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            Wiedereintritt aktivieren
          </>
        )}
      </h3>
      {employee.is_active ? (
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-ink">Austrittsdatum</label>
            <input
              type="date"
              aria-label="Austrittsdatum"
              value={austrittsdatum}
              onChange={(e) => setAustrittsdatum(e.target.value)}
              className="min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
            />
          </div>
          <Button
            type="button"
            variant="danger"
            isLoading={saving}
            onClick={() => void handleLifecycleChange(false)}
          >
            Ausscheiden speichern &amp; Konto sperren
          </Button>
          <p className="w-full text-xs text-ink-muted">
            Beendet offene Zeitmodell-Zuweisungen sauber zum Austrittsdatum und sperrt aktive Sitzungen sofort. Alle historischen Stempelzeiten bleiben erhalten.
          </p>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Button
            type="button"
            variant="success"
            isLoading={saving}
            onClick={() => void handleLifecycleChange(true)}
          >
            Wiedereintritt durchführen (Konto reaktivieren)
          </Button>
        </div>
      )}
    </div>
  );
}
