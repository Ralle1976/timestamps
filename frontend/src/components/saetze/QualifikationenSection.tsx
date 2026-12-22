/**
 * QualifikationenSection (MS 4)
 * Tarifgruppen pflegen: Qualifikationen anlegen und versionierte
 * Lohn-/Kostensaetze pro Qualifikation (GET/POST /saetze/...).
 * Rueckwirkende Saetze (gueltig_von < heute) loesen 409 aus und werden
 * ueber das Vier-Augen-Prinzip angefordert (satz_aenderung, force).
 */

import React, { useCallback, useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import {
  createQualifikation,
  createQualifikationSatz,
  fetchQualifikationSaetze,
  getErrorMessage,
  parseSatzFehler,
  requestVierAugen,
} from '../../services';
import type { Qualifikation, QualifikationSatzResponse } from '../../types';
import { heuteString, inputCls, labelCls, satzBasisRequest, toApiDecimal, eu } from './saetzeShared';

interface Props {
  qualifikationen: Qualifikation[];
  onReload: () => void;
}

export const QualifikationenSection: React.FC<Props> = ({ qualifikationen, onReload }) => {
  const [neuName, setNeuName] = useState('');
  const [speichert, setSpeichert] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  // Satz-Formular
  const [satzQualId, setSatzQualId] = useState('');
  const [lohnsatz, setLohnsatz] = useState('');
  const [kostensatz, setKostensatz] = useState('');
  const [gueltigVon, setGueltigVon] = useState(heuteString());
  const [gueltigBis, setGueltigBis] = useState('');
  const [grund, setGrund] = useState('');
  const [satzFehler, setSatzFehler] = useState<string | null>(null);
  const [rueckwirkendPayload, setRueckwirkendPayload] = useState<Record<string, unknown> | null>(null);
  const [satzSpeichert, setSatzSpeichert] = useState(false);

  // aufklappbare Satz-Versionen
  const [aufgeklappt, setAufgeklappt] = useState<string | null>(null);
  const [versionen, setVersionen] = useState<Record<string, QualifikationSatzResponse[]>>({});
  const [laedtVersionen, setLaedtVersionen] = useState(false);

  const qualSatzAnfordern = useCallback(async () => {
    if (!rueckwirkendPayload || !satzQualId) return;
    try {
      await requestVierAugen({
        aktion: 'satz_aenderung',
        ziel_referenz: { satz_typ: 'qualifikation_satz', qualifikation_id: satzQualId },
        payload: rueckwirkendPayload,
        grund: grund || 'Rueckwirkende Tarifgruppen-Aenderung',
      });
      toast.success('Vier-Augen-Freigabe angefordert - eine zweite Person muss freigeben');
      setSatzFehler(null);
      setRueckwirkendPayload(null);
    } catch (err) {
      setSatzFehler(getErrorMessage(err));
    }
  }, [rueckwirkendPayload, satzQualId, grund]);

  const qualifikationAnlegen = async () => {
    if (!neuName.trim() || speichert) return;
    setSpeichert(true);
    setFehler(null);
    try {
      await createQualifikation({ name: neuName.trim() });
      toast.success('Qualifikation angelegt');
      setNeuName('');
      onReload();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  const satzAnlegen = async () => {
    if (!satzQualId || satzSpeichert) return;
    setSatzSpeichert(true);
    setSatzFehler(null);
    setRueckwirkendPayload(null);
    try {
      await createQualifikationSatz({
        ...satzBasisRequest({ gueltigVon, gueltigBis, grund }),
        qualifikation_id: satzQualId,
        lohnsatz_eur: toApiDecimal(lohnsatz),
        kostensatz_eur: toApiDecimal(kostensatz),
      });
      toast.success('Tarif-Satz angelegt');
      setGrund('');
      onReload();
    } catch (err) {
      const satzFehlerInfo = parseSatzFehler(err);
      if (satzFehlerInfo?.code === 'vier_augen_erforderlich') {
        setSatzFehler(satzFehlerInfo.message);
        setRueckwirkendPayload({
          satz_typ: 'qualifikation_satz',
          felder: {
            ...satzBasisRequest({ gueltigVon, gueltigBis, grund }),
            qualifikation_id: satzQualId,
            lohnsatz_eur: toApiDecimal(lohnsatz),
            kostensatz_eur: toApiDecimal(kostensatz),
          },
        });
      } else {
        setSatzFehler(satzFehlerInfo ? satzFehlerInfo.message : getErrorMessage(err));
      }
    } finally {
      setSatzSpeichert(false);
    }
  };

  const versionenLaden = async (qualifikationId: string) => {
    setAufgeklappt(aufgeklappt === qualifikationId ? null : qualifikationId);
    if (versionen[qualifikationId]) return;
    setLaedtVersionen(true);
    try {
      const daten = await fetchQualifikationSaetze(qualifikationId);
      setVersionen((prev) => ({ ...prev, [qualifikationId]: daten }));
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setLaedtVersionen(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Qualifikation anlegen</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex gap-2">
            <input
              className={inputCls}
              value={neuName}
              onChange={(e) => setNeuName(e.target.value)}
              placeholder="z. B. Gastro-Fachkraft"
              aria-label="Name der neuen Qualifikation"
            />
            <Button onClick={() => void qualifikationAnlegen()} disabled={!neuName.trim() || speichert}>
              Anlegen
            </Button>
          </div>
          {fehler && (
            <p role="alert" className="mt-2 text-sm text-red-700">
              {fehler}
            </p>
          )}
        </CardContent>
      </Card>

      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Tarif-Satz (Lohn/Kosten) versioniert anlegen</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className={labelCls} htmlFor="satz-qual">Qualifikation</label>
              <select id="satz-qual" className={inputCls} value={satzQualId} onChange={(e) => setSatzQualId(e.target.value)}>
                <option value="">Bitte wählen…</option>
                {qualifikationen.map((q) => (
                  <option key={q.id} value={q.id}>{q.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls} htmlFor="satz-lohn">Lohnsatz EUR/Std</label>
              <input id="satz-lohn" className={inputCls} value={lohnsatz} onChange={(e) => setLohnsatz(e.target.value)} placeholder="z. B. 15,50" inputMode="decimal" />
            </div>
            <div>
              <label className={labelCls} htmlFor="satz-kosten">Kostensatz EUR/Std</label>
              <input id="satz-kosten" className={inputCls} value={kostensatz} onChange={(e) => setKostensatz(e.target.value)} placeholder="z. B. 21,00" inputMode="decimal" />
            </div>

            <div>
              <label className={labelCls} htmlFor="satz-von">Gültig von</label>
              <input id="satz-von" type="date" className={inputCls} value={gueltigVon} onChange={(e) => setGueltigVon(e.target.value)} />
            </div>
            <div>
              <label className={labelCls} htmlFor="satz-bis">Gültig bis (leer = unbefristet)</label>
              <input id="satz-bis" type="date" className={inputCls} value={gueltigBis} onChange={(e) => setGueltigBis(e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <label className={labelCls} htmlFor="satz-grund">Grund (GoBD-Nachweis)</label>
              <input id="satz-grund" className={inputCls} value={grund} onChange={(e) => setGrund(e.target.value)} placeholder="z. B. Tarifrunde 2026" />
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={() => void satzAnlegen()} disabled={!satzQualId || satzSpeichert}>
              Satz anlegen
            </Button>
            {rueckwirkendPayload && (
              <Button variant="secondary" onClick={() => void qualSatzAnfordern()}>
                Rückwirkend: Vier-Augen-Freigabe anfordern
              </Button>
            )}
          </div>
          {satzFehler && (
            <div role="alert" className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
              {satzFehler}
            </div>
          )}
          <p className="mt-2 text-xs text-ink-muted">
            Zeitraum überschneidet sich mit einer bestehenden Version → 409. Rückwirkende Änderungen
            (Gültig-von vor heute) erfordern eine Vier-Augen-Freigabe durch eine zweite Person.
          </p>
        </CardContent>
      </Card>

      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Qualifikationen & Satz-Versionen</CardTitle>
        </CardHeader>
        <CardContent>
          {qualifikationen.length === 0 && <p className="text-sm text-ink-muted">Noch keine Qualifikationen.</p>}
          <ul className="divide-y divide-gray-100">
            {qualifikationen.map((q) => (
              <li key={q.id} className="py-2">
                <button
                  type="button"
                  className="flex w-full items-center gap-2 text-left text-sm font-medium text-ink hover:text-primary-ink"
                  onClick={() => void versionenLaden(q.id)}
                  aria-expanded={aufgeklappt === q.id}
                >
                  {aufgeklappt === q.id ? (
                    <ChevronDown className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <ChevronRight className="h-4 w-4" aria-hidden="true" />
                  )}
                  {q.name}
                  {!q.is_active && <span className="text-xs text-ink-muted">(inaktiv)</span>}
                </button>
                {aufgeklappt === q.id && (
                  <div className="mt-2 ms-6">
                    {laedtVersionen && <p className="text-xs text-ink-muted">Lade Versionen…</p>}
                    <table className="w-full text-xs">
                      <thead>
                        <tr className="text-left text-ink-muted">
                          <th className="py-1 pr-2">Zeitraum</th>
                          <th className="py-1 pr-2">Lohn EUR/Std</th>
                          <th className="py-1 pr-2">Kosten EUR/Std</th>
                          <th className="py-1">Grund</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(versionen[q.id] ?? []).map((v) => (
                          <tr key={v.id} className="border-t border-ink-border/70">
                            <td className="py-1 pr-2">{v.gueltig_von} bis {v.gueltig_bis ?? 'offen'}</td>
                            <td className="py-1 pr-2">{eu(v.lohnsatz_eur)}</td>
                            <td className="py-1 pr-2">{eu(v.kostensatz_eur)}</td>
                            <td className="py-1 text-ink-muted">{v.grund}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
};
