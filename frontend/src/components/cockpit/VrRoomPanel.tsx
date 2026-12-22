/**
 * 2D-Zwilling des VR-Raums (S-VR-Planer): dieselben Panels, Werkzeuge und Aktionen wie
 * die In-World-Flächen — per Tastatur, Screenreader und Touch bedienbar, ohne WebGL.
 */
import React from 'react';
import { Button, Chip } from '../common';
import { cn } from '../../utils/cn';
import { fokusEintraege, fokusTitel, wandZeilen } from './vrBoardAuswahl';
import { wocheLabel } from './vrKalender';
import { VR_QUICK_PORTALS, VR_STATIONS } from './vrPanels';
import { VrAktionFormular } from './VrAktionFormular';
import { VrInboxListe } from './VrInboxListe';
import { VrInfoSeite } from './VrInfoSeite';
import { VrPlanerTabelle } from './VrPlanerTabelle';
import { useVrRaum } from './vrRaumKontext';
import { ZEILEN_JE_WAND } from './vrWallLayout';

export const VrRoomPanel: React.FC = () => {
  const { stand, raum } = useVrRaum();
  const panel = stand.activeVrPanel;
  const planend = panel === 'planer' || panel === 'inbox';
  const seiten = Math.max(1, Math.ceil(wandZeilen(stand.fokus, stand.board).length / ZEILEN_JE_WAND));
  const gesperrt = stand.ladet || stand.busy;

  return (
    <section aria-label="Schaltzentrale" className="space-y-3" data-testid="vr-room-panel">
      <div role="tablist" aria-label="Panels der Schaltzentrale" className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {VR_QUICK_PORTALS.map((p) => (
          <button
            key={p.id}
            type="button"
            role="tab"
            aria-selected={p.id === panel}
            data-testid={`vr-tab-${p.id}`}
            onClick={() => raum.panelOeffnen(p.id)}
            className={cn(
              'min-h-[44px] rounded-lg border px-3 py-2 text-left text-xs font-semibold transition-colors',
              p.id === panel ? 'border-primary-600 bg-primary-50 text-primary-ink' : 'border-ink-border bg-surface text-ink hover:border-primary-600',
            )}
          >
            {p.label}
          </button>
        ))}
      </div>

      {planend && (
        <div className="space-y-2">
          <div role="toolbar" aria-label="Woche, Filter und Zeilen" className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant="secondary" disabled={gesperrt} onClick={() => void raum.woche(-1)}>
              Woche zurück
            </Button>
            <Button size="sm" variant="secondary" disabled={gesperrt} onClick={() => void raum.woche(1)}>
              Woche vor
            </Button>
            <Chip aktiv={stand.nurKonflikte} disabled={gesperrt} onClick={() => void raum.nurKonflikteUmschalten()}>
              Nur Konflikte
            </Chip>
            <Button size="sm" variant="secondary" disabled={stand.zeilenSeite <= 0} onClick={() => raum.zeilenSeite(-1)}>
              Zeilen zurück
            </Button>
            <Button size="sm" variant="secondary" disabled={stand.zeilenSeite >= seiten - 1} onClick={() => raum.zeilenSeite(1)}>
              Zeilen vor
            </Button>
            <span className="text-xs text-ink-muted">
              {wocheLabel(stand.von, stand.bis)} · {fokusTitel(stand.fokus, stand.board) || 'Alle Ressourcen'}
            </span>
          </div>
          <div role="group" aria-label="Stationen" className="flex flex-wrap items-center gap-2">
            {VR_STATIONS.map((station) => {
              const anzahl = fokusEintraege(station.key, stand.board).length;
              const fokus = stand.fokus?.station === station.key ? stand.fokus : null;
              return (
                <Chip
                  key={station.key}
                  aktiv={!!fokus}
                  disabled={gesperrt}
                  data-testid={`vr-station-${station.key}`}
                  aria-label={`${station.label}: ${fokus ? (fokus.index >= 0 ? `Eintrag ${fokus.index + 1} von ${anzahl}` : `Überblick, ${anzahl} Einträge`) : `${anzahl} Einträge`}`}
                  onClick={() => raum.stationWaehlen(station.key)}
                >
                  {station.label}
                  <span className="ms-1.5 font-normal opacity-80">{fokus ? (fokus.index >= 0 ? `${fokus.index + 1}/${anzahl}` : `${anzahl} im Überblick`) : anzahl}</span>
                </Chip>
              );
            })}
            {stand.fokus && (
              <Button size="sm" variant="ghost" onClick={() => raum.fokusAufheben()}>
                Fokus aufheben
              </Button>
            )}
          </div>
        </div>
      )}

      {panel === 'planer' && (
        <>
          <VrPlanerTabelle />
          <VrAktionFormular />
        </>
      )}
      {panel === 'inbox' && <VrInboxListe />}
      {panel !== 'planer' && panel !== 'inbox' && <VrInfoSeite panel={panel} />}
    </section>
  );
};
