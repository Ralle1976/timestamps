import React from 'react';
import { Link, Navigate } from 'react-router-dom';
import { ArrowLeft, BookOpen, ExternalLink } from 'lucide-react';
import { VideoGuidesSection } from '../components/common/VideoGuidesSection';
import { DEMO_TOUR_EVENT, WIKI_HANDBOOK_URL, useDemoModeState } from '../components/layout/demoUtils';
import { PublicHeader } from '../components/layout/PublicHeader';

export const DemoVideosPage: React.FC = () => {
  const { demoMode, resolved } = useDemoModeState();
  // A cold load (reload, bookmark) must wait for the backend answer before bouncing to /login.
  if (!resolved) return null;
  if (!demoMode) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas text-ink">
      <PublicHeader />
      <main className="flex-1 px-4 py-8">
        <div className="mx-auto max-w-6xl space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink-border pb-4">
            <div className="flex flex-wrap items-center gap-3">
              <Link
                to="/landing"
                data-testid="demo-videos-back-login"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3.5 py-2 text-sm font-semibold text-ink hover:bg-surface-sunken"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                <span>Zurück zur Übersicht</span>
              </Link>
              <div>
                <h1 className="text-xl font-bold text-ink">TimeStamps Demo-Video-Anleitungen</h1>
                <p className="text-xs text-ink-muted">
                  Alle 4 Bereiche vor oder nach dem Login direkt im Browser ansehen
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <a
                href={WIKI_HANDBOOK_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 py-2 text-xs font-semibold text-ink hover:bg-surface-sunken"
              >
                <BookOpen className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                <span>Handbuch &amp; Wiki</span>
                <ExternalLink className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
              </a>
              <Link
                to="/login"
                onClick={() =>
                  window.setTimeout(
                    () =>
                      window.dispatchEvent(
                        new CustomEvent(DEMO_TOUR_EVENT, { detail: { scope: 'login' } })
                      ),
                    150
                  )
                }
                className="inline-flex min-h-[44px] items-center rounded-md bg-primary-600 px-3.5 py-2 text-xs font-semibold text-primary-contrast hover:bg-primary-700"
              >
                Rolle im Demo-Start wählen →
              </Link>
            </div>
          </div>

          <VideoGuidesSection />
        </div>
      </main>
    </div>
  );
};
