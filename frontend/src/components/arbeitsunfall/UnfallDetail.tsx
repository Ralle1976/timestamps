/**
 * UnfallDetail Component (MS 15)
 * Detailansicht mit Aktionen: BG-Meldung (erfasst -> gemeldet), Abschluss,
 * Storno (GoBD: Grundpflicht, nur admin) und Melde-PDF. Nach der Meldung ist
 * der Eintrag unveränderlich — Korrektur nur über Storno + Neuanlage.
 */

import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { ArrowLeft, CheckCircle2, Download, FileWarning, PenLine } from 'lucide-react';

import { Button, Card, ConfirmDialog } from '../common';
import { UnfallForm } from './UnfallForm';
import { useAuth } from '../../hooks';
import {
  abschliesseArbeitsunfall,
  fetchArbeitsunfall,
  fetchArbeitsunfallPdf,
  getErrorMessage,
  meldeArbeitsunfall,
  stornoArbeitsunfall,
} from '../../services';
import type { MitarbeiterOption } from '../../services/kalenderService';
import type { Arbeitsunfall } from '../../types';

interface Props {
  unfall: Arbeitsunfall;
  mitarbeiter: MitarbeiterOption[];
  /** Nach Meldung/Abschluss/Storno/Bearbeitung an die Liste melden. */
  onGeaendert: (unfall: Arbeitsunfall) => void;
  onZurueck: () => void;
}

const STATUS_CHIP: Record<Arbeitsunfall['status'], { label: string; klasse: string }> = {
  erfasst: { label: 'Erfasst', klasse: 'bg-warning-50 text-warning-600' },
  gemeldet: { label: 'BG-gemeldet', klasse: 'bg-success-50 text-success-600' },
  abgeschlossen: { label: 'Abgeschlossen', klasse: 'bg-primary-100 text-primary-ink' },
  storniert: { label: 'Storniert', klasse: 'bg-danger-50 text-danger-600' },
};

function datum(iso: string): string {
  return new Date(iso).toLocaleDateString('de-DE');
}

function zeitpunkt(iso: string): string {
  return new Date(iso).toLocaleString('de-DE');
}

/** Frist-Ampel nur für offene meldepflichtige Fälle (Kenntnisnahme + 3 Tage). */
function fristBadge(unfall: Arbeitsunfall): { text: string; klasse: string } | null {
  if (!unfall.meldepflichtig || unfall.status !== 'erfasst') return null;
  const heute = new Date().toISOString().slice(0, 10);
  if (heute > unfall.meldefrist_bis) {
    return { text: `Meldefrist versäumt (seit ${datum(`${unfall.meldefrist_bis}T00:00:00`)})`, klasse: 'bg-danger-50 text-danger-600' };
  }
  if (heute === unfall.meldefrist_bis) {
    return { text: 'Meldefrist endet heute', klasse: 'bg-warning-50 text-warning-600' };
  }
  return { text: `Meldefrist bis ${datum(`${unfall.meldefrist_bis}T00:00:00`)}`, klasse: 'bg-warning-50 text-warning-600' };
}

function Feld({ label, wert }: { label: string; wert: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">{label}</p>
      <p className="mt-0.5 text-sm text-ink">{wert || '—'}</p>
    </div>
  );
}

export const UnfallDetail: React.FC<Props> = ({ unfall, mitarbeiter, onGeaendert, onZurueck }) => {
  const { user, isAdmin, isReadOnly } = useAuth();
  const canWrite = !(isReadOnly || user?.rolle === 'pruefer_readonly');
  const [bearbeiten, setBearbeiten] = useState(false);
  const [meldungOffen, setMeldungOffen] = useState(false);
  const [gemeldetAm, setGemeldetAm] = useState(new Date().toISOString().slice(0, 10));
  const [bgAz, setBgAz] = useState('');
  const [stornoOffen, setStornoOffen] = useState(false);
  const [busy, setBusy] = useState(false);

  const chip = STATUS_CHIP[unfall.status];
  const frist = fristBadge(unfall);
  const offen = unfall.status === 'erfasst' || unfall.status === 'gemeldet';

  const pdfHerunterladen = async () => {
    try {
      const blob = await fetchArbeitsunfallPdf(unfall.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${unfall.unfall_nummer}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const bgMelden = async () => {
    setBusy(true);
    try {
      const aktualisiert = await meldeArbeitsunfall(unfall.id, {
        gemeldet_am: gemeldetAm || null,
        bg_aktenzeichen: bgAz.trim() || null,
      });
      toast.success('BG-Meldung erfasst. Der Eintrag ist jetzt unveränderlich.');
      setMeldungOffen(false);
      onGeaendert(aktualisiert);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const abschliessen = async () => {
    setBusy(true);
    try {
      const aktualisiert = await abschliesseArbeitsunfall(unfall.id);
      toast.success('Dokumentation abgeschlossen.');
      onGeaendert(aktualisiert);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const stornieren = async (grund: string) => {
    try {
      await stornoArbeitsunfall(unfall.id, grund);
      toast.success('Eintrag storniert (GoBD-konform, nicht gelöscht).');
      onGeaendert(await fetchArbeitsunfall(unfall.id));
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const input =
    'w-full rounded-md border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-1 focus:ring-primary-500';

  if (bearbeiten && canWrite) {
    return (
      <Card>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-ink">
            Bearbeiten: {unfall.unfall_nummer}
          </h2>
          <Button variant="secondary" size="sm" onClick={() => setBearbeiten(false)}>
            Zurück zur Ansicht
          </Button>
        </div>
        <UnfallForm
          unfall={unfall}
          mitarbeiter={mitarbeiter}
          onGespeichert={(u) => {
            setBearbeiten(false);
            onGeaendert(u);
          }}
          onAbbrechen={() => setBearbeiten(false)}
        />
      </Card>
    );
  }

  return (
    <div className="space-y-4" data-testid="unfall-detail">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <Button variant="secondary" size="sm" onClick={onZurueck}>
            <ArrowLeft className="mr-1 h-4 w-4" />
            Zurück
          </Button>
          <h2 className="text-lg font-semibold text-ink">{unfall.unfall_nummer}</h2>
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${chip.klasse}`}>
            {chip.label}
          </span>
          {frist && (
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${frist.klasse}`}>
              {frist.text}
            </span>
          )}
          {unfall.toedlich && (
            <span className="rounded-full bg-danger-600 px-2.5 py-0.5 text-xs font-medium text-[var(--zr-danger-contrast)]">
              Tödlich
            </span>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => void pdfHerunterladen()}>
            <Download className="mr-1 h-4 w-4" />
            Melde-PDF
          </Button>
          {canWrite && unfall.status === 'erfasst' && (
            <Button variant="secondary" size="sm" onClick={() => setBearbeiten(true)}>
              <PenLine className="mr-1 h-4 w-4" />
              Bearbeiten
            </Button>
          )}
          {canWrite && unfall.status === 'erfasst' && (
            <Button size="sm" onClick={() => setMeldungOffen(true)}>
              <CheckCircle2 className="mr-1 h-4 w-4" />
              BG-Meldung
            </Button>
          )}
          {canWrite && offen && (
            <Button size="sm" onClick={() => void abschliessen()} disabled={busy}>
              Abschluss
            </Button>
          )}
          {isAdmin && offen && (
            <Button variant="danger" size="sm" onClick={() => setStornoOffen(true)}>
              <FileWarning className="mr-1 h-4 w-4" />
              Storno
            </Button>
          )}
        </div>
      </div>

      {meldungOffen && (
        <Card>
          <h3 className="mb-3 text-sm font-semibold text-ink">BG-Meldung dokumentieren</h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="bg-gemeldet-am" className="mb-1 block text-sm font-medium text-ink">
                Gemeldet am
              </label>
              <input
                id="bg-gemeldet-am"
                type="date"
                value={gemeldetAm}
                onChange={(e) => setGemeldetAm(e.target.value)}
                className={input}
              />
            </div>
            <div>
              <label htmlFor="bg-az" className="mb-1 block text-sm font-medium text-ink">
                BG-Aktenzeichen
              </label>
              <input
                id="bg-az"
                type="text"
                value={bgAz}
                onChange={(e) => setBgAz(e.target.value)}
                maxLength={50}
                className={input}
                placeholder="z. B. 1234/A123456"
              />
            </div>
          </div>
          <div className="mt-3 flex gap-2">
            <Button size="sm" onClick={() => void bgMelden()} disabled={busy}>
              Meldung speichern
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setMeldungOffen(false)} disabled={busy}>
              Abbrechen
            </Button>
          </div>
          <p className="mt-2 text-xs text-ink-muted">
            Nach der Meldung ist der Eintrag unveränderlich. Korrekturen laufen über Storno + Neuanlage.
          </p>
        </Card>
      )}

      <Card>
        <h3 className="mb-3 text-sm font-semibold text-ink">Ereignis</h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Feld label="Betroffene Person" wert={unfall.betroffener_name} />
          <Feld label="Zeitpunkt" wert={zeitpunkt(unfall.ereignis_zeitpunkt)} />
          <Feld label="Ort" wert={unfall.ort} />
          <Feld label="Verletzungsart" wert={unfall.verletzungsart} />
          <Feld label="Körperstelle" wert={unfall.koerperstelle} />
          <Feld label="Arbeitsunfähige Tage" wert={unfall.arbeitsunfaehig_tage ?? '—'} />
        </div>
        <div className="mt-4">
          <Feld label="Unfallhergang" wert={<span className="whitespace-pre-wrap">{unfall.unfallhergang}</span>} />
        </div>
      </Card>

      <Card>
        <h3 className="mb-3 text-sm font-semibold text-ink">Erste Hilfe &amp; Zeugen</h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Feld label="Erste Hilfe" wert={unfall.erste_hilfe ? <span className="whitespace-pre-wrap">{unfall.erste_hilfe}</span> : null} />
          <Feld label="Erste Hilfe durch" wert={unfall.erste_hilfe_durch} />
          <Feld
            label="Zeugen"
            wert={
              unfall.zeugen && unfall.zeugen.length > 0
                ? unfall.zeugen.map((z) => z.name).join(', ')
                : null
            }
          />
          <Feld label="Meldepflicht" wert={unfall.meldepflichtig ? 'Ja (SGB VII §193)' : 'Nein'} />
        </div>
      </Card>

      <Card>
        <h3 className="mb-3 text-sm font-semibold text-ink">BG-Meldung</h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Feld label="Gemeldet am" wert={unfall.bg_gemeldet_am ? datum(`${unfall.bg_gemeldet_am}T00:00:00`) : null} />
          <Feld label="BG-Aktenzeichen" wert={unfall.bg_aktenzeichen} />
          <Feld label="Meldefrist (§193 Abs. 5)" wert={datum(`${unfall.meldefrist_bis}T00:00:00`)} />
        </div>
      </Card>

      <ConfirmDialog
        isOpen={stornoOffen}
        title="Eintrag stornieren?"
        message={`Storno statt Löschung (GoBD): ${unfall.unfall_nummer} bleibt sichtbar, erhält den Status "Storniert" und kann nicht wieder aktiviert werden.`}
        confirmLabel="Stornieren"
        reasonRequired
        isLoading={busy}
        onConfirm={(grund) => {
          setStornoOffen(false);
          if (grund) void stornieren(grund);
        }}
        onCancel={() => setStornoOffen(false)}
      />
    </div>
  );
};
