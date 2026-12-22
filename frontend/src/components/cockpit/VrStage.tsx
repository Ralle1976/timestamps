/**
 * VrStage — the only dark island of the app (Wave 10A).
 * data-theme="dark" resolves the semantic classes to dark values while the page is
 * light. The inline variables carry the tenant's dark tokens: without them the static
 * default block of index.css would override a non-default preset inside the island.
 *
 * Die Statusleiste klebt (sticky) über der fixen Smartphone-Bottom-Nav: ihr unterer
 * Rand hält über --zr-bottom-nav (index.css) Abstand zur Navigation und bleibt so auf
 * Handy und Landscape lesbar, statt hinter ihr zu verschwinden. Unterhalb von md wird
 * sie zum 2D-Klartext-Block: Modus, Ziel, Fläche, Steuerung und die fünf Stationen mit
 * ihrer Zahl — die Leiste im Raum ist auf diesen Bildschirmen zu klein zum Lesen.
 */
import React, { type Ref } from 'react';
import { Loader2 } from 'lucide-react';
import { useTenantTheme } from '../../theme/context';
import { buildThemeVariables } from '../../theme/domTheme';
import { cn } from '../../utils/cn';
import type { StationAnzeige } from './vrBoardAuswahl';

interface VrStageProps {
  mountRef: Ref<HTMLDivElement>;
  /** Klartext der Zeigersteuerung (Maus oder Touch), von der Seite je Zeigerart gewählt. */
  steuerung: string;
  /** Anzeige-Modus, bereits für die Zeile formatiert (z. B. BILDSCHIRM). */
  modus: string;
  /** Station/Zelle unter dem Zeiger — null im Ruhezustand. */
  ziel: string | null;
  /** Label der gerade aktiven Fläche (In-World-Panel wie 2D-Zwilling). */
  flaeche: string;
  /** Board oder KPIs werden gerade (nach)geladen. */
  ladet: boolean;
  /** Anzahl geladener Sculta-Modelle — nur als data-Attribut (Readiness-Signal), kein Text. */
  modelle: number;
  /** Die fünf Stationen mit ihrer Zahl, für den 2D-Block unterhalb von md. */
  stationen: readonly StationAnzeige[];
  /** Höhenklasse der Bühne. Im Hochformat passt die Kamera die Breite an — dort macht Höhe nur Leerraum unter und über dem Leitstand. */
  hoehe?: string;
}

export const VrStage: React.FC<VrStageProps> = ({
  mountRef,
  steuerung,
  modus,
  ziel,
  flaeche,
  ladet,
  modelle,
  stationen,
  hoehe = 'h-[44vh] min-h-[300px] md:h-[min(64vh,760px)]',
}) => {
  const { activeBranding } = useTenantTheme();
  const { variables } = buildThemeVariables(activeBranding, 'dark');

  return (
    <div
      data-theme="dark"
      style={variables}
      className="relative rounded-xl border border-ink-strong bg-surface-canvas shadow-sm"
    >
      {/* Das Clipping sitzt am Host selbst: die sticky Statusleiste darf von der Insel nicht abgeschnitten werden. */}
      <div
        ref={mountRef}
        data-testid="vr-cockpit-canvas-host"
        className={cn('zr-vr-stage-host w-full overflow-hidden rounded-t-[11px]', hoehe)}
      />
      <div
        data-testid="vr-stage-status"
        data-modelle={modelle}
        className="zr-vr-status-leiste sticky bottom-[var(--zr-bottom-nav)] z-10 border-t border-ink-border bg-surface-sunken"
      >
        {/* Desktop (ab md): eine Zeile wie bisher — Chip, Steuerung, Modus/Fläche.
            Im kurzen Landscape (index.css) übernimmt stattdessen der 2D-Block. */}
        <div className="zr-vr-status-zeile hidden flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs text-ink-muted md:flex">
          <span className="inline-flex items-center gap-1.5 rounded-md bg-primary-50 px-2 py-0.5 text-[11px] font-semibold text-primary-ink">
            3D-Bühne
          </span>
          <span>
            Steuerung: {steuerung} · Ziel: {ziel ?? '—'}
          </span>
          <span className="font-mono text-[11px] text-warning-600">
            Modus: {modus} · {flaeche}
            {ladet ? ' · lädt …' : ''}
          </span>
        </div>

        {/* Mobil/Portrait-Landscape: derselbe Stand als lesbarer 2D-Block — Werte 13 px statt 11 px Zeile.
            Labels in App-Schrift, ohne gesperrte Großbuchstaben (DESIGN.md). */}
        <div className="zr-vr-status-block space-y-2 px-4 py-3 md:hidden">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-md bg-primary-50 px-2 py-0.5 text-[11px] font-semibold text-primary-ink">
              3D-Bühne
            </span>
            {ladet && (
              <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-warning-600">
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                lädt …
              </span>
            )}
          </div>
          <dl className="zr-vr-status-grid grid grid-cols-[5rem_1fr] gap-x-3 gap-y-1 text-[13px] leading-snug">
            <dt className="text-ink-muted">Modus</dt>
            <dd className="font-mono font-medium text-ink">{modus}</dd>
            <dt className="text-ink-muted">Ziel</dt>
            <dd data-testid="vr-stage-ziel" className="font-mono text-ink">
              {ziel ?? '—'}
            </dd>
            <dt className="text-ink-muted">Fläche</dt>
            <dd className="font-medium text-ink">{flaeche}</dd>
            <dt className="text-ink-muted">Steuerung</dt>
            {/* Ausgeglichener Zeilenfall: kein alleinstehendes „= auswählen“ in der zweiten Zeile. */}
            <dd className="text-balance text-ink-muted">{steuerung}</dd>
            <dt className="text-ink-muted">Stationen</dt>
            <dd
              data-testid="vr-stage-stationen"
              className="zr-vr-stationen flex flex-wrap gap-x-2 gap-y-0.5 font-mono"
            >
              {stationen.map((station) => (
                /* Der Trenner gehört zum Feld davor: am Zeilenende darf er stehen, am Anfang nie. */
                <span
                  key={station.key}
                  data-aktiv={station.aktiv || undefined}
                  className={cn(
                    "after:ms-2 after:content-['·'] after:font-normal after:text-ink-muted last:after:content-none",
                    station.aktiv ? 'font-semibold text-primary-ink' : 'text-ink'
                  )}
                >
                  {station.label} <span className={station.aktiv ? undefined : 'text-ink-muted'}>{station.detail}</span>
                </span>
              ))}
            </dd>
          </dl>
        </div>
      </div>
    </div>
  );
};
