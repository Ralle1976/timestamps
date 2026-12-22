/**
 * Auftrags-Dock (Planer 2.0): offene und laufende Aufträge mit Soll-/Ist-/
 * Reststunden sowie benötigten Qualifikationen und Geräten. Karten lassen
 * sich auf die Tafel ziehen oder mit einem Klick zum Zuteilen vormerken.
 */
import { useMemo, useRef, useState, type DragEvent } from 'react';
import { MapPin, Package, Search, User, Wrench, X } from 'lucide-react';
import type { AuftragDockOut } from '../../../services/planungstafelService';
import { Button, EmptyState, Input } from '../../common';
import { useCanvasLayout } from '../../common/resizableCanvasUtils';
import { cn } from '../../../utils';
import { stundenText } from './auslastung';
import { MIME_AUFTRAG } from './dragDaten';
import { useFillHeight } from './useFillHeight';

const STATUS_FARBE: Record<string, string> = { aktiv: 'text-success-600', pausiert: 'text-warning-600' };
const ZEILE = 'flex items-start gap-1 text-[11px] leading-4 text-ink-muted';

interface Props {
  auftraege: AuftragDockOut[];
  aktiverAuftragId: string | null;
  onZuweisen(auftrag: AuftragDockOut): void;
  /** Aendert sich, wenn sich das Layout ueber dem Dock verschiebt (Aktionsleiste). */
  ausloeser: string;
}

function durchsuchen(liste: AuftragDockOut[], text: string): AuftragDockOut[] {
  const nadel = text.trim().toLowerCase();
  if (!nadel) return liste;
  return liste.filter((a) => [a.nummer, a.name, a.ort, a.kunde]
    .some((v) => v?.toLowerCase().includes(nadel)));
}

export default function AuftragsDock({ auftraege, aktiverAuftragId, onZuweisen, ausloeser }: Props) {
  const root = useRef<HTMLElement>(null);
  const hoehe = useFillHeight(root, ausloeser);
  const { isInsideCanvas, isMaximized, customHeightPx } = useCanvasLayout();
  const canvasManaged = isInsideCanvas && (isMaximized || customHeightPx !== null);
  const [suche, setSuche] = useState('');
  const [offen, setOffen] = useState(false);
  const liste = useMemo(() => durchsuchen(auftraege, suche), [auftraege, suche]);

  return (
    <aside
      ref={root}
      aria-label="Aufträge"
      data-testid="planer-dock"
      className={cn(
        'flex flex-col rounded-lg border border-ink-border bg-surface lg:w-[272px] lg:shrink-0',
        canvasManaged && 'lg:h-full lg:min-h-0',
      )}
      style={hoehe ? { maxHeight: hoehe } : undefined}
    >
      <div className="border-b border-ink-border p-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">
            Aufträge <span className="font-normal text-ink-muted">{auftraege.length}</span>
          </h2>
          <button
            type="button"
            aria-expanded={offen}
            onClick={() => setOffen(!offen)}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong px-2.5 text-xs font-semibold text-ink lg:hidden"
          >
            {offen ? <X className="h-4 w-4" aria-hidden="true" /> : <Package className="h-4 w-4" aria-hidden="true" />}
            {offen ? 'Ausblenden' : 'Zeigen'}
          </button>
        </div>
        <p className="mt-0.5 text-[11px] leading-4 text-ink-muted">
          Karte auf die Tafel ziehen oder „Zuweisen“ wählen.
        </p>
        <div className={`relative mt-2 ${offen ? '' : 'hidden lg:block'}`}>
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
            aria-hidden="true"
          />
          <Input
            type="search"
            value={suche}
            onChange={(e) => setSuche(e.target.value)}
            placeholder="Auftrag, Nummer, Ort"
            aria-label="Aufträge durchsuchen"
            data-testid="planer-dock-suche"
            className="pl-9"
          />
        </div>
      </div>
      <div
        className={`flex-col gap-2 overflow-y-auto p-2 ${offen ? 'flex max-h-[40vh]' : 'hidden lg:flex'} lg:max-h-none lg:min-h-0 lg:flex-1`}
      >
        {auftraege.length === 0 ? (
          <EmptyState
            icon={Package}
            title="Keine offenen Aufträge"
            description="Aufträge mit Status „aktiv“ oder „pausiert“ erscheinen hier."
            className="border-0 bg-transparent shadow-none"
          />
        ) : liste.length === 0 ? (
          <EmptyState
            icon={Search}
            title="Kein Treffer"
            description={`Kein Auftrag passt zu „${suche.trim()}“.`}
            className="border-0 bg-transparent shadow-none"
          />
        ) : (
          liste.map((a) => (
            <Karte
              key={a.id}
              a={a}
              aktiv={a.id === aktiverAuftragId}
              onZuweisen={(auftrag) => {
                onZuweisen(auftrag);
                // Unterhalb des Desktop-Formats verdeckt die Kartenliste Bedienleiste und Tafel.
                setOffen(false);
              }}
            />
          ))
        )}
      </div>
    </aside>
  );
}

function Karte({ a, aktiv, onZuweisen }: { a: AuftragDockOut; aktiv: boolean; onZuweisen: Props['onZuweisen'] }) {
  const dragStart = (e: DragEvent) => {
    e.dataTransfer.setData(MIME_AUFTRAG, a.id);
    e.dataTransfer.effectAllowed = 'copy';
  };
  return (
    <article
      draggable
      onDragStart={dragStart}
      data-testid={`planer-auftrag-${a.id}`}
      className={`rounded-lg border bg-surface p-3 ${aktiv ? 'border-primary-600 ring-1 ring-primary-600' : 'border-ink-border'}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            <span className="truncate">{a.nummer ?? 'Ohne Nummer'}</span>
            {a.intern && (
              <span className="rounded bg-surface-sunken px-1 normal-case tracking-normal">intern</span>
            )}
          </div>
          <h3 className="truncate text-sm font-semibold leading-5 text-ink" title={a.name}>{a.name}</h3>
        </div>
        <span className={`inline-flex shrink-0 items-center gap-1 text-[11px] font-semibold leading-4 ${STATUS_FARBE[a.status] ?? 'text-ink-muted'}`}>
          <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
          {a.status}
        </span>
      </div>
      {a.ort && (
        <div className={`${ZEILE} mt-0.5`}>
          <MapPin className="mt-px h-3 w-3 shrink-0" aria-hidden="true" />
          <span className="truncate">{a.ort}</span>
        </div>
      )}
      <StundenBar a={a} />
      {(a.qualifikationen.length > 0 || a.geraete.length > 0) && (
        <div className="mt-2 space-y-1">
          {a.qualifikationen.length > 0 && (
            <div className={ZEILE} title={`Bisher eingeplant: ${a.qualifikationen.join(', ')}`}>
              <User className="mt-px h-3 w-3 shrink-0" aria-hidden="true" />
              <span className="truncate">{a.qualifikationen.join(', ')}</span>
            </div>
          )}
          {a.geraete.length > 0 && (
            <div className={ZEILE} title={`Bisher eingeplant: ${a.geraete.join(', ')}`}>
              <Wrench className="mt-px h-3 w-3 shrink-0" aria-hidden="true" />
              <span className="truncate">{a.geraete.join(', ')}</span>
            </div>
          )}
        </div>
      )}
      <Button
        size="sm"
        fullWidth
        variant={aktiv ? 'primary' : 'secondary'}
        className="mt-3"
        onClick={() => onZuweisen(a)}
        data-testid={`planer-auftrag-zuweisen-${a.id}`}
      >
        {aktiv ? 'Gewählt' : 'Zuweisen'}
      </Button>
    </article>
  );
}

function StundenBar({ a }: { a: AuftragDockOut }) {
  // Ohne Sollvorgabe ist die Summe aus Ist und Plan der Maßstab.
  const basis = a.soll_stunden && a.soll_stunden > 0 ? a.soll_stunden : Math.max(a.ist_stunden + a.plan_stunden, 1);
  const breite = (h: number) => `${Math.min(100, (h / basis) * 100)}%`;
  const soll = a.soll_stunden != null ? `${stundenText(a.soll_stunden)} h` : 'ohne Soll';
  const rest = a.rest_stunden != null ? `${stundenText(a.rest_stunden)} h` : '–';
  const titel = `Soll ${soll} · Ist ${stundenText(a.ist_stunden)} h · geplant ${stundenText(a.plan_stunden)} h · Rest ${rest}`;
  return (
    <div className="mt-2">
      <div className="flex h-1.5 overflow-hidden rounded-full bg-ink-border/40" aria-hidden="true">
        <div className="h-full bg-success-600" style={{ width: breite(a.ist_stunden) }} />
        <div className="h-full bg-primary-600" style={{ width: breite(a.plan_stunden) }} />
      </div>
      <div role="img" aria-label={titel} title={titel} className="mt-1 grid grid-cols-2 gap-x-2 text-[11px] leading-4 text-ink-muted tabular-nums">
        <span className="inline-flex items-center"><span className="me-1 inline-block h-2 w-2 shrink-0 rounded-full bg-success-600" aria-hidden="true" /><bdi dir="auto">Ist {stundenText(a.ist_stunden)} h</bdi></span>
        <span className="inline-flex items-center"><span className="me-1 inline-block h-2 w-2 shrink-0 rounded-full bg-primary-600" aria-hidden="true" /><bdi dir="auto">Plan {stundenText(a.plan_stunden)} h</bdi></span>
        <span className="col-span-2">Rest {rest} · Soll {soll}</span>
      </div>
    </div>
  );
}
