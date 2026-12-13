/**
 * ZuweisungenCard (MS 7): Zuweisungen eines Zeitmodells zu Mitarbeitern
 * (Gueltigkeitszeitraeume). Zeitraeume duerfen sich nicht ueberschneiden -
 * das Backend antwortet mit 400, dessen Meldung hier erscheint.
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import {
  createZuweisung,
  fetchZuweisungen,
  getErrorMessage,
  getMitarbeiterListe,
  type MitarbeiterSummary,
} from '../../services';
import type { Zuweisung } from '../../types';

interface Props {
  modellId: string;
}

export const ZuweisungenCard: React.FC<Props> = ({ modellId }) => {
  const [zuweisungen, setZuweisungen] = useState<Zuweisung[]>([]);
  const [staff, setStaff] = useState<MitarbeiterSummary[]>([]);
  const [laedt, setLaedt] = useState(true);
  const [mitarbeiterId, setMitarbeiterId] = useState('');
  const [gueltigVon, setGueltigVon] = useState('');
  const [gueltigBis, setGueltigBis] = useState('');
  const [grund, setGrund] = useState('');
  const [speichert, setSpeichert] = useState(false);

  const laden = useCallback(async () => {
    setLaedt(true);
    try {
      const [zList, staffList] = await Promise.all([
        fetchZuweisungen(modellId),
        getMitarbeiterListe().catch(() => [] as MitarbeiterSummary[]),
      ]);
      setZuweisungen(zList);
      setStaff(staffList);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  }, [modellId]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const anlegen = async () => {
    if (speichert) return;
    setSpeichert(true);
    try {
      await createZuweisung(modellId, {
        mitarbeiter_id: mitarbeiterId.trim(),
        gueltig_von: gueltigVon,
        gueltig_bis: gueltigBis || undefined,
        grund: grund.trim() || undefined,
      });
      toast.success('Zuweisung angelegt');
      setMitarbeiterId('');
      setGueltigVon('');
      setGueltigBis('');
      setGrund('');
      await laden();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  const inputCls = 'w-full rounded border border-ink-border px-2 py-1 text-sm';

  return (
    <Card variant="bordered">
      <CardHeader>
        <CardTitle>Zuweisungen</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {laedt && <p className="text-sm text-ink-muted">Lade…</p>}
        {!laedt && zuweisungen.length === 0 && (
          <p className="text-sm text-ink-muted">Noch keine Zuweisungen.</p>
        )}
        {zuweisungen.length > 0 && (
          <ul className="divide-y divide-gray-100">
            {zuweisungen.map((z) => {
              const name = staff.find((s) => s.id === z.mitarbeiter_id)?.name;
              return (
                <li key={z.id} className="py-2 text-sm text-ink">
                  {name ?? `${z.mitarbeiter_id.slice(0, 8)}…`} · {z.gueltig_von} bis{' '}
                  {z.gueltig_bis ?? 'offen'}
                  {z.grund ? ` · ${z.grund}` : ''}
                </li>
              );
            })}
          </ul>
        )}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zu-mid">Mitarbeiter *</label>
            <select
              id="zu-mid"
              className="min-h-[44px] w-full rounded border border-ink-border bg-surface px-2 py-1 text-sm text-ink"
              value={mitarbeiterId}
              onChange={(e) => setMitarbeiterId(e.target.value)}
            >
              <option value="">Mitarbeiter wählen…</option>
              {staff.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}{s.personalnummer ? ` (#${s.personalnummer})` : ''}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zu-von">Gueltig von</label>
            <input id="zu-von" type="date" className={inputCls} value={gueltigVon} onChange={(e) => setGueltigVon(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zu-bis">Gueltig bis (leer = offen)</label>
            <input id="zu-bis" type="date" className={inputCls} value={gueltigBis} onChange={(e) => setGueltigBis(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-ink" htmlFor="zu-grund">Grund</label>
            <input id="zu-grund" className={inputCls} value={grund} onChange={(e) => setGrund(e.target.value)} />
          </div>
        </div>
        <Button onClick={() => void anlegen()} disabled={speichert || !mitarbeiterId.trim() || !gueltigVon}>
          Zuweisung anlegen
        </Button>
      </CardContent>
    </Card>
  );
};
