/**
 * StundenzettelPage (MS 13) - /stundenzettel
 * Wochenbogen Auftrag x Mo-So fuer Buero- und Vertrauensarbeitszeit. Der
 * Mitarbeiter legt eine Woche an, traegt Netto-Stunden ein und gibt ab; das
 * Backoffice sieht die Abgaben, gibt frei oder zurueck. Freigegebene Boegen
 * sind unveraenderlich - Korrektur nur per Storno mit Grund.
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, CheckCircle2 } from 'lucide-react';
import axios from 'axios';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden, Card, CardContent, CardHeader, Spinner } from '../components/common';
import { StundenzettelMatrix } from '../components/stundenzettel/StundenzettelMatrix';
import { StundenzettelAktionen, type Aktion } from '../components/stundenzettel/StundenzettelAktionen';
import { StundenzettelInbox } from '../components/stundenzettel/StundenzettelInbox';
import { StundenzettelWochenListe } from '../components/stundenzettel/StundenzettelWochenListe';
import { KundennachweisFormular } from '../components/stundenzettel/KundennachweisFormular';
import { useAuth } from '../hooks';
import {
  approveStundenzettel,
  cancelStundenzettel,
  createStundenzettel,
  fetchStundenzettel,
  fetchStundenzettelDetail,
  fetchStundenzettelInbox,
  getAuftraege,
  getErrorMessage,
  returnStundenzettel,
  setStundenzettelPositionen,
  submitStundenzettel,
} from '../services';
import { cn, formatDate } from '../utils';
import type {
  Auftrag,
  StundenzettelDetail,
  StundenzettelKopf,
  StundenzettelPositionEingabe,
  StundenzettelStatus,
} from '../types';

const STATUS_TEXT: Record<StundenzettelStatus, string> = {
  entwurf: 'Entwurf',
  abgegeben: 'Abgegeben',
  freigegeben: 'Freigegeben',
  storniert: 'Storniert',
};

const STATUS_KLASSE: Record<StundenzettelStatus, string> = {
  entwurf: 'bg-surface-sunken text-ink',
  abgegeben: 'bg-amber-100 text-amber-800',
  freigegeben: 'bg-green-100 text-green-800',
  storniert: 'bg-red-100 text-red-800',
};

/** ISO-Woche (2026-W50) -> Montag als ISO-Datum. */
function montagAusKw(wert: string): string | null {
  const treffer = /^(\d{4})-W(\d{2})$/.exec(wert);
  if (!treffer) return null;
  const jahr = Number(treffer[1]);
  const kw = Number(treffer[2]);
  const jan4 = new Date(Date.UTC(jahr, 0, 4));
  const wochentag = jan4.getUTCDay() || 7;
  const montag = new Date(jan4);
  montag.setUTCDate(jan4.getUTCDate() - wochentag + 1 + (kw - 1) * 7);
  return montag.toISOString().slice(0, 10);
}

function stempelTageAusFehler(err: unknown): string[] {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail as { stempel_tage?: string[] } | undefined;
    return detail?.stempel_tage ?? [];
  }
  return [];
}

export const StundenzettelPage: React.FC = () => {
  const { user, isAdmin, canStampTime } = useAuth();
  const istAdmin = isAdmin || user?.rolle === 'admin';
  const darfEigeneBoegen = canStampTime && !istAdmin;
  const [jahr, setJahr] = useState(() => new Date().getFullYear());
  const [boegen, setBoegen] = useState<StundenzettelKopf[]>([]);
  const [inbox, setInbox] = useState<StundenzettelKopf[]>([]);
  const [detail, setDetail] = useState<StundenzettelDetail | null>(null);
  const [auftraege, setAuftraege] = useState<Auftrag[]>([]);
  const [woche, setWoche] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [stempelTage, setStempelTage] = useState<string[]>([]);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [matrixDirty, setMatrixDirty] = useState(false);

  const laden = useCallback(async () => {
    setIsLoading(true);
    setFehler(null);
    try {
      const [liste, auftragsliste, inboxListe] = await Promise.all([
        darfEigeneBoegen ? fetchStundenzettel(jahr) : Promise.resolve([]),
        getAuftraege(),
        istAdmin ? fetchStundenzettelInbox() : Promise.resolve([]),
      ]);
      setBoegen(liste);
      setAuftraege(auftragsliste);
      setInbox(inboxListe);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [jahr, istAdmin, darfEigeneBoegen]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const oeffnen = async (id: string) => {
    if (
      matrixDirty &&
      detail?.id !== id &&
      typeof window !== 'undefined' &&
      !window.confirm('Sie haben ungespeicherte Änderungen im aktuellen Entwurf. Wirklich wechseln und verwerfen?')
    ) {
      return;
    }
    setFehler(null);
    setStempelTage([]);
    try {
      setDetail(await fetchStundenzettelDetail(id));
      setMatrixDirty(false);
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  };

  const anlegen = async () => {
    const kwStart = montagAusKw(woche);
    if (!kwStart) {
      setFehler('Bitte eine Woche auswählen (z. B. 2026-W50).');
      return;
    }
    setBusy(true);
    setFehler(null);
    try {
      const neu = await createStundenzettel({ kw_start: kwStart });
      setDetail(neu);
      setMatrixDirty(false);
      setMeldung('Woche angelegt.');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const speichern = async (positionen: StundenzettelPositionEingabe[]) => {
    if (!detail) return;
    setBusy(true);
    setFehler(null);
    setMeldung(null);
    try {
      setDetail(await setStundenzettelPositionen(detail.id, { positionen }));
      setMatrixDirty(false);
      setMeldung('Entwurf gespeichert.');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const aktion = async (art: Aktion, wert: { notiz?: string; grund?: string }) => {
    if (!detail) return;
    if (art === 'abgeben' && matrixDirty) {
      setFehler('Bitte speichern Sie zuerst Ihre ungespeicherten Änderungen im Entwurf, bevor Sie den Stundenzettel abgeben.');
      return;
    }
    setBusy(true);
    setFehler(null);
    setStempelTage([]);
    setMeldung(null);
    try {
      const aktualisiert =
        art === 'abgeben'
          ? await submitStundenzettel(detail.id, { notiz: wert.notiz })
          : art === 'freigeben'
            ? await approveStundenzettel(detail.id, { notiz: wert.notiz })
            : art === 'zurueckgeben'
              ? await returnStundenzettel(detail.id, { grund: wert.grund ?? '' })
              : await cancelStundenzettel(detail.id, { grund: wert.grund ?? '' });
      setDetail(aktualisiert);
      setMeldung(`${STATUS_TEXT[aktualisiert.status]} gespeichert.`);
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
      setStempelTage(stempelTageAusFehler(err));
    } finally {
      setBusy(false);
    }
  };

  const bearbeitbar = useMemo(
    () => detail?.status === 'entwurf' && detail.user_id === user?.id,
    [detail, user?.id],
  );

  return (
    <MainLayout>
      <div className="mx-auto max-w-5xl space-y-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-ink">Stundenzettel</h1>
          <p className="mt-1 text-ink-muted">
            Wochenbogen je Auftrag und Tag – für Büro- und Vertrauensarbeitszeit ohne Stempeluhr.
          </p>
        </div>

        <BereichsLeitfaden
          kurzbeschreibung="Der Wochenbogen ergänzt oder ersetzt das Live-Stempeln im Büro: Netto-Stunden je Auftrag erfassen und zur Freigabe abgeben."
          schritte={[
            'Kalenderwoche wählen und „Woche anlegen“ klicken.',
            'Netto-Stunden je Auftrag eintragen (Doppelerfassung an bereits gestempelten Tagen verhindert der Server automatisch).',
            '„Abgeben“ friert den Entwurf ein; nach der Freigabe durch das Backoffice sind Änderungen nur noch per Storno mit Grund möglich.',
          ]}
        />

        <BereichsHistorieButton bereich="stundenzettel" label="Änderungshistorie Stundenzettel" />

        {fehler && (
          <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p>{fehler}</p>
                {stempelTage.length > 0 && (
                  <p className="mt-1">
                    Bereits gestempelte Tage: {stempelTage.map((tag) => formatDate(tag)).join(', ')}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}
        {meldung && (
          <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
            <CheckCircle2 className="h-4 w-4" />
            {meldung}
          </div>
        )}

        {isLoading ? (
          <Spinner size="lg" className="py-12" />
        ) : (
          <>
            {darfEigeneBoegen && (
              <Card variant="bordered">
                <CardContent>
                  <StundenzettelWochenListe
                    boegen={boegen}
                    jahr={jahr}
                    aktivId={detail?.id ?? null}
                    woche={woche}
                    busy={busy}
                    onJahr={setJahr}
                    onWoche={setWoche}
                    onAnlegen={() => void anlegen()}
                    onOeffnen={(id) => void oeffnen(id)}
                  />
                </CardContent>
              </Card>
            )}

            {istAdmin && (
              <Card variant="bordered">
                <CardContent>
                  <StundenzettelInbox
                    boegen={inbox}
                    aktivId={detail?.id ?? null}
                    onOeffnen={(id) => void oeffnen(id)}
                  />
                </CardContent>
              </Card>
            )}

            {detail && (
              <Card variant="bordered">
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="text-lg font-semibold text-ink">
                        Woche ab {formatDate(detail.kw_start)}
                      </h2>
                      <p className="mt-1 text-sm text-ink-muted">
                        {detail.user_name} · {detail.gesamt_stunden.replace('.', ',')} Stunden
                        {detail.zurueckgabe_grund &&
                          ` · Zurückgegeben: ${detail.zurueckgabe_grund}`}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          'rounded px-2 py-1 text-xs font-medium',
                          STATUS_KLASSE[detail.status],
                        )}
                      >
                        {STATUS_TEXT[detail.status]}
                      </span>
                      <StundenzettelAktionen
                        detail={detail}
                        istAdmin={istAdmin}
                        istEigentuemer={detail.user_id === user?.id}
                        busy={busy}
                        onAktion={(art, wert) => void aktion(art, wert)}
                      />
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <StundenzettelMatrix
                    detail={detail}
                    auftraege={auftraege}
                    editierbar={bearbeitbar}
                    speichert={busy}
                    onSpeichern={(positionen) => void speichern(positionen)}
                    onDirtyChange={setMatrixDirty}
                  />
                </CardContent>
              </Card>
            )}

            {istAdmin && (
              <Card variant="bordered">
                <CardHeader>
                  <h2 className="text-lg font-semibold text-ink">Kunden-Stundennachweis</h2>
                  <p className="mt-1 text-sm text-ink-muted">
                    PDF aus freigegebenen Stunden eines Auftrags, mit Belegnummer und Prüfsumme.
                  </p>
                </CardHeader>
                <CardContent>
                  <KundennachweisFormular auftraege={auftraege} />
                </CardContent>
              </Card>
            )}
          </>
        )}
      </div>
    </MainLayout>
  );
};
