/**
 * RessourcenPage
 * Stammdaten des Planers: Qualifikationskatalog, Ressourcen (Mitarbeiter,
 * Fahrzeuge, Maschinen, Externe) und je Ressource Nachweise, Sätze und Sperrzeiten.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowLeft } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Card, CardContent, CardHeader, CardTitle, Spinner } from '../components/common';
import {
  QualifikationenKarte,
  RessourceQualifikationenPanel,
  RessourceSaetzePanel,
  RessourceStammdatenForm,
  RessourcenTabelle,
} from '../components/planung';
import { getErrorMessage, getRessource, listPlanQualifikationen, listRessourcen } from '../services';
import type { PlanQualifikation, Ressource, RessourceDetail } from '../types';

export const RessourcenPage: React.FC = () => {
  const [ressourcen, setRessourcen] = useState<Ressource[]>([]);
  const [qualifikationen, setQualifikationen] = useState<PlanQualifikation[]>([]);
  const [detail, setDetail] = useState<RessourceDetail | null>(null);
  const [ausgewaehlt, setAusgewaehlt] = useState<string | null>(null);
  const [laden, setLaden] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);

  const ladenDaten = useCallback(async () => {
    setLaden(true);
    try {
      const [ressourcenListe, qualifikationsListe] = await Promise.all([
        listRessourcen({}),
        listPlanQualifikationen(),
      ]);
      setRessourcen(ressourcenListe);
      setQualifikationen(qualifikationsListe);
      setAusgewaehlt((alt) => alt ?? ressourcenListe[0]?.id ?? null);
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setLaden(false);
    }
  }, []);

  useEffect(() => {
    void ladenDaten();
  }, [ladenDaten]);

  useEffect(() => {
    if (!ausgewaehlt) {
      setDetail(null);
      return;
    }
    let abgebrochen = false;
    void getRessource(ausgewaehlt)
      .then((wert) => {
        if (!abgebrochen) setDetail(wert);
      })
      .catch((error) => {
        if (!abgebrochen) setFehler(getErrorMessage(error));
      });
    return () => {
      abgebrochen = true;
    };
  }, [ausgewaehlt]);

  const detailNeu = useCallback(() => {
    if (!ausgewaehlt) return;
    void getRessource(ausgewaehlt).then(setDetail).catch((error) => setFehler(getErrorMessage(error)));
    void ladenDaten();
  }, [ausgewaehlt, ladenDaten]);

  return (
    <MainLayout>
      <div className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <Link to="/planer" className="inline-flex min-h-[24px] items-center gap-1 text-xs text-primary-ink hover:underline">
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" /> zurück zum Planer
            </Link>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-ink">Ressourcen</h1>
            <p className="mt-1 text-sm text-ink-muted">
              Mitarbeiter, Fahrzeuge, Maschinen und Externe mit Qualifikationen, Sätzen, Sperrzeiten und Bedienpflicht.
            </p>
          </div>
        </div>

        {fehler && (
          <div role="alert" className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{fehler}</span>
          </div>
        )}

        {laden && <Spinner size="lg" className="py-12" />}

        {!laden && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="space-y-4">
              <Card variant="bordered">
                <CardHeader>
                  <CardTitle>Qualifikationen</CardTitle>
                </CardHeader>
                <CardContent>
                  <QualifikationenKarte qualifikationen={qualifikationen} onGeaendert={() => void ladenDaten()} onFehler={setFehler} />
                </CardContent>
              </Card>

              <Card variant="bordered">
                <CardHeader>
                  <CardTitle>Ressourcen</CardTitle>
                </CardHeader>
                <CardContent>
                  <RessourcenTabelle
                    ressourcen={ressourcen}
                    qualifikationen={qualifikationen}
                    ausgewaehlt={ausgewaehlt}
                    onAuswahl={setAusgewaehlt}
                    onGeaendert={() => void ladenDaten()}
                    onFehler={setFehler}
                  />
                </CardContent>
              </Card>
            </div>

            <div className="space-y-4">
              {detail ? (
                <>
                  <Card variant="bordered">
                    <CardHeader>
                      <CardTitle>{detail.name} · Stammdaten</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <RessourceStammdatenForm
                        detail={detail}
                        qualifikationen={qualifikationen}
                        onGeaendert={detailNeu}
                        onFehler={setFehler}
                      />
                    </CardContent>
                  </Card>
                  <Card variant="bordered">
                    <CardHeader>
                      <CardTitle>Qualifikationen</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <RessourceQualifikationenPanel
                        detail={detail}
                        qualifikationen={qualifikationen}
                        onGeaendert={detailNeu}
                        onFehler={setFehler}
                      />
                    </CardContent>
                  </Card>
                  <Card variant="bordered">
                    <CardHeader>
                      <CardTitle>Sätze & Sperrzeiten</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <RessourceSaetzePanel detail={detail} onGeaendert={detailNeu} onFehler={setFehler} />
                    </CardContent>
                  </Card>
                </>
              ) : (
                <Card variant="bordered">
                  <CardContent>
                    <p className="py-6 text-sm text-ink-muted">Ressource auswählen, um Details zu bearbeiten.</p>
                  </CardContent>
                </Card>
              )}
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
};
