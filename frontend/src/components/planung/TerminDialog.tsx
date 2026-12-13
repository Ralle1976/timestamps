/**
 * Planung: Termin-Dialog (MS 9)
 * Anlegen und Ändern mit Konflikt-Wächter: blockierende Konflikte antworten
 * 409; „Trotzdem speichern" schickt force=true (wird auditiert). Dazu die
 * Statuskette, Ersatzvorschläge, Entfallen mit Grund und die Ausnahme-Flags
 * gegen den Standard-Skip von Sonntag/Feiertag/freiem Tag.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { Button } from '../common';
import type { Konflikt, PlanStatus, Ressource, Termin, TerminAntwort } from '../../types';
import {
  createEintrag,
  eintragErsatz,
  eintragErsetzen,
  eintragKonflikte,
  eintragStatusAendern,
  getKonfliktFehler,
  getErrorMessage,
  patchEintrag,
} from '../../services';
import { getActiveTeams } from '../../services/teamService';
import { listAuftraege, type AuftragKurz } from '../../services/auftragService';
import { formatDate, formatTime } from '../../utils';
import { KonfliktListe } from './KonfliktListe';
import { StatusBadge } from './Badges';
import { TerminFormular, type TerminFormularWerte } from './TerminFormular';
import { TerminAktionen } from './TerminAktionen';

function alsLokaleEingabe(iso: string): string {
  const datum = new Date(iso);
  const offset = datum.getTimezoneOffset() * 60000;
  return new Date(datum.getTime() - offset).toISOString().slice(0, 16);
}

const LEER: TerminFormularWerte = {
  titel: '',
  start: '',
  ende: '',
  auftragId: '',
  kolonneId: '',
  notiz: '',
  ausgewaehlt: [],
  includeSaturdays: false,
  includeSundays: false,
  includeHolidays: false,
};

export interface TerminDialogProps {
  offen: boolean;
  termin: Termin | null;
  startVorschlag?: Date;
  ressourcen: Ressource[];
  onClose: () => void;
  onGespeichert: (antwort: TerminAntwort) => void;
}

export const TerminDialog: React.FC<TerminDialogProps> = ({
  offen,
  termin,
  startVorschlag,
  ressourcen,
  onClose,
  onGespeichert,
}) => {
  const [werte, setWerte] = useState<TerminFormularWerte>(LEER);
  const [auftraege, setAuftraege] = useState<AuftragKurz[]>([]);
  const [kolonnen, setKolonnen] = useState<{ id: string; name: string }[]>([]);
  const [konflikte, setKonflikte] = useState<Konflikt[]>([]);
  const [hinweise, setHinweise] = useState<string[]>([]);
  const [fehler, setFehler] = useState<string | null>(null);
  const [speichert, setSpeichert] = useState(false);
  const [force, setForce] = useState(false);
  const [entfallenOffen, setEntfallenOffen] = useState(false);
  const [grund, setGrund] = useState('');
  const [ersatzFuer, setErsatzFuer] = useState<string | null>(null);
  const [ersatzListe, setErsatzListe] = useState<Ressource[]>([]);

  const setzen = useCallback(
    <K extends keyof TerminFormularWerte>(feld: K, wert: TerminFormularWerte[K]) => {
      setWerte((alt) => ({ ...alt, [feld]: wert }));
    },
    []
  );

  const ladeStammdaten = useCallback(async () => {
    try {
      const [auftragsListe, teamListe] = await Promise.all([listAuftraege(), getActiveTeams()]);
      setAuftraege(auftragsListe);
      setKolonnen(teamListe.map((team) => ({ id: team.id, name: team.name })));
    } catch (error) {
      setFehler(getErrorMessage(error));
    }
  }, []);

  useEffect(() => {
    if (!offen) return;
    setFehler(null);
    setForce(false);
    setEntfallenOffen(false);
    setGrund('');
    setErsatzFuer(null);
    setErsatzListe([]);
    setHinweise([]);
    if (termin) {
      setWerte({
        titel: termin.titel,
        start: alsLokaleEingabe(termin.start),
        ende: alsLokaleEingabe(termin.ende),
        auftragId: termin.auftrag_id ?? '',
        kolonneId: termin.kolonne_id ?? '',
        notiz: termin.notiz ?? '',
        ausgewaehlt: termin.ressourcen.map((ressource) => ressource.id),
        includeSaturdays: termin.include_saturdays,
        includeSundays: termin.include_sundays,
        includeHolidays: termin.include_holidays,
      });
      void eintragKonflikte(termin.id).then(setKonflikte).catch(() => setKonflikte([]));
    } else {
      const beginn = startVorschlag ?? new Date();
      setWerte({
        ...LEER,
        start: alsLokaleEingabe(beginn.toISOString()),
        ende: alsLokaleEingabe(new Date(beginn.getTime() + 120 * 60000).toISOString()),
      });
      setKonflikte([]);
    }
    void ladeStammdaten();
  }, [offen, termin, startVorschlag, ladeStammdaten]);

  if (!offen) return null;

  const speichern = async (erzwingen: boolean) => {
    setSpeichert(true);
    setFehler(null);
    try {
      const body = {
        titel: werte.titel.trim(),
        start: new Date(werte.start).toISOString(),
        ende: new Date(werte.ende).toISOString(),
        auftrag_id: werte.auftragId || null,
        kolonne_id: werte.kolonneId || null,
        notiz: werte.notiz.trim() || null,
        ressourcen_ids: werte.ausgewaehlt,
        include_saturdays: werte.includeSaturdays,
        include_sundays: werte.includeSundays,
        include_holidays: werte.includeHolidays,
      };
      const antwort = termin
        ? await patchEintrag(termin.id, body, erzwingen)
        : await createEintrag(body);
      setKonflikte(antwort.konflikte);
      setHinweise(antwort.hinweise ?? []);
      setForce(false);
      onGespeichert(antwort);
    } catch (error) {
      const konfliktFehler = getKonfliktFehler(error);
      if (konfliktFehler) {
        setKonflikte(konfliktFehler.konflikte);
        setFehler(konfliktFehler.message);
        setForce(true);
      } else {
        setFehler(getErrorMessage(error));
      }
    } finally {
      setSpeichert(false);
    }
  };

  const statusWechseln = async (status: PlanStatus) => {
    if (!termin) return;
    if (status === 'entfallen' && !grund.trim()) {
      setEntfallenOffen(true);
      return;
    }
    setSpeichert(true);
    setFehler(null);
    try {
      const antwort = await eintragStatusAendern(termin.id, {
        status,
        grund: status === 'entfallen' ? grund.trim() : undefined,
      });
      setKonflikte(antwort.konflikte);
      onGespeichert(antwort);
    } catch (error) {
      const konfliktFehler = getKonfliktFehler(error);
      if (konfliktFehler) {
        setKonflikte(konfliktFehler.konflikte);
        setFehler(konfliktFehler.message);
      } else {
        setFehler(getErrorMessage(error));
      }
    } finally {
      setSpeichert(false);
    }
  };

  const ersatzLaden = async (ressourceId: string) => {
    if (!termin) return;
    setErsatzFuer(ressourceId);
    setErsatzListe([]);
    try {
      setErsatzListe(await eintragErsatz(termin.id, ressourceId));
    } catch (error) {
      setFehler(getErrorMessage(error));
    }
  };

  const ersetzen = async (ressourceId: string, ersatzId: string) => {
    if (!termin) return;
    setSpeichert(true);
    try {
      const antwort = await eintragErsetzen(termin.id, {
        ressource_id: ressourceId,
        ersatz_ressource_id: ersatzId,
        force: true,
      });
      setKonflikte(antwort.konflikte);
      setErsatzFuer(null);
      setErsatzListe([]);
      onGespeichert(antwort);
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setSpeichert(false);
    }
  };

  const sperrtSpeichern = !werte.titel.trim() || !werte.start || !werte.ende;
  const blockiert = konflikte.some((konflikt) => konflikt.grad === 'blockiert');

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/50 p-4 sm:items-center">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={termin ? 'Termin bearbeiten' : 'Termin anlegen'}
        className="w-full max-w-2xl rounded-lg border border-ink-border bg-surface p-4 shadow-lg"
      >
        <div className="mb-3 flex items-start justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold text-ink">
              {termin ? 'Termin bearbeiten' : 'Neuer Termin'}
            </h2>
            {termin && (
              <p className="mt-0.5 flex items-center gap-2 text-xs text-ink-muted">
                <StatusBadge status={termin.status} />
                {termin.serie_id && <span>aus Serie</span>}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Dialog schließen"
            className="rounded-md p-1.5 text-ink-muted transition-colors duration-150 hover:bg-surface-sunken"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {fehler && (
          <div role="alert" className="mb-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {fehler}
          </div>
        )}
        {hinweise.length > 0 && (
          <ul className="mb-3 space-y-1 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-800">
            {hinweise.map((hinweis) => (
              <li key={hinweis}>{hinweis}</li>
            ))}
          </ul>
        )}
        {konflikte.length > 0 && (
          <div className="mb-3">
            <KonfliktListe konflikte={konflikte} kompakt />
            {blockiert && (
              <p className="mt-1 text-xs text-ink-muted">
                Änderungen an Zeit oder Ressourcen werden blockiert; „Trotzdem speichern“ wird auditiert.
              </p>
            )}
          </div>
        )}

        <TerminFormular
          werte={werte}
          setzen={setzen}
          ressourcen={ressourcen}
          auftraege={auftraege}
          kolonnen={kolonnen}
          gesperrt={speichert}
        />

        {termin && !entfallenOffen && (
          <TerminAktionen
            termin={termin}
            speichert={speichert}
            onStatus={(status) => void statusWechseln(status)}
            onErsatzLaden={(ressourceId) => void ersatzLaden(ressourceId)}
            ersatzFuer={ersatzFuer}
            ersatzListe={ersatzListe}
            onErsetzen={(ressourceId, ersatzId) => void ersetzen(ressourceId, ersatzId)}
            onErsatzSchliessen={() => setErsatzFuer(null)}
          />
        )}

        {entfallenOffen && (
          <div className="mt-2 rounded-md border border-red-200 bg-red-50 p-2">
            <label className="text-xs font-medium text-red-800">
              Grund für das Entfallen (Pflicht)
              <input
                value={grund}
                onChange={(event) => setGrund(event.target.value)}
                className="mt-1 min-h-[44px] w-full rounded-md border border-red-300 px-3 text-sm"
              />
            </label>
            <div className="mt-1 flex gap-2">
              <Button size="sm" variant="danger" onClick={() => void statusWechseln('entfallen')} isLoading={speichert}>
                Entfallen bestätigen
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setEntfallenOffen(false)}>Abbrechen</Button>
            </div>
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-ink-border/70 pt-3">
          <div className="text-[11px] text-ink-muted tabular-nums">
            {werte.start && werte.ende && `${formatDate(werte.start)} ${formatTime(werte.start)}–${formatTime(werte.ende)}`}
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="ghost" onClick={onClose}>Schließen</Button>
            {force && (
              <Button size="sm" variant="danger" onClick={() => void speichern(true)} isLoading={speichert}>
                Trotzdem speichern
              </Button>
            )}
            {!force && (
              <Button
                size="sm"
                variant="primary"
                onClick={() => void speichern(false)}
                disabled={sperrtSpeichern}
                isLoading={speichert}
              >
                {termin ? 'Speichern' : 'Anlegen'}
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
