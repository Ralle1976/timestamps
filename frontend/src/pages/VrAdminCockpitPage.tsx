/**
 * VR / AR Admin-Schaltzentrale (WebXR) — S-VR-Planer. Die 3D-Bühne (VrStage, die einzige
 * dunkle Insel der App) zeigt den Leitstand, darunter den 2D-Zwilling derselben Panels.
 * Die XR-Session endet nur über „VR verlassen“ und „In 2D öffnen“.
 */
import React, { useMemo, useRef } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ExternalLink, Eye, LogOut, RefreshCw, RotateCcw } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, ErrorBanner } from '../components/common';
import { VrHeadsetIcon } from '../components/planungstafel/ResourceIcons';
import { VrQuickPortals } from '../components/cockpit/VrQuickPortals';
import { stationsAnzeige } from '../components/cockpit/vrBoardAuswahl';
import { portalFuerPanel } from '../components/cockpit/vrPanels';
import { VrRaumKontext } from '../components/cockpit/vrRaumKontext';
import { VrRoomPanel } from '../components/cockpit/VrRoomPanel';
import { VrStage } from '../components/cockpit/VrStage';
import { useVrLeitstand } from '../hooks/useVrLeitstand';

/** Bedienung der Bühne je Zeigerart: ein Finger dreht, zwei zoomen. */
const STEUERUNG = {
  maus: 'Ziehen = Drehen · Mausrad = Zoom · Klick auf Fläche oder Station = auswählen',
  touch: 'Ziehen = Drehen · Zwei Finger = Zoom · Tippen auf Fläche oder Station = auswählen',
} as const;

export const VrAdminCockpitPage: React.FC = () => {
  const mountRef = useRef<HTMLDivElement>(null);
  const leitstand = useVrLeitstand(mountRef);
  const { stand, raum, hover, modelle, modus, fehler, verfuegbar, neuLaden, sessionStarten, in2dOeffnen, vrVerlassen, kameraZentrieren, touch } =
    leitstand;
  const desktop = modus === 'desktop';
  const bindung = useMemo(() => ({ stand, raum, in2dOeffnen, vrVerlassen, modus }), [stand, raum, in2dOeffnen, vrVerlassen, modus]);
  const panel = portalFuerPanel(stand.activeVrPanel);

  return (
    <MainLayout>
      <div className="space-y-4" data-testid="vr-admin-cockpit-page">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <Link
              to="/cockpit"
              className="inline-flex items-center gap-1 text-xs font-medium text-primary-ink hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Zurück zum Verwaltungs-Cockpit
            </Link>
            <h1 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-ink">
              <VrHeadsetIcon className="h-6 w-6 text-primary-ink" />
              <span>VR / AR Admin-Schaltzentrale (WebXR)</span>
            </h1>
            <p className="zr-landscape-versteckt mt-0.5 max-w-3xl text-sm text-ink-muted">
              Einsatz- &amp; Schichtplanwand, Konflikt-Inbox und Live-Kennzahlen im Raum. Alle sechs Panels bleiben in
              derselben Session umschaltbar — die Session endet nur bei „VR verlassen“ oder „In 2D öffnen“.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant="secondary" onClick={() => void neuLaden()}>
              <RefreshCw className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              KPIs aktualisieren
            </Button>
            <Button size="sm" variant="secondary" onClick={kameraZentrieren}>
              <RotateCcw className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              Kamera zentrieren
            </Button>
            <Button size="sm" variant="secondary" data-testid="open-2d-btn" onClick={() => void in2dOeffnen()}>
              <ExternalLink className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              In 2D öffnen
            </Button>
            <Button size="sm" variant="danger" data-testid="leave-vr-btn" onClick={() => void vrVerlassen()}>
              <LogOut className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              VR verlassen
            </Button>
            <Button
              size="sm"
              data-testid="enter-vr-btn"
              variant={verfuegbar['immersive-vr'] ? 'primary' : 'secondary'}
              className="disabled:opacity-70"
              disabled={!verfuegbar['immersive-vr'] || !desktop}
              onClick={() => void sessionStarten('immersive-vr')}
            >
              <VrHeadsetIcon className="me-1.5 h-4 w-4" />
              {verfuegbar['immersive-vr'] ? 'In VR-Brille öffnen (WebXR)' : 'VR (Headset nicht erkannt)'}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              data-testid="enter-ar-btn"
              className="disabled:opacity-70"
              disabled={!verfuegbar['immersive-ar'] || !desktop}
              onClick={() => void sessionStarten('immersive-ar')}
            >
              <Eye className="me-1.5 h-4 w-4" aria-hidden="true" />
              {verfuegbar['immersive-ar'] ? 'AR-Passthrough starten' : 'AR (Passthrough nicht erkannt)'}
            </Button>
          </div>
        </div>

        {(fehler || stand.boardFehler) && <ErrorBanner message={fehler ?? stand.boardFehler ?? ''} />}

        {/* 3D / WebXR canvas: the only dark room stage (see VrStage). */}
        <VrStage
          mountRef={mountRef}
          steuerung={touch ? STEUERUNG.touch : STEUERUNG.maus}
          modus={modus === 'desktop' ? 'BILDSCHIRM' : modus.toUpperCase()}
          ziel={hover}
          flaeche={panel.label}
          ladet={stand.ladet}
          modelle={modelle}
          stationen={stationsAnzeige(stand.fokus, stand.board)}
        />

        {/* 2D-Zwilling der In-World-Flächen: barrierefrei per Tastatur, Screenreader und Touch. */}
        <VrRaumKontext.Provider value={bindung}>
          <VrRoomPanel />
        </VrRaumKontext.Provider>

        {/* Direkte 2D-Module unter der Bühne (Barrierefreiheit). */}
        <VrQuickPortals />
      </div>
    </MainLayout>
  );
};
