import React from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, Code2, Compass, ExternalLink, PlayCircle, Scale } from 'lucide-react';
import { DEMO_TOUR_EVENT, WIKI_HANDBOOK_URL } from '../layout/demoUtils';

interface DemoQuickstartLinksProps {
  wikiLabel: string;
  tourLabel: string;
}

export const DemoQuickstartLinks: React.FC<DemoQuickstartLinksProps> = ({
  wikiLabel,
  tourLabel,
}) => (
  <div className="grid grid-cols-2 gap-2 border-t border-ink-border pt-3">
    <Link
      to="/demo-videos"
      data-testid="login-video-help-link"
      className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-primary-600/40 bg-primary-50/70 px-2.5 py-1.5 text-xs font-semibold text-primary-ink transition-colors hover:bg-primary-100"
    >
      <PlayCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>Video-Anleitungen</span>
    </Link>
    <Link
      to="/rechtskompass"
      data-testid="login-rechtskompass-link"
      className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-ink-border bg-surface-canvas px-2.5 py-1.5 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken"
    >
      <Scale className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
      <span>Rechtskompass</span>
    </Link>
    <a
      href={WIKI_HANDBOOK_URL}
      target="_blank"
      rel="noopener noreferrer"
      data-tour="demo-wiki"
      data-testid="login-wiki-link"
      className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-ink-border bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken"
    >
      <BookOpen className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
      <span>{wikiLabel}</span>
      <ExternalLink className="h-3 w-3 shrink-0 opacity-70" aria-hidden="true" />
    </a>
    <button
      type="button"
      data-testid="login-demo-tour-btn"
      onClick={() =>
        window.dispatchEvent(new CustomEvent(DEMO_TOUR_EVENT, { detail: { scope: 'login' } }))
      }
      className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-ink-border bg-surface-sunken px-2.5 py-1.5 text-xs font-semibold text-ink transition-colors hover:border-primary-600 hover:bg-primary-50"
    >
      <Compass className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
      <span>{tourLabel}</span>
    </button>
    <a
      href="/api-sandbox/"
      data-testid="login-api-sandbox-link"
      className="col-span-2 inline-flex min-h-[38px] items-center justify-center gap-1.5 rounded-md border border-ink-border bg-surface-canvas px-3 py-1.5 text-xs font-medium text-ink-muted transition-colors hover:text-ink"
    >
      <Code2 className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
      <span>Eigenständige REST-API-Sandbox (/api-sandbox/) öffnen →</span>
    </a>
  </div>
);
