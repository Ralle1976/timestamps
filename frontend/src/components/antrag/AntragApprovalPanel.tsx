/**
 * AntragApprovalPanel Component
 * Genehmigen / Ablehnen / Gegenvorschlag für Admins und Kolonnenführer
 * mit Prüf-Kontext (Resturlaub, Beschäftigungsstatus/Austritt, Team-Kollisionen),
 * DE-Datumsformat und verbindlichem Bestätigungsdialog vor Genehmigung.
 */

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { MessageSquare, RefreshCw, ShieldCheck } from 'lucide-react';
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ConfirmDialog,
  InlineAlert,
  Spinner,
} from '../common';
import { useAntrag } from '../../hooks';
import { useI18n } from '../../i18n';
import { getAntraege, getAntragKontext, getErrorMessage } from '../../services';
import { formatDate } from '../../utils';
import toast from 'react-hot-toast';
import type { AntragPruefKontext, AntragResponse, ApplicationType } from '../../types';
import { ANTRAG_TYP_LABELS } from './antragLabels';
import { AntragAuswahl } from './AntragAuswahl';
import { AntragGenehmigungsSperre } from './AntragGenehmigungsSperre';
import { AntragGenehmigtStornoSection } from './AntragGenehmigtStornoSection';
import { AntragKontextZusammenfassung } from './AntragKontextZusammenfassung';
import { AntragPruefKontextCard, AntragWarnhinweise } from './AntragPruefKontextCard';
import { gegenvorschlagMoeglich, hatKritischeWarnung, pruefKontextFuerAntrag, statusAnzeige } from './antragPruefKontext';

const COUNTER_TYPES: Array<{ value: ApplicationType; label: string }> = [
  { value: 'urlaub', label: 'Urlaub (U)' },
  { value: 'fza', label: 'Überstundenabbau (ÜA)' },
  { value: 'sonderurlaub', label: 'Sonderurlaub (SF)' },
  { value: 'unbezahlt', label: 'Unbezahlte Freistellung (SF)' },
];

export const AntragApprovalPanel: React.FC = () => {
  const { approve, reject, proposeCounter, isProcessing } = useAntrag();
  const { t } = useI18n();
  const [antragId, setAntragId] = useState('');
  const [ansicht, setAnsicht] = useState<'offen' | 'genehmigt'>('offen');
  const [openRequests, setOpenRequests] = useState<AntragResponse[]>([]);
  const [loadingOpen, setLoadingOpen] = useState(true);
  const [kontext, setKontext] = useState<AntragPruefKontext | null>(null);
  const [loadingKontext, setLoadingKontext] = useState(false);
  const [kontextErrorState, setKontextErrorState] = useState<{
    antragId: string;
    message: string;
  } | null>(null);
  const [confirmApproveOpen, setConfirmApproveOpen] = useState(false);
  const [ablehnungsgrund, setAblehnungsgrund] = useState('');
  const [showCounter, setShowCounter] = useState(false);
  const [counterTyp, setCounterTyp] = useState<ApplicationType>('urlaub');
  const [counterVon, setCounterVon] = useState('');
  const [counterBis, setCounterBis] = useState('');
  const [counterGrund, setCounterGrund] = useState('');
  const [panelError, setPanelError] = useState<string | null>(null);
  const genehmigenRef = useRef<HTMLButtonElement>(null);
  const genehmigtRef = useRef<string | null>(null);
  const kontextSeqRef = useRef(0);
  const [fokusNachGenehmigung, setFokusNachGenehmigung] = useState(false);

  const loadOpen = useCallback(async () => {
    setLoadingOpen(true);
    try {
      const list = await getAntraege({ alle: true, statusFilter: 'offen' });
      setOpenRequests(list);
      setAntragId((prev) => {
        if (prev && list.some((r) => r.id === prev)) return prev;
        return list.length > 0 ? list[0].id : '';
      });
    } catch {
      setOpenRequests([]);
      setAntragId('');
    } finally {
      setLoadingOpen(false);
    }
  }, []);

  useEffect(() => {
    void loadOpen();
  }, [loadOpen]);

  const trimmedId = antragId.trim();
  const idLooksValid = trimmedId.length >= 32;
  const selectedRequest = openRequests.find((r) => r.id === trimmedId) ?? null;
  const aktiverKontext = pruefKontextFuerAntrag(kontext, trimmedId);
  const aktiverKontextError =
    kontextErrorState && kontextErrorState.antragId === trimmedId
      ? kontextErrorState.message
      : null;
  const kontextLaedt =
    loadingKontext || (idLooksValid && aktiverKontext === null && aktiverKontextError === null);

  // Ein "Trotzdem" gibt es hier nicht: das Backend verweigert die Genehmigung (409), wegen
  // gebuchter Tage (#217) oder der Beschäftigung (#116). Ob, sagt erst der Kontext – solange er
  // lädt, bleibt der Knopf lahm. Scheitert das Laden, geht der Knopf wieder: der Server lehnt
  // dann mit dem Grund ab, und der steht in der Meldung.
  const beschaeftigungsSperre = kontext?.beschaeftigungs_sperre_grund ?? null;
  const genehmigungGesperrt = beschaeftigungsSperre !== null || kontext?.genehmigung_geblockt === true;
  const genehmigenLahm = !idLooksValid || isProcessing || genehmigungGesperrt || loadingKontext;
  // Wem die Beschäftigung fehlt, dem ist auch mit einem Gegenvorschlag nicht geholfen.
  const gegenvorschlagLahm = !idLooksValid || isProcessing || !gegenvorschlagMoeglich(kontext);

  // Nach einer Genehmigung springt die Auswahl auf den nächsten Antrag und hält Genehmigen lahm,
  // bis dessen Kontext da ist. Ein lahm gelegter Knopf mit Fokus gibt den Fokus an die Seite her:
  // der Fokus aus dem Dialog kommt zurück, sobald der Knopf wieder geht.
  useEffect(() => {
    if (!fokusNachGenehmigung || genehmigenLahm) return;
    setFokusNachGenehmigung(false);
    genehmigenRef.current?.focus({ preventScroll: true });
  }, [fokusNachGenehmigung, genehmigenLahm]);

  // Bleibt die Auswahl nach dem Nachladen auf demselben Antrag, gibt es keinen nächsten: nichts zurückzuholen.
  useEffect(() => {
    if (genehmigtRef.current === trimmedId) genehmigtRef.current = null;
  }, [openRequests, trimmedId]);

  useEffect(() => {
    setConfirmApproveOpen(false);
    const seq = ++kontextSeqRef.current;
    if (!idLooksValid) {
      genehmigtRef.current = null;
      setKontext(null);
      setKontextErrorState(null);
      setLoadingKontext(false);
      return;
    }
    const controller = new AbortController();
    setKontext(null);
    setLoadingKontext(true);
    if (genehmigtRef.current !== null) {
      genehmigtRef.current = null;
      setFokusNachGenehmigung(true);
    }
    setKontextErrorState(null);
    getAntragKontext(trimmedId, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted && seq === kontextSeqRef.current) {
          setKontext(res);
        }
      })
      .catch((err) => {
        if (controller.signal.aborted || seq !== kontextSeqRef.current) return;
        const aborted =
          typeof err === 'object' &&
          err !== null &&
          ((err as { name?: string }).name === 'CanceledError' ||
            (err as { code?: string }).code === 'ERR_CANCELED' ||
            (err as { name?: string }).name === 'AbortError');
        if (!aborted) {
          setKontext(null);
          setKontextErrorState({ antragId: trimmedId, message: getErrorMessage(err) });
        }
      })
      .finally(() => {
        if (!controller.signal.aborted && seq === kontextSeqRef.current) {
          setLoadingKontext(false);
        }
      });
    return () => controller.abort();
  }, [idLooksValid, trimmedId]);

  const handleConfirmApprove = async () => {
    setPanelError(null);
    try {
      const updated = await approve(trimmedId);
      setConfirmApproveOpen(false);
      genehmigtRef.current = trimmedId;
      toast.success(
        `Antrag (${ANTRAG_TYP_LABELS[updated.typ] ?? updated.typ}) vom ${formatDate(updated.von_datum)} genehmigt`
      );
      await loadOpen();
    } catch (error) {
      setConfirmApproveOpen(false);
      setPanelError(getErrorMessage(error));
    }
  };

  const handleReject = async () => {
    setPanelError(null);
    if (!ablehnungsgrund.trim()) {
      setPanelError('Ablehnungsgrund ist erforderlich (Backend-Validierung).');
      return;
    }
    try {
      const updated = await reject(trimmedId, ablehnungsgrund.trim());
      toast.success(`Antrag (${ANTRAG_TYP_LABELS[updated.typ] ?? updated.typ}) abgelehnt`);
      setAblehnungsgrund('');
      await loadOpen();
    } catch (error) {
      setPanelError(getErrorMessage(error));
    }
  };

  const handleProposeCounter = async () => {
    setPanelError(null);
    if (!counterVon || !counterBis || counterBis < counterVon) {
      setPanelError('Bitte gültigen Gegenvorschlag-Zeitraum angeben.');
      return;
    }
    if (counterGrund.trim().length < 5) {
      setPanelError(t('antraege.counter.reasonMinHint'));
      return;
    }
    try {
      await proposeCounter(trimmedId, {
        von_datum: counterVon,
        bis_datum: counterBis,
        typ: counterTyp,
        grund: counterGrund.trim(),
      });
      toast.success(t('antraege.counter.submitProposal'));
      setCounterVon('');
      setCounterBis('');
      setCounterGrund('');
      setShowCounter(false);
      await loadOpen();
    } catch (error) {
      setPanelError(getErrorMessage(error));
    }
  };

  const statusInfo = statusAnzeige(aktiverKontext, selectedRequest);
  const hasCriticalWarning = hatKritischeWarnung(aktiverKontext);

  return (
    <Card variant="elevated">
      <CardHeader>
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-primary-ink" aria-hidden="true" />
          <CardTitle>Antrag prüfen (Genehmigen / Ablehnen / Gegenvorschlag)</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <InlineAlert variant="info" className="mb-4">
          Offenen Mitarbeiter-Antrag auswählen und Kontextdaten (Resturlaub, Beschäftigungsstatus,
          Team-Kollisionen, eigene Überschneidungen) vor der Bestätigung prüfen. Bereits genehmigte
          Anträge lassen sich im Reiter „Genehmigte Anträge“ mit Begründung stornieren (GoBD).
          Krankmeldungen sind Anzeigen (§5 EFZG).
        </InlineAlert>

        <div className="mb-4 flex flex-wrap gap-2 border-b border-ink-border pb-2" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={ansicht === 'offen'}
            data-testid="approval-tab-offen"
            onClick={() => setAnsicht('offen')}
            className={`min-h-[44px] rounded-md px-3.5 py-2 text-sm font-medium transition-colors ${
              ansicht === 'offen'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            Offene Anträge ({openRequests.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={ansicht === 'genehmigt'}
            data-testid="approval-tab-genehmigt"
            onClick={() => setAnsicht('genehmigt')}
            className={`min-h-[44px] rounded-md px-3.5 py-2 text-sm font-medium transition-colors ${
              ansicht === 'genehmigt'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            Genehmigte Anträge (Storno)
          </button>
        </div>

        {ansicht === 'genehmigt' ? (
          <AntragGenehmigtStornoSection />
        ) : (
        <div className="space-y-4">
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label htmlFor="approval-select" className="block text-sm font-medium text-ink">
                Offene Anträge ({openRequests.length})
              </label>
              <button
                type="button"
                onClick={() => void loadOpen()}
                className="inline-flex min-h-[36px] items-center gap-1 text-xs font-medium text-primary-ink hover:underline"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Aktualisieren
              </button>
            </div>
            {loadingOpen ? (
              <Spinner size="sm" />
            ) : openRequests.length > 0 ? (
              <AntragAuswahl
                openRequests={openRequests}
                value={antragId}
                onChange={setAntragId}
              />
            ) : (
              <p className="rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs text-ink-muted">
                Aktuell liegen keine offenen Anträge zur Entscheidung vor.
              </p>
            )}
          </div>

          {selectedRequest && (
            <AntragPruefKontextCard
              kontext={aktiverKontext}
              selectedRequest={selectedRequest}
              statusInfo={statusInfo}
              loadingKontext={kontextLaedt}
              kontextError={aktiverKontextError}
            />
          )}

          <div>
            <label htmlFor="approval-grund" className="mb-1 block text-sm font-medium text-ink">
              Ablehnungsgrund (nur bei Ablehnen, Pflicht)
            </label>
            <textarea
              id="approval-grund"
              value={ablehnungsgrund}
              onChange={(e) => setAblehnungsgrund(e.target.value)}
              maxLength={500}
              rows={2}
              className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
            />
          </div>

          {showCounter && (
            <div className="zr-schichtkante-akzent space-y-3 rounded-lg border border-ink-border bg-surface-canvas p-3.5">
              <p className="text-sm font-semibold text-ink">{t('antraege.counter.proposeTitle')}</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                  <span>{t('antraege.counter.newType')}</span>
                  <select
                    value={counterTyp}
                    onChange={(e) => setCounterTyp(e.target.value as ApplicationType)}
                    className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm text-ink"
                  >
                    {COUNTER_TYPES.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                  <span>{t('antraege.counter.newFrom')}</span>
                  <input
                    type="date"
                    value={counterVon}
                    onChange={(e) => setCounterVon(e.target.value)}
                    className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                  <span>{t('antraege.counter.newTo')}</span>
                  <input
                    type="date"
                    value={counterBis}
                    min={counterVon || undefined}
                    onChange={(e) => setCounterBis(e.target.value)}
                    className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
                  />
                </label>
              </div>
              <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
                <span>{t('antraege.counter.reasonLabel')}</span>
                <textarea
                  value={counterGrund}
                  onChange={(e) => setCounterGrund(e.target.value)}
                  rows={2}
                  minLength={5}
                  className="w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                />
              </label>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  disabled={!idLooksValid || isProcessing || counterGrund.trim().length < 5}
                  isLoading={isProcessing}
                  onClick={() => void handleProposeCounter()}
                >
                  {t('antraege.counter.submitProposal')}
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={() => setShowCounter(false)}>
                  {t('common.cancel')}
                </Button>
              </div>
            </div>
          )}

          {panelError && <InlineAlert variant="danger">{panelError}</InlineAlert>}

          {genehmigungGesperrt && kontext && (
            <AntragGenehmigungsSperre kontext={kontext} antrag={selectedRequest} />
          )}

          <div className="flex flex-wrap gap-2">
            <Button
              ref={genehmigenRef}
              variant="success"
              data-testid="approval-open-confirm-btn"
              aria-describedby={genehmigungGesperrt ? 'approval-gesperrt-hinweis' : undefined}
              onClick={() => {
                setPanelError(null);
                setConfirmApproveOpen(true);
              }}
              disabled={genehmigenLahm}
              isLoading={isProcessing}
            >
              Genehmigen
            </Button>
            <Button
              variant="secondary"
              onClick={() => setShowCounter((v) => !v)}
              disabled={gegenvorschlagLahm}
            >
              <MessageSquare className="me-1.5 h-4 w-4" aria-hidden="true" />
              {t('antraege.counter.proposeBtn')}
            </Button>
            <Button
              variant="danger"
              onClick={handleReject}
              disabled={!idLooksValid || isProcessing}
            >
              Ablehnen
            </Button>
          </div>
        </div>
        )}
      </CardContent>

      <ConfirmDialog
        isOpen={confirmApproveOpen && selectedRequest !== null}
        title={
          hasCriticalWarning
            ? 'Antrag trotz Warnhinweis genehmigen?'
            : 'Antrag endgültig genehmigen?'
        }
        message={
          selectedRequest ? (
            <>
              {aktiverKontext?.mitarbeiter_name ?? selectedRequest.mitarbeiter_name ?? 'Mitarbeiter'} ·{' '}
              {ANTRAG_TYP_LABELS[selectedRequest.typ] ?? selectedRequest.typ} (
              <span className="whitespace-nowrap">
                {formatDate(selectedRequest.von_datum)} – {formatDate(selectedRequest.bis_datum)}
              </span>
              )
            </>
          ) : (
            ''
          )
        }
        confirmLabel={hasCriticalWarning ? 'Trotzdem genehmigen' : 'Ja, genehmigen'}
        cancelLabel="Abbrechen"
        confirmVariant="success"
        isLoading={isProcessing}
        onConfirm={() => void handleConfirmApprove()}
        onCancel={() => setConfirmApproveOpen(false)}
      >
        {selectedRequest && (
          <div className="space-y-2.5 text-xs" data-testid="approval-confirm-summary">
            <AntragKontextZusammenfassung
              kontext={aktiverKontext}
              antrag={selectedRequest}
              statusLabel={statusInfo.label}
            />
            {aktiverKontext && aktiverKontext.warnungen.length > 0 && (
              <InlineAlert
                variant={hasCriticalWarning ? 'danger' : 'warning'}
                title={`Warnhinweise (${aktiverKontext.warnungen.length})`}
              >
                <AntragWarnhinweise warnungen={aktiverKontext.warnungen} />
              </InlineAlert>
            )}
          </div>
        )}
      </ConfirmDialog>
    </Card>
  );
};
