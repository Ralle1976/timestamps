/**
 * ZweiStufenHilfeBlock (Wave 5)
 * Klare Trennung zwischen:
 *   Stufe 1: Ersteinweisung / Schnellstart (Oberflaeche + Abhaengigkeiten in korrekter Reihenfolge)
 *   Stufe 2: Vollumfaenglicher A-Z Kurs (Granulares RBAC + Datenschutz Pro/Contra, Merkmale, Historie, Konten +/-, Bidirektionale REST-API)
 */
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  Compass,
  KeyRound,
  Layers,
  Palette,
  Scale,
  Shield,
  Tag,
  Wallet,
} from 'lucide-react';
import { cn } from '../../utils';

type KursStufe = 'alle' | 'stufe1' | 'stufe2';

export const ZweiStufenHilfeBlock: React.FC = () => {
  const [stufe, setStufe] = useState<KursStufe>('alle');

  return (
    <section
      aria-labelledby="zwei-stufen-heading"
      className="space-y-4 rounded-xl border border-ink-border bg-surface p-5 shadow-sm"
      data-testid="hilfe-zwei-stufen"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="zwei-stufen-heading" className="text-xl font-bold text-ink">
            Schulungskurs &amp; Handbuch (2 Stufen)
          </h2>
          <p className="text-sm text-ink-muted">
            Wählen Sie zwischen der kompakten Ersteinweisung für Neukunden und dem vollständigen A–Z Fachkurs inklusive REST-API.
          </p>
        </div>
        <div className="inline-flex overflow-hidden rounded-md border border-ink-border bg-surface-sunken">
          {[
            { id: 'alle' as const, label: 'Alle Ebenen' },
            { id: 'stufe1' as const, label: 'Stufe 1: Ersteinweisung' },
            { id: 'stufe2' as const, label: 'Stufe 2: A–Z & API' },
          ].map((b) => (
            <button
              key={b.id}
              type="button"
              onClick={() => setStufe(b.id)}
              className={cn(
                'min-h-[40px] px-3 py-1.5 text-xs font-semibold transition-colors',
                stufe === b.id
                  ? 'bg-primary-600 text-primary-contrast'
                  : 'text-ink hover:bg-surface'
              )}
            >
              {b.label}
            </button>
          ))}
        </div>
      </div>

      {/* STUFE 1: ERSTEINWEISUNG & ABHAENGIGKEITEN */}
      {(stufe === 'alle' || stufe === 'stufe1') && (
        <div
          data-testid="hilfe-stufe-1"
          className="space-y-3 rounded-lg border border-primary-600/30 bg-primary-50/40 p-4"
        >
          <div className="flex items-center gap-2">
            <Compass className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <h3 className="text-base font-bold text-ink">
              Stufe 1 · Ersteinweisung: Oberfläche &amp; richtige Einrichtungs-Reihenfolge
            </h3>
          </div>
          <p className="text-xs text-ink-muted sm:text-sm">
            Damit Mitarbeiter nicht ohne Vorgaben angelegt werden müssen, bauen die Stammdaten logisch aufeinander auf. Gehen Sie beim Erstaufbau genau in dieser Reihenfolge vor:
          </p>
          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-5">
            {[
              {
                nr: '1',
                titel: 'Zeitmodelle',
                text: 'Wochen-, Monats-, Jahres-, Saison- oder Gleitzeitmodelle festlegen.',
                to: '/zeitmodelle',
              },
              {
                nr: '2',
                titel: 'Qualifikationen & Sätze',
                text: 'Meister, Facharbeiter, Azubi sowie Tarif-/Stundensätze pflegen.',
                to: '/saetze',
              },
              {
                nr: '3',
                titel: 'Merkmale (optional)',
                text: 'Kundeneigene Zusatzfelder (z. B. Schuhgröße, Kranzugang) definieren.',
                to: '/merkmale',
              },
              {
                nr: '4',
                titel: 'Mitarbeiter anlegen',
                text: 'Personalnummer, Kürzel, Abteilung, Modus (Kommen/Gehen vs. Kolonne) & Modell wählen.',
                to: '/mitarbeiter',
              },
              {
                nr: '5',
                titel: 'Aufträge & 4-Q-Leistungen',
                text: 'Kundenaufträge plus Tätigkeiten (Produktiv/Unproduktiv × Bezahlt/Unbezahlt) pflegen.',
                to: '/auftraege',
              },
            ].map((step) => (
              <Link
                key={step.nr}
                to={step.to}
                className="flex flex-col justify-between rounded-lg border border-ink-border bg-surface p-3 transition-colors hover:border-primary-600"
              >
                <div>
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary-600 text-xs font-bold text-primary-contrast">
                    {step.nr}
                  </span>
                  <div className="mt-2 font-semibold text-sm text-ink">{step.titel}</div>
                  <p className="mt-1 text-xs text-ink-muted">{step.text}</p>
                </div>
                <span className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-primary-ink">
                  Öffnen <ArrowRight className="h-3 w-3" aria-hidden="true" />
                </span>
              </Link>
            ))}
          </div>
          <div className="rounded border border-ink-border bg-surface p-3 text-xs text-ink">
            <strong>Trennung Stempelmodi (keine Vermischung):</strong> Jeder Mitarbeiter besitzt exakt{' '}
            <em>einen</em> aktiven Erfassungsmodus — entweder{' '}
            <strong>Kommen / Gehen</strong>, <strong>Auftragsbezogen</strong> oder{' '}
            <strong>Kolonne / Multikolonne</strong> (mit fester Mitgliederliste unter{' '}
            <Link to="/teams" className="font-semibold text-primary-ink underline">
              Kolonnen
            </Link>
            ). Die Schnellwahl per Sternchen (★) führt direkt in diese aktiven Aktionen.
          </div>
        </div>
      )}

      {/* STUFE 2: VOLLUMFAENGLICHER A-Z KURS & API */}
      {(stufe === 'alle' || stufe === 'stufe2') && (
        <div
          data-testid="hilfe-stufe-2"
          className="space-y-3 rounded-lg border border-ink-border bg-surface-canvas p-4"
        >
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <h3 className="text-base font-bold text-ink">
              Stufe 2 · Vollumfänglicher A–Z Fachkurs: Datenschutz, Merkmale, Konten (+/-) &amp; REST-API
            </h3>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="rounded-lg border border-ink-border bg-surface p-3.5 text-xs leading-relaxed text-ink">
              <div className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold">
                <Shield className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                Granulares Berechtigungskonzept &amp; Datenschutz (Pro/Contra)
              </div>
              <p>
                Unter <Link to="/mitarbeiter" className="font-semibold underline">Mitarbeiter → Details → Berechtigungen</Link>{' '}
                lassen sich 12 Rechte pro Person feingranular überschreiben (z. B. Sichtbarkeit nur auf{' '}
                <strong>Abteilung</strong> oder <strong>Kolonne</strong>). Private Kontaktdaten (
                <strong>E-Mail &amp; Telefon privat</strong>) sehen ausschließlich <strong>Admin</strong> und{' '}
                <strong>Sachbearbeitung Lohn</strong>.
              </p>
              <p className="mt-1.5 text-ink-muted">
                <strong>Pro Abschottung:</strong> Schutz sensibler Personal-, Krankheits- &amp; Stundensatzdaten in großen Betrieben.{' '}
                <strong>Contra:</strong> Abteilungsübergreifende Vertretungen erfordern bewusste Rechtevergabe.
              </p>
            </div>

            <div className="rounded-lg border border-ink-border bg-surface p-3.5 text-xs leading-relaxed text-ink">
              <div className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold">
                <Tag className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                Flexible Merkmale (Text / Ja-Nein / Auswahl) &amp; Filter
              </div>
              <p>
                Unter <Link to="/merkmale" className="font-semibold underline">Einstellungen → Merkmale</Link>{' '}
                erweitern Sie Mitarbeiter- und Auftragsstammdaten flexibel (z. B. <em>Konfektionsgröße</em>,{' '}
                <em>Arbeitsschuhgröße</em>, <em>Kranzugang</em>). Aktivieren Sie{' '}
                <strong>„Als Filter &amp; Tabellenspalte anbieten“</strong>, erscheint das Merkmal direkt als Spalte und Filter in der Übersicht.
              </p>
            </div>

            <div className="rounded-lg border border-ink-border bg-surface p-3.5 text-xs leading-relaxed text-ink">
              <div className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold">
                <Wallet className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                Lebenszyklus-Historie, Konten (+/-) &amp; 4-Quadranten-Leistungen
              </div>
              <p>
                Beim Ausscheiden bleiben Stempelzeiten erhalten — offene Zeitmodelle werden automatisch zum Austrittsdatum geschlossen. Im Ledger (<strong>Konten +/-</strong> unter Mitarbeiter bzw.{' '}
                <Link to="/urlaubskonto" className="font-semibold underline">Urlaubskonto</Link>) verbuchen Lohn/Admin signierte Stunden- oder Tageskorrekturen (+/-) mit GoBD-Storno; im Drawer zeigt „Urlaubskonto (Tage)“ dazu den Stand des Urlaubskontos für das gewählte Jahr. Leistungen unterscheiden{' '}
                <em>Produktiv/Unproduktiv × Bezahlt/Unbezahlt</em> (z. B. Hinfahrt vs. Rückfahrt), während gesetzliche Pausen sauber in der Anwesenheit bleiben.
              </p>
            </div>

            <div className="rounded-lg border border-ink-border bg-surface p-3.5 text-xs leading-relaxed text-ink">
              <div className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold">
                <KeyRound className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                REST-API: Einweg (Pull/Push) &amp; Bidirektionaler ERP-Abgleich
              </div>
              <p>
                Unter <Link to="/integrationen" className="font-semibold underline">Integrationen → REST-API &amp; API-Schlüssel</Link>{' '}
                erzeugen Admins langlebige <code>X-API-Key</code>-Token (Scope <code>read</code> für BI/Auswertungen,{' '}
                <code>read_write</code> für bidirektionalen ERP-Roundtrip: Aufträge/Merkmale per <code>POST/PUT</code> anliefern und{' '}
                <code>/api/v1/analytics/leistungsnachweis</code> + DATEV-Daten abholen).
              </p>
              <p className="mt-1 inline-flex items-center gap-1 text-ink-muted">
                <Layers className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>Alle Endpunkte &amp; cURL-Beispiele stehen direkt im API-Tab kopierbereit.</span>
              </p>
            </div>

            <div className="rounded-lg border border-ink-border bg-surface p-3.5 text-xs leading-relaxed text-ink">
              <div className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold">
                <Palette className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
                <span>5 Optische Design-Varianten &amp; optionales Mitarbeiterfoto</span>
              </div>
              <p>
                Unter <Link to="/einstellungen" className="font-semibold underline">Einstellungen → Design &amp; Branding</Link>{' '}
                kombinieren Sie 5 Stil-Varianten (<em>Werkbank Klar</em>, <em>Modernes SaaS-Studio</em>,{' '}
                <em>Leitstand Kompakt</em>, <em>Kontrast Plus</em>, <em>Brushed Graphite</em>) mit 5 Branchen-Farbwelten &amp; Hell/Dunkel.
                Unter <Link to="/mitarbeiter" className="font-semibold underline">Mitarbeiter</Link> lässt sich optional ein{' '}
                <strong>Profilfoto</strong> hinterlegen (freiwillige DSGVO-Einwilligung, automatische EXIF-Bereinigung,
                Anzeige in Liste &amp; nach Terminal-PIN — keine Biometrie).
              </p>
            </div>

            <div className="rounded-lg border border-ink-border bg-surface p-3.5 text-xs leading-relaxed text-ink">
              <div className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold">
                <Scale className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                Rechtssicherheit (EuGH C-55/18 · BAG 1 ABR 22/21 · MiLoG · GoBD)
              </div>
              <p>
                Systematische Zeiterfassung nach <strong>§ 3 ArbSchG</strong>, <strong>ArbZG</strong> (konfigurierbare
                Auswertungszeitzone &amp; Pausenregeln), <strong>§ 17 MiLoG</strong>, <strong>HGB § 257 / GoBD</strong>{' '}
                (SHA-256 Hash-Chain &amp; Storno statt Löschen) sowie <strong>DSGVO</strong> auf Ihrem eigenen Docker-Server.
              </p>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
