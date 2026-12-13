/**
 * KorrekturInbox — Sachbearbeiter-Sicht auf offene Antraege und Rueckfragen.
 * Zeigt Diff „Alt vs. Neu", ArbZG-Auswirkung, Pflichtgrund und ermoeglicht
 * Freigeben, Rueckfrage, Gegenvorschlag sowie Ablehnen.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Check, HelpCircle, Inbox, MessageSquare, RefreshCw, X } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorBanner, Spinner } from '../common';
import { formatDateTime } from '../../utils';
import { typLabel } from '../../utils/kalender';
import {
  ablehnenKorrektur,
  freigebenKorrektur,
  getErrorMessage,
  getKorrekturInbox,
  proposeKorrekturGegenvorschlag,
  rueckfrageKorrektur,
} from '../../services';
import { useI18n } from '../../i18n';
import toast from 'react-hot-toast';
import { AktionDialog } from './AktionDialog';
import { ArbZGWirkungAnzeige, ArbZGPlatzhalter, KorrekturDiff, KorrekturStatusChip } from './KorrekturBausteine';
import { TimezoneBadge } from '../time/TimezoneBadge';
import type { KorrekturAntrag, KorrekturListe } from '../../types';

type Aktion = 'freigeben' | 'ablehnen' | 'rueckfrage';

interface KorrekturInboxProps {
  onZaehlerChange?: () => void;
}

export const KorrekturInbox: React.FC<KorrekturInboxProps> = ({ onZaehlerChange }) => {
  const { t } = useI18n();
  const [liste, setListe] = useState<KorrekturListe | null>(null);
  const [laedt, setLaedt] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [aktion, setAktion] = useState<{ antrag: KorrekturAntrag; art: Aktion } | null>(null);
  const [gegenFuer, setGegenFuer] = useState<KorrekturAntrag | null>(null);
  const [gegenWert, setGegenWert] = useState('');
  const [gegenGrund, setGegenGrund] = useState('');
  const [busy, setBusy] = useState(false);

  const laden = useCallback(async () => {
    setLaedt(true);
    setFehler(null);
    try {
      setListe(await getKorrekturInbox());
    } catch (error) {
      setFehler(getErrorMessage(error));
      setListe(null);
    } finally {
      setLaedt(false);
    }
  }, []);

  useEffect(() => {
    laden();
  }, [laden]);

  const ausfuehren = async (art: Aktion, antrag: KorrekturAntrag, text: string) => {
    setBusy(true);
    try {
      if (art === 'freigeben') {
        await freigebenKorrektur(antrag.id, text || undefined);
        toast.success('Korrektur freigegeben — Original storniert, neuer Eintrag angelegt');
      } else if (art === 'ablehnen') {
        await ablehnenKorrektur(antrag.id, text);
        toast.success('Antrag abgelehnt');
      } else {
        await rueckfrageKorrektur(antrag.id, text);
        toast.success('Rückfrage an den Mitarbeiter gesendet');
      }
      setAktion(null);
      await laden();
      onZaehlerChange?.();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const openGegenvorschlag = (antrag: KorrekturAntrag) => {
    const aktuellerNeu = antrag.diff[0]?.neu;
    setGegenFuer(antrag);
    setGegenWert(aktuellerNeu != null ? String(aktuellerNeu) : '');
    setGegenGrund('');
  };

  const submitGegenvorschlag = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!gegenFuer) return;
    if (!gegenWert.trim() || gegenGrund.trim().length < 5) {
      toast.error(t('antraege.counter.reasonMinHint'));
      return;
    }
    setBusy(true);
    try {
      await proposeKorrekturGegenvorschlag(gegenFuer.id, {
        vorgeschlagener_wert: gegenWert.trim(),
        grund: gegenGrund.trim(),
      });
      toast.success(t('korrekturen.counter.submitProposal'));
      setGegenFuer(null);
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
          {liste
            ? `${liste.offen} offen · ${liste.rueckfrage} ${
                liste.rueckfrage === 1 ? 'Rückfrage' : 'Rückfragen'
              }`
            : 'Inbox nicht geladen'}
        </p>
        <Button variant="ghost" size="sm" onClick={laden} isLoading={laedt}>
          <RefreshCw className="me-1 h-4 w-4" aria-hidden />
          {t('common.refresh')}
        </Button>
      </div>

      {liste && liste.items.length === 0 && (
        <EmptyState
          icon={Inbox}
          title="Keine offenen Korrekturanträge"
          description="Neue Korrekturwünsche erscheinen hier automatisch."
        />
      )}

      {liste?.items.map((antrag) => (
        <Card key={antrag.id} variant="elevated">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>
                  {antrag.user_name ?? 'Mitarbeiter'} · {antrag.diff[0]?.label ?? antrag.feld}
                </CardTitle>
                <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs tabular-nums text-ink-muted">
                  <span>
                    Antrag vom {formatDateTime(antrag.created_at)} ·{' '}
                    {antrag.zeiteintrag?.typ
                      ? typLabel(antrag.zeiteintrag.typ)
                      : 'Eintrag'}{' '}
                    vom{' '}
                    {antrag.zeiteintrag?.timestamp
                      ? formatDateTime(antrag.zeiteintrag.timestamp)
                      : 'unbekannt'}
                  </span>
                  <TimezoneBadge
                    timezone={antrag.zeiteintrag?.event_timezone}
                    timestamp={antrag.zeiteintrag?.timestamp}
                    showDomestic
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

              {antrag.arbzg ? (
                <ArbZGWirkungAnzeige wirkung={antrag.arbzg} />
              ) : (
                <ArbZGPlatzhalter />
              )}

              <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
                <p className="text-xs font-semibold text-ink-muted">
                  Begründung des Mitarbeiters
                </p>
                <p className="mt-1 text-sm text-ink">{antrag.grund}</p>
              </div>

              {antrag.rueckfrage && (
                <div className="zr-schichtkante-pause rounded-lg border border-warning-600/30 bg-warning-50 p-3">
                  <p className="text-xs font-semibold text-warning-600">
                    Rückfrage
                  </p>
                  <p className="mt-1 text-sm text-ink">{antrag.rueckfrage}</p>
                  {antrag.antwort && (
                    <>
                      <p className="mt-2 text-xs font-semibold text-warning-600">
                        Antwort
                      </p>
                      <p className="mt-1 text-sm text-ink">{antrag.antwort}</p>
                    </>
                  )}
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                <Button
                  variant="success"
                  size="sm"
                  onClick={() => setAktion({ antrag, art: 'freigeben' })}
                >
                  <Check className="me-1 h-4 w-4" aria-hidden />
                  Freigeben
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  data-testid={`korrektur-open-counter-${antrag.id}`}
                  onClick={() => openGegenvorschlag(antrag)}
                >
                  <MessageSquare className="me-1 h-4 w-4" aria-hidden />
                  {t('korrekturen.counter.proposeBtn')}
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setAktion({ antrag, art: 'rueckfrage' })}
                >
                  <HelpCircle className="me-1 h-4 w-4" aria-hidden />
                  Rückfrage
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  onClick={() => setAktion({ antrag, art: 'ablehnen' })}
                >
                  <X className="me-1 h-4 w-4" aria-hidden />
                  Ablehnen
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      ))}

      {gegenFuer && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-label={t('korrekturen.counter.proposeTitle')}
        >
          <div className="w-full max-w-md rounded-xl border border-ink-border bg-surface p-5 shadow-lg">
            <h2 className="text-base font-semibold text-ink">
              {t('korrekturen.counter.proposeTitle')}
            </h2>
            <form onSubmit={submitGegenvorschlag} className="mt-3 space-y-3">
              <label className="block text-xs font-medium text-ink-muted">
                <span>{t('korrekturen.counter.proposedValueLabel')}</span>
                <input
                  type="text"
                  required
                  value={gegenWert}
                  onChange={(e) => setGegenWert(e.target.value)}
                  className="mt-1 min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 text-sm text-ink"
                />
              </label>
              <label className="block text-xs font-medium text-ink-muted">
                <span>{t('korrekturen.counter.reasonLabel')}</span>
                <textarea
                  required
                  minLength={5}
                  rows={3}
                  value={gegenGrund}
                  onChange={(e) => setGegenGrund(e.target.value)}
                  className="mt-1 w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
                />
              </label>
              <div className="flex flex-wrap justify-end gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setGegenFuer(null)}
                >
                  {t('common.cancel')}
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  isLoading={busy}
                  disabled={!gegenWert.trim() || gegenGrund.trim().length < 5}
                >
                  {t('korrekturen.counter.submitProposal')}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {aktion && (
        <AktionDialog
          isOpen
          title={
            aktion.art === 'freigeben'
              ? 'Korrektur freigeben?'
              : aktion.art === 'ablehnen'
                ? 'Antrag ablehnen'
                : 'Rückfrage stellen'
          }
          beschreibung={
            aktion.art === 'freigeben'
              ? 'Der Original-Eintrag wird storniert und ein korrigierter Eintrag angelegt — beides atomar und auditiert. Die Notiz ist optional.'
              : aktion.art === 'ablehnen'
                ? 'Die Begründung wird dem Mitarbeiter angezeigt und auditiert.'
                : 'Der Antrag bleibt in der Inbox; der Mitarbeiter kann antworten.'
          }
          feldLabel={
            aktion.art === 'freigeben'
              ? 'Notiz zur Freigabe (optional)'
              : aktion.art === 'ablehnen'
                ? 'Ablehnungsgrund'
                : 'Frage an den Mitarbeiter'
          }
          platzhalter={
            aktion.art === 'freigeben'
              ? 'z. B. mit Lohnabrechnung abgestimmt'
              : aktion.art === 'ablehnen'
                ? 'z. B. keine nachvollziehbare Begründung'
                : 'z. B. Welche Tätigkeit wurde in der Pause ausgeführt?'
          }
          pflicht={aktion.art !== 'freigeben'}
          mindestLaenge={5}
          bestaetigenLabel={
            aktion.art === 'freigeben'
              ? 'Freigeben'
              : aktion.art === 'ablehnen'
                ? 'Ablehnen'
                : 'Rückfrage senden'
          }
          variant={aktion.art === 'ablehnen' ? 'danger' : aktion.art === 'freigeben' ? 'success' : 'secondary'}
          isLoading={busy}
          onConfirm={(text) => ausfuehren(aktion.art, aktion.antrag, text)}
          onCancel={() => setAktion(null)}
        />
      )}
    </div>
  );
};
