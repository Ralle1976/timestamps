/**
 * FreigabenSection (MS 4)
 * Technisches Vier-Augen-Prinzip: Anforderung kritischer Aktionen,
 * Entscheidung (freigeben/ablehnen - DB verweigert Selbstfreigabe) und
 * Ausfuehrung freigegebener Aktionen. Ablauf: 14 Tage.
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import {
  decideVierAugen,
  executeVierAugen,
  fetchVierAugen,
  getErrorMessage,
  getMitarbeiterOptionen,
  requestVierAugen,
  type MitarbeiterOption,
} from '../../services';
import type { Freigabe, VierAugenAktion } from '../../types';
import { inputCls, labelCls } from './saetzeShared';

const EXPORT_TYPEN = ['SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL'] as const;

const AKTION_LABEL: Record<VierAugenAktion, string> = {
  sammel_storno: 'Sammel-Storno',
  export_wiedereroeffnung: 'Export-Wiedereröffnung',
  satz_aenderung: 'Satz-Änderung (rückwirkend)',
  dsgvo_anonymisierung: 'DSGVO-Anonymisierung',
  mfa_reset: '2FA-Reset',
};

const STATUS_LABEL: Record<string, string> = {
  offen: 'offen',
  freigegeben: 'freigegeben',
  abgelehnt: 'abgelehnt',
  abgelaufen: 'abgelaufen',
};

const STATUS_FARBE: Record<string, string> = {
  offen: 'bg-amber-100 text-amber-800',
  freigegeben: 'bg-green-100 text-green-800',
  abgelehnt: 'bg-red-100 text-red-800',
  abgelaufen: 'bg-surface-sunken text-ink-muted',
};

/** Datum ("2026-03-01") -> ISO-Datetime Mitternacht UTC. */
function datumZuIso(datum: string): string {
  return `${datum}T00:00:00Z`;
}

export const FreigabenSection: React.FC = () => {
  const [nurOffen, setNurOffen] = useState(false);
  const [freigaben, setFreigaben] = useState<Freigabe[]>([]);
  const [laedt, setLaedt] = useState(true);
  const [entscheidGrund, setEntscheidGrund] = useState<Record<string, string>>({});

  // Anforderungsformular
  const [aktion, setAktion] = useState<'sammel_storno' | 'export_wiedereroeffnung' | 'dsgvo_anonymisierung' | 'mfa_reset'>('export_wiedereroeffnung');
  const [exportTyp, setExportTyp] = useState<(typeof EXPORT_TYPEN)[number]>('SV_PRUEFUNG');
  const [vonDatum, setVonDatum] = useState('');
  const [bisDatum, setBisDatum] = useState('');
  const [idFeld, setIdFeld] = useState('');
  const [stornoGrund, setStornoGrund] = useState('');
  const [anfrageGrund, setAnfrageGrund] = useState('');
  const [speichert, setSpeichert] = useState(false);
  const [mitarbeiterOptionen, setMitarbeiterOptionen] = useState<MitarbeiterOption[]>([]);

  const laden = useCallback(async () => {
    setLaedt(true);
    try {
      const daten = await fetchVierAugen(nurOffen);
      setFreigaben(daten);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  }, [nurOffen]);

  useEffect(() => {
    void laden();
    void getMitarbeiterOptionen()
      .then((list) => setMitarbeiterOptionen(list))
      .catch(() => {});
  }, [laden]);

  const anfordern = async () => {
    if (speichert) return;
    setSpeichert(true);
    try {
      let zielReferenz: Record<string, unknown> = {};
      let payload: Record<string, unknown> | null = null;
      if (aktion === 'export_wiedereroeffnung') {
        zielReferenz = {
          export_typ: exportTyp,
          zeitraum_von: datumZuIso(vonDatum),
          zeitraum_bis: datumZuIso(bisDatum),
        };
      } else if (aktion === 'sammel_storno') {
        const ids = idFeld
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean);
        payload = { zeiteintrag_ids: ids, storno_grund: stornoGrund };
        zielReferenz = { zeiteintrag_ids: ids.length };
      } else {
        payload = { mitarbeiter_id: idFeld.trim() };
        zielReferenz = { mitarbeiter_id: idFeld.trim() };
      }
      await requestVierAugen({
        aktion,
        ziel_referenz: zielReferenz,
        payload,
        grund: anfrageGrund,
      });
      toast.success('Anforderung gestellt - eine zweite Person entscheidet');
      setAnfrageGrund('');
      setStornoGrund('');
      setIdFeld('');
      await laden();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  const entscheiden = async (freigabe: Freigabe, entscheidung: 'freigegeben' | 'abgelehnt') => {
    try {
      await decideVierAugen(freigabe.id, {
        entscheidung,
        ablehnungsgrund: entscheidung === 'abgelehnt' ? entscheidGrund[freigabe.id] : undefined,
      });
      toast.success(entscheidung === 'freigegeben' ? 'Freigegeben' : 'Abgelehnt');
      setEntscheidGrund((prev) => ({ ...prev, [freigabe.id]: '' }));
      await laden();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const ausfuehren = async (freigabe: Freigabe) => {
    try {
      const antwort = await executeVierAugen(freigabe.id);
      const ergebnis = JSON.stringify(antwort.ergebnis, null, 2);
      toast.success(`Aktion ausgeführt: ${ergebnis.slice(0, 120)}`);
      await laden();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Kritische Aktion anfordern</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className={labelCls} htmlFor="fa-aktion">Aktion</label>
              <select id="fa-aktion" className={inputCls} value={aktion} onChange={(e) => setAktion(e.target.value as typeof aktion)}>
                <option value="export_wiedereroeffnung">Export-Wiedereröffnung</option>
                <option value="sammel_storno">Sammel-Storno</option>
                <option value="dsgvo_anonymisierung">DSGVO-Anonymisierung</option>
                <option value="mfa_reset">2FA-Reset (Anmeldung des Mitarbeiters zuruecksetzen)</option>
              </select>
            </div>
            {aktion === 'export_wiedereroeffnung' && (
              <div>
                <label className={labelCls} htmlFor="fa-exporttyp">Export-Typ</label>
                <select id="fa-exporttyp" className={inputCls} value={exportTyp} onChange={(e) => setExportTyp(e.target.value as typeof exportTyp)}>
                  {EXPORT_TYPEN.map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
              </div>
            )}
            {aktion === 'export_wiedereroeffnung' && (
              <>
                <div>
                  <label className={labelCls} htmlFor="fa-von">Zeitraum von</label>
                  <input id="fa-von" type="date" className={inputCls} value={vonDatum} onChange={(e) => setVonDatum(e.target.value)} />
                </div>
                <div>
                  <label className={labelCls} htmlFor="fa-bis">Zeitraum bis</label>
                  <input id="fa-bis" type="date" className={inputCls} value={bisDatum} onChange={(e) => setBisDatum(e.target.value)} />
                </div>
              </>
            )}
            {aktion !== 'export_wiedereroeffnung' && (
              <div className="sm:col-span-2">
                <label className={labelCls} htmlFor="fa-id">
                  {aktion === 'sammel_storno' ? 'Zeiteintrag-IDs (Komma-getrennt)' : 'Mitarbeiter wählen'}
                </label>
                {aktion === 'sammel_storno' ? (
                  <input id="fa-id" className={inputCls} value={idFeld} onChange={(e) => setIdFeld(e.target.value)} />
                ) : (
                  <select id="fa-id" className={inputCls} value={idFeld} onChange={(e) => setIdFeld(e.target.value)}>
                    <option value="">-- Mitarbeiter wählen --</option>
                    {mitarbeiterOptionen.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            )}
            {aktion === 'sammel_storno' && (
              <div className="sm:col-span-2">
                <label className={labelCls} htmlFor="fa-storno">Storno-Grund</label>
                <input id="fa-storno" className={inputCls} value={stornoGrund} onChange={(e) => setStornoGrund(e.target.value)} />
              </div>
            )}
            <div className="sm:col-span-2">
              <label className={labelCls} htmlFor="fa-grund">Grund (GoBD-Nachweis)</label>
              <input id="fa-grund" className={inputCls} value={anfrageGrund} onChange={(e) => setAnfrageGrund(e.target.value)} />
            </div>
          </div>
          <div className="mt-4">
            <Button onClick={() => void anfordern()} disabled={speichert || !anfrageGrund.trim()}>
              Freigabe anfordern
            </Button>
          </div>
          <p className="mt-2 text-xs text-ink-muted">
            Satz-Änderungen (rückwirkend) werden direkt aus den Satz-Formularen angefordert.
            Freigaben laufen 14 Tage; die freigebende Person darf nicht die anfordernde sein.
          </p>
        </CardContent>
      </Card>

      <Card variant="bordered">
        <CardHeader className="flex flex-wrap items-center justify-between gap-3">
          <CardTitle>Anforderungen</CardTitle>
          <label className="flex items-center gap-2 text-sm text-ink">
            <input type="checkbox" checked={nurOffen} onChange={(e) => setNurOffen(e.target.checked)} />
            Nur offene
          </label>
        </CardHeader>
        <CardContent>
          {laedt && <p className="text-sm text-ink-muted">Lade…</p>}
          {!laedt && freigaben.length === 0 && (
            <p className="text-sm text-ink-muted">Keine Anforderungen vorhanden.</p>
          )}
          <ul className="divide-y divide-gray-100">
            {freigaben.map((f) => (
              <li key={f.id} className="py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_FARBE[f.status] ?? ''}`}>
                    {STATUS_LABEL[f.status] ?? f.status}
                  </span>
                  <span className="text-sm font-medium text-ink">{AKTION_LABEL[f.aktion]}</span>
                  <span className="text-xs text-ink-muted">
                    von {f.antragsteller_name ?? f.angefordert_von ?? '–'}
                    {f.freigeber_name ? ` · freigeg. ${f.freigeber_name}` : ''}
                  </span>
                </div>
                <p className="mt-1 text-xs text-ink-muted">{f.grund}</p>
                <p className="text-xs text-ink-muted">
                  Ziel: {JSON.stringify(f.ziel_referenz).slice(0, 160)} · Ablauf: {f.ablauf_am.slice(0, 10)}
                </p>
                {f.ablehnungsgrund && (
                  <p className="text-xs text-red-600">Ablehnung: {f.ablehnungsgrund}</p>
                )}
                {f.ausfuehrung_ergbnis && (
                  <p className="text-xs text-green-700">Ausgeführt: {f.ausfuehrung_ergbnis}</p>
                )}
                {f.status === 'offen' && (
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <input
                      className={`${inputCls} max-w-xs`}
                      placeholder="Ablehnungsgrund (nur bei Ablehnen)"
                      value={entscheidGrund[f.id] ?? ''}
                      onChange={(e) => setEntscheidGrund((prev) => ({ ...prev, [f.id]: e.target.value }))}
                    />
                    <Button size="sm" variant="success" onClick={() => void entscheiden(f, 'freigegeben')}>
                      Freigeben
                    </Button>
                    <Button
                      size="sm"
                      variant="danger"
                      disabled={!(entscheidGrund[f.id] ?? '').trim()}
                      onClick={() => void entscheiden(f, 'abgelehnt')}
                    >
                      Ablehnen
                    </Button>
                  </div>
                )}
                {f.status === 'freigegeben' && !f.ausfuehrung_ergbnis && (
                  <div className="mt-2">
                    <Button size="sm" onClick={() => void ausfuehren(f)}>
                      Aktion ausführen
                    </Button>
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
