/**
 * Einstellungen: Sichtbarkeits-Horizont (MS 9)
 * Wie weit im Voraus Mitarbeitende freigegebene Termine sehen. Ein
 * Kolonnenwert gewinnt über den Mandantenwert; nur der Mandanten-Admin schreibt.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle, Button } from '../common';
import type { PlanungEinstellung } from '../../types';
import { getErrorMessage, getEinstellungen, putEinstellungen } from '../../services';
import { getActiveTeams } from '../../services/teamService';
import { parseHorizontTage } from '../../utils';

export const HorizontCard: React.FC = () => {
  const [kolonnen, setKolonnen] = useState<{ id: string; name: string }[]>([]);
  const [kolonneId, setKolonneId] = useState('');
  const [einstellung, setEinstellung] = useState<PlanungEinstellung | null>(null);
  const [tage, setTage] = useState('28');
  const [laden, setLaden] = useState(true);
  const [speichert, setSpeichert] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [meldung, setMeldung] = useState<string | null>(null);

  useEffect(() => {
    void getActiveTeams()
      .then((teams) => setKolonnen(teams.map((team) => ({ id: team.id, name: team.name }))))
      .catch(() => setKolonnen([]));
  }, []);

  const ladenDaten = useCallback(async (gewaehlteKolonne: string) => {
    setLaden(true);
    setFehler(null);
    setMeldung(null);
    try {
      const wert = await getEinstellungen(gewaehlteKolonne || null);
      setEinstellung(wert);
      setTage(String(wert.horizont_tage));
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setLaden(false);
    }
  }, []);

  useEffect(() => {
    void ladenDaten(kolonneId);
  }, [kolonneId, ladenDaten]);

  const speichern = async () => {
    const anzahl = parseHorizontTage(tage);
    if (anzahl === null) {
      setFehler('Bitte eine ganze Zahl zwischen 1 und 365 angeben.');
      return;
    }
    setSpeichert(true);
    setFehler(null);
    setMeldung(null);
    try {
      const wert = await putEinstellungen({
        sichtbarkeits_horizont_tage: anzahl,
        kolonne_id: kolonneId || null,
      });
      setEinstellung(wert);
      setMeldung('Sichtbarkeits-Horizont gespeichert.');
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setSpeichert(false);
    }
  };

  return (
    <Card variant="bordered">
      <CardHeader>
        <CardTitle>Sichtbarkeits-Horizont</CardTitle>
        <p className="mt-1 text-sm text-gray-600">
          Mitarbeitende sehen freigegebene Termine nur bis zu diesem Horizont.
        </p>
      </CardHeader>
      <CardContent className="space-y-3">
        {laden && <p className="text-sm text-gray-500">Lade Einstellung…</p>}
        {fehler && (
          <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {fehler}
          </p>
        )}
        {meldung && (
          <p className="rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-800">{meldung}</p>
        )}

        <label className="block">
          <span className="text-xs font-medium text-gray-700">Geltungsbereich</span>
          <select
            value={kolonneId}
            onChange={(event) => setKolonneId(event.target.value)}
            className="mt-1 min-h-[44px] w-full rounded-md border border-gray-300 bg-white px-2 text-sm"
          >
            <option value="">Ganzer Mandant</option>
            {kolonnen.map((kolonne) => (
              <option key={kolonne.id} value={kolonne.id}>Kolonne: {kolonne.name}</option>
            ))}
          </select>
        </label>

        <label className="block">
          <span className="text-xs font-medium text-gray-700">Horizont in Tagen (1–365)</span>
          <input
            type="number"
            min={1}
            max={365}
            value={tage}
            onChange={(event) => setTage(event.target.value)}
            className="mt-1 min-h-[44px] w-32 rounded-md border border-gray-300 px-3 text-sm tabular-nums"
          />
        </label>

        {einstellung && (
          <p className="text-xs text-gray-500 tabular-nums">
            Wirksam: {einstellung.horizont_tage} Tage
            {einstellung.geerbt ? ' (vom Mandanten geerbt)' : ' (eigener Wert)'}
          </p>
        )}

        <Button variant="primary" size="sm" onClick={() => void speichern()} isLoading={speichert}>
          Horizont speichern
        </Button>
      </CardContent>
    </Card>
  );
};
