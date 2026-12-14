/**
 * FilterBar (MS 10 Planungstafel — Redesign Handwerk-Cockpit)
 * Saubere zweistufige Bedienleiste:
 * 1) Zeitraum (1W / 2W / 4W / Monat / Tag / Stunde) + Zurueck / Heute / Vor + Konflikt-Schalter
 * 2) Aufklappbare Detailfilter, Farbmodus, Thema und gespeicherte Ansichten (keine Emoji-Icons)
 */
import { useState } from 'react';
import {
  AlertTriangle,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Printer,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import type { BoardFilter, BoardOptionen, Ansicht } from '../../services/planungstafelService';
import { ZOOM_TAGE, type Farbmodus, type Thema, type Zeilenhoehe, type Zoom } from './boardStyles';

interface Props {
  startDatum: string;
  onStartDatum: (v: string) => void;
  zoom: Zoom;
  onZoom: (v: Zoom) => void;
  zeilenhoehe: Zeilenhoehe;
  onZeilenhoehe: (v: Zeilenhoehe) => void;
  thema: Thema;
  onThema: (v: Thema) => void;
  modus: Farbmodus;
  onModus: (v: Farbmodus) => void;
  filter: BoardFilter;
  onFilter: (f: BoardFilter) => void;
  optionen: BoardOptionen;
  ansichten: Ansicht[];
  onAnsichtSpeichern: (name: string) => void;
  onAnsichtLaden: (a: Ansicht) => void;
  onAnsichtLoeschen: (id: string) => void;
  onDrucken: () => void;
}

const FIELD =
  'min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 py-1.5 text-xs font-medium text-ink';

const PRIMARY_ZOOMS: { key: Zoom; label: string }[] = [
  { key: 'woche', label: '1 Woche' },
  { key: 'zweiwochen', label: '2 Wochen' },
  { key: 'vierwochen', label: '4 Wochen' },
  { key: 'monat', label: 'Monat' },
  { key: 'quartal', label: 'Grob (Quartal)' },
];

const MODUS_LABEL: Record<Farbmodus, string> = {
  status: 'Farbe: Status',
  auftrag: 'Farbe: Auftrag',
  qualifikation: 'Farbe: Qualifikation',
  auslastung: 'Farbe: Auslastung',
};

function addDaysIso(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

function todayIso(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export default function FilterBar(p: Props) {
  const [filterOffen, setFilterOffen] = useState(false);
  const f = p.filter;
  const set = (patch: Partial<BoardFilter>) => p.onFilter({ ...f, ...patch });

  const aktiveFilterAnzahl = [
    f.abteilung,
    f.kolonne_id,
    f.qualifikation_id,
    f.maschine_id,
    f.auftrag_id,
    f.status,
  ].filter(Boolean).length;

  const stepDays = Math.max(1, ZOOM_TAGE[p.zoom] >= 28 ? 28 : ZOOM_TAGE[p.zoom]);

  return (
    <div className="rounded-lg border border-ink-border bg-surface shadow-sm">
      {/* Primärleiste: Zeitraum + Navigation + Kernaktionen */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-ink-border bg-surface-sunken/50 px-3.5 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          {/* Segmentierte Haupt-Zeiträume */}
          <div
            role="group"
            aria-label="Zeitraum-Raster"
            className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
          >
            {PRIMARY_ZOOMS.map((z) => (
              <button
                key={z.key}
                type="button"
                onClick={() => p.onZoom(z.key)}
                aria-pressed={p.zoom === z.key}
                className={
                  p.zoom === z.key
                    ? 'min-h-[44px] bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white transition-colors duration-150'
                    : 'min-h-[44px] bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                }
              >
                {z.label}
              </button>
            ))}
          </div>

          {/* Vor / Heute / Zurück + Startdatum */}
          <div className="inline-flex items-center gap-1 rounded-md border border-ink-strong bg-surface p-0.5">
            <button
              type="button"
              aria-label="Zeitraum zurück"
              onClick={() => p.onStartDatum(addDaysIso(p.startDatum, -stepDays))}
              className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded text-ink hover:bg-surface-sunken"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => p.onStartDatum(todayIso())}
              className="min-h-[44px] rounded px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
            >
              Heute
            </button>
            <button
              type="button"
              aria-label="Zeitraum vor"
              onClick={() => p.onStartDatum(addDaysIso(p.startDatum, stepDays))}
              className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded text-ink hover:bg-surface-sunken"
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          <input
            type="date"
            className={FIELD}
            value={p.startDatum}
            onChange={(e) => p.onStartDatum(e.target.value)}
            aria-label="Startdatum"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-canvas">
            <input
              type="checkbox"
              checked={f.nur_konflikte ?? false}
              onChange={(e) => set({ nur_konflikte: e.target.checked || undefined })}
              className="accent-danger-600"
            />
            <AlertTriangle className="h-3.5 w-3.5 text-danger-600" aria-hidden="true" />
            <span>Nur Konflikte</span>
          </label>

          <button
            type="button"
            onClick={() => setFilterOffen((v) => !v)}
            aria-expanded={filterOffen}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
            <span>Filter &amp; Ansicht</span>
            {aktiveFilterAnzahl > 0 && (
              <span className="rounded bg-primary-600 px-1.5 py-0.5 text-[10px] font-bold text-white tabular-nums">
                {aktiveFilterAnzahl}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={p.onDrucken}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md bg-ink px-3.5 py-1.5 text-xs font-semibold text-surface transition-colors duration-150 hover:opacity-90"
          >
            <Printer className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Drucken / PDF</span>
          </button>
        </div>
      </div>

      {/* Erweiterte Filter & Ansichten (aufklappbar, aufgeräumt) */}
      {filterOffen && (
        <div className="space-y-3 bg-surface-canvas/70 px-3.5 py-3">
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <select
              className={FIELD}
              value={f.kolonne_id ?? ''}
              onChange={(e) => set({ kolonne_id: e.target.value || undefined })}
              aria-label="Filter Kolonne"
            >
              <option value="">Alle Kolonnen</option>
              {p.optionen.kolonnen.map((k) => (
                <option key={k.id} value={k.id}>
                  {k.name}
                </option>
              ))}
            </select>

            <select
              className={FIELD}
              value={f.auftrag_id ?? ''}
              onChange={(e) => set({ auftrag_id: e.target.value || undefined })}
              aria-label="Filter Auftrag"
            >
              <option value="">Alle Aufträge</option>
              {p.optionen.auftraege.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>

            <select
              className={FIELD}
              value={f.qualifikation_id ?? ''}
              onChange={(e) => set({ qualifikation_id: e.target.value || undefined })}
              aria-label="Filter Qualifikation"
            >
              <option value="">Alle Qualifikationen</option>
              {p.optionen.qualifikationen.map((q) => (
                <option key={q.id} value={q.id}>
                  {q.name}
                </option>
              ))}
            </select>

            <select
              className={FIELD}
              value={f.status ?? ''}
              onChange={(e) => set({ status: e.target.value || undefined })}
              aria-label="Filter Status"
            >
              <option value="">Alle Status</option>
              <option value="geplant">Geplant</option>
              <option value="bestaetigt">Bestätigt</option>
              <option value="abgesagt">Abgesagt</option>
              <option value="abwesend">Abwesend</option>
            </select>

            <select
              className={FIELD}
              value={f.abteilung ?? ''}
              onChange={(e) => set({ abteilung: e.target.value || undefined })}
              aria-label="Filter Abteilung"
            >
              <option value="">Alle Abteilungen</option>
              {p.optionen.abteilungen.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>

            <select
              className={FIELD}
              value={f.maschine_id ?? ''}
              onChange={(e) => set({ maschine_id: e.target.value || undefined })}
              aria-label="Filter Maschine"
            >
              <option value="">Alle Maschinen</option>
              {p.optionen.maschinen.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>

            <select
              className={FIELD}
              value={p.modus}
              onChange={(e) => p.onModus(e.target.value as Farbmodus)}
              aria-label="Farbmodus"
            >
              {(Object.keys(MODUS_LABEL) as Farbmodus[]).map((m) => (
                <option key={m} value={m}>
                  {MODUS_LABEL[m]}
                </option>
              ))}
            </select>

            <div className="flex gap-2">
              <select
                className={`${FIELD} flex-1`}
                value={p.zoom}
                onChange={(e) => p.onZoom(e.target.value as Zoom)}
                aria-label="Zoomstufe"
              >
                <option value="stunde">Stunde (0–24)</option>
                <option value="tag">Tag (Slots)</option>
                <option value="woche">1 Woche</option>
                <option value="zweiwochen">2 Wochen</option>
                <option value="vierwochen">4 Wochen</option>
                <option value="monat">Monat</option>
                <option value="quartal">Quartal</option>
              </select>
              <select
                className={`${FIELD} flex-1`}
                value={p.thema}
                onChange={(e) => p.onThema(e.target.value as Thema)}
                aria-label="Farbthema"
              >
                <option value="hell">Hell</option>
                <option value="dunkel">Dunkel</option>
                <option value="kontrast">Hochkontrast</option>
              </select>
              <select
                className={`${FIELD} flex-1`}
                value={p.zeilenhoehe}
                onChange={(e) => p.onZeilenhoehe(e.target.value as Zeilenhoehe)}
                aria-label="Zeilenhöhe"
              >
                <option value="kompakt">Kompakt</option>
                <option value="komfort">Komfort</option>
              </select>
            </div>
          </div>

          {/* Gespeicherte Ansichten */}
          <div className="flex flex-wrap items-center gap-2 border-t border-ink-border pt-2.5">
            <select
              className={FIELD}
              value=""
              onChange={(e) => {
                const a = p.ansichten.find((x) => x.id === e.target.value);
                if (a) p.onAnsichtLaden(a);
              }}
              aria-label="Gespeicherte Ansicht laden"
            >
              <option value="">Gespeicherte Ansicht laden…</option>
              {p.ansichten.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
            <AnsichtSpeichern onSpeichern={p.onAnsichtSpeichern} />
            {p.ansichten.length > 0 && (
              <button
                type="button"
                onClick={() => p.onAnsichtLoeschen(p.ansichten[0].id)}
                title="Zuletzt gelistete Ansicht löschen"
                className="inline-flex min-h-[44px] items-center gap-1 rounded border border-danger-600/40 bg-surface px-3 py-1.5 text-xs font-medium text-danger-600 hover:bg-danger-50"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Ansicht löschen</span>
              </button>
            )}
            {aktiveFilterAnzahl > 0 && (
              <button
                type="button"
                onClick={() => p.onFilter({})}
                className="ms-auto min-h-[44px] px-2 text-xs font-semibold text-primary-700 hover:underline"
              >
                Filter zurücksetzen
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function AnsichtSpeichern({ onSpeichern }: { onSpeichern: (name: string) => void }) {
  const [name, setName] = useState('');
  return (
    <span className="inline-flex items-center gap-1">
      <input
        className={FIELD}
        placeholder="Ansicht speichern als…"
        value={name}
        onChange={(e) => setName(e.target.value)}
        aria-label="Ansichtsname"
      />
      <button
        type="button"
        disabled={!name.trim()}
        onClick={() => {
          onSpeichern(name.trim());
          setName('');
        }}
        className="inline-flex min-h-[44px] items-center gap-1 rounded border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken disabled:opacity-40"
      >
        <Bookmark className="h-3.5 w-3.5" aria-hidden="true" />
        <span>Speichern</span>
      </button>
    </span>
  );
}
