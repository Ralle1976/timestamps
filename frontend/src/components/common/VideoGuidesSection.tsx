import React from 'react';
import { PlayCircle, Volume2 } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from './Card';

export interface VideoGuideItem {
  id: string;
  src: string;
  title: string;
  desc: string;
  durationHint: string;
}

export const VIDEO_GUIDES: VideoGuideItem[] = [
  {
    id: 'mitarbeiter',
    src: '/videos/01-mitarbeiter-stempeln.webm',
    title: '1. Mitarbeiter (Kommen/Gehen): Stempeln, Pause & Schnellwahl-Stern (★)',
    desc: 'Reine Präsenz-Erfassung ohne Auftrags-Ablenkung: Kommen, Pause, Dienstgang und Schnellwahl-Stern (★) am Smartphone & Desktop.',
    durationHint: 'Studio-Sprachführung',
  },
  {
    id: 'auftrag',
    src: '/videos/02-auftrag-und-vortag.webm',
    title: '2. Monteur (Auftragsbezogen): Aufträge, VMA & vergessener Vortag',
    desc: 'Ausschließlich auftragsbezogene Buchung auf Projekte & Leistungen (ohne Kommen/Gehen-Duplikat), Reisekosten & Vortagskorrekturen.',
    durationHint: 'Studio-Sprachführung',
  },
  {
    id: 'kolonne',
    src: '/videos/03-kolonne-team-stempeln.webm',
    title: '3. Kolonnenführer (Kolonne): Eigene Mannschaft stempeln & buchen',
    desc: 'Verbindliche Kolonnen-Zugehörigkeit: Eigene Crew geschlossen einstempeln, umbuchen und Urlaubs-/Zeitkorrekturen prüfen.',
    durationHint: 'Studio-Sprachführung',
  },
  {
    id: 'admin',
    src: '/videos/04-admin-komplettablauf.webm',
    title: '4. Admin: Erfassungsmodus, Zeitmodelle, Auswertung & GoBD-Suche',
    desc: 'Kompletter Verwaltungs-Durchlauf: Exklusiver Erfassungsmodus je Mitarbeiter, Zeitmodelle, Arbeits-/Fehlzeitenstatistik & GoBD Z1/Z2/Z3-Audit.',
    durationHint: 'Studio-Sprachführung',
  },
  {
    id: 'multikolonne',
    src: '/videos/05-multikolonne-auswertung.webm',
    title: '5. Bauleiter (Multikolonne): Mehrere Kolonnen & Auftrags-Leistungsnachweis',
    desc: 'Kolonnen- und Multikolonnen-Buchung über Baustellen hinweg sowie direkter Auftrags-Leistungsnachweis (Budget vs. Produktiv/Unproduktiv, VMA & Hotel).',
    durationHint: 'Studio-Sprachführung',
  },
];

export const VideoGuidesSection: React.FC = () => {
  return (
    <section
      aria-labelledby="video-guides-heading"
      className="space-y-3"
      data-testid="hilfe-video-section"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <PlayCircle className="h-5 w-5 text-primary-600" aria-hidden="true" />
          <h2 id="video-guides-heading" className="text-lg font-semibold text-ink">
            Video-Anleitungen (Schritt für Schritt)
          </h2>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-primary-600/30 bg-primary-50/70 px-2.5 py-0.5 text-xs font-medium text-primary-700">
          <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
          Vertonte Live-Durchläufe (Ton einschalten)
        </span>
      </div>
      <p className="text-sm text-ink-muted">
        Alle Arbeitsabläufe direkt aus dem Live-System aufgenommen und vertont — vom ersten Einstempeln bis zum kompletten Admin-Ablauf.
      </p>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {VIDEO_GUIDES.map((vid) => (
          <Card key={vid.src} className="overflow-hidden border border-ink-border bg-surface">
            <CardHeader className="pb-2">
              <CardTitle className="text-base">{vid.title}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <p className="text-xs text-ink-muted">{vid.desc}</p>
              <video
                controls
                preload="metadata"
                playsInline
                className="aspect-video w-full rounded-md border border-ink-border bg-black"
              >
                <source src={vid.src} type="video/webm" />
              </video>
            </CardContent>
          </Card>
        ))}
      </div>
    </section>
  );
};
