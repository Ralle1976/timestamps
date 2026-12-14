/**
 * EinsatzDialog (MS 10 SOLL-Ressourcenplaner): Einzel- und Serien-Anlage
 * (Drag-Range) von Einsätzen. Im Serien-Popover: 3 Ausnahme-Checkboxen
 * (Samstag/Sonntag/Feiertage) + Serien-Feiertagsregel + Live-Konflikt-
 * Vorschau mit 1-Klick-Ersatzvorschlag.
 */
import { useMemo, useState, useEffect } from 'react';
import type { BoardOptionen, EinsatzOut, EinsatzPayload, Slot, EinsatzStatus, ZeileOut } from '../../services/planungstafelService';
import type { DatumSlotZelle } from './BoardGrid';
import { SERIE_DEFAULTS, serieTage, type FeiertagsRegel, type SerieRegeln } from './serie';
import { vorschauKonflikte, ersatzvorschlag } from './konfliktPreview';
import type { Bundesland } from './feiertage';

interface Props {
  zelle: DatumSlotZelle | null;
  optionen: BoardOptionen;
  alleZeilen: ZeileOut[] | null;
  land: Bundesland;
  range: { von: string; bis: string; slot: string | null } | null;
  prefill?: Partial<EinsatzPayload> | null;
  onSpeichern: (id: string | null, payload: EinsatzPayload, tage?: string[]) => Promise<void>;
  onStorno: (id: string) => Promise<void>;
  onClose: () => void;
}

const FIELD = 'min-h-[44px] w-full rounded border border-ink-strong bg-surface px-2.5 py-1.5 text-sm text-ink';
const LBL = 'block text-xs font-semibold text-ink-muted mb-0.5';

export default function EinsatzDialog({
  zelle, optionen, alleZeilen, land, range, prefill,
  onSpeichern, onStorno, onClose,
}: Props) {
  const e: EinsatzOut | null = zelle?.einsatz ?? null;
  const [datum, setDatum] = useState(zelle?.datum ?? '');
  const [slot, setSlot] = useState<Slot>((zelle?.slot as Slot) ?? 'tag');
  const [status, setStatus] = useState<EinsatzStatus>(e?.status ?? 'geplant');
  const [auftragId, setAuftragId] = useState(e?.auftrag_id ?? '');
  const [maschineId, setMaschineId] = useState(e?.maschine_id ?? '');
  const [kolonneId, setKolonneId] = useState(e?.kolonne_id ?? '');
  const [startZeit, setStartZeit] = useState(e?.start_zeit?.slice(0, 5) ?? '');
  const [endZeit, setEndZeit] = useState(e?.end_zeit?.slice(0, 5) ?? '');
  const [notiz, setNotiz] = useState(e?.notiz ?? '');
  const [busy, setBusy] = useState(false);
  const [dlgError, setDlgError] = useState<string | null>(null);
  const [regeln, setRegeln] = useState<SerieRegeln>(SERIE_DEFAULTS);
  const [rVon, setRVon] = useState(range?.von ?? zelle?.datum ?? '');
  const [rBis, setRBis] = useState(range?.bis ?? zelle?.datum ?? '');
  const serienModus = !!range && range.von !== range.bis;

  useEffect(() => {
    if (zelle) {
      setDatum(zelle.datum);
      setSlot((zelle.slot as Slot) ?? 'tag');
      setStatus(zelle.einsatz?.status ?? 'geplant');
      setAuftragId(zelle.einsatz?.auftrag_id ?? '');
      setMaschineId(zelle.einsatz?.maschine_id ?? '');
      setKolonneId(zelle.einsatz?.kolonne_id ?? '');
      setStartZeit(zelle.einsatz?.start_zeit?.slice(0, 5) ?? '');
      setEndZeit(zelle.einsatz?.end_zeit?.slice(0, 5) ?? '');
      setNotiz(zelle.einsatz?.notiz ?? '');
      setRVon(range?.von ?? zelle.datum);
      setRBis(range?.bis ?? zelle.datum);
      if (prefill) {
        if (prefill.auftrag_id !== undefined) setAuftragId(prefill.auftrag_id ?? '');
        if (prefill.maschine_id !== undefined) setMaschineId(prefill.maschine_id ?? '');
        if (prefill.kolonne_id !== undefined) setKolonneId(prefill.kolonne_id ?? '');
        if (prefill.start_zeit) setStartZeit(prefill.start_zeit.slice(0, 5));
        if (prefill.notiz) setNotiz(prefill.notiz);
      }
    }
  }, [zelle, range, prefill]);

  const zeile: ZeileOut | null = zelle?.zeile ?? null;
  const tage = useMemo(
    () => (serienModus && rVon && rBis ? serieTage(rVon, rBis, regeln, land) : []),
    [serienModus, rVon, rBis, regeln, land],
  );
  const vorschau = useMemo(() => {
    if (!zeile || !alleZeilen || !rVon) return [];
    return vorschauKonflikte(zeile, alleZeilen, rVon, rBis, slot, maschineId || null, land);
  }, [zeile, alleZeilen, rVon, rBis, slot, maschineId, land]);

  if (!zelle) return null;
  const payload: EinsatzPayload = {
    mitarbeiter_id: zelle.zeile.mitarbeiter_id,
    datum, slot, status,
    auftrag_id: auftragId || null,
    maschine_id: maschineId || null,
    kolonne_id: kolonneId || null,
    start_zeit: startZeit ? `${startZeit}:00` : null,
    end_zeit: endZeit ? `${endZeit}:00` : null,
    notiz: notiz || null,
  };
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label="Einsatz bearbeiten">
      <div className="w-full max-w-lg rounded-xl border border-ink-border bg-surface p-5 shadow-lg">
        <h2 className="mb-3 text-base font-semibold text-ink">
          {e ? 'Einsatz ändern' : 'Neuer Einsatz'} — {zelle.zeile.name}
        </h2>
        <div className="grid grid-cols-2 gap-2">
          <div><label className={LBL}>Datum</label>
            <input type="date" className={FIELD} value={datum} onChange={(ev) => setDatum(ev.target.value)} /></div>
          <div><label className={LBL}>Slot</label>
            <select className={FIELD} value={slot} onChange={(ev) => setSlot(ev.target.value as Slot)}>
              <option value="tag">Tag</option><option value="frueh">Früh</option>
              <option value="spaet">Spät</option><option value="nacht">Nacht</option>
            </select></div>
          <div><label className={LBL}>Status</label>
            <select className={FIELD} value={status} onChange={(ev) => setStatus(ev.target.value as EinsatzStatus)}>
              <option value="geplant">Geplant</option>
              <option value="bestaetigt">Bestätigt</option>
              <option value="abgesagt">Abgesagt</option>
            </select></div>
          <div><label className={LBL}>Auftrag</label>
            <select className={FIELD} value={auftragId} onChange={(ev) => setAuftragId(ev.target.value)}>
              <option value="">— kein —</option>
              {optionen.auftraege.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select></div>
          <div><label className={LBL}>Maschine</label>
            <select className={FIELD} value={maschineId} onChange={(ev) => setMaschineId(ev.target.value)}>
              <option value="">— keine —</option>
              {optionen.maschinen.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
            </select></div>
          <div><label className={LBL}>Kolonne</label>
            <select className={FIELD} value={kolonneId} onChange={(ev) => setKolonneId(ev.target.value)}>
              <option value="">— keine —</option>
              {optionen.kolonnen.map((k) => <option key={k.id} value={k.id}>{k.name}</option>)}
            </select></div>
          <div><label className={LBL}>Start</label>
            <input type="time" className={FIELD} value={startZeit} onChange={(ev) => setStartZeit(ev.target.value)} /></div>
          <div><label className={LBL}>Ende</label>
            <input type="time" className={FIELD} value={endZeit} onChange={(ev) => setEndZeit(ev.target.value)} /></div>
          <div className="col-span-2"><label className={LBL}>Notiz</label>
            <input className={FIELD} value={notiz} maxLength={500}
              onChange={(ev) => setNotiz(ev.target.value)} /></div>
        </div>
        {serienModus && (
          <div className="zr-schichtkante-akzent mt-3 rounded border border-ink-border bg-surface-sunken p-3 text-xs text-ink">
            <p className="mb-1 font-semibold">
              Serie: {rVon} – {rBis} ({tage.length} Tage werden geplant)
            </p>
            <div className="flex flex-wrap gap-3">
              <label className="flex items-center gap-1">
                <input type="checkbox" checked={regeln.samstag}
                  onChange={(ev) => setRegeln({ ...regeln, samstag: ev.target.checked })} />
                Samstag planen
              </label>
              <label className="flex items-center gap-1">
                <input type="checkbox" checked={regeln.sonntag}
                  onChange={(ev) => setRegeln({ ...regeln, sonntag: ev.target.checked })} />
                Sonntag planen
              </label>
              <label className="flex items-center gap-1">
                <input type="checkbox" checked={regeln.feiertageEinschliessen}
                  onChange={(ev) => setRegeln({ ...regeln, feiertageEinschliessen: ev.target.checked })} />
                Feiertage einschließen
              </label>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <label className="flex items-center gap-1">
                Feiertagsregel:
                <select value={regeln.feiertagsRegel} className="rounded border border-ink-border px-1 py-0.5"
                  onChange={(ev) => setRegeln({ ...regeln, feiertagsRegel: ev.target.value as FeiertagsRegel })}>
                  <option value="auslassen">Auslassen</option>
                  <option value="naechster_werktag">Nächster Werktag</option>
                  <option value="trotzdem">Trotzdem planen</option>
                </select>
              </label>
              <button type="button"
                onClick={() => {
                  const ersatz = ersatzvorschlag(zeile as ZeileOut, alleZeilen ?? [], rVon, rBis, slot, maschineId || null, land);
                  if (ersatz) { setRVon(ersatz.von); setRBis(ersatz.bis); }
                }}
                className="min-h-[44px] rounded border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-primary-700 hover:bg-primary-50">
                1-Klick-Ersatzvorschlag
              </button>
            </div>
            {vorschau.length > 0 && (
              <ul className="mt-2 max-h-28 overflow-auto" aria-label="Konflikt-Vorschau">
                {vorschau.map((k, i) => (
                  <li key={i} className={k.hart ? 'text-red-700' : 'text-amber-700'}>
                    {k.hart ? '⛔' : '⚠'} {k.regel}: {k.text}
                  </li>
                ))}
              </ul>
            )}
            <p className="mt-1 text-[10px] text-ink-muted">
              Vorschau clientseitig — harte Prüfung beim Speichern serverseitig.
            </p>
          </div>
        )}
        {!serienModus && vorschau.length > 0 && (
          <ul className="mt-2 max-h-24 overflow-auto rounded border border-amber-300 bg-amber-50 p-1 text-[11px]" aria-label="Konflikt-Vorschau">
            {vorschau.map((k, i) => (
              <li key={i} className={k.hart ? 'text-red-700' : 'text-amber-700'}>
                {k.hart ? '⛔' : '⚠'} {k.regel}: {k.text}
              </li>
            ))}
          </ul>
        )}
        {dlgError && (
          <p role="alert" className="mt-2 rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-800">
            {dlgError}
          </p>
        )}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <span className="flex-1">
            {e && (
              <button type="button" disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  setDlgError(null);
                  try { await onStorno(e.id); onClose(); }
                  catch (err) { setDlgError(err instanceof Error ? err.message : 'Fehler beim Absagen'); }
                  finally { setBusy(false); }
                }}
                className="min-h-[44px] rounded-md border border-danger-600/40 px-3 py-2 text-xs font-semibold text-danger-600 hover:bg-danger-50">
                Einsatz absagen
              </button>
            )}
          </span>
          <button type="button" onClick={onClose}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3.5 py-2 text-xs font-medium text-ink hover:bg-surface-sunken">
            Abbrechen
          </button>
          <button type="button" disabled={busy || !datum || (serienModus && tage.length === 0)}
            onClick={async () => {
              setBusy(true);
              setDlgError(null);
              try {
                await onSpeichern(e?.id ?? null, payload, serienModus ? tage : undefined);
                onClose();
              } catch (err) {
                setDlgError(err instanceof Error ? err.message : 'Speichern wegen Konflikt abgelehnt');
              } finally { setBusy(false); }
            }}
            className="min-h-[44px] rounded-md bg-primary-600 px-4 py-2 text-xs font-semibold text-white hover:bg-primary-700 disabled:opacity-40">
            {serienModus ? `Serie anlegen (${tage.length} Tage)` : e ? 'Änderungen speichern' : 'Einsatz anlegen'}
          </button>
        </div>
      </div>
    </div>
  );
}
