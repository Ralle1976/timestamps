/**
 * Woche kopieren (Planer 2.0, Slice 2): die aktiven Einsätze einer Woche in
 * eine andere kopieren — erst die Vorschau, dann das Übernehmen. Der Server
 * nimmt nur konfliktfreie Einsätze an und nennt die übersprungenen.
 */
import { useRef, useState } from 'react';
import { Copy } from 'lucide-react';
import { getErrorMessage } from '../../../services';
import type { Slot } from '../../../services/planungstafelService';
import { wocheKopieren, type WocheKopierenResponse } from '../../../services/planungstafelAssistentService';
import { Button, Input } from '../../common';
import { tagMonatJahr } from './kalenderRaster';
import { FELD_LABEL as LBL } from './SerienRessourcen';
import { SLOT_KURZ } from './schichtZeiten';
import { useDialogFokus } from './dialogFokus';
import {
  antwortPasst, istGueltigeKopierAntwort, kannUebernehmen, kopierErgebnisText, kopierFeld, kopierStart,
  type KopierForm,
} from './wochenKopieren';

const HINWEIS_FELD = 'Beliebiger Tag der Woche — es wird immer die ganze Woche (Montag bis Sonntag) kopiert.';

/** Eine Zeile der Ergebnislisten: Name · Tag · Schicht · Auftrag (· Grund). */
function eintragText(name: string, datum: string, slot: Slot, auftrag: string | null): string {
  return `${name} · ${tagMonatJahr(datum)} · ${SLOT_KURZ[slot]} · ${auftrag ?? 'Ohne Auftrag'}`;
}

export function KopierListen({ ergebnis }: { ergebnis: WocheKopierenResponse }) {
  const uebernommen = Array.isArray(ergebnis?.uebernommen) ? ergebnis.uebernommen : [];
  const uebersprungen = Array.isArray(ergebnis?.uebersprungen) ? ergebnis.uebersprungen : [];
  if (!uebernommen.length && !uebersprungen.length) {
    return (
      <p className="mt-4 rounded border border-ink-border bg-surface-sunken px-3 py-2 text-sm text-ink">
        Die Quellwoche enthält keine Einsätze.
      </p>
    );
  }
  return (
    <div className="mt-4 space-y-3 text-sm">
      <div>
        <p className="text-xs font-semibold text-ink-muted">
          Übernommen ({uebernommen.length})
        </p>
        <ul
          data-testid="planer-woche-kopieren-uebernommen"
          className="mt-1 divide-y divide-ink-border rounded border border-ink-border"
        >
          {uebernommen.map((e) => (
            <li key={e.quell_einsatz_id} className="px-2 py-1 leading-5 text-ink">
              {eintragText(e.name, e.datum, e.slot, e.auftrag_name)}
            </li>
          ))}
        </ul>
      </div>
      {uebersprungen.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-ink-muted">
            Übersprungen ({uebersprungen.length})
          </p>
          <ul
            data-testid="planer-woche-kopieren-uebersprungen"
            className="mt-1 divide-y divide-ink-border rounded border border-ink-border"
          >
            {uebersprungen.map((e) => (
              <li key={e.quell_einsatz_id} className="px-2 py-1 leading-5 text-ink">
                {eintragText(e.name, e.datum, e.slot, e.auftrag_name)} ·{' '}
                <span className="text-ink-muted">{e.grund}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

interface Props {
  /** Erster Tag der sichtbaren Woche — Vorgabe für Quellwoche und Ziel. */
  von: string;
  /** Nach dem echten Kopieren: Die Seite lädt die Tafel neu. */
  onKopiert(): void;
  onClose(): void;
}

export default function WochenKlonenDialog({ von, onKopiert, onClose }: Props) {
  const bereich = useDialogFokus<HTMLDivElement>(onClose);
  const [stand, setStand] = useState<KopierForm>(() => kopierStart(von));
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  // Der Dialog darf waehrend der Anfrage nicht zurueckgestellt werden —
  // das Ergebnis gehoert sonst zu einer anderen Woche.
  const standRef = useRef(stand);
  standRef.current = stand;

  const setzen = async (dryRun: boolean) => {
    setLaedt(true);
    setFehler(null);
    const { quelle, ziel } = standRef.current;
    try {
      const ergebnis = await wocheKopieren({
        quell_von: quelle, ziel_von: ziel, dry_run: dryRun,
      });
      if (!antwortPasst(standRef.current, quelle, ziel)) {
        // Zwischen Anfrage und Antwort wurden die Daten geaendert — das
        // Ergebnis passt nicht mehr dazu und wird verworfen.
        return;
      }
      if (!istGueltigeKopierAntwort(ergebnis)) {
        setFehler('Antwort des Servers zum Woche-Kopieren ist unvollständig.');
        return;
      }
      setStand((s) => ({ ...s, ergebnis, kopiert: !dryRun }));
      if (!dryRun) onKopiert();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  };
  const uebernehmen = Array.isArray(stand.ergebnis?.uebernommen) ? stand.ergebnis.uebernommen.length : 0;

  return (
    <div
      className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/40 p-4 sm:items-center"
      role="dialog" aria-modal="true" aria-labelledby="planer-woche-kopieren-titel"
      data-testid="planer-woche-kopieren-dialog"
    >
      <div
        ref={bereich}
        tabIndex={-1}
        className="max-h-[calc(100dvh-2rem)] w-full max-w-xl overflow-y-auto rounded-xl border border-ink-border bg-surface p-5 shadow-lg"
      >
        <h2 id="planer-woche-kopieren-titel" className="text-lg font-semibold text-ink">Woche kopieren</h2>
        <p className="mt-1 text-sm text-ink-muted">
          Aktive Einsätze einer Woche in eine andere Woche übernehmen — nur konfliktfreie Einsätze werden angelegt.
        </p>

        <div className="mt-4 grid gap-x-3 gap-y-2 sm:grid-cols-2">
          <div>
            <label className={LBL} htmlFor="planer-woche-kopieren-quelle">Quellwoche</label>
            <Input
              id="planer-woche-kopieren-quelle" type="date" value={stand.quelle} autoFocus
              onChange={(e) => setStand((s) => kopierFeld(s, 'quelle', e.target.value))}
              data-testid="planer-woche-kopieren-quelle"
            />
          </div>
          <div>
            <label className={LBL} htmlFor="planer-woche-kopieren-ziel">Zielwoche</label>
            <Input
              id="planer-woche-kopieren-ziel" type="date" value={stand.ziel}
              onChange={(e) => setStand((s) => kopierFeld(s, 'ziel', e.target.value))}
              data-testid="planer-woche-kopieren-ziel"
            />
          </div>
          <p className="text-xs leading-5 text-ink-muted sm:col-span-2">{HINWEIS_FELD}</p>
        </div>

        {stand.ergebnis && <KopierListen ergebnis={stand.ergebnis} />}
        {stand.kopiert && stand.ergebnis && (
          <p
            aria-live="polite"
            data-testid="planer-woche-kopieren-ergebnis"
            className="mt-3 text-sm font-semibold text-success-600"
          >
            {kopierErgebnisText(stand.ergebnis)}
          </p>
        )}
        {fehler && (
          <p role="alert" data-testid="planer-woche-kopieren-fehler" className="mt-3 text-sm text-danger-600">
            {fehler}
          </p>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Schließen</Button>
          {!stand.kopiert && (
            <>
              <Button
                variant="secondary" disabled={laedt}
                onClick={() => void setzen(true)}
                data-testid="planer-woche-kopieren-vorschau"
              >
                <Copy className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Vorschau
              </Button>
              <Button
                variant="primary" disabled={laedt || !kannUebernehmen(stand)}
                onClick={() => void setzen(false)}
                data-testid="planer-woche-kopieren-uebernehmen"
              >
                {`${uebernehmen} ${uebernehmen === 1 ? 'Einsatz' : 'Einsätze'} übernehmen`}
              </Button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}