/**
 * AuftragBuchungPanel Component (MS 2, Schicht B)
 * Zweite Zeitebene unterhalb der Anwesenheit: aktive Auftrags-/Leistungsbuchung
 * mit 1-Klick-Wechsel von Auftrag und Tätigkeit. Buchung ohne Auftragswahl
 * läuft auf den internen Gemeinkosten-Sammelauftrag (typ "intern").
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Briefcase, MapPin } from 'lucide-react';
import {
  Card, CardHeader, CardTitle, CardContent,
  ConfirmDialog, InfoTooltip, ErrorBanner, Spinner,
} from '../common';
import { DOMAIN_TOOLTIPS } from '../../data/helpContent';
import { useAuth, useGpsStamp } from '../../hooks';
import { useI18n } from '../../i18n';
import { enqueueOp } from '../../offline/outbox';
import { getErrorMessage } from '../../services/api';
import {
  getAktiveZeitbuchungen,
  startZeitbuchung,
  beendeZeitbuchung,
  umstempelnZeitbuchung,
  stornoZeitbuchung,
  updateZeitbuchungNotiz,
  getAuftraege,
  getLeistungen,
  getActiveTeams,
  getTeamMembers,
} from '../../services';
import type {
  Auftrag,
  AuftragLeistung,
  BuchungsModus,
  KolonneMember,
  KolonneResponse,
  NotizSichtbarkeit,
  Zeitbuchung,
  ZeitbuchungStartPayload,
  ZeitbuchungUmstempelnPayload,
} from '../../types';
import { KolonneModusForm } from './KolonneModusForm';
import { AktivBuchungBanner } from './AktivBuchungBanner';
import { AussendienstFelderPanel } from '../aussendienst/AussendienstFelderPanel';
import { BuchungNotizFelder } from './BuchungNotizFelder';
import { GpsConsentModal } from './GpsConsentModal';

const INTERN_LABEL = 'Interner Auftrag (Gemeinkosten)';

interface Auswahl {
  auftragId: string; // '' = interner Sammelauftrag
  leistungId: string;
}
interface AuftragBuchungPanelProps {
  /** Wenn DashboardPage den zugewiesenen Erfassungsmodus bereits oben anzeigt, keine Doppelung rendern (#61). */
  showAssignedModusHint?: boolean;
}

export const AuftragBuchungPanel: React.FC<AuftragBuchungPanelProps> = ({
  showAssignedModusHint = true,
}) => {
  const { user, isAdmin, isKolonnenführer } = useAuth();
  const { t } = useI18n();
  const assignedModus: BuchungsModus =
    user?.erfassungsmodus === 'multikolonne'
      ? 'multikolonne'
      : user?.erfassungsmodus === 'kolonne'
        ? 'kolonne'
        : 'einzelbuchung';
  const hatFesteModusVorgabe = Boolean(user?.erfassungsmodus);
  const erlaubteModi: BuchungsModus[] =
    user?.erfassungsmodus === 'multikolonne'
      ? ['multikolonne']
      : user?.erfassungsmodus === 'kolonne'
        ? ['kolonne']
        : user?.erfassungsmodus === 'auftragsbezogen'
          ? ['einzelbuchung']
          : isKolonnenführer
            ? ['einzelbuchung', 'kolonne', 'multikolonne']
            : ['einzelbuchung'];
  const zeigeKolonnenForm =
    assignedModus !== 'einzelbuchung' || (isKolonnenführer && !hatFesteModusVorgabe) || isAdmin;
  const {
    policy,
    platform,
    consentChoice,
    promptOpen,
    resolveGpsCapture,
    confirmAllow,
    confirmSkip,
    cancelPrompt,
    setConsentPreference,
  } = useGpsStamp();
  const kannStornieren = isAdmin || isKolonnenführer;

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [aktive, setAktive] = useState<Zeitbuchung | null>(null);
  const [auftraege, setAuftraege] = useState<Auftrag[]>([]);
  const [leistungen, setLeistungen] = useState<AuftragLeistung[]>([]);
  const [kolonnen, setKolonnen] = useState<KolonneResponse[]>([]);
  const [mitglieder, setMitglieder] = useState<KolonneMember[]>([]);
  const [selectedMitglieder, setSelectedMitglieder] = useState<Set<string>>(new Set());
  const [auftragId, setAuftragId] = useState('');
  const [leistungId, setLeistungId] = useState('');
  const [modus, setModus] = useState<BuchungsModus>(assignedModus);
  const [kolonneId, setKolonneId] = useState(user?.kolonne_id ?? '');

  useEffect(() => {
    setModus(assignedModus);
  }, [assignedModus]);

  useEffect(() => {
    if (!kolonneId && user?.kolonne_id && assignedModus !== 'einzelbuchung') {
      setKolonneId(user.kolonne_id);
    }
  }, [assignedModus, kolonneId, user?.kolonne_id]);
  const [notiz, setNotiz] = useState('');
  const [notizSichtbarkeit, setNotizSichtbarkeit] = useState<NotizSichtbarkeit>('intern');
  const [istProduktiv, setIstProduktiv] = useState(true);
  const [unproduktivGrund, setUnproduktivGrund] = useState('');
  const [busy, setBusy] = useState(false);
  const [wechselZiel, setWechselZiel] = useState<Auswahl | null>(null);
  const [stornoOffen, setStornoOffen] = useState(false);

  const ladeBasis = useCallback(async () => {
    try {
      setError(null);
      const [aktiveListe, alleAuftraege, teams] = await Promise.all([
        getAktiveZeitbuchungen(),
        getAuftraege(),
        getActiveTeams(),
      ]);
      setAktive(aktiveListe[0] ?? null);
      // Interne Aufträge hat der feste Chip bereits abgedeckt; geschlossene Aufträge nicht zur Buchung anbieten.
      setAuftraege(alleAuftraege.filter((a) => a.is_active && a.status === 'aktiv' && a.typ !== 'intern'));
      setKolonnen(teams);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void ladeBasis();
    const onSynced = () => {
      void ladeBasis();
    };
    window.addEventListener('timestamps:auftrag-synced', onSynced);
    return () => window.removeEventListener('timestamps:auftrag-synced', onSynced);
  }, [ladeBasis]);

  // Leistungen des gewählten Auftrags nachladen ('' = intern → keine Tätigkeiten)
  useEffect(() => {
    setLeistungId('');
    if (!auftragId) {
      setLeistungen([]);
      return;
    }
    let abgebrochen = false;
    getLeistungen(auftragId)
      .then((liste) => {
        if (!abgebrochen) setLeistungen(liste);
      })
      .catch((err) => {
        if (!abgebrochen) setError(getErrorMessage(err));
      });
    return () => {
      abgebrochen = true;
    };
  }, [auftragId]);

  // Kolonnen-Mitglieder nachladen (nur modus "kolonne": individuelles Ab-/Zuwählen)
  useEffect(() => {
    setSelectedMitglieder(new Set());
    if (modus !== 'kolonne' || !kolonneId) {
      setMitglieder([]);
      return;
    }
    let abgebrochen = false;
    getTeamMembers(kolonneId)
      .then((liste) => {
        if (!abgebrochen) setMitglieder(liste);
      })
      .catch((err) => {
        if (!abgebrochen) setError(getErrorMessage(err));
      });
    return () => {
      abgebrochen = true;
    };
  }, [modus, kolonneId]);

  const bauePayload = (ziel: Auswahl): ZeitbuchungStartPayload => {
    const payload: ZeitbuchungStartPayload = { modus };
    if (ziel.auftragId) payload.auftrag_id = ziel.auftragId;
    if (ziel.leistungId) payload.auftrag_leistung_id = ziel.leistungId;
    const text = notiz.trim();
    if (text) {
      payload.sichtbarkeit = notizSichtbarkeit;
      if (notizSichtbarkeit === 'kundenrelevant') {
        payload.kunden_leistungsbeschreibung = text;
      } else {
        payload.intern_notiz = text;
        payload.notiz = text;
      }
    }
    if (modus !== 'einzelbuchung') payload.kolonne_id = kolonneId;
    if (modus === 'kolonne' && selectedMitglieder.size > 0) {
      payload.mitglieder_ids = Array.from(selectedMitglieder);
    }
    const gewLeistung = ziel.leistungId ? leistungen.find((l) => l.id === ziel.leistungId) : undefined;
    if (gewLeistung) {
      payload.ist_produktiv = gewLeistung.ist_produktiv;
      payload.ist_bezahlt = gewLeistung.ist_bezahlt;
    } else {
      payload.ist_produktiv = istProduktiv;
    }
    if (!payload.ist_produktiv && unproduktivGrund.trim()) {
      payload.unproduktiv_grund = unproduktivGrund.trim();
    }
    return payload;
  };

  const isOfflineError = (err: unknown): boolean => {
    if (typeof navigator !== 'undefined' && navigator.onLine !== true) return true;
    if (typeof err === 'object' && err !== null) {
      const e = err as { response?: unknown; code?: string };
      return !e.response && e.code === 'ERR_NETWORK';
    }
    return false;
  };

  const starteBuchung = async (ziel: Auswahl) => {
    setBusy(true);
    const basePayload = bauePayload(ziel);
    const gpsFields = await resolveGpsCapture('Auftragsbuchung Start');
    const payload: ZeitbuchungStartPayload = { ...basePayload, ...gpsFields };
    if (typeof navigator !== 'undefined' && navigator.onLine !== true) {
      try {
        await enqueueOp('auftrag_start', { ...payload, start: new Date().toISOString() } as Record<string, unknown>);
        toast.success('Auftragsbuchung offline gespeichert — wird automatisch synchronisiert.');
        setNotiz('');
        setNotizSichtbarkeit('intern');
      } finally {
        setBusy(false);
      }
      return;
    }
    try {
      const erstellt = await startZeitbuchung(payload);
      toast.success(
        erstellt.length > 1
          ? erstellt.length + ' Kolonnen-Buchungen gestartet.'
          : 'Auftragsbuchung gestartet.'
      );
      setNotiz('');
      setNotizSichtbarkeit('intern');
      setIstProduktiv(true);
      setUnproduktivGrund('');
      await ladeBasis();
    } catch (err) {
      if (isOfflineError(err)) {
        await enqueueOp('auftrag_start', { ...payload, start: new Date().toISOString() } as Record<string, unknown>);
        toast.success('Auftragsbuchung offline gespeichert — wird automatisch synchronisiert.');
        setNotiz('');
        setNotizSichtbarkeit('intern');
      } else {
        toast.error(getErrorMessage(err));
      }
    } finally {
      setBusy(false);
    }
  };

  /** Klick auf Auftrag/Leistung: ohne aktive Buchung direkt starten, sonst Wechsel bestätigen lassen. */
  const starteOderWechsle = (ziel: Auswahl) => {
    if (busy) return;
    setAuftragId(ziel.auftragId);
    setLeistungId(ziel.leistungId);
    if (modus !== 'einzelbuchung' && !kolonneId) {
      toast.error('Bitte zuerst eine Kolonne auswählen.');
      return;
    }
    if (aktive) {
      setWechselZiel(ziel);
      return;
    }
    void starteBuchung(ziel);
  };

  const wechsleJetzt = async () => {
    if (!aktive || !wechselZiel) return;
    const ziel = wechselZiel;
    setBusy(true);
    const basePayload = bauePayload(ziel);
    const gpsFields = await resolveGpsCapture('Auftragswechsel (Umstempeln)');
    const umstempelnPayload: ZeitbuchungUmstempelnPayload = {
      ...basePayload,
      ...gpsFields,
      auftrag_id: ziel.auftragId ? ziel.auftragId : null,
      auftrag_leistung_id: ziel.leistungId ? ziel.leistungId : null,
    };
    if (typeof navigator !== 'undefined' && navigator.onLine !== true) {
      try {
        await enqueueOp('auftrag_umstempeln', {
          ...umstempelnPayload,
          start: new Date().toISOString(),
        } as Record<string, unknown>);
        toast.success('Auftragswechsel offline gespeichert — wird automatisch synchronisiert.');
        setWechselZiel(null);
      } finally {
        setBusy(false);
      }
      return;
    }
    try {
      await umstempelnZeitbuchung(umstempelnPayload);
      toast.success('Buchung gewechselt.');
      setWechselZiel(null);
      setNotiz('');
      setNotizSichtbarkeit('intern');
      setIstProduktiv(true);
      setUnproduktivGrund('');
      await ladeBasis();
    } catch (err) {
      if (isOfflineError(err)) {
        await enqueueOp('auftrag_umstempeln', {
          ...umstempelnPayload,
          start: new Date().toISOString(),
        } as Record<string, unknown>);
        toast.success('Auftragswechsel offline gespeichert — wird automatisch synchronisiert.');
        setWechselZiel(null);
      } else {
        toast.error(getErrorMessage(err));
        setWechselZiel(null);
        await ladeBasis();
      }
    } finally {
      setBusy(false);
    }
  };

  const beende = async () => {
    if (!aktive) return;
    setBusy(true);
    const gpsFields = await resolveGpsCapture('Auftragsbuchung Ende');
    if (typeof navigator !== 'undefined' && navigator.onLine !== true) {
      try {
        await enqueueOp('auftrag_stop', {
          id: aktive.id,
          end: new Date().toISOString(),
          gps: gpsFields,
        });
        toast.success('Buchungsende offline gespeichert — wird automatisch synchronisiert.');
        setAktive(null);
      } finally {
        setBusy(false);
      }
      return;
    }
    try {
      await beendeZeitbuchung(aktive.id, undefined, gpsFields);
      toast.success('Auftragsbuchung beendet.');
      await ladeBasis();
    } catch (err) {
      if (isOfflineError(err)) {
        await enqueueOp('auftrag_stop', {
          id: aktive.id,
          end: new Date().toISOString(),
          gps: gpsFields,
        });
        toast.success('Buchungsende offline gespeichert — wird automatisch synchronisiert.');
        setAktive(null);
      } else {
        toast.error(getErrorMessage(err));
      }
    } finally {
      setBusy(false);
    }
  };

  const storniere = async (grund?: string) => {
    if (!aktive || !grund) return;
    setBusy(true);
    try {
      await stornoZeitbuchung(aktive.id, grund);
      toast.success('Buchung storniert (GoBD-Audit).');
      setStornoOffen(false);
      await ladeBasis();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const zielName = (ziel: Auswahl): string => {
    const auftrag = auftraege.find((a) => a.id === ziel.auftragId);
    const leistung = leistungen.find((l) => l.id === ziel.leistungId);
    const auftragLabel = auftrag ? auftrag.name : INTERN_LABEL;
    return leistung ? auftragLabel + ' · ' + leistung.name : auftragLabel;
  };

  const toggleMitglied = (id: string) => {
    setSelectedMitglieder((prev) => {
      const naechste = new Set(prev);
      if (naechste.has(id)) naechste.delete(id);
      else naechste.add(id);
      return naechste;
    });
  };

  if (isLoading) {
    return (
      <Card variant="elevated" data-tour="auftrag-panel">
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card variant="elevated" data-tour="auftrag-panel">
      <CardHeader>
        <div className="flex items-center gap-2">
          <Briefcase className="h-5 w-5 text-primary-ink" aria-hidden="true" />
          <CardTitle>Auftragsbuchung</CardTitle>
          <InfoTooltip
            title={DOMAIN_TOOLTIPS.auftragsbuchung.title}
            text={DOMAIN_TOOLTIPS.auftragsbuchung.text}
            align="left"
          />
        </div>
      </CardHeader>
      <CardContent>
        <ErrorBanner message={error} className="mb-4" />

        {policy?.effective_enabled && (
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-md border border-ink-border bg-surface-sunken px-3 py-1.5 text-xs">
            <span className="inline-flex items-center gap-1.5 text-ink-muted">
              <MapPin className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
              {consentChoice === true
                ? t('gps.capture.enabledBadge')
                : consentChoice === false
                  ? t('gps.capture.skippedBadge')
                  : t('gps.capture.askOnStampBadge')}
            </span>
            <button
              type="button"
              onClick={() => setConsentPreference(consentChoice !== true)}
              className="min-h-[44px] rounded px-2.5 py-1 font-medium text-primary-ink hover:bg-surface"
            >
              {consentChoice === true ? t('gps.capture.turnOff') : t('gps.capture.turnOn')}
            </button>
          </div>
        )}

        {aktive ? (
          <>
          <AktivBuchungBanner
            aktive={aktive}
            busy={busy}
            kannStornieren={kannStornieren}
            onBeenden={beende}
            onStorno={() => setStornoOffen(true)}
            onNotizSpeichern={async (wert) => {
              const aktualisiert = await updateZeitbuchungNotiz(aktive.id, wert);
              setAktive(aktualisiert);
              return aktualisiert;
            }}
          />
          {/* MS 14: Aussendienst-Felder nur bei aktiver Buchung + aktivem Flag */}
          <AussendienstFelderPanel zeitbuchungId={aktive.id} />
          </>
        ) : (
          <p className="mb-4 text-sm text-ink-muted">
            Keine aktive Auftragsbuchung — Auftrag antippen startet die Auftragszeit.
          </p>
        )}

        {zeigeKolonnenForm && (
          <KolonneModusForm
            modus={modus}
            onModusChange={setModus}
            erlaubteModi={isAdmin ? undefined : erlaubteModi}
            showAssignedHint={showAssignedModusHint}
            kolonnen={kolonnen}
            kolonneId={kolonneId}
            onKolonneChange={setKolonneId}
            mitglieder={mitglieder}
            selectedMitglieder={selectedMitglieder}
            onToggleMitglied={toggleMitglied}
            disabled={busy}
          />
        )}

        <p className="mt-4 mb-2 text-sm font-medium text-ink">Auftrag wählen (1-Klick)</p>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => starteOderWechsle({ auftragId: '', leistungId: '' })}
            disabled={busy}
            className={auftragChipClass(aktive?.auftrag_id ?? null, '')}
          >
            {INTERN_LABEL}
          </button>
          {auftraege.map((a) => (
            <button
              key={a.id}
              type="button"
              onClick={() => starteOderWechsle({ auftragId: a.id, leistungId: '' })}
              disabled={busy}
              className={auftragChipClass(aktive?.auftrag_id ?? null, a.id)}
            >
              {a.name}
              {a.nummer ? ' (' + a.nummer + ')' : ''}
              {a.typ === 'intern' ? ' — intern' : ''}
            </button>
          ))}
        </div>

        {auftragId && leistungen.length > 0 && (
          <div className="mt-4">
            <p className="mb-2 text-sm font-medium text-ink">Tätigkeit / Leistung (optional)</p>
            <div className="flex flex-wrap gap-2">
              {leistungen.map((l) => {
                const quadBadge = l.ist_produktiv
                  ? l.ist_bezahlt
                    ? 'P·B'
                    : 'P·Unb'
                  : l.ist_bezahlt
                    ? 'U·B'
                    : 'U·Unb';
                return (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => starteOderWechsle({ auftragId, leistungId: l.id })}
                  disabled={busy}
                  title={`${l.ist_produktiv ? 'Produktiv' : 'Unproduktiv'} / ${l.ist_bezahlt ? 'Bezahlt' : 'Unbezahlt'}`}
                  className={
                    'inline-flex min-h-[44px] items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm transition-colors duration-150 ' +
                    (leistungId === l.id
                      ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                      : 'border-ink-strong bg-surface text-ink hover:bg-primary-50')
                  }
                >
                  <span>{l.name}{l.ist_standard ? ' ★' : ''}</span>
                  <span
                    className={
                      leistungId === l.id
                        ? 'rounded bg-white/20 px-1.5 py-0.5 text-[10px] font-semibold'
                        : 'rounded bg-surface-sunken px-1.5 py-0.5 text-[10px] font-semibold text-ink-muted'
                    }
                  >
                    {quadBadge}
                  </span>
                </button>
                );
              })}
            </div>
          </div>
        )}

        {!aktive && (
          <BuchungNotizFelder
            auftragId={auftragId}
            istProduktiv={istProduktiv}
            unproduktivGrund={unproduktivGrund}
            notiz={notiz}
            notizSichtbarkeit={notizSichtbarkeit}
            onChangeIstProduktiv={setIstProduktiv}
            onChangeUnproduktivGrund={setUnproduktivGrund}
            onChangeNotiz={setNotiz}
            onChangeNotizSichtbarkeit={setNotizSichtbarkeit}
          />
        )}
      </CardContent>

      <ConfirmDialog
        isOpen={wechselZiel !== null}
        title="Buchung wechseln?"
        message={'Die aktive Buchung wird beendet und eine neue auf „' + (wechselZiel ? zielName(wechselZiel) : '') + '“ gestartet.'}
        confirmLabel="Wechseln"
        isLoading={busy}
        onConfirm={() => void wechsleJetzt()}
        onCancel={() => setWechselZiel(null)}
      />

      <ConfirmDialog
        isOpen={stornoOffen}
        title="Buchung stornieren?"
        message="Storno ist revisionssicher (GoBD) und erfordert eine Begründung."
        confirmLabel="Stornieren"
        reasonRequired
        isLoading={busy}
        onConfirm={(grund) => void storniere(grund)}
        onCancel={() => setStornoOffen(false)}
      />

      <GpsConsentModal
        isOpen={promptOpen}
        platform={platform}
        modus={policy?.gps_modus ?? 'optional'}
        onAllow={confirmAllow}
        onSkip={confirmSkip}
        onCancel={cancelPrompt}
      />
    </Card>
  );
};

/** Hervorhebung des aktuell gebuchten Auftrags im 1-Klick-Grid. */
function auftragChipClass(aktiveAuftragId: string | null, id: string): string {
  const basis =
    'min-h-[44px] rounded-full border px-3 py-1.5 text-sm font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50';
  const aktiv = aktiveAuftragId !== null && aktiveAuftragId === id;
  if (aktiv) {
    return basis + ' border-primary-600 bg-primary-600 text-primary-contrast hover:bg-primary-700';
  }
  return basis + ' border-ink-strong bg-surface text-ink hover:bg-primary-50';
}
