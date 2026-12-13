/**
 * MeineKorrekturen — Mitarbeiter-Sicht auf die eigenen Antraege.
 * Offene Rueckfragen koennen beantwortet, Arbeitgeber-Gegenvorschlaege
 * angenommen/abgelehnt und offene Antraege zurueckgezogen werden.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Check, ClipboardList, MessageSquare, RefreshCw, Undo2, X } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorBanner, Spinner } from '../common';
import { formatDateTime } from '../../utils';
import {
  acceptKorrekturGegenvorschlag,
  antworteKorrektur,
  getEigeneKorrekturen,
  getErrorMessage,
  rejectKorrekturGegenvorschlag,
  zieheKorrekturZurueck,
} from '../../services';
import { useI18n } from '../../i18n';
import toast from 'react-hot-toast';
import { AktionDialog } from './AktionDialog';
import { KorrekturDiff, KorrekturStatusChip } from './KorrekturBausteine';
import { formatKorrekturWert } from './korrekturFormat';
import { TimezoneBadge } from '../time/TimezoneBadge';
import type { KorrekturAntrag, KorrekturListe } from '../../types';

interface MeineKorrekturenProps {
  reloadKey?: number;
  onZaehlerChange?: () => void;
}

export const MeineKorrekturen: React.FC<MeineKorrekturenProps> = ({
  reloadKey = 0,
  onZaehlerChange,
}) => {
  const { t } = useI18n();
  const [liste, setListe] = useState<KorrekturListe | null>(null);
  const [laedt, setLaedt] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [antwortFuer, setAntwortFuer] = useState<KorrekturAntrag | null>(null);
  const [ablehnenFuer, setAblehnenFuer] = useState<KorrekturAntrag | null>(null);
  const [busy, setBusy] = useState(false);

  const laden = useCallback(async () => {
    setLaedt(true);
    setFehler(null);
    try {
      setListe(await getEigeneKorrekturen());
    } catch (error) {
      setFehler(getErrorMessage(error));
      setListe(null);
    } finally {
      setLaedt(false);
    }
  }, []);

  useEffect(() => {
    laden();
  }, [laden, reloadKey]);

  const antworten = async (antrag: KorrekturAntrag, antwort: string) => {
    setBusy(true);
    try {
      await antworteKorrektur(antrag.id, antwort);
      toast.success('Antwort gesendet — der Antrag liegt wieder in der Inbox');
      setAntwortFuer(null);
      await laden();
      onZaehlerChange?.();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const zurueckziehen = async (antrag: KorrekturAntrag) => {
    setBusy(true);
    try {
      await zieheKorrekturZurueck(antrag.id);
      toast.success('Antrag zurückgezogen');
      await laden();
      onZaehlerChange?.();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const gegenAnnehmen = async (antrag: KorrekturAntrag) => {
    setBusy(true);
    try {
      await acceptKorrekturGegenvorschlag(antrag.id);
      toast.success('Gegenvorschlag angenommen');
      await laden();
      onZaehlerChange?.();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const gegenAblehnen = async (antrag: KorrekturAntrag, grund: string) => {
    setBusy(true);
    try {
      await rejectKorrekturGegenvorschlag(antrag.id, grund);
      toast.success('Gegenvorschlag abgelehnt');
      setAblehnenFuer(null);
      await laden();
      onZaehlerChange?.();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  if (laedt && !liste) {
    return (
      <Card>
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <ErrorBanner message={fehler} onRetry={() => void laden()} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm tabular-nums text-ink-muted">
          {liste ? `${liste.gesamt} Antrag/Anträge` : 'Anträge nicht geladen'}
        </p>
        <Button variant="ghost" size="sm" onClick={laden} isLoading={laedt}>
          <RefreshCw className="me-1 h-4 w-4" aria-hidden />
          {t('common.refresh')}
        </Button>
      </div>

      {liste && liste.items.length === 0 && (
        <EmptyState
          icon={ClipboardList}
          title="Noch keine Korrekturanträge"
          description="In der Zeiterfassungs-Historie können Sie zu jedem Eintrag eine GoBD-konforme Korrektur beantragen."
        />
      )}

      {liste?.items.map((antrag) => {
        const isCounter = antrag.status === 'gegenvorschlag';
        const beantragterWert = antrag.diff[0]?.neu ?? antrag.neu_wert?.wert;

        return (
          <Card key={antrag.id} className={isCounter ? 'zr-schichtkante-akzent' : undefined}>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>{antrag.diff[0]?.label ?? antrag.feld}</CardTitle>
                  <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs tabular-nums text-ink-muted">
                    <span>
                      Gestellt am {formatDateTime(antrag.created_at)}
                      {antrag.entschieden_am &&
                        ` · entschieden am ${formatDateTime(antrag.entschieden_am)}`}
                    </span>
                    <TimezoneBadge
                      timezone={antrag.zeiteintrag?.event_timezone}
                      timestamp={antrag.zeiteintrag?.timestamp}
                      compact
                    />
                  </div>
                </div>
                <KorrekturStatusChip status={antrag.status} />
              </div>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                <KorrekturDiff antrag={antrag} />

                <div>
                  <p className="text-xs font-semibold text-ink-muted">Ihre Begründung</p>
                  <p className="mt-1 text-sm text-ink">{antrag.grund}</p>
                </div>

                {isCounter && (
                  <div
                    data-testid={`korrektur-counter-box-${antrag.id}`}
                    className="space-y-3 rounded-lg border border-primary-600/30 bg-primary-50/60 p-3 text-sm"
                  >
                    <p className="flex items-center gap-1.5 font-semibold text-primary-700">
                      <MessageSquare className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>{t('korrekturen.counter.employerProposalTitle')}</span>
                    </p>
                    <div className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
                      <div className="rounded border border-ink-border bg-surface p-2.5">
                        <p className="font-semibold text-ink-muted">
                          {t('korrekturen.counter.requestedValue')}
                        </p>
                        <p className="mt-1 font-medium tabular-nums text-ink">
                          {formatKorrekturWert(beantragterWert, antrag.feld)}
                        </p>
                      </div>
                      <div className="rounded border border-primary-600/40 bg-surface p-2.5">
                        <p className="font-semibold text-primary-700">
                          {t('korrekturen.counter.proposedValue')}
                        </p>
                        <p className="mt-1 font-semibold tabular-nums text-ink">
                          {formatKorrekturWert(antrag.gegenvorschlag_wert, antrag.feld)}
                        </p>
                      </div>
                    </div>
                    {antrag.gegenvorschlag_grund && (
                      <p className="text-xs text-ink">
                        <strong>{t('common.reason')}:</strong> {antrag.gegenvorschlag_grund}
                      </p>
                    )}
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="success"
                        size="sm"
                        data-testid={`korrektur-accept-counter-${antrag.id}`}
                        isLoading={busy}
                        onClick={() => void gegenAnnehmen(antrag)}
                      >
                        <Check className="me-1 h-4 w-4" aria-hidden="true" />
                        {t('korrekturen.counter.acceptBtn')}
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        data-testid={`korrektur-reject-counter-${antrag.id}`}
                        onClick={() => setAblehnenFuer(antrag)}
                      >
                        <X className="me-1 h-4 w-4" aria-hidden="true" />
                        {t('korrekturen.counter.rejectBtn')}
                      </Button>
                    </div>
                  </div>
                )}

                {antrag.rueckfrage && (
                  <div className="zr-schichtkante-pause rounded-lg border border-warning-600/30 bg-warning-50 p-3">
                    <p className="text-xs font-semibold text-warning-600">
                      Rückfrage des Sachbearbeiters
                    </p>
                    <p className="mt-1 text-sm text-ink">{antrag.rueckfrage}</p>
                    {antrag.antwort && (
                      <>
                        <p className="mt-2 text-xs font-semibold text-warning-600">Ihre Antwort</p>
                        <p className="mt-1 text-sm text-ink">{antrag.antwort}</p>
                      </>
                    )}
                  </div>
                )}

                {antrag.entscheidung_notiz && (
                  <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
                    <p className="text-xs font-semibold text-ink-muted">
                      {antrag.status === 'abgelehnt' ? 'Ablehnungsgrund' : 'Entscheidungsnotiz'}
                    </p>
                    <p className="mt-1 text-sm text-ink">{antrag.entscheidung_notiz}</p>
                  </div>
                )}

                <div className="flex flex-wrap gap-2">
                  {antrag.status === 'rueckfrage' && (
                    <Button variant="secondary" size="sm" onClick={() => setAntwortFuer(antrag)}>
                      <MessageSquare className="me-1 h-4 w-4" aria-hidden />
                      Antworten
                    </Button>
                  )}
                  {(antrag.status === 'offen' || antrag.status === 'rueckfrage') && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => zurueckziehen(antrag)}
                      isLoading={busy}
                    >
                      <Undo2 className="me-1 h-4 w-4" aria-hidden />
                      Zurückziehen
                    </Button>
                  )}
                </div>
              </div>
            </CardContent>
          </Card>
        );
      })}

      {antwortFuer && (
        <AktionDialog
          isOpen
          title="Antwort auf die Rückfrage"
          beschreibung="Ihre Antwort wird an den Sachbearbeiter übermittelt; der Antrag geht zurück in die Inbox."
          feldLabel="Ihre Antwort"
          platzhalter="z. B. Die Pause begann um 12:06, der Stempel wurde erst um 12:10 gedrückt"
          mindestLaenge={2}
          bestaetigenLabel="Antwort senden"
          variant="secondary"
          isLoading={busy}
          onConfirm={(text) => antworten(antwortFuer, text)}
          onCancel={() => setAntwortFuer(null)}
        />
      )}

      {ablehnenFuer && (
        <AktionDialog
          isOpen
          title={t('korrekturen.counter.confirmReject')}
          beschreibung="Der Gegenvorschlag wird mit Ihrer Begründung abgelehnt."
          feldLabel={t('korrekturen.counter.rejectReasonLabel')}
          platzhalter="z. B. Arbeitszeit begann nachweislich um 06:45 Uhr"
          mindestLaenge={5}
          bestaetigenLabel={t('korrekturen.counter.rejectBtn')}
          variant="danger"
          isLoading={busy}
          onConfirm={(text) => gegenAblehnen(ablehnenFuer, text)}
          onCancel={() => setAblehnenFuer(null)}
        />
      )}
    </div>
  );
};
