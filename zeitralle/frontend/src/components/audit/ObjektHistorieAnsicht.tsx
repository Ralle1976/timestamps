/**
 * ObjektHistorieAnsicht — „Wer hat das geaendert?" fuer ein Objekt.
 *
 * Formular: Entitaetstyp + ID (vorbelegbar per Deep-Link
 * /audit?objekt=zeiteintrag&id=...). Ergebnis ist eine Timeline mit
 * Aktion, Bearbeiter, Zeitpunkt, Alt-/Neuwert und Hash-Verweis.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { History, Search } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { getErrorMessage, getObjektHistorie } from '../../services';
import type { ObjektHistorie } from '../../types';
import { ENTITAET_TYPEN } from './auditLabels';
import { AuditTimelineList } from './AuditTimelineList';

interface ObjektHistorieAnsichtProps {
  initialTyp?: string;
  initialId?: string;
}

export const ObjektHistorieAnsicht: React.FC<ObjektHistorieAnsichtProps> = ({
  initialTyp = 'zeiteintrag',
  initialId = '',
}) => {
  const [typ, setTyp] = useState(initialTyp);
  const [id, setId] = useState(initialId);
  const [historie, setHistorie] = useState<ObjektHistorie | null>(null);
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const laden = useCallback(async (suchTyp: string, suchId: string) => {
    if (!suchId.trim()) {
      setFehler('Bitte eine Objekt-ID eingeben.');
      return;
    }
    setLaedt(true);
    setFehler(null);
    try {
      setHistorie(await getObjektHistorie(suchTyp, suchId.trim()));
    } catch (error) {
      setFehler(getErrorMessage(error));
      setHistorie(null);
    } finally {
      setLaedt(false);
    }
  }, []);

  useEffect(() => {
    if (initialId) {
      laden(initialTyp, initialId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <span className="inline-flex items-center gap-2">
            <History className="h-5 w-5 text-primary-600" aria-hidden />
            Objekt-Historie — wer hat das geändert?
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="flex flex-col gap-2 sm:flex-row sm:items-end"
          onSubmit={(event) => {
            event.preventDefault();
            laden(typ, id);
          }}
        >
          <div className="sm:w-52">
            <label htmlFor="audit-typ" className="block text-xs font-medium text-ink-muted">
              Objekttyp
            </label>
            <select
              id="audit-typ"
              value={typ}
              onChange={(event) => setTyp(event.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            >
              {ENTITAET_TYPEN.map((eintrag) => (
                <option key={eintrag.wert} value={eintrag.wert}>
                  {eintrag.label}
                </option>
              ))}
            </select>
          </div>
          <div className="flex-1">
            <label htmlFor="audit-id" className="block text-xs font-medium text-ink-muted">
              Objekt-ID (UUID)
            </label>
            <input
              id="audit-id"
              value={id}
              onChange={(event) => setId(event.target.value)}
              placeholder="z. B. 12345678-1234-1234-1234-123456789012"
              className="mt-1 min-h-[44px] w-full rounded-lg border border-ink-border px-3 py-2 font-mono text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
          </div>
          <Button type="submit" isLoading={laedt}>
            <Search className="mr-1 h-4 w-4" aria-hidden />
            Historie laden
          </Button>
        </form>

        <ErrorBanner message={fehler} className="mt-3" />

        {laedt && !historie ? (
          <div className="mt-4">
            <Spinner size="md" />
          </div>
        ) : historie ? (
          <div className="mt-4 space-y-3">
            <p className="text-sm text-ink-muted">
              {historie.gesamt}{' '}
              {historie.gesamt === 1 ? 'Eintrag' : 'Einträge'} für{' '}
              {historie.entitaet_typ}{' '}
              <span className="font-mono text-xs">{historie.entitaet_id}</span>
            </p>
            {historie.gesamt === 0 && (
              <p className="rounded border border-ink-border bg-surface-sunken p-3 text-sm text-ink">
                Keine Änderungen protokolliert. (Der Eintrag kann vor Einführung des Audit-Logs
                entstanden sein.)
              </p>
            )}
            <AuditTimelineList items={historie.items} />
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
};
