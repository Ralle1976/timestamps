/**
 * KioskVerwaltungPage (MS 13) - /kiosk/verwaltung
 * PINs und Badges fuer das Wandterminal: ausstellen, entfernen, Zugang
 * sperren. Der PIN wird nie angezeigt; ein Badge-Token erscheint genau einmal
 * im Dialog nach der Ausstellung.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, KeyRound, Lock, QrCode, Unlock } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, Spinner } from '../components/common';
import { KioskBadgeDialog } from '../components/kiosk/KioskBadgeDialog';
import {
  fetchKioskZugaenge,
  getErrorMessage,
  issueKioskBadge,
  lockKioskZugang,
  removeKioskPin,
  revokeKioskBadge,
  setKioskPin,
  unlockKioskZugang,
} from '../services';
import { cn, formatDateTime } from '../utils';
import type { KioskBadgeResponse, KioskVerwaltungResponse, KioskZugangAnsicht } from '../types';

export const KioskVerwaltungPage: React.FC = () => {
  const [daten, setDaten] = useState<KioskVerwaltungResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [pinFuer, setPinFuer] = useState<KioskZugangAnsicht | null>(null);
  const [pin, setPin] = useState('');
  const [badge, setBadge] = useState<{ name: string; antwort: KioskBadgeResponse } | null>(null);

  const laden = useCallback(async () => {
    setIsLoading(true);
    setFehler(null);
    try {
      setDaten(await fetchKioskZugaenge());
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void laden();
  }, [laden]);

  const fuehreAus = async (schluessel: string, aktion: () => Promise<void>, text: string) => {
    setBusy(schluessel);
    setFehler(null);
    setMeldung(null);
    try {
      await aktion();
      setMeldung(text);
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const pinSpeichern = () => {
    if (!pinFuer) return;
    const ziel = pinFuer;
    setPinFuer(null);
    setPin('');
    void fuehreAus(
      `pin-${ziel.mitarbeiter_id}`,
      () => setKioskPin(ziel.mitarbeiter_id, { pin }),
      `PIN für ${ziel.vorname} ${ziel.nachname} gesetzt.`,
    );
  };

  const badgeAusstellen = async (zeile: KioskZugangAnsicht) => {
    setBusy(`badge-${zeile.mitarbeiter_id}`);
    setFehler(null);
    try {
      const antwort = await issueKioskBadge(zeile.mitarbeiter_id);
      setBadge({ name: `${zeile.vorname} ${zeile.nachname}`, antwort });
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <MainLayout>
      <div className="mx-auto max-w-5xl space-y-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-ink">Kiosk-Zugänge</h1>
          <p className="mt-1 text-ink-muted">
            PIN und Badge für das gemeinsame Terminal. Vier Ziffern, nicht 1234 – und nach fünf
            Fehlversuchen ruht die Anmeldung des Mandanten für 60 Sekunden.
          </p>
        </div>

        {fehler && (
          <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{fehler}</p>
            </div>
          </div>
        )}
        {meldung && (
          <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
            <CheckCircle2 className="h-4 w-4" />
            {meldung}
          </div>
        )}

        {isLoading ? (
          <Spinner size="lg" className="py-12" />
        ) : (
          daten && (
            <Card variant="bordered">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-semibold text-ink">Mitarbeiter</h2>
                    <p className="text-xs text-ink-muted">
                      Für das Wandterminal unter <code className="font-mono">/kiosk</code> wird einmalig die Mandanten-ID (UUID) hinterlegt.
                    </p>
                  </div>
                  {daten.login_sperre && daten.login_sperre.gesperrt_bis && (
                    <span className="rounded bg-amber-100 px-2 py-1 text-xs font-medium text-amber-800">
                      Anmeldung gesperrt bis {formatDateTime(daten.login_sperre.gesperrt_bis)}
                    </span>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[720px] border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-ink-border text-left text-xs uppercase tracking-wide text-ink-muted">
                        <th className="py-2 pr-3 font-medium">Mitarbeiter</th>
                        <th className="whitespace-nowrap px-2 py-2 font-medium">PIN</th>
                        <th className="whitespace-nowrap px-2 py-2 font-medium">Badge</th>
                        <th className="whitespace-nowrap px-2 py-2 font-medium">Status</th>
                        <th className="whitespace-nowrap px-2 py-2 font-medium">Letzte Anmeldung</th>
                        <th className="py-2 pl-2 text-right font-medium">Aktionen</th>
                      </tr>
                    </thead>
                    <tbody>
                      {daten.zugaenge.map((zeile) => (
                        <tr key={zeile.mitarbeiter_id} className="border-b border-ink-border/70">
                          <td className="py-2 pr-3 font-medium text-ink">
                            {zeile.vorname} {zeile.nachname}
                          </td>
                          <td className="px-2 py-2">
                            <span className={zeile.pin_gesetzt ? 'text-green-700' : 'text-ink-muted'}>
                              {zeile.pin_gesetzt ? 'gesetzt' : '–'}
                            </span>
                          </td>
                          <td className="whitespace-nowrap px-2 py-2 text-ink-muted">
                            {zeile.badge_ausgestellt_am
                              ? formatDateTime(zeile.badge_ausgestellt_am)
                              : '–'}
                          </td>
                          <td className="px-2 py-2">
                            <span
                              className={cn(
                                'rounded px-2 py-0.5 text-xs font-medium',
                                zeile.is_gesperrt
                                  ? 'bg-red-100 text-red-800'
                                  : 'bg-green-100 text-green-800',
                              )}
                            >
                              {zeile.is_gesperrt ? 'gesperrt' : 'aktiv'}
                            </span>
                          </td>
                          <td className="whitespace-nowrap px-2 py-2 text-ink-muted">
                            {zeile.letzte_anmeldung ? formatDateTime(zeile.letzte_anmeldung) : '–'}
                          </td>
                          <td className="py-2 pl-2">
                            <div className="flex flex-col items-end gap-1">
                              <div className="flex gap-1">
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  onClick={() => {
                                    setPin('');
                                    setPinFuer(zeile);
                                  }}
                                >
                                  <KeyRound className="me-1 h-4 w-4" />
                                  PIN
                                </Button>
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  isLoading={busy === `badge-${zeile.mitarbeiter_id}`}
                                  onClick={() => void badgeAusstellen(zeile)}
                                >
                                  <QrCode className="me-1 h-4 w-4" />
                                  Badge
                                </Button>
                              </div>
                              <div className="flex gap-3 whitespace-nowrap text-xs">
                                {zeile.pin_gesetzt && (
                                  <button
                                    type="button"
                                    className="text-ink-muted hover:text-red-700"
                                    onClick={() =>
                                      void fuehreAus(
                                        `pin-${zeile.mitarbeiter_id}`,
                                        () => removeKioskPin(zeile.mitarbeiter_id),
                                        'PIN entfernt.',
                                      )
                                    }
                                  >
                                    PIN löschen
                                  </button>
                                )}
                                {zeile.badge_ausgestellt_am && (
                                  <button
                                    type="button"
                                    className="text-ink-muted hover:text-red-700"
                                    onClick={() =>
                                      void fuehreAus(
                                        `badge-${zeile.mitarbeiter_id}`,
                                        () => revokeKioskBadge(zeile.mitarbeiter_id),
                                        'Badge widerrufen.',
                                      )
                                    }
                                  >
                                    Badge widerrufen
                                  </button>
                                )}
                                {zeile.is_gesperrt ? (
                                  <button
                                    type="button"
                                    className="inline-flex items-center text-ink-muted hover:text-green-700"
                                    onClick={() =>
                                      void fuehreAus(
                                        `sperre-${zeile.mitarbeiter_id}`,
                                        () => unlockKioskZugang(zeile.mitarbeiter_id),
                                        'Zugang entsperrt.',
                                      )
                                    }
                                  >
                                    <Unlock className="me-1 h-3.5 w-3.5 shrink-0" />
                                    <bdi dir="auto">Entsperren</bdi>
                                  </button>
                                ) : (
                                  <button
                                    type="button"
                                    className="inline-flex items-center text-ink-muted hover:text-red-700"
                                    onClick={() =>
                                      void fuehreAus(
                                        `sperre-${zeile.mitarbeiter_id}`,
                                        () => lockKioskZugang(zeile.mitarbeiter_id),
                                        'Zugang gesperrt.',
                                      )
                                    }
                                  >
                                    <Lock className="me-1 h-3.5 w-3.5 shrink-0" />
                                    <bdi dir="auto">Sperren</bdi>
                                  </button>
                                )}
                              </div>
                            </div>
                          </td>
                        </tr>
                      ))}
                      {daten.zugaenge.length === 0 && (
                        <tr>
                          <td colSpan={6} className="py-6 text-center text-sm text-ink-muted">
                            Keine Mitarbeiter mit Stempel-Berechtigung gefunden.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          )
        )}
      </div>

      {pinFuer && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-scrim p-4">
          <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-lg bg-surface p-6">
            <h2 className="text-lg font-semibold text-ink">
              PIN für {pinFuer.vorname} {pinFuer.nachname}
            </h2>
            <label htmlFor="kiosk-pin" className="mt-3 block text-sm font-medium text-ink">
              Vier Ziffern (nicht 1234 oder 1111)
            </label>
            <input
              id="kiosk-pin"
              autoFocus
              inputMode="numeric"
              maxLength={4}
              value={pin}
              onChange={(event) => setPin(event.target.value.replace(/\D/g, '').slice(0, 4))}
              className="mt-1 w-full rounded-md border border-ink-border px-3 py-3 text-center font-mono text-2xl tracking-[0.4em]"
            />
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => setPinFuer(null)}>
                Abbrechen
              </Button>
              <Button size="sm" onClick={pinSpeichern} disabled={pin.length !== 4}>
                Speichern
              </Button>
            </div>
          </div>
        </div>
      )}

      {badge && (
        <KioskBadgeDialog
          mitarbeiterName={badge.name}
          badge={badge.antwort}
          onClose={() => setBadge(null)}
        />
      )}
    </MainLayout>
  );
};
