/**
 * RegieberichtPage (MS 14)
 * Digitale Kunden-Regieberichte: Liste mit Status-Filter, Anlage
 * (Auftrag + Titel + Material-/Foto-Notiz) und Detailansicht mit
 * Touch-/Maus-Signatur. Nur aktiv mit Mandanten-Flag (Aussendienst Pro).
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Plus } from 'lucide-react';

import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, InlineAlert, Spinner } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { useAuth } from '../hooks';
import { RegieberichtDetail } from '../components/aussendienst/RegieberichtDetail';
import {
  createRegiebericht,
  fetchAussendienstStatus,
  fetchRegieberichte,
  getAuftraege,
  getErrorMessage,
} from '../services';
import type { Auftrag, AussendienstStatus, Regiebericht } from '../types';

export const RegieberichtPage: React.FC = () => {
  const { user } = useAuth();
  const isReadonly = user?.rolle === 'pruefer_readonly';
  const [status, setStatus] = useState<AussendienstStatus | null>(null);
  const [liste, setListe] = useState<Regiebericht[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [ausgewaehlt, setAusgewaehlt] = useState<string | null>(null);
  const [erstellOffen, setErstellOffen] = useState(false);

  const [auftragId, setAuftragId] = useState('');
  const [titel, setTitel] = useState('');
  const [notiz, setNotiz] = useState('');
  const [busy, setBusy] = useState(false);
  const [auftraege, setAuftraege] = useState<Auftrag[]>([]);

  const lade = useCallback(async () => {
    setIsLoading(true);
    try {
      const neuerStatus = await fetchAussendienstStatus();
      setStatus(neuerStatus);
      if (!neuerStatus.aktiv) {
        setListe([]);
        setAuftraege([]);
        setFehler(null);
        return;
      }
      const [berichte, auftraegeListe] = await Promise.all([
        fetchRegieberichte(),
        getAuftraege(),
      ]);
      setListe(berichte);
      setAuftraege(auftraegeListe.filter((a) => a.is_active && a.typ !== 'intern'));
      setFehler(null);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void lade();
  }, [lade]);

  const erstelle = async () => {
    if (auftragId === '' || titel.trim().length < 1) {
      toast.error('Bitte Auftrag und Titel angeben.');
      return;
    }
    setBusy(true);
    try {
      const neu = await createRegiebericht({
        auftrag_id: auftragId,
        titel: titel.trim(),
        material_notiz: notiz.trim() || undefined,
      });
      toast.success('Regiebericht ' + neu.bericht_nummer + ' angelegt.');
      setErstellOffen(false);
      setTitel('');
      setNotiz('');
      setAusgewaehlt(neu.id);
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (isLoading && status === null) {
    return (
      <MainLayout>
        <div className="mx-auto max-w-3xl">
          <Spinner size="lg" className="py-12" />
        </div>
      </MainLayout>
    );
  }

  if (status && !status.aktiv) {
    return (
      <MainLayout>
        <div className="mx-auto max-w-3xl space-y-6">
          <h1 className="text-2xl font-semibold text-ink sm:text-3xl">Regieberichte</h1>
          <InlineAlert variant="info">
            Aussendienst Pro ist für diesen Mandanten nicht aktiviert. Ein Admin kann das
            Modul unter Einstellungen einschalten (auch per Branchen-Preset).
          </InlineAlert>
        </div>
      </MainLayout>
    );
  }

  return (
    <MainLayout>
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-2xl font-semibold text-ink sm:text-3xl">Regieberichte</h1>
          <div className="flex flex-wrap items-center gap-2">
            <ScenarioPickerLauncher variant="compact" initialCategory="auftraege" buttonLabel="Assistent" />
            {!isReadonly && !erstellOffen && ausgewaehlt === null && (
              <Button onClick={() => setErstellOffen(true)}>
                <Plus className="me-1 h-4 w-4" aria-hidden="true" />
                Neuer Bericht
              </Button>
            )}
          </div>
        </div>

        {fehler && <InlineAlert variant="danger">{fehler}</InlineAlert>}

        {ausgewaehlt !== null ? (
          <RegieberichtDetail berichtId={ausgewaehlt} onZurueck={() => setAusgewaehlt(null)} />
        ) : erstellOffen ? (
          <Card>
            <CardHeader>
              <CardTitle>Neuer Regiebericht</CardTitle>
            </CardHeader>
            <CardContent>
              <label htmlFor="rb-neu-auftrag" className="block text-sm font-medium text-ink">
                Auftrag
              </label>
              <select
                id="rb-neu-auftrag"
                value={auftragId}
                onChange={(e) => setAuftragId(e.target.value)}
                className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
              >
                <option value="">Bitte wählen…</option>
                {auftraege.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
              <div className="mt-3">
                <label htmlFor="rb-neu-titel" className="block text-sm font-medium text-ink">
                  Titel
                </label>
                <input
                  id="rb-neu-titel"
                  type="text"
                  value={titel}
                  onChange={(e) => setTitel(e.target.value)}
                  maxLength={200}
                  className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                />
              </div>
              <div className="mt-3">
                <label htmlFor="rb-neu-notiz" className="block text-sm font-medium text-ink">
                  Material-/Foto-Notiz (optional)
                </label>
                <textarea
                  id="rb-neu-notiz"
                  value={notiz}
                  onChange={(e) => setNotiz(e.target.value)}
                  maxLength={5000}
                  rows={2}
                  className="mt-1 w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                />
              </div>
              <div className="mt-4 flex gap-2">
                <Button onClick={() => void erstelle()} disabled={busy}>
                  {busy ? 'Legt an…' : 'Anlegen'}
                </Button>
                <Button variant="secondary" onClick={() => setErstellOffen(false)}>
                  Abbrechen
                </Button>
              </div>
            </CardContent>
          </Card>
        ) : (
          <>
            {liste.length === 0 ? (
              <EmptyState
                title="Noch keine Regieberichte"
                description="Erstellen Sie einen digitalen Kunden-Regiebericht inklusive Touch-Signatur und PDF."
                actionLabel={isReadonly ? undefined : 'Neuer Bericht'}
                onAction={isReadonly ? undefined : () => setErstellOffen(true)}
              />
            ) : (
              liste.map((bericht) => (
                <button
                  key={bericht.id}
                  type="button"
                  onClick={() => setAusgewaehlt(bericht.id)}
                  data-testid={'regiebericht-' + bericht.bericht_nummer}
                  className="zr-schichtkante-ruht min-h-[48px] w-full rounded-lg border border-ink-border bg-surface p-4 text-start transition-colors hover:border-primary-600 hover:bg-primary-50/40"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="font-medium text-ink">
                        {bericht.bericht_nummer} · {bericht.titel}
                      </p>
                      <p className="text-sm tabular-nums text-ink-muted">
                        {bericht.created_at && new Date(bericht.created_at).toLocaleDateString('de-DE')}
                        {bericht.unterzeichner_name ? ' · signiert von ' + bericht.unterzeichner_name : ''}
                      </p>
                    </div>
                    <span className={'shrink-0 rounded border px-2 py-0.5 text-xs font-medium ' + CHIP_KLASSE[bericht.status]}>
                      {STATUS_LABEL[bericht.status]}
                    </span>
                  </div>
                </button>
              ))
            )}
          </>
        )}
      </div>
    </MainLayout>
  );
};

const STATUS_LABEL: Record<string, string> = {
  offen: 'Offen',
  signiert: 'Signiert',
  storniert: 'Storniert',
};

const CHIP_KLASSE: Record<string, string> = {
  offen: 'bg-yellow-100 text-yellow-800',
  signiert: 'bg-green-100 text-green-800',
  storniert: 'bg-red-100 text-red-700',
};
