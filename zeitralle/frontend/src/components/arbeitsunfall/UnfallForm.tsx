/**
 * UnfallForm Component (MS 15)
 * Erfassung und Bearbeitung einer Unfall-Dokumentation. Nummer, Status,
 * Meldepflicht und Meldefrist setzt der Server — die Person ist nach der
 * Anlage unveränderlich (Korrektur über Storno + Neuanlage).
 */

import React, { useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import { Save, Trash2 } from 'lucide-react';

import { Button } from '../common';
import { ZeugenEditor } from './ZeugenEditor';
import { createArbeitsunfall, getErrorMessage, updateArbeitsunfall } from '../../services';
import type { MitarbeiterOption } from '../../services/kalenderService';
import type { Arbeitsunfall } from '../../types';

interface Props {
  /** Vorhandener Eintrag = Bearbeiten (nur Status 'erfasst'). */
  unfall?: Arbeitsunfall | null;
  mitarbeiter: MitarbeiterOption[];
  onGespeichert: (unfall: Arbeitsunfall) => void;
  onAbbrechen: () => void;
}

/** ISO- Zeitstempel -> "YYYY-MM-DDTHH:mm" für <input type="datetime-local">. */
function toDatetimeLocal(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export const UnfallForm: React.FC<Props> = ({ unfall, mitarbeiter, onGespeichert, onAbbrechen }) => {
  const bearbeiten = Boolean(unfall);
  const [mitarbeiterId, setMitarbeiterId] = useState(unfall?.mitarbeiter_id ?? '');
  const [zeitpunkt, setZeitpunkt] = useState(
    unfall ? toDatetimeLocal(unfall.ereignis_zeitpunkt) : ''
  );
  const [ort, setOrt] = useState(unfall?.ort ?? '');
  const [hergang, setHergang] = useState(unfall?.unfallhergang ?? '');
  const [verletzungsart, setVerletzungsart] = useState(unfall?.verletzungsart ?? '');
  const [koerperstelle, setKoerperstelle] = useState(unfall?.koerperstelle ?? '');
  const [toedlich, setToedlich] = useState(unfall?.toedlich ?? false);
  const [ausfalltage, setAusfalltage] = useState(
    unfall?.arbeitsunfaehig_tage != null ? String(unfall.arbeitsunfaehig_tage) : ''
  );
  const [ersteHilfe, setErsteHilfe] = useState(unfall?.erste_hilfe ?? '');
  const [ersteHilfeDurch, setErsteHilfeDurch] = useState(unfall?.erste_hilfe_durch ?? '');
  const [kenntnisnahme, setKenntnisnahme] = useState('');
  const [zeugen, setZeugen] = useState<string[]>(
    (unfall?.zeugen ?? []).map((z) => z.name)
  );
  const [busy, setBusy] = useState(false);

  const personName = useMemo(
    () => mitarbeiter.find((m) => m.id === unfall?.mitarbeiter_id)?.name ?? 'Unbekannt',
    [mitarbeiter, unfall]
  );

  const speichern = async () => {
    if (!bearbeiten && !mitarbeiterId) {
      toast.error('Bitte die betroffene Person auswählen.');
      return;
    }
    if (!zeitpunkt) {
      toast.error('Bitte den exakten Zeitpunkt angeben.');
      return;
    }
    if (ort.trim().length < 2) {
      toast.error('Bitte den Ort angeben.');
      return;
    }
    if (hergang.trim().length < 10) {
      toast.error('Bitte den Hergang mit mindestens 10 Zeichen beschreiben.');
      return;
    }
    if (verletzungsart.trim().length < 2) {
      toast.error('Bitte die Verletzungsart angeben.');
      return;
    }
    const tage = ausfalltage.trim() === '' ? null : Number(ausfalltage);
    if (tage != null && (!Number.isInteger(tage) || tage < 0 || tage > 3650)) {
      toast.error('Ausfalltage müssen eine ganze Zahl zwischen 0 und 3650 sein.');
      return;
    }
    setBusy(true);
    try {
      const zeugenNamen = zeugen
        .map((z) => z.trim())
        .filter((z) => z.length >= 2)
        .map((name) => ({ name }));
      const payload = {
        ort: ort.trim(),
        unfallhergang: hergang.trim(),
        verletzungsart: verletzungsart.trim(),
        koerperstelle: koerperstelle.trim() || null,
        toedlich,
        arbeitsunfaehig_tage: tage,
        erste_hilfe: ersteHilfe.trim() || null,
        erste_hilfe_durch: ersteHilfeDurch.trim() || null,
        zeugen: zeugenNamen.length > 0 ? zeugenNamen : null,
        kenntnisnahme_am: kenntnisnahme.trim() || null,
      };
      const gespeichert = bearbeiten
        ? await updateArbeitsunfall(unfall!.id, payload)
        : await createArbeitsunfall({
            ...payload,
            mitarbeiter_id: mitarbeiterId,
            ereignis_zeitpunkt: new Date(zeitpunkt).toISOString(),
          });
      toast.success(bearbeiten ? 'Unfall-Dokumentation aktualisiert.' : 'Unfall erfasst.');
      onGespeichert(gespeichert);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const input =
    'w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500';

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        void speichern();
      }}
      data-testid="unfall-form"
    >
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {bearbeiten ? (
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Betroffene Person</label>
            <p className="rounded-md bg-gray-50 px-3 py-2 text-sm text-gray-700">{personName}</p>
          </div>
        ) : (
          <div>
            <label htmlFor="unfall-person" className="mb-1 block text-sm font-medium text-gray-700">
              Betroffene Person *
            </label>
            <select
              id="unfall-person"
              value={mitarbeiterId}
              onChange={(e) => setMitarbeiterId(e.target.value)}
              className={input}
              required
            >
              <option value="">Bitte auswählen …</option>
              {mitarbeiter.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label htmlFor="unfall-zeitpunkt" className="mb-1 block text-sm font-medium text-gray-700">
            Exakter Zeitpunkt *
          </label>
          <input
            id="unfall-zeitpunkt"
            type="datetime-local"
            value={zeitpunkt}
            onChange={(e) => setZeitpunkt(e.target.value)}
            className={input}
            required
          />
        </div>
        <div>
          <label htmlFor="unfall-ort" className="mb-1 block text-sm font-medium text-gray-700">
            Ort *
          </label>
          <input
            id="unfall-ort"
            type="text"
            value={ort}
            onChange={(e) => setOrt(e.target.value)}
            maxLength={500}
            className={input}
            required
          />
        </div>
        <div>
          <label htmlFor="unfall-verletzung" className="mb-1 block text-sm font-medium text-gray-700">
            Verletzungsart *
          </label>
          <input
            id="unfall-verletzung"
            type="text"
            value={verletzungsart}
            onChange={(e) => setVerletzungsart(e.target.value)}
            maxLength={500}
            className={input}
            required
          />
        </div>
        <div>
          <label htmlFor="unfall-koerperstelle" className="mb-1 block text-sm font-medium text-gray-700">
            Körperstelle
          </label>
          <input
            id="unfall-koerperstelle"
            type="text"
            value={koerperstelle}
            onChange={(e) => setKoerperstelle(e.target.value)}
            maxLength={200}
            className={input}
          />
        </div>
        <div>
          <label htmlFor="unfall-ausfalltage" className="mb-1 block text-sm font-medium text-gray-700">
            Arbeitsunfähige Tage (falls bekannt)
          </label>
          <input
            id="unfall-ausfalltage"
            type="number"
            min={0}
            max={3650}
            value={ausfalltage}
            onChange={(e) => setAusfalltage(e.target.value)}
            className={input}
            placeholder="leer = noch unbekannt"
          />
        </div>
        <div>
          <label htmlFor="unfall-kenntnisnahme" className="mb-1 block text-sm font-medium text-gray-700">
            Kenntnisnahme (Datum)
          </label>
          <input
            id="unfall-kenntnisnahme"
            type="date"
            value={kenntnisnahme}
            onChange={(e) => setKenntnisnahme(e.target.value)}
            className={input}
          />
          <p className="mt-1 text-xs text-gray-500">Leer = heute. Startet die Meldefrist (3 Tage).</p>
        </div>
        <div className="flex items-center sm:col-span-2">
          <input
            id="unfall-toedlich"
            type="checkbox"
            checked={toedlich}
            onChange={(e) => setToedlich(e.target.checked)}
            className="h-4 w-4 rounded border-gray-300 text-red-600 focus:ring-red-500"
          />
          <label htmlFor="unfall-toedlich" className="ml-2 text-sm text-gray-700">
            Tödlicher Arbeitsunfall (immer sofort meldepflichtig)
          </label>
        </div>
      </div>

      <div>
        <label htmlFor="unfall-hergang" className="mb-1 block text-sm font-medium text-gray-700">
          Unfallhergang * (min. 10 Zeichen)
        </label>
        <textarea
          id="unfall-hergang"
          value={hergang}
          onChange={(e) => setHergang(e.target.value)}
          rows={4}
          maxLength={5000}
          className={input}
          required
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="unfall-erste-hilfe" className="mb-1 block text-sm font-medium text-gray-700">
            Erste Hilfe (Maßnahmen)
          </label>
          <textarea
            id="unfall-erste-hilfe"
            value={ersteHilfe}
            onChange={(e) => setErsteHilfe(e.target.value)}
            rows={2}
            maxLength={5000}
            className={input}
          />
        </div>
        <div>
          <label htmlFor="unfall-erste-hilfe-durch" className="mb-1 block text-sm font-medium text-gray-700">
            Erste Hilfe durch
          </label>
          <input
            id="unfall-erste-hilfe-durch"
            type="text"
            value={ersteHilfeDurch}
            onChange={(e) => setErsteHilfeDurch(e.target.value)}
            maxLength={200}
            className={input}
          />
        </div>
      </div>

      <ZeugenEditor zeugen={zeugen} onChange={setZeugen} />

      <div className="flex flex-wrap gap-2 border-t border-gray-200 pt-4">
        <Button type="submit" disabled={busy}>
          <Save className="mr-1 h-4 w-4" />
          {bearbeiten ? 'Änderungen speichern' : 'Unfall erfassen'}
        </Button>
        <Button type="button" variant="secondary" onClick={onAbbrechen} disabled={busy}>
          <Trash2 className="mr-1 h-4 w-4" />
          Verwerfen
        </Button>
      </div>
    </form>
  );
};
