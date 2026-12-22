/**
 * ZuschlagVerrechnungSection (MS 4)
 * Zuschlagssaetze (Ueberstunden/Nacht/Sonntag/Feiertag/Zulage - Prozent oder
 * Fixbetrag) und Verrechnungssaetze (Leistung/Satz, auftragsspezifisch oder
 * mandantenweit) anlegen und auflisten. Rueckwirkend -> Vier-Augen.
 */

import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import {
  apiClient,
  createVerrechnungssatz,
  createZuschlagssatz,
  fetchVerrechnungssaetze,
  fetchZuschlagssaetze,
  getErrorMessage,
  parseSatzFehler,
  requestVierAugen,
} from '../../services';
import type { Auftrag, VerrechnungssatzResponse, ZuschlagssatzResponse } from '../../types';
import { heuteString, inputCls, labelCls, satzBasisRequest, toApiDecimal, eu } from './saetzeShared';

const ZUSCHLAG_TYPEN = ['ueberstunden', 'nacht', 'sonntag', 'feiertag', 'zulage'] as const;

interface Props {
  qualifikationen: { id: string; name: string }[];
}

export const ZuschlagVerrechnungSection: React.FC<Props> = ({ qualifikationen }) => {
  const [auftraege, setAuftraege] = useState<Auftrag[]>([]);
  const [zuschlaege, setZuschlaege] = useState<ZuschlagssatzResponse[]>([]);
  const [verrechnungen, setVerrechnungen] = useState<VerrechnungssatzResponse[]>([]);

  const [zTyp, setZTyp] = useState<(typeof ZUSCHLAG_TYPEN)[number]>('ueberstunden');
  const [zQualId, setZQualId] = useState('');
  const [zProzent, setZProzent] = useState('');
  const [zFix, setZFix] = useState('');
  const [zVon, setZVon] = useState(heuteString());
  const [zBis, setZBis] = useState('');
  const [zGrund, setZGrund] = useState('');
  const [zFehler, setZFehler] = useState<string | null>(null);
  const [zPayload, setZPayload] = useState<Record<string, unknown> | null>(null);
  const [zSpeichert, setZSpeichert] = useState(false);

  const [vAuftragId, setVAuftragId] = useState('');
  const [vLeistung, setVLeistung] = useState('');
  const [vSatz, setVSatz] = useState('');
  const [vVon, setVVon] = useState(heuteString());
  const [vBis, setVBis] = useState('');
  const [vGrund, setVGrund] = useState('');
  const [vFehler, setVFehler] = useState<string | null>(null);
  const [vPayload, setVPayload] = useState<Record<string, unknown> | null>(null);
  const [vSpeichert, setVSpeichert] = useState(false);

  useEffect(() => {
    const laden = async () => {
      try {
        const [a, zs, vs] = await Promise.all([
          apiClient.get<Auftrag[]>('/auftraege').then((res) => res.data),
          fetchZuschlagssaetze(),
          fetchVerrechnungssaetze(),
        ]);
        setAuftraege(a);
        setZuschlaege(zs);
        setVerrechnungen(vs);
      } catch (err) {
        toast.error(getErrorMessage(err));
      }
    };
    void laden();
  }, []);

  const vierAugenAnfordern = async (
    satzTyp: string,
    payload: Record<string, unknown>,
    zielReferenz: Record<string, unknown>,
    grundText: string,
    onOk: () => void
  ) => {
    try {
      await requestVierAugen({
        aktion: 'satz_aenderung',
        ziel_referenz: zielReferenz,
        payload,
        grund: grundText || 'Rueckwirkende Satz-Aenderung',
      });
      toast.success('Vier-Augen-Freigabe angefordert - eine zweite Person muss freigeben');
      onOk();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const zuschlagAnlegen = async () => {
    if (zSpeichert) return;
    setZSpeichert(true);
    setZFehler(null);
    setZPayload(null);
    const felder = {
      ...satzBasisRequest({ gueltigVon: zVon, gueltigBis: zBis, grund: zGrund }),
      typ: zTyp,
      qualifikation_id: zQualId || null,
      prozent: toApiDecimal(zProzent),
      fix_eur: toApiDecimal(zFix),
    };
    try {
      const satz = await createZuschlagssatz(felder);
      toast.success('Zuschlagssatz angelegt');
      setZuschlaege((prev) => [satz, ...prev]);
      setZGrund('');
    } catch (err) {
      const info = parseSatzFehler(err);
      if (info?.code === 'vier_augen_erforderlich') {
        setZFehler(info.message);
        setZPayload({ satz_typ: 'zuschlagssatz', felder });
      } else {
        setZFehler(info ? info.message : getErrorMessage(err));
      }
    } finally {
      setZSpeichert(false);
    }
  };

  const verrechnungAnlegen = async () => {
    if (vSpeichert || !vLeistung.trim() || !vSatz.trim()) return;
    setVSpeichert(true);
    setVFehler(null);
    setVPayload(null);
    const felder = {
      ...satzBasisRequest({ gueltigVon: vVon, gueltigBis: vBis, grund: vGrund }),
      auftrag_id: vAuftragId || null,
      leistung: vLeistung.trim(),
      satz_eur: toApiDecimal(vSatz) ?? '0.00',
    };
    try {
      const satz = await createVerrechnungssatz(felder);
      toast.success('Verrechnungssatz angelegt');
      setVerrechnungen((prev) => [satz, ...prev]);
      setVGrund('');
    } catch (err) {
      const info = parseSatzFehler(err);
      if (info?.code === 'vier_augen_erforderlich') {
        setVFehler(info.message);
        setVPayload({ satz_typ: 'verrechnungssatz', felder });
      } else {
        setVFehler(info ? info.message : getErrorMessage(err));
      }
    } finally {
      setVSpeichert(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Zuschlagssatz anlegen (Prozent oder Fixbetrag)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className={labelCls} htmlFor="z-typ">Typ</label>
              <select id="z-typ" className={inputCls} value={zTyp} onChange={(e) => setZTyp(e.target.value as typeof zTyp)}>
                {ZUSCHLAG_TYPEN.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls} htmlFor="z-qual">Qualifikation (leer = mandantenweit)</label>
              <select id="z-qual" className={inputCls} value={zQualId} onChange={(e) => setZQualId(e.target.value)}>
                <option value="">Mandantenweit</option>
                {qualifikationen.map((q) => (
                  <option key={q.id} value={q.id}>{q.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls} htmlFor="z-prozent">Prozent (z. B. 25)</label>
              <input id="z-prozent" className={inputCls} value={zProzent} onChange={(e) => { setZProzent(e.target.value); if (e.target.value) setZFix(''); }} inputMode="decimal" />
            </div>
            <div>
              <label className={labelCls} htmlFor="z-fix">Fix EUR/Std (z. B. 2,50)</label>
              <input id="z-fix" className={inputCls} value={zFix} onChange={(e) => { setZFix(e.target.value); if (e.target.value) setZProzent(''); }} inputMode="decimal" />
            </div>
            <div>
              <label className={labelCls} htmlFor="z-von">Gültig von</label>
              <input id="z-von" type="date" className={inputCls} value={zVon} onChange={(e) => setZVon(e.target.value)} />
            </div>
            <div>
              <label className={labelCls} htmlFor="z-bis">Gültig bis (leer = unbefristet)</label>
              <input id="z-bis" type="date" className={inputCls} value={zBis} onChange={(e) => setZBis(e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <label className={labelCls} htmlFor="z-grund">Grund (GoBD-Nachweis)</label>
              <input id="z-grund" className={inputCls} value={zGrund} onChange={(e) => setZGrund(e.target.value)} placeholder="z. B. Tarifliche Nachtzulage" />
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={() => void zuschlagAnlegen()} disabled={zSpeichert}>Satz anlegen</Button>
            {zPayload && (
              <Button
                variant="secondary"
                onClick={() =>
                  void vierAugenAnfordern('zuschlagssatz', zPayload, { satz_typ: 'zuschlagssatz', typ: zTyp }, zGrund, () => {
                    setZFehler(null);
                    setZPayload(null);
                  })
                }
              >
                Rückwirkend: Vier-Augen-Freigabe anfordern
              </Button>
            )}
          </div>
          {zFehler && (
            <div role="alert" className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
              {zFehler}
            </div>
          )}
          <p className="mt-2 text-xs text-ink-muted">Genau eines von Prozent oder Fixbetrag muss gesetzt sein.</p>
        </CardContent>
      </Card>

      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Verrechnungssatz anlegen (Leistung/Satz)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className={labelCls} htmlFor="v-auftrag">Auftrag (leer = mandantenweit)</label>
              <select id="v-auftrag" className={inputCls} value={vAuftragId} onChange={(e) => { setVAuftragId(e.target.value); const a = auftraege.find((x) => x.id === e.target.value); if (a) setVLeistung(a.name); }}>
                <option value="">Mandantenweit</option>
                {auftraege.map((a) => (
                  <option key={a.id} value={a.id}>{a.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls} htmlFor="v-leistung">Leistung (= Schlüssel im Auftrag)</label>
              <input id="v-leistung" className={inputCls} value={vLeistung} onChange={(e) => setVLeistung(e.target.value)} placeholder="z. B. Catering Bauholz" />
            </div>
            <div>
              <label className={labelCls} htmlFor="v-satz">Satz EUR/Std</label>
              <input id="v-satz" className={inputCls} value={vSatz} onChange={(e) => setVSatz(e.target.value)} placeholder="z. B. 35,00" inputMode="decimal" />
            </div>
            <div>
              <label className={labelCls} htmlFor="v-von">Gültig von</label>
              <input id="v-von" type="date" className={inputCls} value={vVon} onChange={(e) => setVVon(e.target.value)} />
            </div>
            <div>
              <label className={labelCls} htmlFor="v-bis">Gültig bis (leer = unbefristet)</label>
              <input id="v-bis" type="date" className={inputCls} value={vBis} onChange={(e) => setVBis(e.target.value)} />
            </div>
            <div>
              <label className={labelCls} htmlFor="v-grund">Grund (GoBD-Nachweis)</label>
              <input id="v-grund" className={inputCls} value={vGrund} onChange={(e) => setVGrund(e.target.value)} placeholder="z. B. Konditionsanpassung" />
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={() => void verrechnungAnlegen()} disabled={vSpeichert || !vLeistung.trim() || !vSatz.trim()}>
              Satz anlegen
            </Button>
            {vPayload && (
              <Button
                variant="secondary"
                onClick={() =>
                  void vierAugenAnfordern('verrechnungssatz', vPayload, { satz_typ: 'verrechnungssatz', leistung: vLeistung }, vGrund, () => {
                    setVFehler(null);
                    setVPayload(null);
                  })
                }
              >
                Rückwirkend: Vier-Augen-Freigabe anfordern
              </Button>
            )}
          </div>
          {vFehler && (
            <div role="alert" className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
              {vFehler}
            </div>
          )}
        </CardContent>
      </Card>

      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Bestehende Sätze</CardTitle>
        </CardHeader>
        <CardContent>
          <h3 className="text-sm font-semibold text-ink">Zuschläge</h3>
          <table className="mt-2 w-full text-xs">
            <thead>
              <tr className="text-left text-ink-muted">
                <th className="py-1 pr-2">Typ</th>
                <th className="py-1 pr-2">Wert</th>
                <th className="py-1 pr-2">Zeitraum</th>
                <th className="py-1">Grund</th>
              </tr>
            </thead>
            <tbody>
              {zuschlaege.map((z) => (
                <tr key={z.id} className="border-t border-ink-border/70">
                  <td className="py-1 pr-2">{z.typ}</td>
                  <td className="py-1 pr-2">{z.prozent ? `${eu(z.prozent)} %` : `${eu(z.fix_eur)} EUR/Std`}</td>
                  <td className="py-1 pr-2">{z.gueltig_von} bis {z.gueltig_bis ?? 'offen'}</td>
                  <td className="py-1 text-ink-muted">{z.grund}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <h3 className="mt-4 text-sm font-semibold text-ink">Verrechnungssätze</h3>
          <table className="mt-2 w-full text-xs">
            <thead>
              <tr className="text-left text-ink-muted">
                <th className="py-1 pr-2">Leistung</th>
                <th className="py-1 pr-2">Satz EUR/Std</th>
                <th className="py-1 pr-2">Zeitraum</th>
                <th className="py-1">Grund</th>
              </tr>
            </thead>
            <tbody>
              {verrechnungen.map((v) => (
                <tr key={v.id} className="border-t border-ink-border/70">
                  <td className="py-1 pr-2">{v.leistung}</td>
                  <td className="py-1 pr-2">{eu(v.satz_eur)}</td>
                  <td className="py-1 pr-2">{v.gueltig_von} bis {v.gueltig_bis ?? 'offen'}</td>
                  <td className="py-1 text-ink-muted">{v.grund}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
};
