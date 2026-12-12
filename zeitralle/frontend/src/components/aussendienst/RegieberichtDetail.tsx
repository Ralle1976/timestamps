/**
 * RegieberichtDetail Component (MS 14)
 * Detailansicht eines Regieberichts: Bearbeitung nur im Status 'offen'
 * (RegieberichtForm), digitale Signatur (SignaturePad + Unterzeichner),
 * PDF-Download und GoBD-Storno mit Pflicht-Grund.
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { ArrowLeft, Download, FileSignature, PenTool } from 'lucide-react';

import {
  Button, Card, CardContent, CardHeader, CardTitle, ConfirmDialog, Spinner,
} from '../common';
import { SignaturePad } from './SignaturePad';
import { RegieberichtForm } from './RegieberichtForm';
import {
  fetchRegiebericht,
  fetchRegieberichtPdf,
  getErrorMessage,
  signRegiebericht,
  stornoRegiebericht,
} from '../../services';
import { useAuth } from '../../hooks';
import type { Regiebericht } from '../../types';

interface Props {
  berichtId: string;
  onZurueck: () => void;
}

const STATUS_CHIP: Record<string, { label: string; klasse: string }> = {
  offen: { label: 'Offen', klasse: 'bg-yellow-100 text-yellow-800' },
  signiert: { label: 'Signiert', klasse: 'bg-green-100 text-green-800' },
  storniert: { label: 'Storniert', klasse: 'bg-red-100 text-red-700' },
};

export const RegieberichtDetail: React.FC<Props> = ({ berichtId, onZurueck }) => {
  const { isAdmin } = useAuth();
  const [bericht, setBericht] = useState<Regiebericht | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [signaturOffen, setSignaturOffen] = useState(false);
  const [signaturPng, setSignaturPng] = useState('');
  const [unterzeichner, setUnterzeichner] = useState('');
  const [stornoOffen, setStornoOffen] = useState(false);

  const ladeBericht = useCallback(async () => {
    setIsLoading(true);
    try {
      const geladen = await fetchRegiebericht(berichtId);
      setBericht(geladen);
      setFehler(null);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [berichtId]);

  useEffect(() => {
    void ladeBericht();
  }, [ladeBericht]);

  const signiere = async () => {
    if (signaturPng === '') {
      toast.error('Bitte zuerst unterschreiben.');
      return;
    }
    if (unterzeichner.trim().length < 2) {
      toast.error('Bitte Name des Unterzeichners angeben.');
      return;
    }
    setBusy(true);
    setSignaturOffen(false);
    try {
      const signiert = await signRegiebericht(berichtId, {
        unterschrift_png: signaturPng,
        unterzeichner_name: unterzeichner.trim(),
      });
      setBericht(signiert);
      toast.success('Regiebericht digital signiert.');
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const ladePdf = async () => {
    setBusy(true);
    try {
      const blob = await fetchRegieberichtPdf(berichtId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = (bericht?.bericht_nummer ?? 'regiebericht') + '.pdf';
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const storniere = async (grund?: string) => {
    if (!grund) return;
    setBusy(true);
    try {
      await stornoRegiebericht(berichtId, grund);
      toast.success('Regiebericht storniert (GoBD-Audit).');
      await ladeBericht();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (isLoading && !bericht) {
    return (
      <Card>
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }
  if (fehler && !bericht) {
    return (
      <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        <p>{fehler}</p>
        <Button variant="secondary" size="sm" className="mt-2" onClick={() => void ladeBericht()}>
          Erneut versuchen
        </Button>
      </div>
    );
  }
  if (!bericht) return null;

  const istOffen = bericht.status === 'offen';
  const chip = STATUS_CHIP[bericht.status] ?? STATUS_CHIP.offen;

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onZurueck}
              aria-label="Zurück zur Liste"
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md p-1 text-ink-muted hover:bg-surface-sunken"
            >
              <ArrowLeft className="h-5 w-5" />
            </button>
            <CardTitle>{bericht.bericht_nummer}</CardTitle>
            <span className={'rounded-full px-2 py-0.5 text-xs font-medium ' + chip.klasse}>
              {chip.label}
            </span>
          </div>
          <Button variant="secondary" size="sm" onClick={() => void ladePdf()} disabled={busy}>
            <Download className="mr-1 h-4 w-4" />
            PDF
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {istOffen ? (
          <RegieberichtForm bericht={bericht} onGespeichert={setBericht} />
        ) : (
          <div className="space-y-3">
            <h3 className="text-lg font-semibold text-ink">{bericht.titel}</h3>
            {(bericht.ist_produktiv !== undefined ||
              bericht.uebernachtung ||
              bericht.kilometer) && (
              <div className="flex flex-wrap gap-2 text-xs">
                {bericht.ist_produktiv !== undefined && (
                  <span className="rounded border border-ink-border bg-surface-canvas px-2 py-0.5 font-medium text-ink">
                    {bericht.ist_produktiv ? 'Produktiv' : 'Unproduktiv'}
                  </span>
                )}
                {bericht.uebernachtung && (
                  <span className="rounded border border-primary-600/30 bg-primary-50 px-2 py-0.5 font-medium text-primary-700">
                    Übernachtung
                  </span>
                )}
                {bericht.kilometer && (
                  <span className="rounded border border-ink-border bg-surface-canvas px-2 py-0.5 font-medium tabular-nums text-ink">
                    {bericht.kilometer} km
                  </span>
                )}
              </div>
            )}
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-ink-border text-start text-ink-muted">
                  <th className="py-1 pe-2">Pos</th>
                  <th className="py-1 pe-2">Beschreibung</th>
                  <th className="py-1 pe-2 text-end">Menge</th>
                  <th className="py-1 pe-2">Einheit</th>
                  <th className="py-1 pe-2 text-end">Einzelpreis</th>
                </tr>
              </thead>
              <tbody>
                {(bericht.positionen ?? []).map((position, index) => (
                  <tr key={index} className="border-b border-ink-border">
                    <td className="py-1 pe-2 tabular-nums text-ink-muted">{index + 1}</td>
                    <td className="py-1 pe-2">{position.beschreibung}</td>
                    <td className="py-1 pe-2 text-end tabular-nums">{position.menge ?? '-'}</td>
                    <td className="py-1 pe-2">{position.einheit ?? '-'}</td>
                    <td className="py-1 pe-2 text-end tabular-nums">{position.einzelpreis ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {bericht.material_notiz && (
              <p className="text-sm text-ink-muted">
                <span className="font-medium text-ink">Material-/Foto-Notiz:</span> {bericht.material_notiz}
              </p>
            )}
          </div>
        )}

        <div className="mt-6 border-t border-gray-200 pt-4">
          <h3 className="text-sm font-semibold text-gray-900">Kunden-Signatur</h3>
          <p className="text-sm text-gray-500">
            Direkt beim Kunden im Browser unterschreiben — Zeitstempel und Nachweis-Hash setzt der Server.
          </p>
          {bericht.unterzeichner_name && (
            <p className="mt-2 text-sm text-gray-700">
              <span className="font-medium">Unterzeichner:</span> {bericht.unterzeichner_name}
              {bericht.unterschrift_zeitpunkt && (
                <span> · {new Date(bericht.unterschrift_zeitpunkt).toLocaleString('de-DE')}</span>
              )}
            </p>
          )}
          {istOffen && !signaturOffen && (
            <Button className="mt-3" onClick={() => setSignaturOffen(true)}>
              <PenTool className="mr-1 h-4 w-4" />
              Signieren
            </Button>
          )}
          {istOffen && signaturOffen && (
            <div className="mt-3 space-y-3" data-testid="signatur-flow">
              <SignaturePad onChange={setSignaturPng} disabled={busy} />
              <input
                type="text"
                aria-label="Name des Unterzeichners"
                placeholder="Name des Unterzeichners"
                value={unterzeichner}
                onChange={(e) => setUnterzeichner(e.target.value)}
                maxLength={200}
                className="min-h-[44px] w-full max-w-md rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
              />
              <div className="flex gap-2">
                <Button
                  onClick={() => void signiere()}
                  disabled={busy || signaturPng === '' || unterzeichner.trim().length < 2}
                >
                  <FileSignature className="mr-1 h-4 w-4" />
                  Signieren & fixieren
                </Button>
                <Button variant="secondary" onClick={() => setSignaturOffen(false)}>
                  Abbrechen
                </Button>
              </div>
            </div>
          )}
          {bericht.status === 'storniert' && bericht.storno_grund && (
            <p className="mt-2 text-sm text-red-600">
              <span className="font-medium">Storno-Grund:</span> {bericht.storno_grund}
            </p>
          )}
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {isAdmin && (
            <Button variant="secondary" onClick={() => setStornoOffen(true)} disabled={busy}>
              Storno
            </Button>
          )}
        </div>

        <ConfirmDialog
          isOpen={stornoOffen}
          title="Regiebericht stornieren?"
          message="Storno statt Löschung (GoBD): Der Bericht bleibt mit Vermerk sichtbar. Grund ist Pflicht."
          confirmLabel="Stornieren"
          reasonRequired
          isLoading={busy}
          onConfirm={(grund) => void storniere(grund)}
          onCancel={() => setStornoOffen(false)}
        />
      </CardContent>
    </Card>
  );
};
