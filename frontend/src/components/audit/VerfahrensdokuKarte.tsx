/**
 * VerfahrensdokuKarte (Wave 8A)
 * Generiert und zeigt die Live-GoBD- & BetrVG-Verfahrensdokumentation des Mandanten
 * inklusive 1-Klick-Markdown-Download und expliziten offenen Klaerungspunkten.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Download, FileCheck2, RefreshCw, AlertTriangle } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { getErrorMessage } from '../../services';
import {
  downloadVerfahrensdokumentationMd,
  getVerfahrensdokumentation,
  type VerfahrensdokumentationDto,
} from '../../services/auditService';

export const VerfahrensdokuKarte: React.FC = () => {
  const [doku, setDoku] = useState<VerfahrensdokumentationDto | null>(null);
  const [laden, setLaden] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLaden(true);
    setFehler(null);
    try {
      setDoku(await getVerfahrensdokumentation());
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaden(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleDownload = async () => {
    setDownloading(true);
    try {
      const { blob, filename } = await downloadVerfahrensdokumentationMd();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      toast.success(`Verfahrensdokumentation heruntergeladen (${filename})`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <Card variant="bordered" data-testid="verfahrensdoku-karte">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>
            <span className="inline-flex items-center gap-2">
              <FileCheck2 className="h-5 w-5 text-primary-ink" aria-hidden="true" />
              GoBD-Verfahrensdokumentation &amp; BetrVG-§87-Systembeschreibung
            </span>
          </CardTitle>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" onClick={() => void load()} isLoading={laden}>
              <RefreshCw className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              Aktualisieren
            </Button>
            <Button
              size="sm"
              data-testid="download-verfahrensdoku-btn"
              onClick={() => void handleDownload()}
              isLoading={downloading}
              disabled={!doku}
            >
              <Download className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              Als Markdown (.md) exportieren
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <ErrorBanner message={fehler} />
        {laden && !doku ? (
          <Spinner size="md" />
        ) : doku ? (
          <>
            <p className="rounded border border-ink-border bg-surface-canvas px-3 py-2 text-xs text-ink-muted">
              {doku.keine_rechtsberatung}
            </p>
            <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
              <div className="rounded border border-ink-border bg-surface-sunken p-3">
                <div className="font-semibold text-ink">Mandant &amp; Preset</div>
                <div className="mt-1 text-ink-muted">
                  {doku.mandant.name} (<code>{doku.mandant.branche_preset}</code>)
                </div>
              </div>
              <div className="rounded border border-ink-border bg-surface-sunken p-3">
                <div className="font-semibold text-ink">Zeitzone &amp; Rundung</div>
                <div className="mt-1 text-ink-muted">
                  {doku.arbeitszeit_und_compliance.arbzg_auswertungszeitzone} ·{' '}
                  {doku.arbeitszeit_und_compliance.rundungsregel}
                </div>
              </div>
              <div className="rounded border border-ink-border bg-surface-sunken p-3">
                <div className="font-semibold text-ink">Pausenautomatik</div>
                <div className="mt-1 text-ink-muted">
                  {doku.arbeitszeit_und_compliance.pausen_automatik.aktiv
                    ? `Opt-in aktiv (${doku.arbeitszeit_und_compliance.pausen_automatik.dauer_minuten} Min.)`
                    : 'Aus (manuelle Stempelung)'}
                </div>
              </div>
            </div>
            <div className="space-y-1.5 rounded-lg border border-warning-600/30 bg-warning-50 p-3 text-xs">
              <div className="flex items-center gap-1.5 font-bold text-ink">
                <AlertTriangle className="h-3.5 w-3.5 text-warning-600" aria-hidden="true" />
                <span>Offene Klärungspunkte für Betriebsrat, Steuerberater &amp; Prüfer</span>
              </div>
              <ul className="list-disc space-y-1 pl-4 text-ink-muted">
                {doku.offene_klaerungspunkte.map((punkt: string) => (
                  <li key={punkt}>{punkt}</li>
                ))}
              </ul>
            </div>
          </>
        ) : null}
      </CardContent>
    </Card>
  );
};
