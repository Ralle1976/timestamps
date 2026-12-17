/**
 * Bedienleiste (Planer 2.0): zeigt immer, was gerade passiert — welcher
 * Auftrag, welche Ressourcen, welcher Zeitraum, ob Konflikte drohen — und
 * führt in einem Schritt zum Bestätigen oder Abbrechen. Harte Konflikte
 * sperren das Bestätigen, Hinweise lassen sich bewusst übergehen.
 */
import { AlertTriangle, ArrowRight, CheckCircle2, Info } from 'lucide-react';
import type { AuftragDockOut, Slot } from '../../../services/planungstafelService';
import { Button, InlineAlert } from '../../common';
import { bestandText, konfliktText, statusVon, type Pruefung, type Ton } from './aktionsStatus';
import { stundenText } from './auslastung';
import { tagMonat } from './kalenderRaster';
import type { Spur } from './spuren';
import type { WorkbenchState } from './zuweisung';
import type { VorschauKonflikt, ZuweisungVorschau } from './zuweisungVorschau';
import { SlotFeld, default as ZuweisenFelder } from './ZuweisenFelder';

const MAX_KONFLIKTE = 3;

export interface AktionsLeisteAktionen {
  auftrag(id: string | null): void;
  spurRaus(spurId: string): void;
  bereich(von: string, bis: string): void;
  wochentag(tag: number): void;
  slot(slot: Slot): void;
  rueckgaengig(): void;
  abbrechen(): void;
  bestaetigen(): void;
  /** Einzelnen Einsatz mit Zeiten anlegen — auch ohne Auftrag (EinsatzDialog). */
  einzelEinsatz(): void;
  /** Wirft Notiz und Meilenstein der Auswahl weg — sonst trügen sie jeder neue Einsatz. */
  notizLoeschen(): void;
}

const TON_ICON: Record<Ton, typeof CheckCircle2> = {
  ok: CheckCircle2, neutral: Info, hart: AlertTriangle, weich: AlertTriangle,
};
const TON_FARBE: Record<Ton, string> = {
  ok: 'text-success-600', neutral: 'text-ink-muted', hart: 'text-danger-600', weich: 'text-plan-under',
};

interface Props {
  state: WorkbenchState;
  spuren: Spur[];
  auftraege: Pick<AuftragDockOut, 'id' | 'nummer' | 'name'>[];
  vorschau: ZuweisungVorschau | null;
  verschieben: Pruefung | null;
  bestand: { hart: number; weich: number };
  kannRueckgaengig: boolean;
  speichert: boolean;
  fehler: string | null;
  /** Server-Meldung nach dem Speichern (z. B. Konflikte, die nur der Server sieht). */
  hinweis: string | null;
  /** Erster und letzter Tag der Tafel — die Datumsfelder enden dort. */
  zeitraum: { von: string; bis: string };
  aktionen: AktionsLeisteAktionen;
}

export default function AktionsLeiste(p: Props) {
  const { state } = p;
  const pruefung = state.modus === 'verschieben' ? p.verschieben : p.vorschau;
  return (
    <section
      aria-label="Bedienung"
      data-testid="planer-aktionsleiste"
      className="sticky top-0 z-20 flex max-h-[45dvh] flex-col overflow-hidden rounded-lg border border-ink-border bg-surface shadow-sm lg:max-h-none lg:overflow-visible"
    >
      {/* Unterhalb des Desktop-Formats scrollen nur die Felder — Meldungen und Knöpfe bleiben im Bild. */}
      <div className="min-h-0 overflow-y-auto lg:overflow-visible">
        {state.modus === 'leer' && <Anleitung bestand={p.bestand} aktionen={p.aktionen} />}
        {state.modus === 'zuweisen' && (
          <ZuweisenFelder state={state} spuren={p.spuren} auftraege={p.auftraege} aktionen={p.aktionen} zeitraum={p.zeitraum} />
        )}
        {state.modus === 'verschieben' && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-2">
            <p className="text-sm text-ink">
              <span className="mr-2 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">Einsatz verschieben</span>
              <strong className="font-semibold">{state.einsatz.auftrag_name ?? 'Ohne Auftrag'}</strong>
              {' → '}
              {p.spuren.find((s) => s.id === state.zielSpurId)?.name ?? state.zielSpurId}
              {' · '}
              {tagMonat(state.zielDatum)}
            </p>
            <SlotFeld slot={state.slot} setzen={p.aktionen.slot} />
          </div>
        )}
      </div>
      {p.fehler && (
        <InlineAlert variant="danger" className="mx-3 mt-2 shrink-0" data-testid="planer-fehler">{p.fehler}</InlineAlert>
      )}
      {p.hinweis && (
        <InlineAlert variant="warning" className="mx-3 mt-2 shrink-0" data-testid="planer-hinweis">{p.hinweis}</InlineAlert>
      )}
      {state.modus !== 'leer' && (
        <Fuss
          state={state}
          vorschau={p.vorschau}
          pruefung={pruefung}
          kannRueckgaengig={p.kannRueckgaengig}
          speichert={p.speichert}
          aktionen={p.aktionen}
        />
      )}
    </section>
  );
}

function Anleitung({ bestand, aktionen }: { bestand: Props['bestand']; aktionen: AktionsLeisteAktionen }) {
  const n = bestand.hart + bestand.weich;
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 px-3 py-2">
      <h2 className="text-sm font-semibold text-ink">So wird geplant</h2>
      <ol className="hidden flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-muted md:flex">
        {['Auftrag links wählen', 'Zellen anmalen oder Haken setzen', 'Konflikte prüfen', 'Bestätigen — erst dann wird gespeichert']
          .map((text, i) => (
            <li key={text} className="flex items-center gap-2">
              {i > 0 && <ArrowRight className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />}
              <span><b className="font-semibold text-ink">{i + 1}</b> {text}</span>
            </li>
          ))}
      </ol>
      <div className="ml-auto flex flex-wrap items-center gap-3">
        <p
          role="status"
          aria-live="polite"
          data-testid="planer-status"
          className={`flex items-center gap-1.5 text-xs font-semibold ${n === 0 ? 'text-success-600' : bestand.hart ? 'text-danger-600' : 'text-plan-under'}`}
        >
          {n === 0 ? <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> : <AlertTriangle className="h-4 w-4" aria-hidden="true" />}
          {bestandText(bestand)}
        </p>
        <Button variant="secondary" size="sm" onClick={aktionen.einzelEinsatz} data-testid="planer-neuer-einsatz">
          Einsatz einzeln anlegen
        </Button>
      </div>
    </div>
  );
}

function Fuss({ state, vorschau, pruefung, kannRueckgaengig, speichert, aktionen }: {
  state: Exclude<WorkbenchState, { modus: 'leer' }>;
  vorschau: ZuweisungVorschau | null;
  pruefung: Pruefung | null;
  kannRueckgaengig: boolean;
  speichert: boolean;
  aktionen: AktionsLeisteAktionen;
}) {
  const konflikte = pruefung?.konflikte ?? [];
  const { titel, ton } = statusVon(state, vorschau, pruefung);
  // Ein neutraler Ton heißt: Auftrag oder Zellen fehlen, oder es ist nichts planbar.
  const gesperrt = speichert || ton === 'neutral' || Boolean(pruefung?.blockiert);
  const uebersprungen = vorschau?.uebersprungen.length ?? 0;
  // Nur Zellen der Auswahl zählen — ein Meilenstein außerhalb liegt nicht mehr auf der Tafel-Auswahl.
  const eigeneNotizen = state.modus === 'zuweisen'
    ? Object.keys(state.zellNotizen ?? {}).filter((z) => state.zellen.includes(z)).length
    : 0;
  const Icon = TON_ICON[ton];

  return (
    <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2 border-t border-ink-border bg-surface-sunken px-3 py-2">
      {/* Der sichtbare Block ist die Live-Region — ein zweiter, unsichtbarer Text würde den Titel verdoppeln. */}
      <div role="status" aria-live="polite" data-testid="planer-status" className="min-w-0 flex-1 basis-64">
        <p className="flex items-center gap-1.5 text-sm font-semibold text-ink">
          <Icon className={`h-4 w-4 shrink-0 ${TON_FARBE[ton]}`} aria-hidden="true" />
          {titel}
          {vorschau && vorschau.posten.length > 0 && (
            <span className="font-normal text-ink-muted">
              · {vorschau.posten.length} {vorschau.posten.length === 1 ? 'Einsatz' : 'Einsätze'} · {stundenText(vorschau.stunden)} h
            </span>
          )}
        </p>
        <KonfliktListe liste={konflikte} />
        {(uebersprungen > 0 || vorschau?.kolonneHinweis) && (
          <p className="text-xs leading-4 text-ink-muted">
            {uebersprungen > 0 && `${uebersprungen} Tag${uebersprungen === 1 ? '' : 'e'} wegen Abwesenheit übersprungen`}
            {uebersprungen > 0 && vorschau?.kolonneHinweis && ' · '}
            {vorschau?.kolonneHinweis}
          </p>
        )}
        {state.modus === 'zuweisen' && (state.notiz || eigeneNotizen > 0) && (
          <p className="text-xs leading-4 text-ink-muted" data-testid="planer-notiz">
            {state.notiz && <>Notiz an allen Einsätzen: <span className="text-ink">{state.notiz}</span></>}
            {state.notiz && eigeneNotizen > 0 && ' · '}
            {eigeneNotizen > 0 && <>{eigeneNotizen} {eigeneNotizen === 1 ? 'Einsatz' : 'Einsätze'} mit eigener Notiz (Meilenstein)</>}
            <button
              type="button"
              onClick={aktionen.notizLoeschen}
              disabled={speichert}
              className="ml-2 font-semibold text-primary-700 underline hover:no-underline"
            >
              Notiz entfernen
            </button>
          </p>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="ghost" size="sm" onClick={aktionen.rueckgaengig} disabled={!kannRueckgaengig || speichert}>
          Rückgängig
        </Button>
        <Button variant="secondary" size="sm" onClick={aktionen.abbrechen} disabled={speichert}>
          Abbrechen
        </Button>
        <Button
          variant="primary"
          size="sm"
          onClick={aktionen.bestaetigen}
          disabled={gesperrt}
          isLoading={speichert}
          data-testid="planer-bestaetigen"
        >
          Bestätigen
        </Button>
      </div>
    </div>
  );
}

function KonfliktListe({ liste }: { liste: VorschauKonflikt[] }) {
  if (!liste.length) return null;
  return (
    <ul className="mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5 text-xs leading-4">
      {liste.slice(0, MAX_KONFLIKTE).map((k, i) => (
        <li key={`${k.spurId}-${k.datum}-${k.regel}-${i}`} className={k.hart ? 'text-danger-600' : 'text-plan-under'}>
          {konfliktText(k)}
        </li>
      ))}
      {liste.length > MAX_KONFLIKTE && (
        <li className="text-ink-muted" title={liste.slice(MAX_KONFLIKTE).map(konfliktText).join(', ')}>
          + {liste.length - MAX_KONFLIKTE} weitere
        </li>
      )}
    </ul>
  );
}
