/**
 * 2D-Zwilling des In-World-Aktionspanels (S-VR-Planer): Einsatz der gewählten Zelle
 * anlegen, ändern, umlegen oder stornieren — dieselben Controller-Aktionen wie der Laser.
 */
import React from 'react';
import type { Option } from '../../services/planungstafelService';
import { Button, Select } from '../common';
import { cn } from '../../utils/cn';
import { alleZeilen } from './vrBoardAuswahl';
import { tagLabel } from './vrKalender';
import { useVrRaum } from './vrRaumKontext';
import { FELD_LABEL, SLOT_LABEL, SLOT_REIHENFOLGE, type AktionsFeld } from './vrWallLayout';

interface FeldProps {
  feld: Exclude<AktionsFeld, 'slot'>;
  wert: string | null;
  optionen: Option[] | undefined;
  aktiv: boolean;
  gesperrt: boolean;
}

function AuswahlFeld({ feld, wert, optionen, aktiv, gesperrt }: FeldProps) {
  const { raum } = useVrRaum();
  return (
    <label className="block text-xs">
      <span className="text-ink-muted">{FELD_LABEL[feld]}</span>
      <Select
        aria-label={FELD_LABEL[feld]}
        value={aktiv ? (wert ?? '') : ''}
        disabled={gesperrt || !aktiv}
        onChange={(e) => raum.feldWaehlen(feld, e.target.value || null)}
        className="mt-1"
      >
        <option value="">Ohne {FELD_LABEL[feld].toLowerCase()}</option>
        {aktiv && optionen?.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </Select>
    </label>
  );
}

export const VrAktionFormular: React.FC = () => {
  const { stand, raum } = useVrRaum();
  const { auswahl, formular, umlegen, busy, meldung, stornoBestaetigt } = stand;

  if (umlegen) {
    return (
      <div role="status" className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-primary-600 bg-primary-50 px-3 py-2 text-xs text-ink">
        <span className="font-semibold">Einsatz umlegen: Zielzelle in der Schichtplanwand wählen.</span>
        <Button size="sm" variant="secondary" onClick={() => raum.auswahlSchliessen()}>
          Abbrechen
        </Button>
      </div>
    );
  }
  const zeile = alleZeilen(stand.board).find((z) => z.zeile_id === auswahl?.zeileId);
  if (!auswahl || !zeile) return null;
  const optionen = stand.board?.optionen;
  const mitarbeiter = zeile.ressource_typ === 'mitarbeiter';

  return (
    <form
      aria-label="Einsatz in der gewählten Zelle"
      data-testid="vr-aktion-formular"
      className="space-y-2 rounded-lg border border-ink-border bg-surface p-3"
      onSubmit={(e) => {
        e.preventDefault();
        void raum.einsatzAnlegen();
      }}
    >
      <h3 className="text-sm font-bold text-ink">
        {auswahl.einsatzId ? 'Einsatz bearbeiten' : 'Einsatz anlegen'}: {zeile.name} · {tagLabel(auswahl.datum)} · {SLOT_LABEL[auswahl.slot]}
      </h3>
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        <AuswahlFeld feld="auftrag" wert={formular.auftrag_id} optionen={optionen?.auftraege} aktiv gesperrt={busy} />
        <AuswahlFeld feld="kolonne" wert={formular.kolonne_id} optionen={optionen?.kolonnen} aktiv={mitarbeiter} gesperrt={busy} />
        <AuswahlFeld feld="maschine" wert={formular.maschine_id} optionen={optionen?.maschinen} aktiv={mitarbeiter} gesperrt={busy} />
        <label className="block text-xs">
          <span className="text-ink-muted">{FELD_LABEL.slot}</span>
          <Select
            aria-label={FELD_LABEL.slot}
            value={formular.slot}
            disabled={busy}
            onChange={(e) => raum.feldWaehlen('slot', e.target.value)}
            className="mt-1"
          >
            {SLOT_REIHENFOLGE.map((slot) => (
              <option key={slot} value={slot}>
                {SLOT_LABEL[slot]}
              </option>
            ))}
          </Select>
        </label>
      </div>
      {meldung && (
        <p role={meldung.typ === 'fehler' ? 'alert' : 'status'} className={cn('text-xs font-semibold', meldung.typ === 'fehler' ? 'text-danger-600' : 'text-success-600')}>
          {meldung.typ === 'ok' ? '✓ ' : '× '}
          {meldung.text}
        </p>
      )}
      <div className="flex flex-wrap gap-2 whitespace-nowrap">
        <Button type="submit" variant="primary" disabled={busy}>
          {auswahl.einsatzId ? 'Speichern' : 'Anlegen'}
        </Button>
        {auswahl.einsatzId && (
          <>
            <Button variant="secondary" disabled={busy} onClick={() => raum.einsatzUmlegenStarten()}>
              Umlegen
            </Button>
            <Button variant="danger" disabled={busy} onClick={() => void raum.einsatzStornieren()}>
              {stornoBestaetigt ? 'Wirklich stornieren?' : 'Stornieren'}
            </Button>
          </>
        )}
        <Button variant="ghost" disabled={busy} onClick={() => raum.auswahlSchliessen()}>
          Schließen
        </Button>
      </div>
    </form>
  );
};
