/**
 * ZertifikatePage (MS 13) - /zertifikate
 * TUEV/UVV, Erste Hilfe und Schulungen der Mitarbeiter mit Ablaufdatum. Ein
 * Zertifikat wird deaktiviert, nie geloescht; die Hinweisregel meldet
 * ablaufende Nachweise von selbst.
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, CheckCircle2, FileBadge, Plus } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, Spinner } from '../components/common';
import {
  createZertifikat,
  deactivateZertifikat,
  fetchZertifikate,
  getErrorMessage,
  getMitarbeiterOptionen,
} from '../services';
import { cn, formatDate } from '../utils';
import type { Zertifikat, ZertifikatStatus, ZertifikatTyp } from '../types';
import type { MitarbeiterOption } from '../services';

const TYPEN: { id: ZertifikatTyp; label: string }[] = [
  { id: 'tuev', label: 'TÜV' },
  { id: 'uvv', label: 'UVV' },
  { id: 'ersthelfer', label: 'Erste Hilfe' },
  { id: 'schulung', label: 'Schulung' },
  { id: 'sonstige', label: 'Sonstiges' },
];

const STATUS_KLASSE: Record<ZertifikatStatus, string> = {
  gueltig: 'bg-green-100 text-green-800',
  laeuft_ab: 'bg-amber-100 text-amber-800',
  abgelaufen: 'bg-red-100 text-red-800',
};

const STATUS_TEXT: Record<ZertifikatStatus, string> = {
  gueltig: 'gültig',
  laeuft_ab: 'läuft ab',
  abgelaufen: 'abgelaufen',
};

export const ZertifikatePage: React.FC = () => {
  const [zertifikate, setZertifikate] = useState<Zertifikat[]>([]);
  const [mitarbeiter, setMitarbeiter] = useState<MitarbeiterOption[]>([]);
  const [filter, setFilter] = useState<'alle' | 'bald'>('alle');
  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [formOffen, setFormOffen] = useState(false);
  const [neu, setNeu] = useState({
    mitarbeiter_id: '',
    typ: 'tuev' as ZertifikatTyp,
    bezeichnung: '',
    ausgestellt_am: '',
    gueltig_bis: '',
    notiz: '',
  });

  const laden = useCallback(async () => {
    setIsLoading(true);
    setFehler(null);
    try {
      const [liste, personen] = await Promise.all([fetchZertifikate(), getMitarbeiterOptionen()]);
      setZertifikate(liste);
      setMitarbeiter(personen);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void laden();
  }, [laden]);

  const anlegen = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy('anlegen');
    setFehler(null);
    setMeldung(null);
    try {
      await createZertifikat({
        mitarbeiter_id: neu.mitarbeiter_id,
        typ: neu.typ,
        bezeichnung: neu.bezeichnung,
        ausgestellt_am: neu.ausgestellt_am || null,
        gueltig_bis: neu.gueltig_bis || null,
        notiz: neu.notiz || null,
      });
      setMeldung('Zertifikat angelegt.');
      setFormOffen(false);
      setNeu({
        mitarbeiter_id: '',
        typ: 'tuev',
        bezeichnung: '',
        ausgestellt_am: '',
        gueltig_bis: '',
        notiz: '',
      });
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const deaktivieren = async (zertifikat: Zertifikat) => {
    setBusy(zertifikat.id);
    setFehler(null);
    setMeldung(null);
    try {
      await deactivateZertifikat(zertifikat.id);
      setMeldung('Zertifikat deaktiviert.');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const sichtbar = useMemo(
    () =>
      zertifikate.filter((zertifikat) =>
        filter === 'alle' ? true : zertifikat.status !== 'gueltig',
      ),
    [zertifikate, filter],
  );

  return (
    <MainLayout>
      <div className="mx-auto max-w-5xl space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-gray-900">Zertifikate</h1>
            <p className="mt-1 text-gray-600">
              Nachweise mit Ablaufdatum – TÜV, UVV, Erste Hilfe und Schulungen. Abgelaufene
              Nachweise werden deaktiviert, nicht gelöscht.
            </p>
          </div>
          <Button size="sm" onClick={() => setFormOffen((offen) => !offen)}>
            <Plus className="mr-2 h-4 w-4" />
            Zertifikat anlegen
          </Button>
        </div>

        {fehler && (
          <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{fehler}</p>
            </div>
          </div>
        )}
        {meldung && (
          <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
            <CheckCircle2 className="h-4 w-4" />
            {meldung}
          </div>
        )}

        {formOffen && (
          <Card variant="bordered">
            <CardHeader>
              <h2 className="text-lg font-semibold text-gray-900">Neues Zertifikat</h2>
            </CardHeader>
            <CardContent>
              <form onSubmit={anlegen} className="grid gap-3 sm:grid-cols-2">
                <label className="block text-sm sm:col-span-2">
                  <span className="font-medium text-gray-700">Mitarbeiter</span>
                  <select
                    required
                    value={neu.mitarbeiter_id}
                    onChange={(event) => setNeu({ ...neu, mitarbeiter_id: event.target.value })}
                    className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                  >
                    <option value="">wählen …</option>
                    {mitarbeiter.map((person) => (
                      <option key={person.id} value={person.id}>
                        {person.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-sm">
                  <span className="font-medium text-gray-700">Typ</span>
                  <select
                    value={neu.typ}
                    onChange={(event) =>
                      setNeu({ ...neu, typ: event.target.value as ZertifikatTyp })
                    }
                    className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                  >
                    {TYPEN.map((typ) => (
                      <option key={typ.id} value={typ.id}>
                        {typ.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-sm">
                  <span className="font-medium text-gray-700">Bezeichnung</span>
                  <input
                    required
                    value={neu.bezeichnung}
                    onChange={(event) => setNeu({ ...neu, bezeichnung: event.target.value })}
                    placeholder="Kranprüfung"
                    className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="font-medium text-gray-700">Ausgestellt am</span>
                  <input
                    type="date"
                    lang="de"
                    value={neu.ausgestellt_am}
                    onChange={(event) => setNeu({ ...neu, ausgestellt_am: event.target.value })}
                    className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="font-medium text-gray-700">Gültig bis (leer = unbefristet)</span>
                  <input
                    type="date"
                    lang="de"
                    value={neu.gueltig_bis}
                    onChange={(event) => setNeu({ ...neu, gueltig_bis: event.target.value })}
                    className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                  />
                </label>
                <label className="block text-sm sm:col-span-2">
                  <span className="font-medium text-gray-700">Notiz (optional)</span>
                  <input
                    value={neu.notiz}
                    onChange={(event) => setNeu({ ...neu, notiz: event.target.value })}
                    className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                  />
                </label>
                <div className="flex justify-end gap-2 sm:col-span-2">
                  <Button type="button" variant="ghost" size="sm" onClick={() => setFormOffen(false)}>
                    Abbrechen
                  </Button>
                  <Button type="submit" size="sm" isLoading={busy === 'anlegen'}>
                    Anlegen
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        )}

        {isLoading ? (
          <Spinner size="lg" className="py-12" />
        ) : (
          <Card variant="bordered">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-gray-900">Nachweise</h2>
                <div className="flex gap-1 text-sm">
                  {(['alle', 'bald'] as const).map((wert) => (
                    <button
                      key={wert}
                      type="button"
                      onClick={() => setFilter(wert)}
                      className={cn(
                        'rounded px-2 py-1 transition-colors',
                        filter === wert ? 'bg-gray-900 text-white' : 'text-gray-600 hover:bg-gray-100',
                      )}
                    >
                      {wert === 'alle' ? 'Alle' : 'Ablaufend/abgelaufen'}
                    </button>
                  ))}
                </div>
              </div>
            </CardHeader>
            <CardContent>
              {sichtbar.length === 0 ? (
                <div className="flex flex-col items-center gap-2 py-10 text-center text-gray-500">
                  <FileBadge className="h-8 w-8 text-gray-300" />
                  <p className="text-sm">Keine Zertifikate in dieser Ansicht.</p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[720px] border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-gray-200 text-left text-xs uppercase tracking-wide text-gray-500">
                        <th className="py-2 pr-3 font-medium">Mitarbeiter</th>
                        <th className="px-2 py-2 font-medium">Nachweis</th>
                        <th className="px-2 py-2 font-medium">Gültig bis</th>
                        <th className="px-2 py-2 font-medium">Status</th>
                        <th className="py-2 pl-2 text-right font-medium" />
                      </tr>
                    </thead>
                    <tbody>
                      {sichtbar.map((zertifikat) => (
                        <tr key={zertifikat.id} className="border-b border-gray-100">
                          <td className="py-2 pr-3 font-medium text-gray-900">
                            {zertifikat.mitarbeiter_vorname} {zertifikat.mitarbeiter_nachname}
                          </td>
                          <td className="px-2 py-2 text-gray-700">
                            {zertifikat.bezeichnung}
                            <span className="ml-2 text-xs text-gray-500">
                              {TYPEN.find((typ) => typ.id === zertifikat.typ)?.label ?? zertifikat.typ}
                            </span>
                          </td>
                          <td className="px-2 py-2 tabular-nums text-gray-700">
                            {zertifikat.gueltig_bis ? formatDate(zertifikat.gueltig_bis) : 'unbefristet'}
                          </td>
                          <td className="px-2 py-2">
                            <span
                              className={cn(
                                'rounded px-2 py-0.5 text-xs font-medium',
                                STATUS_KLASSE[zertifikat.status],
                              )}
                            >
                              {STATUS_TEXT[zertifikat.status]}
                              {zertifikat.tage_bis_ablauf !== null &&
                                zertifikat.tage_bis_ablauf >= 0 &&
                                ` (${zertifikat.tage_bis_ablauf} T.)`}
                            </span>
                          </td>
                          <td className="py-2 pl-2 text-right">
                            <Button
                              size="sm"
                              variant="ghost"
                              isLoading={busy === zertifikat.id}
                              onClick={() => void deaktivieren(zertifikat)}
                            >
                              Deaktivieren
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </MainLayout>
  );
};
