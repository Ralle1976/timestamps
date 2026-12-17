/**
 * EinsatzDialog (MS 10 SOLL-Ressourcenplaner): Einzel- und Serien-Anlage
 * (Drag-Range) von Einsätzen — wahlweise auf Mitarbeiter, Fahrzeug oder
 * Maschine als Haupt-Ressource (Inline-Anlage siehe HauptRessourceFeld).
 * Im Serien-Popover: 3 Ausnahme-Checkboxen (Samstag/Sonntag/Feiertage)
 * + Serien-Feiertagsregel + Live-Konfliktvorschau mit Ersatzvorschlag.
 */
import { useMemo, useRef, useState, useEffect, type MutableRefObject, type RefObject } from 'react';
import { getErrorMessage } from '../../services';
import type {
  BoardOptionen, EinsatzOut, EinsatzPayload, HauptRessourceTyp, PlanerRessourceOut,
  Slot, EinsatzStatus, ZeileOut,
} from '../../services/planungstafelService';
import { SERIE_DEFAULTS, serieTage, type SerieRegeln } from './serie';
import { vorschauKonflikte, ersatzvorschlag } from './konfliktPreview';
import { hauptRessourceId, hauptRessourcePayloadAusTyp } from './hauptRessource';
import HauptRessourceFeld, { type RessourceAnlegenData } from './HauptRessourceFeld';
import SerieRegelnBlock from './SerieRegelnBlock';
import type { Bundesland } from './feiertage';
import { useDialogFokus } from './workbench/dialogFokus';

/** Dialog-Bezug: Zeile optional (Neuer Einsatz ohne Zeilen-Bezug). */
export interface DialogZelle {
  zeile: ZeileOut | null;
  datum: string;
  slot: Slot | null;
  einsatz: EinsatzOut | null;
}

interface Props {
  zelle: DialogZelle | null;
  optionen: BoardOptionen;
  alleZeilen: ZeileOut[] | null;
  ressourcenZeilen: ZeileOut[] | null;
  defaultTyp: HauptRessourceTyp;
  land: Bundesland;
  range: { von: string; bis: string; slot: string | null } | null;
  prefill?: Partial<EinsatzPayload> | null;
  onRessourceAnlegen: (data: RessourceAnlegenData) => Promise<PlanerRessourceOut>;
  onSpeichern: (id: string | null, payload: EinsatzPayload, tage?: string[]) => Promise<void>;
  onStorno: (id: string) => Promise<void>;
  onClose: () => void;
}

const FIELD = 'min-h-[44px] w-full rounded border border-ink-strong bg-surface px-2.5 py-1.5 text-sm text-ink';
const LBL = 'block text-xs font-semibold text-ink-muted mb-0.5';

interface BodyProps extends Omit<Props, 'zelle'> {
  zelle: DialogZelle;
  cardRef?: RefObject<HTMLDivElement>;
  busyRef?: MutableRefObject<boolean>;
}

export default function EinsatzDialog(props: Props) {
  if (!props.zelle) return null;
  if (typeof document === 'undefined') {
    return <EinsatzDialogBody {...props} zelle={props.zelle} />;
  }
  return <EinsatzDialogMitFokus {...props} zelle={props.zelle} />;
}

function EinsatzDialogMitFokus(props: BodyProps) {
  const busyRef = useRef(false);
  const bereich = useDialogFokus<HTMLDivElement>(() => {
    if (!busyRef.current) props.onClose();
  });
  return <EinsatzDialogBody {...props} cardRef={bereich} busyRef={busyRef} />;
}

function EinsatzDialogBody({
  zelle, optionen, alleZeilen, ressourcenZeilen, defaultTyp, land, range, prefill,
  onRessourceAnlegen, onSpeichern, onStorno, onClose, cardRef, busyRef,
}: BodyProps) {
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
  const [hauptTyp, setHauptTyp] = useState<HauptRessourceTyp>(defaultTyp);
  const [hauptId, setHauptId] = useState('');
  const [neuRessource, setNeuRessource] = useState<PlanerRessourceOut | null>(null);
  const [busy, setBusy] = useState(false);
  const updateBusy = (next: boolean) => {
    if (busyRef) busyRef.current = next;
    setBusy(next);
  };
  const [dlgError, setDlgError] = useState<string | null>(null);
  const [regeln, setRegeln] = useState<SerieRegeln>(SERIE_DEFAULTS);
  const [rVon, setRVon] = useState(range?.von ?? zelle?.datum ?? '');
  const [rBis, setRBis] = useState(range?.bis ?? zelle?.datum ?? '');
  const serienModus = !!range && range.von !== range.bis;

  useEffect(() => {
    if (zelle) {
      setDatum(zelle.datum);
      setSlot(zelle.slot ?? 'tag');
      setStatus(zelle.einsatz?.status ?? 'geplant');
      setAuftragId(zelle.einsatz?.auftrag_id ?? '');
      setMaschineId(zelle.einsatz?.maschine_id ?? '');
      setKolonneId(zelle.einsatz?.kolonne_id ?? '');
      setStartZeit(zelle.einsatz?.start_zeit?.slice(0, 5) ?? '');
      setEndZeit(zelle.einsatz?.end_zeit?.slice(0, 5) ?? '');
      setNotiz(zelle.einsatz?.notiz ?? '');
      setRVon(range?.von ?? zelle.datum);
      setRBis(range?.bis ?? zelle.datum);
      setNeuRessource(null);
      // Vorbelegung der Haupt-Ressource: Einsatz -> Zeile -> Planer-Typ
      const einsatz = zelle.einsatz;
      if (einsatz?.mitarbeiter_id) {
        setHauptTyp('mitarbeiter');
        setHauptId(einsatz.mitarbeiter_id);
      } else if (einsatz?.ressource_id) {
        const z = (ressourcenZeilen ?? []).find((r) => r.zeile_id === einsatz.ressource_id);
        setHauptTyp(z?.ressource_typ ?? 'fahrzeug');
        setHauptId(einsatz.ressource_id);
      } else if (zelle.zeile) {
        setHauptTyp(zelle.zeile.ressource_typ);
        setHauptId(hauptRessourceId(zelle.zeile));
      } else {
        setHauptTyp(defaultTyp);
        setHauptId('');
      }
      if (prefill) {
        if (prefill.auftrag_id !== undefined) setAuftragId(prefill.auftrag_id ?? '');
        if (prefill.maschine_id !== undefined) setMaschineId(prefill.maschine_id ?? '');
        if (prefill.kolonne_id !== undefined) setKolonneId(prefill.kolonne_id ?? '');
        if (prefill.start_zeit) setStartZeit(prefill.start_zeit.slice(0, 5));
        if (prefill.notiz) setNotiz(prefill.notiz);
      }
    }
    // Absichtlich ohne defaultTyp/ressourcenZeilen: Board-Reload darf die Auswahl nicht zuruecksetzen
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zelle, range, prefill]);

  const tage = useMemo(
    () => (serienModus && rVon && rBis ? serieTage(rVon, rBis, regeln, land) : []),
    [serienModus, rVon, rBis, regeln, land],
  );
  const alleZeilenKomplett = useMemo(
    () => [...(alleZeilen ?? []), ...(ressourcenZeilen ?? [])],
    [alleZeilen, ressourcenZeilen],
  );
  const vorschauZeile: ZeileOut | null = useMemo(
    () => alleZeilenKomplett.find((z) => hauptRessourceId(z) === hauptId && z.ressource_typ === hauptTyp) ?? null,
    [alleZeilenKomplett, hauptId, hauptTyp],
  );
  const vorschau = useMemo(() => {
    if (!vorschauZeile || !rVon) return [];
    return vorschauKonflikte(
      vorschauZeile, alleZeilenKomplett, rVon, rBis, slot,
      hauptTyp === 'mitarbeiter' ? maschineId || null : null, land, auftragId || null,
    );
  }, [vorschauZeile, alleZeilenKomplett, rVon, rBis, slot, maschineId, hauptTyp, land, auftragId]);

  const titelName = vorschauZeile?.name ?? neuRessource?.name;
  const payload: EinsatzPayload = {
    ...hauptRessourcePayloadAusTyp(hauptTyp, hauptId),
    datum, slot, status,
    auftrag_id: auftragId || null,
    maschine_id: hauptTyp === 'mitarbeiter' ? maschineId || null : null,
    kolonne_id: kolonneId || null,
    start_zeit: startZeit ? `${startZeit}:00` : null,
    end_zeit: endZeit ? `${endZeit}:00` : null,
    notiz: notiz || null,
  };
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog" aria-modal="true" aria-label="Einsatz bearbeiten"
      data-testid="einsatz-dialog"
    >
      <div
        ref={cardRef}
        tabIndex={-1}
        className="max-h-[calc(100dvh-2rem)] w-full max-w-lg overflow-y-auto rounded-xl border border-ink-border bg-surface p-5 shadow-lg"
      >
        <h2 className="mb-3 text-base font-semibold text-ink">
          {e ? `Einsatz ändern${titelName ? ` — ${titelName}` : ''}` : 'Neuer Einsatz'}
        </h2>
        <div className="mb-3 rounded border border-ink-border p-2.5">
          <HauptRessourceFeld
            typ={hauptTyp}
            onTyp={setHauptTyp}
            id={hauptId}
            onId={setHauptId}
            mitarbeiterZeilen={alleZeilen ?? []}
            ressourcenZeilen={ressourcenZeilen ?? []}
            neuRessource={neuRessource}
            onAnlegen={async (data) => {
              const res = await onRessourceAnlegen(data);
              setNeuRessource(res);
              return res;
            }}
          />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div><label className={LBL}>Datum</label>
            <input type="date" className={FIELD} data-testid="einsatz-datum" value={datum} onChange={(ev) => setDatum(ev.target.value)} /></div>
          <div><label className={LBL}>Slot</label>
            <select className={FIELD} data-testid="einsatz-slot" value={slot} onChange={(ev) => setSlot(ev.target.value as Slot)}>
              <option value="tag">Tag</option><option value="frueh">Früh</option>
              <option value="spaet">Spät</option><option value="nacht">Nacht</option>
            </select></div>
          <div><label className={LBL}>Status</label>
            <select className={FIELD} data-testid="einsatz-status" value={status} onChange={(ev) => setStatus(ev.target.value as EinsatzStatus)}>
              <option value="geplant">Geplant</option>
              <option value="bestaetigt">Bestätigt</option>
              <option value="abgesagt">Abgesagt</option>
            </select></div>
          <div><label className={LBL}>Auftrag</label>
            <select className={FIELD} data-testid="einsatz-auftrag" value={auftragId} onChange={(ev) => setAuftragId(ev.target.value)}>
              <option value="">— kein —</option>
              {optionen.auftraege.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select></div>
          {hauptTyp === 'mitarbeiter' && (
            <div><label className={LBL}>Maschine</label>
              <select className={FIELD} data-testid="einsatz-maschine" value={maschineId} onChange={(ev) => setMaschineId(ev.target.value)}>
                <option value="">— keine —</option>
                {optionen.maschinen.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select></div>
          )}
          <div><label className={LBL}>Kolonne</label>
            <select className={FIELD} data-testid="einsatz-kolonne" value={kolonneId} onChange={(ev) => setKolonneId(ev.target.value)}>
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
          <SerieRegelnBlock
            rVon={rVon}
            rBis={rBis}
            tage={tage}
            regeln={regeln}
            onRegeln={setRegeln}
            vorschau={vorschau}
            vorschauZeile={vorschauZeile}
            onErsatz={() => {
              if (!vorschauZeile) return;
              const ersatz = ersatzvorschlag(vorschauZeile, alleZeilenKomplett, rVon, rBis, slot,
                hauptTyp === 'mitarbeiter' ? maschineId || null : null, land);
              if (ersatz) { setRVon(ersatz.von); setRBis(ersatz.bis); }
            }}
          />
        )}
        {!serienModus && vorschau.length > 0 && (
          <ul className="mt-2 max-h-24 overflow-auto rounded border border-warning-600/35 bg-warning-50 p-1 text-[11px]" aria-label="Konflikt-Vorschau">
            {vorschau.map((k, i) => (
              <li key={i} className={k.hart ? 'text-danger-600' : 'text-warning-600'}>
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
                  updateBusy(true);
                  setDlgError(null);
                  try { await onStorno(e.id); onClose(); }
                  catch (err) { setDlgError(getErrorMessage(err)); }
                  finally { updateBusy(false); }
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
          <button type="button" data-testid="einsatz-speichern"
            disabled={busy || !datum || !hauptId || (serienModus && tage.length === 0)}
            onClick={async () => {
              updateBusy(true);
              setDlgError(null);
              try {
                await onSpeichern(e?.id ?? null, payload, serienModus ? tage : undefined);
                onClose();
              } catch (err) {
                setDlgError(getErrorMessage(err));
              } finally { updateBusy(false); }
            }}
            className="min-h-[44px] rounded-md bg-primary-600 px-4 py-2 text-xs font-semibold text-primary-contrast hover:bg-primary-700 disabled:opacity-40">
            {serienModus ? `Serie anlegen (${tage.length} Tage)` : e ? 'Änderungen speichern' : 'Einsatz anlegen'}
          </button>
        </div>
      </div>
    </div>
  );
}
