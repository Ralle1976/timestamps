/**
 * StundensaetzeSection (MS 4 + Wave 3C GoBD-Historie)
 * Versionierte Mitarbeiter-Stundensaetze (Lohn/Kosten): Stichtag-Historie ohne
 * stille Ueberschreibung, Pflichtbegruendung & Vier-Augen-Freigabe.
 */

import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { History } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, InlineAlert } from '../common';
import { useI18n } from '../../i18n';
import {
  createMitarbeiterStundensatz,
  fetchMitarbeiterStundensaetze,
  getErrorMessage,
  getMitarbeiterOptionen,
  parseSatzFehler,
  requestVierAugen,
  type MitarbeiterOption,
} from '../../services';
import type { MitarbeiterStundensatzResponse } from '../../types';
import { heuteString, inputCls, labelCls, satzBasisRequest, toApiDecimal, eu } from './saetzeShared';

function sliceStatus(von: string, bis: string | null): 'active' | 'scheduled' | 'historical' {
  const today = heuteString();
  if (von > today) return 'scheduled';
  if (bis && bis < today) return 'historical';
  return 'active';
}

export const StundensaetzeSection: React.FC = () => {
  const { t } = useI18n();
  const [mitarbeiterId, setMitarbeiterId] = useState('');
  const [lohnsatz, setLohnsatz] = useState('');
  const [kostensatz, setKostensatz] = useState('');
  const [gueltigVon, setGueltigVon] = useState(heuteString());
  const [gueltigBis, setGueltigBis] = useState('');
  const [grund, setGrund] = useState('');
  const [fehler, setFehler] = useState<string | null>(null);
  const [rueckwirkendPayload, setRueckwirkendPayload] = useState<Record<string, unknown> | null>(null);
  const [speichert, setSpeichert] = useState(false);

  const [versionen, setVersionen] = useState<MitarbeiterStundensatzResponse[] | null>(null);
  const [laedtVersionen, setLaedtVersionen] = useState(false);
  const [mitarbeiterOptionen, setMitarbeiterOptionen] = useState<MitarbeiterOption[]>([]);

  useEffect(() => {
    void getMitarbeiterOptionen()
      .then((list) => setMitarbeiterOptionen(list))
      .catch(() => {});
  }, []);

  const satzAnlegen = async () => {
    if (!mitarbeiterId.trim() || speichert) return;
    if (grund.trim().length < 5) {
      setFehler(t('saetze.reasonRequiredHint'));
      return;
    }
    setSpeichert(true);
    setFehler(null);
    setRueckwirkendPayload(null);
    try {
      await createMitarbeiterStundensatz({
        ...satzBasisRequest({ gueltigVon, gueltigBis, grund: grund.trim() }),
        mitarbeiter_id: mitarbeiterId.trim(),
        lohnsatz_eur: toApiDecimal(lohnsatz),
        kostensatz_eur: toApiDecimal(kostensatz),
      });
      toast.success('Stundensatz-Version angelegt');
      setGrund('');
      if (versionen !== null) {
        const daten = await fetchMitarbeiterStundensaetze(mitarbeiterId.trim());
        setVersionen(daten);
      }
    } catch (err) {
      const satzFehlerInfo = parseSatzFehler(err);
      if (satzFehlerInfo?.code === 'vier_augen_erforderlich') {
        setFehler(satzFehlerInfo.message);
        setRueckwirkendPayload({
          satz_typ: 'mitarbeiter_stundensatz',
          felder: {
            ...satzBasisRequest({ gueltigVon, gueltigBis, grund: grund.trim() }),
            mitarbeiter_id: mitarbeiterId.trim(),
            lohnsatz_eur: toApiDecimal(lohnsatz),
            kostensatz_eur: toApiDecimal(kostensatz),
          },
        });
      } else {
        setFehler(satzFehlerInfo ? satzFehlerInfo.message : getErrorMessage(err));
      }
    } finally {
      setSpeichert(false);
    }
  };

  const freigabeAnfordern = async () => {
    if (!rueckwirkendPayload) return;
    try {
      await requestVierAugen({
        aktion: 'satz_aenderung',
        ziel_referenz: { satz_typ: 'mitarbeiter_stundensatz', mitarbeiter_id: mitarbeiterId.trim() },
        payload: rueckwirkendPayload,
        grund: grund || 'Rueckwirkende Stundensatz-Aenderung',
      });
      toast.success('Vier-Augen-Freigabe angefordert — eine zweite Person muss freigeben');
      setFehler(null);
      setRueckwirkendPayload(null);
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  };

  const versionenLaden = async () => {
    if (!mitarbeiterId.trim()) return;
    setLaedtVersionen(true);
    try {
      const daten = await fetchMitarbeiterStundensaetze(mitarbeiterId.trim());
      setVersionen(daten);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setLaedtVersionen(false);
    }
  };

  return (
    <div className="space-y-6">
      <InlineAlert variant="info">{t('saetze.gobdHistoryNotice')}</InlineAlert>

      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Neue Stundensatz-Version anlegen</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className={labelCls} htmlFor="ms-id">Mitarbeiter wählen</label>
              <select id="ms-id" className={inputCls} value={mitarbeiterId} onChange={(e) => setMitarbeiterId(e.target.value)}>
                <option value="">-- Mitarbeiter wählen --</option>
                {mitarbeiterOptionen.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls} htmlFor="ms-lohn">Lohnsatz EUR/Std</label>
              <input id="ms-lohn" className={`${inputCls} tabular-nums`} value={lohnsatz} onChange={(e) => setLohnsatz(e.target.value)} placeholder="z. B. 16,00" inputMode="decimal" />
            </div>
            <div>
              <label className={labelCls} htmlFor="ms-kosten">Kostensatz EUR/Std</label>
              <input id="ms-kosten" className={`${inputCls} tabular-nums`} value={kostensatz} onChange={(e) => setKostensatz(e.target.value)} placeholder="z. B. 22,00" inputMode="decimal" />
            </div>
            <div>
              <label className={labelCls} htmlFor="ms-von">Gültig ab</label>
              <input id="ms-von" type="date" className={`${inputCls} tabular-nums`} value={gueltigVon} onChange={(e) => setGueltigVon(e.target.value)} />
            </div>
            <div>
              <label className={labelCls} htmlFor="ms-bis">Gültig bis (leer = unbefristet)</label>
              <input id="ms-bis" type="date" className={`${inputCls} tabular-nums`} value={gueltigBis} onChange={(e) => setGueltigBis(e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <label className={labelCls} htmlFor="ms-grund">Grund (GoBD-Pflichtnachweis, mind. 5 Zeichen)</label>
              <input id="ms-grund" minLength={5} className={inputCls} value={grund} onChange={(e) => setGrund(e.target.value)} placeholder="z. B. Gehaltserhöhung zum 01.03." />
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={() => void satzAnlegen()} disabled={!mitarbeiterId.trim() || speichert} isLoading={speichert}>
              Neue Version anlegen
            </Button>
            {rueckwirkendPayload && (
              <Button variant="secondary" onClick={() => void freigabeAnfordern()}>
                Rückwirkend: Vier-Augen-Freigabe anfordern
              </Button>
            )}
          </div>
          {fehler && (
            <InlineAlert variant="warning" className="mt-3">
              {fehler}
            </InlineAlert>
          )}
        </CardContent>
      </Card>

      <Card variant="bordered">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle>GoBD-Stichtags-Historie des Mitarbeiters</CardTitle>
            <Button variant="secondary" size="sm" onClick={() => void versionenLaden()} disabled={!mitarbeiterId.trim()} isLoading={laedtVersionen}>
              <History className="me-1.5 h-4 w-4" aria-hidden="true" />
              Historie laden
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {versionen !== null && versionen.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-ink-border text-start text-ink-muted">
                    <th className="py-2 pe-2">Status</th>
                    <th className="py-2 pe-2">Zeitraum</th>
                    <th className="py-2 pe-2 text-end">Lohn EUR/Std</th>
                    <th className="py-2 pe-2 text-end">Kosten EUR/Std</th>
                    <th className="py-2">Begründung</th>
                  </tr>
                </thead>
                <tbody>
                  {versionen.map((v) => {
                    const st = sliceStatus(v.gueltig_von, v.gueltig_bis);
                    const badgeCls =
                      st === 'active'
                        ? 'border-success-600/30 bg-success-50 text-success-600'
                        : st === 'scheduled'
                          ? 'border-primary-600/30 bg-primary-50 text-primary-ink'
                          : 'border-ink-border bg-surface-sunken text-ink-muted';
                    const badgeLabel =
                      st === 'active'
                        ? t('saetze.statusActive')
                        : st === 'scheduled'
                          ? t('saetze.statusScheduled')
                          : t('saetze.statusHistorical');
                    return (
                      <tr key={v.id} className="border-t border-ink-border">
                        <td className="py-2 pe-2">
                          <span className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${badgeCls}`}>
                            {badgeLabel}
                          </span>
                        </td>
                        <td className="py-2 pe-2 tabular-nums text-ink">
                          {v.gueltig_von} bis {v.gueltig_bis ?? 'offen'}
                        </td>
                        <td className="py-2 pe-2 text-end font-semibold tabular-nums text-ink">
                          {eu(v.lohnsatz_eur)}
                        </td>
                        <td className="py-2 pe-2 text-end font-semibold tabular-nums text-ink">
                          {eu(v.kostensatz_eur)}
                        </td>
                        <td className="py-2 text-ink-muted">{v.grund}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          {versionen !== null && versionen.length === 0 && (
            <EmptyState
              icon={History}
              title="Keine Satz-Historie vorhanden"
              description="Für diesen Mitarbeiter wurden noch keine zeitlichen Stundensätze hinterlegt."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
};
