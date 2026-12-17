/**
 * VideoGuidesSection (Wave 7: 13 kategorisierte Studio-Videos 01-13)
 * Eingebunden auf /hilfe und /demo-videos (mit lazy preload="none").
 */
import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Film, PlayCircle } from 'lucide-react';
import toast from 'react-hot-toast';
import {
  DEMO_STEP_VIDEOS,
  VIDEO_KATEGORIEN,
  type StepVideoGuide,
  type VideoKategorie,
} from '../../data/videoGuides';
import { useAuth } from '../../hooks';
import { getErrorMessage } from '../../services';
import { openDemoFeatureRoute, useIsDemoMode } from '../layout/demoUtils';
import { cn } from '../../utils';

export const VideoGuidesSection: React.FC = () => {
  const [kategorie, setKategorie] = useState<VideoKategorie>('alle');
  const [unavailable, setUnavailable] = useState<Record<string, boolean>>({});
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [playingId, setPlayingId] = useState<string | null>(null);
  const navigate = useNavigate();
  const demoMode = useIsDemoMode();
  const { user, isAuthenticated, canStampTime, demoLogin } = useAuth();

  const handleOpenDemoFeature = async (v: StepVideoGuide) => {
    if (openingId) return;
    setOpeningId(v.id);
    try {
      await openDemoFeatureRoute({
        demoMode,
        isAuthenticated,
        user,
        canStampTime,
        targetRolle: v.demoRolle,
        targetRoute: v.targetRoute,
        demoLogin,
        navigate,
      });
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setOpeningId(null);
    }
  };

  const visibleVideos =
    kategorie === 'alle'
      ? DEMO_STEP_VIDEOS
      : DEMO_STEP_VIDEOS.filter((v) => v.category === kategorie);

  return (
    <section className="space-y-4" data-testid="hilfe-video-section">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Film className="h-5 w-5 text-primary-ink" aria-hidden="true" />
          <div>
            <h2 className="text-xl font-bold text-ink">
              Vertonte Video-Anleitungen ({DEMO_STEP_VIDEOS.length} Praxis-Szenarien · A–Z)
            </h2>
            <p className="text-xs text-ink-muted sm:text-sm">
              Einheitliche Studio-Vertonung über alle Rollen und Module — nach Lernphase und Aufgabenbereich filterbar.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {VIDEO_KATEGORIEN.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setKategorie(cat.id)}
              className={cn(
                'min-h-[40px] rounded-md border px-2.5 py-1 text-xs font-semibold transition-colors',
                kategorie === cat.id
                  ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                  : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken'
              )}
            >
              {cat.label}
            </button>
          ))}
        </div>
      </div>

      <div
        data-testid="video-guides-status-notice"
        className="rounded-lg border border-ink-border bg-surface-sunken px-3.5 py-2.5 text-xs text-ink-muted"
      >
        <strong className="font-semibold text-ink">Hinweis zum Oberflächenstand:</strong> Alle Videos zeigen
        die realen Kernfunktionen. Clips mit{' '}
        <span className="font-semibold text-primary-ink">Planer 2.0 · Glas-Studio</span> bilden bereits das
        aktuelle Standard-Design ab; ältere Nummern (insbesondere rund um den früheren Einsatzplaner) zeigen die
        identischen Funktionen noch in der vorherigen Optik und werden nach dem finalen Feature-Freeze komplett neu
        aufgezeichnet.
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {visibleVideos.map((v) => (
          <article
            key={v.id}
            data-testid={`video-card-${v.id}`}
            className="flex flex-col justify-between rounded-lg border border-ink-border bg-surface p-4 shadow-sm"
          >
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="inline-flex items-center gap-1 rounded bg-primary-50 px-2 py-0.5 font-semibold text-primary-ink">
                    <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    {v.role}
                  </span>
                  {v.uiStand === 'aktuell' ? (
                    <span className="rounded bg-primary-50 px-2 py-0.5 text-[11px] font-semibold text-primary-ink">
                      Planer 2.0 · Glas-Studio
                    </span>
                  ) : (
                    <span className="rounded border border-ink-border bg-surface-sunken px-2 py-0.5 text-[11px] font-medium text-ink-muted">
                      Kernfunktion · älterer UI-Stand
                    </span>
                  )}
                </div>
                <span className="text-ink-muted">
                  {v.categoryLabel} · {v.duration}
                </span>
              </div>
              <h3 className="text-base font-bold text-ink">{v.title}</h3>
              <p className="text-xs leading-relaxed text-ink-muted">{v.summary}</p>
            </div>

            <div className="mt-3 space-y-2">
              {unavailable[v.id] ? (
                <div className="flex h-44 flex-col items-center justify-center rounded-md border border-dashed border-ink-border bg-surface-sunken p-4 text-center text-xs text-ink-muted">
                  <Film className="mb-1.5 h-6 w-6 text-primary-ink" aria-hidden="true" />
                  Studio-Video wird gerade auf diesem Server bereitgestellt ({v.file}).
                </div>
              ) : playingId === v.id ? (
                // Loaded on click only: the request itself surfaces a missing file here.
                <video
                  controls
                  autoPlay
                  playsInline
                  src={v.file}
                  onError={() => setUnavailable((prev) => ({ ...prev, [v.id]: true }))}
                  className="aspect-video w-full rounded-md border border-ink-border bg-surface-sunken"
                />
              ) : (
                <button
                  type="button"
                  onClick={() => setPlayingId(v.id)}
                  aria-label={`Video abspielen: ${v.title}`}
                  className="flex aspect-video w-full flex-col items-center justify-center gap-1.5 rounded-md border border-ink-border bg-surface-sunken transition-colors hover:border-primary-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--zr-focus)]"
                >
                  <PlayCircle className="h-9 w-9 text-primary-ink" aria-hidden="true" />
                  <span className="text-xs font-semibold text-ink">Video abspielen</span>
                  <span className="font-mono text-[11px] text-ink-muted">{v.duration}</span>
                </button>
              )}
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono text-[11px] text-ink-muted">{v.file}</span>
                {demoMode ? (
                  <button
                    type="button"
                    data-testid={`video-open-${v.id}`}
                    disabled={openingId !== null}
                    onClick={() => void handleOpenDemoFeature(v)}
                    className="font-semibold text-primary-ink hover:underline disabled:opacity-60"
                  >
                    {openingId === v.id ? 'Demo-Rolle wird geöffnet…' : 'Funktion öffnen →'}
                  </button>
                ) : (
                  <Link
                    to={v.targetRoute}
                    data-testid={`video-open-${v.id}`}
                    className="font-semibold text-primary-ink hover:underline"
                  >
                    Funktion öffnen →
                  </Link>
                )}
              </div>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
};
