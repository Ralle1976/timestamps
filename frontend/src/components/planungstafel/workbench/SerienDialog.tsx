/**
 * Serien-Dialog (Planer 2.0): derselbe Einsatz an vielen Tagen — als Serie
 * oder als Projektphase mit Meilenstein. Er reicht das Muster an die Tafel
 * weiter; Konfliktprüfung und Speichern laufen dort über die Aktionsleiste.
 */
import { useMemo, useState } from 'react';
import type { BoardResponse, Slot } from '../../../services/planungstafelService';
import { Button, Input, Select } from '../../common';
import type { FeiertagsRegel } from '../serie';
import { stunden, stundenText } from './auslastung';
import { useDialogFokus } from './dialogFokus';
import { ISO_WOCHENTAG_KURZ, QUARTAL_TAGE, tageZwischen, type Horizont } from './kalenderRaster';
import { phasenNotizen, serienTage, type Muster } from './serienMuster';
import { AusnahmeTage, FELD_LABEL as LBL, RessourcenWaehler } from './SerienRessourcen';
import { spurenBauen } from './spuren';
import { MONTAG_BIS_FREITAG, zellSchluessel } from './zuweisung';

const FEIERTAGS_TEXT: Record<FeiertagsRegel, string> = {
  auslassen: 'im Muster — sie werden ausgelassen.',
  naechster_werktag: 'im Muster — sie rücken auf den nächsten Werktag.',
  trotzdem: 'im Muster — sie werden geplant.',
};

interface Form {
  auftragId: string;
  spurIds: string[];
  von: string;
  bis: string;
  wochentage: number[];
  ausnahmen: string[];
  feiertagsRegel: FeiertagsRegel;
  slot: Slot;
  phase: string;
  meilensteinDatum: string;
  meilensteinText: string;
  notiz: string;
}

interface Props {
  variante: 'serie' | 'phase';
  board: BoardResponse;
  /** Erster und letzter Tag der Tafel — das Muster plant nur innerhalb. */
  zeitraum: { von: string; bis: string };
  onHorizont(horizont: Horizont, anker: string): void;
  onUebernehmen(muster: Muster): void;
  onClose(): void;
}

function toggeln<T>(liste: T[], wert: T): T[] {
  return liste.includes(wert) ? liste.filter((x) => x !== wert) : [...liste, wert];
}

export default function SerienDialog({ variante, board, zeitraum, onHorizont, onUebernehmen, onClose }: Props) {
  const bereich = useDialogFokus<HTMLDivElement>(onClose);
  const phase = variante === 'phase';
  const titel = phase ? 'Projektphase planen' : 'Einsatz / Serientermin';
  const spuren = useMemo(() => spurenBauen(board, 'alle'), [board]);
  const auftraege = board.auftrags_dock ?? [];
  const feiertage = board.feiertage ?? {};
  const [f, setF] = useState<Form>(() => ({
    auftragId: '',
    spurIds: phase ? spuren.filter((s) => s.typ === 'kolonne').map((s) => s.id) : [],
    von: zeitraum.von, bis: zeitraum.bis, wochentage: MONTAG_BIS_FREITAG, ausnahmen: [],
    feiertagsRegel: 'auslassen', slot: 'tag', phase: '', meilensteinDatum: '', meilensteinText: '', notiz: '',
  }));
  const set = <K extends keyof Form>(key: K, wert: Form[K]) => setF((alt) => ({ ...alt, [key]: wert }));

  const regeln = {
    von: f.von || zeitraum.von, bis: f.bis || zeitraum.bis,
    wochentage: f.wochentage, ausnahmen: f.ausnahmen, feiertagsRegel: f.feiertagsRegel,
  };
  const ausserhalb = (f.von !== '' && f.von < zeitraum.von) || (f.bis !== '' && f.bis > zeitraum.bis);
  const passtInsQuartal = tageZwischen(regeln.von, regeln.bis).length <= QUARTAL_TAGE;
  const tage = serienTage(regeln, feiertage);
  const meilenstein = phase && f.meilensteinDatum && f.meilensteinText.trim()
    && regeln.von <= f.meilensteinDatum && f.meilensteinDatum <= regeln.bis
    ? { datum: f.meilensteinDatum, text: f.meilensteinText }
    : null;
  // Der Meilensteintag wird immer eingeplant — auch als Ausnahmetag oder am Wochenende.
  const phasenTage = meilenstein && !tage.includes(meilenstein.datum)
    ? [...tage, meilenstein.datum].sort()
    : tage;
  const zusammen = phasenTage.length * f.spurIds.length;
  const stundenGesamt = stunden({ slot: f.slot, start_zeit: null, end_zeit: null }) * zusammen;
  const feiertageImMuster = serienTage({ ...regeln, feiertagsRegel: 'trotzdem' }, feiertage)
    .filter((d) => feiertage[d]).length;
  const bereit = Boolean(
    f.auftragId && f.spurIds.length && f.von && f.bis && f.von <= f.bis && !ausserhalb && zusammen > 0
    && (!phase || f.phase.trim()),
  );

  function uebernehmen() {
    onUebernehmen({
      auftragId: f.auftragId,
      zellen: f.spurIds.flatMap((s) => phasenTage.map((d) => zellSchluessel(s, d))).sort(),
      bereich: { von: regeln.von, bis: regeln.bis, wochentage: f.wochentage },
      slot: f.slot,
      ...(phase ? phasenNotizen(f.spurIds, f.phase, meilenstein) : { notiz: f.notiz.trim() || null, zellNotizen: {} }),
    });
  }

  return (
    <div
      className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/40 p-4 sm:items-center"
      role="dialog" aria-modal="true" aria-label={titel} data-testid="serien-dialog"
    >
      {/* Auf kurzen Bildschirmen scrollt die Karte — sonst sähen die Knöpfe unten ab. */}
      <div
        ref={bereich}
        tabIndex={-1}
        className="max-h-[calc(100dvh-2rem)] w-full max-w-2xl overflow-y-auto rounded-xl border border-ink-border bg-surface p-5 shadow-lg"
      >
        <h2 className="text-lg font-semibold text-ink">{titel}</h2>
        <p className="mt-1 text-sm text-ink-muted">
          {phase
            ? 'Eine Phase plant denselben Auftrag von Start bis Ende. Jeder Einsatz trägt den Phasennamen, der Meilenstein steht als Fahne auf der Tafel.'
            : 'Ein Einsatz, viele Tage: Zeitraum, Wochentage und Ausnahmen wählen — die Tafel malt die Tage vor.'}
        </p>

        <div className="mt-4 grid gap-x-3 gap-y-2 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className={LBL} htmlFor="serie-auftrag">Auftrag</label>
            <Select
              id="serie-auftrag"
              value={f.auftragId}
              onChange={(e) => set('auftragId', e.target.value)}
              data-testid="serie-auftrag"
            >
              <option value="">— Auftrag wählen —</option>
              {auftraege.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </Select>
            {auftraege.length === 0 && (
              <p className="mt-1 text-xs text-ink-muted">Das Auftrags-Dock ist leer — ohne offenen Auftrag gibt es keine Serie.</p>
            )}
          </div>

          {phase && (
            <div className="sm:col-span-2">
              <label className={LBL} htmlFor="serie-phase">Phasenname</label>
              <Input
                id="serie-phase" value={f.phase} maxLength={500} placeholder="z. B. Rohbau Erdgeschoss"
                onChange={(e) => set('phase', e.target.value)} data-testid="serie-phase"
              />
            </div>
          )}

          <RessourcenWaehler
            spuren={spuren}
            gewaehlt={f.spurIds}
            onToggle={(id) => set('spurIds', toggeln(f.spurIds, id))}
            hinweis={phase && spuren.some((s) => s.typ === 'kolonne') ? 'Kolonnen sind vorbelegt' : undefined}
          />

          <div>
            <label className={LBL} htmlFor="serie-von">Von</label>
            <Input
              id="serie-von" type="date" min={zeitraum.von} max={zeitraum.bis} value={f.von}
              onChange={(e) => set('von', e.target.value)} data-testid="serie-von"
            />
          </div>
          <div>
            <label className={LBL} htmlFor="serie-bis">Bis</label>
            <Input
              id="serie-bis" type="date" min={zeitraum.von} max={zeitraum.bis} value={f.bis}
              onChange={(e) => set('bis', e.target.value)} data-testid="serie-bis"
            />
          </div>

          <div className="sm:col-span-2">
            <p className={LBL}>Wochentage</p>
            <div role="group" aria-label="Wochentage" className="flex flex-wrap gap-1.5">
              {ISO_WOCHENTAG_KURZ.map((kurz, tag) => {
                const an = f.wochentage.includes(tag);
                return (
                  <button
                    key={kurz} type="button" aria-pressed={an} onClick={() => set('wochentage', toggeln(f.wochentage, tag))}
                    className={`min-h-[44px] min-w-[44px] rounded-md border px-2 text-xs font-semibold ${an ? 'border-primary-600 bg-primary-600 text-primary-contrast' : 'border-ink-strong bg-surface text-ink hover:bg-surface-sunken'}`}
                  >
                    {kurz}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label className={LBL} htmlFor="serie-feiertag">Feiertage</label>
            <Select
              id="serie-feiertag" value={f.feiertagsRegel}
              onChange={(e) => set('feiertagsRegel', e.target.value as FeiertagsRegel)}
            >
              <option value="auslassen">Auslassen</option>
              <option value="naechster_werktag">Auf den nächsten Werktag</option>
              <option value="trotzdem">Trotzdem planen</option>
            </Select>
          </div>
          <div>
            <label className={LBL} htmlFor="serie-slot">Schicht</label>
            <Select id="serie-slot" value={f.slot} onChange={(e) => set('slot', e.target.value as Slot)}>
              <option value="tag">Tag</option>
              <option value="frueh">Früh</option>
              <option value="spaet">Spät</option>
              <option value="nacht">Nacht</option>
            </Select>
          </div>

          {phase && (
            <>
              <div>
                <label className={LBL} htmlFor="serie-meilenstein-datum">Meilenstein am (optional)</label>
                <Input
                  id="serie-meilenstein-datum" type="date" min={f.von || undefined} max={f.bis || undefined}
                  value={f.meilensteinDatum} onChange={(e) => set('meilensteinDatum', e.target.value)}
                  data-testid="serie-meilenstein-datum"
                />
              </div>
              <div>
                <label className={LBL} htmlFor="serie-meilenstein-text">Was dann fertig ist</label>
                <Input
                  id="serie-meilenstein-text" value={f.meilensteinText} maxLength={480} placeholder="z. B. Dach dicht"
                  onChange={(e) => set('meilensteinText', e.target.value)} data-testid="serie-meilenstein-text"
                />
              </div>
            </>
          )}

          <AusnahmeTage
            tage={f.ausnahmen}
            onHinzufuegen={(d) => set('ausnahmen', [...f.ausnahmen, d].sort())}
            onEntfernen={(d) => set('ausnahmen', f.ausnahmen.filter((x) => x !== d))}
          />

          {!phase && (
            <div className="sm:col-span-2">
              <label className={LBL} htmlFor="serie-notiz">Notiz an allen Einsätzen (optional)</label>
              <Input
                id="serie-notiz" value={f.notiz} maxLength={500} placeholder="z. B. Schutzausrüstung mitbringen"
                onChange={(e) => set('notiz', e.target.value)} data-testid="serie-notiz"
              />
            </div>
          )}
        </div>

        <div className="mt-4 space-y-1 rounded border border-ink-border bg-surface-sunken px-3 py-2 text-sm text-ink" data-testid="serie-zusammenfassung">
          <p className="font-semibold">
            {f.spurIds.length === 0
              ? 'Ressourcen wählen — darauf entstehen die Einsätze.'
              : zusammen === 0
                ? 'Kein Tag im Muster — Wochentage oder Zeitraum anpassen.'
                : `${phasenTage.length} ${phasenTage.length === 1 ? 'Tag' : 'Tage'} × ${f.spurIds.length} ${f.spurIds.length === 1 ? 'Ressource' : 'Ressourcen'} = ${zusammen} ${zusammen === 1 ? 'Einsatz' : 'Einsätze'} · ${stundenText(stundenGesamt)} h`}
          </p>
          {feiertageImMuster > 0 && (
            <p className="text-xs text-ink-muted">
              {feiertageImMuster} {feiertageImMuster === 1 ? 'Feiertag' : 'Feiertage'} {FEIERTAGS_TEXT[f.feiertagsRegel]}
            </p>
          )}
          {meilenstein && !tage.includes(meilenstein.datum) && (
            <p className="text-xs text-ink-muted">Der Meilensteintag kommt zum Muster dazu — er liegt außerhalb der Phasentage.</p>
          )}
          {ausserhalb && (
            <p className="text-xs text-danger-600">
              {passtInsQuartal ? 'Außerhalb der angezeigten Tafel: ' : 'Länger als 13 Wochen — in zwei Abschnitten planen.'}
              {passtInsQuartal && (
                <button type="button" className="font-semibold underline" onClick={() => onHorizont('quartal', regeln.von)}>
                  Quartal anzeigen und weiterplanen
                </button>
              )}
            </p>
          )}
          <p className="text-xs text-ink-muted">
            Nach dem Übernehmen prüft die Aktionsleiste Konflikte und Wegezeit — gespeichert wird erst mit „Bestätigen“.
          </p>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Schließen</Button>
          <Button variant="primary" disabled={!bereit} onClick={uebernehmen} data-testid="serie-uebernehmen">
            {phase ? 'Phase in die Tafel übernehmen' : `Serie in die Tafel übernehmen (${zusammen})`}
          </Button>
        </div>
      </div>
    </div>
  );
}
