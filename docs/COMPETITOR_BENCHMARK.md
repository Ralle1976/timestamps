# Wettbewerbs-Benchmark — Zeiterfassung / Handwerker-Software (DACH)

> **Erhebungsdatum:** 2026-12-09 · **Methode:** Abruf der öffentlichen Preis- und
> Funktionsseiten der genannten Anbieter, Auswertung der Tarif-/Feature-Tabellen.
> **Preise:** Netto pro Monat, sofern nicht anders vermerkt. Zeitpunktbezogen —
> Preis- und Funktionsänderungen sind jederzeit möglich und vor einer
> Kaufentscheidung erneut zu prüfen.
>
> **Nicht verifizierbar:** Die Preis- und Funktionsseiten von **Personio** waren
> zum Erhebungszeitpunkt automatisiert nicht abrufbar (HTTP 429, Rate-Limit des
> Anbieters). Für Personio fließt daher ausschließlich die **öffentlich
> einsehbare API-Dokumentation** (`developer.personio.de`) in dieses Dokument
> ein — die Tarifstruktur ist hier **bewusst nicht** ausgewiesen. Alle
> Personio-Aussagen sind entsprechend als „nur API-Seite verifiziert" markiert.

---

## 1. Kurzfassung — was der Markt heute als „selbstverständlich" setzt

Sechs Beobachtungen, die für die Positionierung von TimeStamps entscheidend sind:

1. **Zwei-Säulen-Trennung ist Marktstandard.** Clockodo trennt explizit
   „Arbeitszeit" (Kommen/Gehen/Pausen/Urlaub) von „Projektzeit" (Kunden,
   Projekte, Leistungen, Abrechnung) als **eigene Produktlinien mit eigenen
   Preisen**. 123erfasst trennt in **Module** (Personal, Planung, Projekte,
   Geräte, Kalkulation, Qualität), die einzeln lizenziert werden. Plancraft und
   Hero bündeln, trennen aber **Büro-Lizenz** und **Mobile/App-Lizenz**.
   → TimeStamps braucht genau diese Trennung als Lizenz- und Architekturprinzip
   (siehe `ENTERPRISE_BLUEPRINT.md`, Baustein A + C).

2. **Die Lizenzgrenze verläuft entlang „Büro vs. Baustelle", nicht entlang
   „Admin vs. Mitarbeiter".** Plancraft: „Büro Nutzer" 39,90–49,90 € vs.
   „Mobile Nutzer" 15,92–19,90 €. Hero: „Standard-Lizenz" 55,20–69 € vs.
   „App-Lizenz" 17,60–22 €. Craftnote: „Büro" 29,90 € vs. „Baustelle" 14,90 €.
   → Das ist exakt die geforderte **Verwaltungs-Lizenz vs. Stempel-Lizenz** —
   sie ist am Markt erprobt und preislich etabliert.

3. **Zeiterfassung ist überall das billigste Modul, die Planung das teuerste.**
   123erfasst: Personal (Zeiterfassung) 7,00–12,00 €/User, Planung 50,00–60,00 €
   pro Modul. Plancraft: „Zeiterfassung" im günstigsten Plan enthalten,
   „Plantafel" als kostenpflichtiges Add-on (31,92–49,90 €). Craftnote: „Zeit"
   als Zusatzmodul 49,90 €, „Plantafel" im Büro-Paket.
   → Wer Säule B (Ressourcen-/Phasenplanung) als eigenes Lizenzmodell führt,
   kann den Einstiegspreis für Säule A niedrig halten.

4. **API-Zugang ist ein bezahltes Feature — und wird zunehmend als
   KI-Schnittstelle vermarktet.** Plancraft verkauft „MCP + API Connect" als
   Add-on für 19,90 €/Monat. Hero liefert „API-Zugang" erst ab dem
   mittleren Plan (im Einstiegsplan „Nicht enthalten"). Clockodo staffelt
   Webhooks (1 Webhook mit 3 Eventtypen im günstigsten Tarif → unbegrenzt im
   teureren) und bietet zusätzlich einen MCP-Server.
   → Eine offene, versionierte API ist ein **verkaufsfähiges Differenzierungs-
   merkmal**, kein Hygienefaktor. TimeStamps kann hier mit einer
   provider-unabhängigen Lohn-Pull-API punkten, die keiner DATEV-Bindung
   unterliegt.

5. **Handwerks-Module sind ohne Material, Fahrzeit und Abnahme wertlos.**
   123erfasst nennt im Modul „Projekte" explizit **Material**, **Leistungen**,
   **Tagelohn**, **Nachunternehmer**; Plancraft bewirbt **Zeiterfassung mit
   GPS** samt **GPS-Projektvorschlag**, **Berichte & Rapporte**, **Aufmaß**;
   Craftnote führt **Rapport**, **Baudokumentation**, **Fahrzeug-Tracking** mit
   automatischem Fahrtenbuch. Clockodo nennt „Pauschalen für
   Material/Fahrtkosten/etc." und „Digitale Unterschrift".
   → Die geforderte Verzahnung von Außendienst/Regiebericht/GPS-Consent mit
   Artikeln, Fahrzeit und digitaler Kundenabnahme ist **kein Nice-to-have**,
   sondern Eintrittskarte in den Handwerksmarkt.

6. **Team-Chat ist im Handwerkssegment Standard, nicht optional.**
   Craftnote („Chat", „projektbezogene Chats"), Plancraft („Chat —
   Kommunikation zwischen Baustelle und Büro"), 123erfasst („Baustellenchats").
   → Der optionale Team-Chat inkl. Datei-/PDF-Versand ist marktkonform; die
   **DLP-Regeln, der Offline-Nano-Moderator und die Admin-Zugriffssperre**
   sind es nicht — das ist echtes Differenzierungspotenzial.

---

## 2. Anbieter im Detail

### 2.1 Clockodo — der reine Zeiterfassungs-Spezialist

**Positionierung:** „Welcher Tarif passt zu Ihrem Team?" — zwei Produktlinien,
jeweils zwei Tarife. Sehr transparent, sehr klar auf Arbeitszeit- und
Projektzeit-Erfassung fokussiert. Branchen: Agenturen, IT-Dienstleister,
Beratungen, Kanzleien, Steuerberater, Architekten & Ingenieure. **Kein
Handwerks-Fokus** (keine Material-/Rapport-/Baustellen-Funktionen).

**Produktlinien und Preise (Stand 2026-12-09):**

| Linie | Tarif | Preis/User/Monat (jährl.) | Preis (monatl.) | Kern |
|---|---|---|---|---|
| Arbeitszeit | Basic | 3,80 € | 4,00 € | Kommen, Gehen, Pausen, Urlaub, Stundenkonten |
| Arbeitszeit | Basic Plus | 5,70 € | 6,00 € | + SSO, priorisierter Service, erweitertes SLA, automatische Backups |
| Projektzeit | Pro | 9,50 € | 10,00 € | + Projektzeiterfassung, Projektcontrolling, Rechnungspositionen an Lexware Office/sevdesk/easybill |
| Projektzeit | Pro Plus | 11,40 € | 12,00 € | + SSO, priorisierter Service, erweitertes SLA, Budget-Warnungen |

Zusätzlich: **Free-Tarif** für Solo-Selbstständige (1 Nutzer, 0 €), mit
bewussten Einschränkungen (u. a. keine Bearbeitungssperre, keine Abwesenheiten,
keine Team-Funktionen, PDF/CSV mit Anbieter-Logo). Ab 20 Nutzern
Individualangebot. 14 Tage kostenloser Test, keine Kreditkarte, keine
automatische Verlängerung.

**Feature-Matrix (aus der öffentlichen Tarifvergleichstabelle):**

| Feature-Gruppe | Einzelne Features |
|---|---|
| Zeiterfassung | Stoppuhr + manuell, Bearbeiten von Zeiteinträgen, **Bearbeitungssperre für Zeiteinträge**, Terminalanbindung |
| Arbeitszeit | Arbeitszeitvorschriften, Pausenabzug, Sollstunden, Stundenkonten, Überstundenverwaltung, **Anbindung Lohnbuchhaltungstools** |
| Abwesenheiten | Urlaubskontingente, **Feiertage**, **Genehmigungsprozess**, Urlaubskalender |
| KI (optional) | Zeiteinträge per Sprache erfassen, Beschreibungen verbessern, Rechnungstexte erstellen |
| Projektzeiten | Kunden/Projekte/Leistungen, Beschreibungstexte, Budgets, Budget-Warnungen, Intervallbudgets, Stundensätze, **Pauschalen für Material/Fahrtkosten**, Auswertung, Anbindung Rechnungstools |
| Team | **Rollenbasierte Zugriffsrechte**, Teamstruktur |
| Weiteres | Berichte als PDF/CSV, **Digitale Unterschrift**, Im-/Export, **eigene Datensicherung (manuell / automatisch)**, **offene API-Schnittstelle**, **Webhooks (1 Webhook/3 Eventtypen → unbegrenzt)**, **MCP-Server**, Mobile Apps mit Offline-Funktion, Zeitzonen/Landeswährung, SSO, priorisierter Service, erweitertes SLA |

**Was TimeStamps daraus lernen muss:**

- **Bearbeitungssperre für Zeiteinträge** ist ein benanntes, verkauftes
  Feature. Der geforderte 1-Klick-Schalter „Original-Stempelungen (Roh) ↔
  Nach Bearbeitung" ist die *bessere* Antwort darauf: nicht nur sperren,
  sondern Roh- und Bearbeitungsstand nebeneinander sichtbar machen.
- **Feiertage + Genehmigungsprozess + rollenbasierte Rechte** sind im
  Basistarif — nicht im Premium. Das ist die Preisschwelle, unter der
  TimeStamps nicht anbieten darf, wenn es als „reine Zeiterfassung" antritt.
- **Eigene Datensicherung** und **offene API** sind explizit gelistet. Ein
  Self-Hosting-Angebot mit `pg_dump`/PITR/restic und 1-Befehl-Restore ist
  gegenüber „automatische Backups" (ohne Kontrolle) ein starkes Argument.
- **Webhooks werden nach Eventtypen abgerechnet.** Eine großzügige,
  HMAC-signierte Webhook-Policy ist ein Differenzierungsmerkmal.
- **Kein Schichtplan, kein Jahresarbeitszeitkonto, keine 2-/3-/4-Schichtmodelle,
  keine Abteilungen, keine Ressourcenplanung** in der Feature-Tabelle.
  → Genau hier liegt die Lücke, die TimeStamps mit Säule B und der
  Schichtmodell-Verzahnung besetzen kann.

---

### 2.2 123erfasst — modularer Bau-Standard

**Positionierung:** „Bezahle nur das, was du brauchst." **Modulare
Einzellizenzierung** mit Free-Stufe je Modul. Zielgruppe: Bauunternehmen und
Handwerk. Sehr breite Funktionsabdeckung (Baudokumentation, Bautagebuch,
Baustellenchats, Gerätewartung, Telematik, Arbeitsschutz, Kalkulation).

**Modulpreise (Stand 2026-12-09, monatlich/jährlich, je Modul):**

| Modul | Free | Standard (jährl./monatl.) | Pro (jährl./monatl.) |
|---|---|---|---|
| **Projekte** (Baudoku) | bis 3 User kostenlos: Bautagebuch, Fotodoku, Notizen, Wetter, **offene API** | 10,00 / 12,00 € — + Nachunternehmer, Leistungen, **Material**, **Tagelohn**, Kontakte, Rollen & Rechte, Exporte & Importe, Integrationen | 15,00 / 18,00 € — + Formulare, Dokumente |
| **Kalkulation** | 1 User: einfache Angebote/Rechnungen | 50,00 / 56,00 € — + Kostenelemente, Aufträge, Nachträge, Materiallisten, **GAEB**, Rollen & Rechte | 75,00 / 85,00 € — + Abschlagsrechnungen, KI-Kalkulationskontrolle, E-Mail-Versand |
| **Planung** (Disposition) | 1 User: Projekt-, Geräte-, Personalplanung | 50,00 / 60,00 € — + Teamplanung, Filter, Rollen & Rechte, Integrationen | — |
| **Personal** (Zeiterfassung) | bis 10 User: Zeiterfassung, Abwesenheiten | 7,00 / 8,40 € — + Anträge, **Skills**, Rollen & Rechte, Exporte & Importe | 12,00 / 14,40 € — + Formulare, Dokumente, **Zulagen**, Monatskalender, **Zeitkonten**, **Baulohn** |
| **Geräte** | bis 3 User, unbegrenzt Geräte: Gerätezeiten, -bewegungen, Wartung | 10,00 / 12,00 € | 15,00 / 18,00 € |
| **Qualität** (Mängel/Tickets) | 1 User: Ticketerfassung, Beobachter, Bearbeiter, Pläne & Verortung, Nachunternehmer | 30,00 / 36,00 € | 50,00 / 60,00 € |
| Add-on **Standort** | — | 25,00 / 30,00 € pro 50 Geräte/Monat — Hersteller- und Ortungsportale, Kartenübersicht, Geoposition | — |
| Add-on **Betriebsdaten** | — | 12,00 / 14,90 € pro Gerät/Monat | — |

**Wichtige Lizenzregeln (aus den FAQ):**
- Beim Wechsel von Free auf Standard müssen **alle** User des Moduls bezahlt
  werden.
- **Lizenzen sind nicht zwischen Usern wechselbar.**
- Ein Unternehmen kann in der Free-Variante **maximal 10 Mitarbeitende**
  abbilden.
- Keine 14-Tage-Testversion mehr — Free ist der Test.

**Was TimeStamps daraus lernen muss:**

- **Die Free-Stufe ist ein Wachstumsmodell, kein Test.** Für TimeStamps ist das
  eine Option: eine kostenlose Stufe für Kleinbetriebe (z. B. bis 10 MA, nur
  Säule A) als Akquisitionskanal — aber nur, wenn die Lizenzgrenze technisch
  hart ist.
- **Modulare Lizenzen, die nicht zwischen Usern wechselbar sind** — genau die
  geforderte **strikte Lizenz- & Konten-Trennung**. Bei 123erfasst ist das
  eine bewusste, kommunizierte Einschränkung.
- **Material, Tagelohn, Zulagen, Zeitkonten und Baulohn** sind die
  Handwerks-spezifischen Ausbaustufen der Zeiterfassung. Das ist die
  Zielrichtung für die Verzahnung von Zeitmodellen/Schichtplan/Jahreskonto.
- **Personalplanung ist ein eigenes Modul** — bestätigt Säule B als eigenständig
  lizenzierbare Einheit.
- **Geräte/Telematik mit Geoposition** ist ein ganzes Geschäftsfeld. Für
  TimeStamps ist Maschinen-Einsatzplanung in Säule B der Einstieg — GPS von
  Geräten ist eine spätere Ausbaustufe, kein V1-Scope.

---

### 2.3 Plancraft — Handwerk mit KI- und API-Add-on

**Positionierung:** Handwerkersoftware mit klarer **Büro/Mobil-Lizenzgrenze**,
drei Plänen und einem **kostenpflichtigen „MCP + API Connect"-Add-on**.

**Preise (Stand 2026-12-09, 2-Jahres-Abo / 1-Jahres-Abo / Monats-Abo):**

| Plan | 2 Jahre | 1 Jahr | Monat | Enthalten |
|---|---|---|---|---|
| **Business** | 47,92 € | 59,90 € | 74,90 € | Aufmaß, Berichte & Rapporte, **Zeiterfassung**, Stammdaten, Abschlagsrechnung, Telefonsupport |
| **Pro** (beliebtester) | 87,92 € | 109,90 € | 139,90 € | + kumulative Abschläge, **GAEB**, **DATANORM**, Nachkalkulation, Eingangsrechnungen (bis 50 Scans/Monat) |
| **Premium** | 159,92 € | 199,90 € | 249,90 € | + persönliche Ansprechpartner, Einrichtungstermin, unbegrenzte Scans |

**Add-ons und Lizenzen (jeweils 2-Jahres-Preis):**

| Position | Preis |
|---|---|
| **Plantafel** | 31,92 € / 39,90 € / 49,90 € (Business → Premium, in Premium inklusive) |
| **MCP + API Connect** | **19,90 €** — in allen Plänen gleich |
| Büro-Nutzer (inkl. mobilem Nutzer) | 39,92 € / 49,90 € (2 J. / 1 J.) |
| **Mobiler Nutzer** | **15,92 € / 19,90 €** |
| Inklusive Büro-Nutzer | 1 (Business) / 2 (Pro) / 3 (Premium) |

**Beworbene Kernfunktionen:** Bürosoftware mit KI-Empfang, Auftragsdokumente
(Angebote, Auftragsbestätigungen, Lieferscheine, Rechnungen), Stammdaten,
Plantafel, Projektmappe, Eingangsrechnungen, Nachkalkulation, E-Rechnung;
Handwerker-App mit mobilem Aufmaß, **Zeiterfassung mit GPS** inkl.
**GPS-Projektvorschlag**, **Chat** (Baustelle ↔ Büro), Baudokumentation.
Cloud-Software, Mac/iOS und Windows.

**Was TimeStamps daraus lernen muss:**

- **„MCP + API Connect" als bezahltes Add-on für 19,90 €** — der Markt bewertet
  eine offene, KI-fähige API als eigenständiges Produkt. Für TimeStamps ist das
  die Bestätigung, dass die Enterprise-API (Baustein D) monetarisierbar ist.
- **„Zeiterfassung mit GPS" + „GPS-Projektvorschlag"** — GPS ist bei Plancraft
  ein Produktivitätsfeature (Projektvorschlag), nicht nur Datenschutzthema.
  Die geforderte Verknüpfung von GPS-/Fahrzeit-Protokoll mit Außendienst und
  Regiebericht ist damit marktkonform.
- **Mobiler Nutzer ≈ 40 % des Büro-Nutzers** — diese Preisrelation ist ein
  guter Anker für die eigene Stempel-Lizenz.
- **Plantafel ist ein Add-on, nicht Teil des Grundplans** — bestätigt die
  Trennung Säule A / Säule B.

---

### 2.4 Craftnote — Handwerk mit starker App-Trennung

**Positionierung:** „Statte das Büro mit vollumfänglicher Software aus …
währenddessen profitieren Deine Mitarbeiter auf der Baustelle von einer App."
Sehr explizite **Büro/Baustelle-Dichotomie**. Gewerke-Fokus: SHK, Hoch-/Tief-/
Trockenbau, Elektriker, Maler, Metallbauer, Schreiner, Fliesenleger,
Dachdecker, Zimmerer, GaLaBau.

**Preise (Stand 2026-12-09, jährliche Abrechnung, exkl. MwSt., pro Nutzer/Monat):**

| Paket | Preis | Zielgruppe |
|---|---|---|
| **Büro Plus** | 49,90 € (Aktionspreis, statt 69,90 €) | Angebote/Rechnungen, projektbezogene Kommunikation, Aufgaben |
| **Büro** | 29,90 € | „Herzstück Deines Betriebs" — mindestens eine Lizenz nötig |
| **Baustelle** | 14,90 € | Mobile App: projektbezogene Chats, Aufgabenlisten, digitale Stechuhr, Foto-/Formulardoku |

**Zusatzmodule:**

| Modul | Preis | Inhalt |
|---|---|---|
| **Zeit** | 49,90 € | Urlaubsanträge mit Freigabe per Klick, Krankmeldungen und Abwesenheiten in der Plantafel, **Überstunden automatisch erfasst (auch bei Teilzeit)**, Resturlaub und **Stundenkonto** je Mitarbeiter einsehbar, Arbeitszeiterfassung fürs Team **auch ohne Projekt** |
| **Fahrzeug** | 24,90 € | GPS-Tracker für Firmenwagen, Live-Karte, **automatisch geführtes Fahrtenbuch**, steuerkonform |

**Weitere beworbene Funktionen:** Bautagebuch, Baudokumentation, Zeiterfassung,
Chat, Rapport (standardisierte Berichte + individuelle Formulare), Plantafel,
Fahrzeug-Tracking, Schnittstellen, **GoBD-konforme Rechnungen mit
DATEV-Export**, Großhändler-Artikel per **IDS-Connect oder DATANORM** direkt
im Angebot, Anzahlungs-/Abschlags-/Schlussrechnungen mit automatischer
Verrechnung, unterschiedliche Steuersätze pro Rechnung, Dashboard für
Angebote/Rechnungen/offene Forderungen inkl. Mahnungen.

**Was TimeStamps daraus lernen muss:**

- **„Überstunden automatisch erfasst, auch bei Teilzeit"** ist ein beworbenes
  Verkaufsargument — das Arbeitszeitkonto ist Kundenwert, nicht
  Verwaltungsdetail.
- **„Arbeitszeiterfassung fürs Team auch ohne Projekt"** — bestätigt die
  Notwendigkeit, Säule A **vollständig ohne** Säule B betreiben zu können.
- **„Resturlaub und Stundenkonto für jeden einsehbar"** — Mitarbeiter-Transparenz
  ist ein Feature. Der geforderte, für Mitarbeiter sichtbare Änderungsnachweis
  passt genau in dieses Muster.
- **GoBD + DATEV-Export + IDS-Connect/DATANORM** — die Artikel-Anbindung an
  Großhändler ist ein eigenes Ökosystem. Für TimeStamps V1: Artikel/Material
  als Stammdaten mit `external_id`; DATANORM/IDS-Connect als spätere
  Adapter-Option, nicht als V1-Scope.
- **Fahrtenbuch steuerkonform** ist ein eigener Wert. Das geforderte
  GPS-/Fahrzeit-Protokoll im Außendienst ist der Einstieg in diese Domäne.

---

### 2.5 Hero Software — Handwerk mit KI- und Automations-Fokus

**Positionierung:** Drei Pläne, stark auf KI (Voice/Command/Report), Finance
(Wallet) und Automation (Copilot) ausgerichtet. Ebenfalls
**Standard-Lizenz vs. App-Lizenz** getrennt.

**Preise (Stand 2026-12-09, 2-Jahres-Abo mit 20 % Rabatt / regulär):**

| Plan | Basis (mtl., inkl. 1 Standard-Lizenz) | 2-Jahres-Preis | Zusätzliche Standard-Lizenz | Zusätzliche **App-Lizenz** |
|---|---|---|---|---|
| **HERO Select** | ab 69,00 € | ab 55,20 € | **nicht enthalten** | 22,00 € / 17,60 € |
| **HERO OS** (Empfehlung) | ab 119,00 € | ab 105,20 € | 69,00 € / 55,20 € | 22,00 € / 17,60 € |
| **HERO OS Plus** | ab 299,00 € | ab 285,20 € | 69,00 € / 55,20 € | 22,00 € / 17,60 € |

Laufzeit: 24 Monate Mindestlaufzeit bei den Rabattpreisen, danach Verlängerung
um 12 Monate zu den dann gültigen Jahrespreisen. HERO OS Plus erfordert
zusätzlich einen kostenpflichtigen Implementierungsservice.

**Funktionsvergleich (Auszug der öffentlichen Tabelle):**

| Feature | Select | OS | OS Plus |
|---|---|---|---|
| Web + mobil, Android & iOS App | ✓ | ✓ | ✓ |
| Digitale Kundenkartei, detaillierte Stammdaten | ✓ | ✓ | ✓ |
| Angebote & Rechnungen, digitaler Rechnungsversand, Mahnwesen | ✓ | ✓ | ✓ |
| **Digitale Personalplanung**, **exakte Zeiterfassung**, Abwesenheiten & Urlaub | ✓ | ✓ | ✓ |
| **Digitale Plantafel**, individuelle Projektpipeline, Branchen-Schnittstellen | ✓ | ✓ | ✓ |
| **API-Zugang** | ✗ | ✓ | ✓ |
| Lagerverwaltung | ✗ | ✓ | ✓ |
| HERO Voice (KI-Telefonassistent) | ✗ | 60 Min./Monat, danach 0,30 €/Min | 150 Min./Monat, danach 0,20 €/Min |
| HERO Command (KI-Betriebsassistent), HERO Report (KI-Baustellendoku) | ✗ | ✓ | ✓ |
| KI-Credits | ✗ | 1.000/Monat inkl., Mehrverbrauch 2,50 €/100 | 3.000/Monat inkl. |
| HERO Wallet (Zahlungen, Auto-Rechnungsabgleich, Ausgangsrechnungen) | ✗ | ✓ | ✓ |
| Eingangsrechnungen | ✗ | ✓ (Coming soon) | ✓ (Coming soon) |
| HERO Copilot (Automationen: Kunden-Boost, Projekt-Power, Team-Effizienz) | ✗ | ✗ | ✓ |

**Was TimeStamps daraus lernen muss:**

- **API-Zugang ist ein Plan-Gate** — Hero nutzt die API als Upsell. TimeStamps
  kann mit einer **offenen** API bewusst das Gegenteil behaupten: kein
  Feature-Gate, sondern offener Vertrag mit Scopes. Das ist die stärkere
  Position für ERP-Integrationen.
- **KI ist bei Hero ein Kosten- und Credits-Modell.** Der geforderte
  **optionale lokale Offline-Nano-Moderator im Serverkern** ist die Antwort
  darauf: keine Credits, kein Internet-Abfluss, keine Cloud-Abhängigkeit —
  ein echtes Gegenargument, das bei DSGVO-sensiblen Kunden zieht.
- **„Exakte Zeiterfassung" und „digitale Personalplanung" sind im Einstiegsplan**
  — TimeStamps darf diese Basis nicht hinter einem Premium-Plan verstecken.
- **Implementierungsservice als Pflicht beim Top-Plan** — zeigt, dass
  Enterprise-Rollenketten und komplexe Schichtmodelle ohne
  Einrichtungsunterstützung nicht verkäuflich sind. Ein geführtes Setup
  (Branchen-Preset + Rollenkette + Zeitmodell-Import) ist ein
  Produktbestandteil, keine Dienstleistung.

---

### 2.6 Personio — HR-Plattform (nur API-Seite verifiziert)

**Positionierung:** HR-Plattform für den Mittelstand, mit Zeiterfassung als
Teilmodul. **Preise und Funktionsumfang zum Erhebungszeitpunkt nicht abrufbar**
(HTTP 429 auf `personio.de/preise/` und `personio.com/pricing/`). Die
folgenden Aussagen stammen ausschließlich aus der öffentlichen
Entwicklerdokumentation und betreffen **die API-Architektur**, nicht das
Produktangebot.

**Verifizierte API-Eckdaten (Stand 2026-12-09):**

| Aspekt | Befund |
|---|---|
| **Versionierung** | Zwei parallele Hauptversionen: **v1.0** und **v2.0**, jeweils mit eigener Doku und eigenem Changelog |
| **Authentifizierung** | **OAuth 2.0 Client Credentials Grant** (`POST /v2/auth/token`), Token-Revoke (`POST /v2/auth/revoke`) |
| **Token-Lebensdauer** | Bearer-Token mit `papi-`-Präfix, **24 h stabil**, beliebig viele parallele Calls |
| **Rate-Limit Auth** | **150 Requests/Minute** (v2); bei Überschreitung 60 s lang nur 1 Request/Sekunde, danach Reset. v1 hatte 60 Requests/Minute — v2 ist ein explizites Upgrade |
| **Scopes** | Fein granular, z. B. `personio:persons:read`, `personio:persons:write`, `personio:webhooks:read`, `personio:webhooks:write` |
| **Identifikations-Header** | `X-Personio-Partner-ID` und `X-Personio-App-ID`, verbindlich im Format **UPPER_SNAKE_CASE**; ohne diese Header kann der Anbieter API-Probleme nicht debuggen |
| **Webhooks** | Eigene Management-API: Listen, Anlegen, Abrufen, Ändern, Löschen, **Delivery-Activity** (30 Tage), **Events** (30 Tage), **Redelivery** (bis 30 Tage rückwirkend), **Ping-Event**, **Test-Event mit eigenem Payload** |
| **Signatur-Rotation** | `POST /v2/webhooks/{id}/signing-secret` — erzeugt ein neues aktives Secret (oder übernimmt ein kundengeliefertes), das alte wandert in ein **7-tägiges „retiring grace window"**; das neue Secret wird **genau einmal** zurückgegeben |
| **Ressourcen** | Persons, Employments, Org Units (mit `type` = `department`/`team` und `leads`), Legal Entities, Absence Periods (+ Breakdowns, Absence Types), **Attendance Periods**, Projects, Project Members, Document Management, Recruiting/Applications |
| **Pagination** | Cursor-basiert (`limit` + `cursor`), Filter kombinierbar (AND) |
| **Fehlersemantik** | `422` bei Konflikten — z. B. schlägt das Löschen eines Projekts mit Attendances mit `422` fehl statt kaskadierend zu löschen |
| **Marktplatz** | Partnerprogramm, dokumentierte API-Policy und TOS; KI-Agenten-Index über `llms.txt`, jede Doku-Seite als `.md` abrufbar |

**Was TimeStamps daraus lernen muss — und wo es besser sein kann:**

- **Zwei parallele Hauptversionen sind teuer.** Personio pflegt v1 und v2
  gleichzeitig. TimeStamps sollte von Anfang an **eine** versionierte API mit
  `X-API-Version`-Header und klarer Deprecation-Policy bauen und v1 nicht
  jahrelang mitschleppen.
- **Webhook-Signatur-Rotation mit Grace-Window ist Best Practice** — genau das
  Muster, das für die HMAC-signierten Lohn-Webhooks gefordert ist. Übernahme
  empfohlen: neues Secret aktiv, altes Secret 7 Tage weiter gültig.
- **Redelivery + Delivery-Activity + Ping-Event** machen Webhooks
  produktionsreif. Ohne diese drei Funktionen ist ein Webhook-System nicht
  wartbar. Für TimeStamps ist das ein Pflichtumfang der Webhook-API.
- **Explizite `422` statt Kaskadenlöschung** ist die richtige Semantik für
  referenzielle Integrität. Für den ERP-Sync heißt das: Konflikte werden
  gemeldet, nicht still überschrieben.
- **Cursor-Pagination** statt Offset — bei jahrelangen Zeitdaten ein
  Performance- und Korrektheitsvorteil. Für die Mehrjahres-Auswertung
  (Baustein E) ist das relevant.
- **`llms.txt` + `.md`-Doku-Endpunkte** sind ein moderner, kostenloser
  Integrationsvorteil. Für TimeStamps empfohlen: OpenAPI 3.1 als
  Single Source of Truth, daraus automatisch ReDoc/Swagger **und** ein
  `llms.txt`-Index.
- **Rate-Limit mit definiertem Verhalten bei Überschreitung** (Drosselung statt
  Ablehnung) ist kundenfreundlicher als ein hartes `429` ohne
  Retry-After-Hinweis. Für die Pull-API ist ein großzügiges Kontingent
  wichtiger als ein niedriges.

---

## 3. Vergleichsmatrix — TimeStamps-Zielbild gegen den Markt

Legende: ● = vorhanden und beworben · ◐ = teilweise/vorhanden aber nicht
beworben oder eingeschränkt · ○ = nicht vorhanden · **–** = nicht erhoben
(Anbieter nicht auswertbar)

| Fähigkeit | Clockodo | 123erfasst | Plancraft | Craftnote | Hero | Personio | **TimeStamps-Ziel (V1)** |
|---|---|---|---|---|---|---|---|
| **Säule A — reine Zeiterfassung** | | | | | | | |
| Kommen/Gehen/Pausen | ● | ● | ● | ● | ● | – | ● |
| Arbeitszeitkonto / Überstunden | ● | ● (Zeitkonten) | ● | ● (auch Teilzeit) | ● | – | ● |
| Urlaub/Abwesenheiten mit Antrag | ● | ● | ● | ● | ● | – | ● |
| Feiertage (Bundesländer) | ● | ◐ | ◐ | ◐ | ◐ | – | ● (16 BL + AT/CH) |
| Genehmigungsprozess | ● | ● | ◐ | ● | ◐ | – | ● (mehrstufig) |
| Rollenbasierte Rechte | ● | ● | ● | ● | ● | – | ● |
| **Bearbeitungssperre / Rohdaten-Trennung** | ● (Sperre) | ○ | ○ | ○ | ○ | – | ● (**Roh ↔ bearbeitet + Protokoll**) |
| **2-/3-/4-Schichtmodelle** | ○ | ◐ | ○ | ◐ | ◐ | – | ● (Kern-V1) |
| **Jahresarbeitszeitkonto** | ○ | ◐ (Zeitkonten) | ○ | ◐ | ○ | – | ● (Kern-V1) |
| **Abteilungen (neben Kolonne)** | ◐ (Teamstruktur) | ◐ | ◐ | ◐ | ◐ | ● (Org Units) | ● |
| Lohn-Export DATEV | ● (Lohnbuchhaltungs-Tools) | ● (Baulohn) | ● | ● (GoBD/DATEV) | ◐ | – | ● **+ provider-unabhängig** |
| **Provider-unabhängige Lohn-Pull-API** | ○ | ○ | ○ | ○ | ○ | – | ● (**Differenzierer**) |
| **Säule B — Ressourcen-/Phasenplanung** | | | | | | | |
| Aufträge/Projekte | ● (Projektzeit) | ● | ● | ● | ● | ● (Projects) | ● |
| Projektphasen | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ● |
| Mitarbeiter-Einsatzplanung | ○ | ● (Planung) | ● (Plantafel) | ● (Plantafel) | ● (Plantafel) | ◐ (Shift Planning) | ● |
| Team-/Kolonnenplanung | ○ | ● | ● | ● | ● | ◐ | ● |
| **Maschinen-/Geräteeinsatzplanung** | ○ | ● (Geräte) | ◐ | ◐ | ◐ | ○ | ● |
| Kundenabnahme | ◐ (digitale Unterschrift) | ● (Bauübergabe) | ◐ (Rapporte) | ◐ (Rapport) | ◐ (Report) | ○ | ● (**mit Vor-Ort-Unterschrift**) |
| **Handwerk-Spezifika** | | | | | | | |
| Artikel/Material | ◐ (Pauschalen) | ● | ◐ (DATANORM) | ● (IDS/DATANORM) | ● (Lager) | ○ | ● |
| GPS-Zeiterfassung | ◐ | ● (Standort) | ● (GPS-Projektvorschlag) | ● (Fahrzeug) | ◐ | ○ | ● **+ Consent-Modell** |
| Fahrzeit / Fahrtenbuch | ◐ (Fahrtkosten) | ◐ | ◐ | ● (steuerkonform) | ◐ | ○ | ● (Fahrzeit-Protokoll) |
| Regiebericht/Rapport | ○ | ● | ● | ● | ● | ○ | ● |
| **Plattform** | | | | | | | |
| Team-Chat | ○ | ● (Baustellenchats) | ● | ● | ◐ | ○ | ● **+ DLP + Offline-Moderator** |
| Mobile App offline | ● | ● | ● | ● | ● | – | ● |
| Kiosk/Terminal | ● (Terminal) | ◐ | ◐ | ◐ | ◐ | – | ● |
| Offene API | ● | ● (Free!) | ● (Add-on 19,90 €) | ◐ | ◐ (ab OS) | ● | ● (**offen, versioniert**) |
| Webhooks | ● (gestaffelt) | ◐ | ◐ | ◐ | ◐ | ● (vorbildlich) | ● (**HMAC + Rotation**) |
| MCP-Server | ● | ○ | ● (Add-on) | ○ | ○ | ● (`llms.txt`) | ● (aus OpenAPI) |
| **Betrieb** | | | | | | | |
| Self-Hosting | ○ | ○ | ○ | ○ | ○ | ○ | ● (**Differenzierer**) |
| Eigene Datensicherung | ● (manuell/automatisch) | ◐ | ◐ | ◐ | ◐ | – | ● (**pg_dump + PITR + restic/age**) |
| **Lizenzmodell** | | | | | | | |
| Büro vs. Mobil getrennt | ○ (nur User) | ◐ (Module) | ● (39,90 vs. 15,92 €) | ● (29,90 vs. 14,90 €) | ● (69 vs. 22 €) | – | ● (**Verwaltung vs. Stempel**) |
| Modulweise lizenzierbar | ● (Arbeitszeit/Projektzeit) | ● | ◐ | ◐ | ◐ | – | ● (Säule A / B) |
| Kostenlose Einstiegsstufe | ● (1 User) | ● (bis 10 MA) | ○ (Test) | ○ (Test) | ○ (Test) | – | ○ (V1) / Option |

---

## 4. Differenzierungsstrategie für TimeStamps

Der Markt ist bei Basisfunktionen gesättigt. TimeStamps gewinnt nicht über
„auch Zeiterfassung", sondern über fünf Dinge, die **kein** untersuchter
Anbieter heute bietet:

| # | Differenzierer | Warum er zieht | Wo es im Blueprint steht |
|---|---|---|---|
| 1 | **Rohdaten ↔ bearbeitete Daten als 1-Klick-Schalter, sichtbar für Verwalter UND Mitarbeiter** | Der Markt kennt nur „Bearbeitungssperre". Kunden, die eine Betriebsprüfung fürchten, kaufen Nachvollziehbarkeit, nicht Sperren. | Baustein E |
| 2 | **Provider-unabhängige Lohn-Pull-API statt DATEV-Zwang** | Alle Handwerks-Anbieter binden an DATEV. Ein Kunde mit SAP, Sage, lexoffice oder eigener Lohnabrechnung ist heute gezwungen, einen DATEV-Umweg zu gehen. | Baustein D |
| 3 | **Self-Hosting mit `restore.sh` in einem Befehl, RPO ≤ 15 min / RTO ≤ 30 min, verschlüsselt** | Alle untersuchten Anbieter sind reine Cloud-Produkte. Für DSGVO-sensible Kunden (Gesundheit, öffentliche Hand, Konzern-Töchter) ist das ein Ausschlusskriterium — und für TimeStamps ein Türöffner. | Baustein F |
| 4 | **Optionaler lokaler Offline-Nano-Moderator für den Team-Chat, ohne Internet-Abfluss** | Hero und 123erfasst verkaufen KI als Cloud-Service mit Credits. Ein lokaler Moderator ohne Datenabfluss ist das Gegenmodell — und datenschutzrechtlich die einfachere Position. | Baustein B |
| 5 | **Harte Lizenz- und Kontentrennung: stempelnder Admin braucht einen verknüpften Stempel-Account mit eigener Lizenz** | Der Markt trennt „Büro-Lizenz" und „App-Lizenz" preislich, aber nicht kontotechnisch. Ein Admin, der stempelt, verschwimmt bei allen Anbietern die Rollengrenze. | Baustein C |

**Preispositionierung (Empfehlung, kein Beschluss):** Säule A (reine
Zeiterfassung, inkl. Schichtmodelle, Jahresarbeitszeitkonto, Freigabekette,
Lohn-Pull-API) als Einstiegsprodukt im Bereich **5–9 €/Stempel-Lizenz**;
Säule B (Ressourcen-, Phasen- und Auftragsplanung) als **30–50 €/Verwaltungs-
Modul** analog zur Plantafel-Preisspanne (Plancraft 31,92–49,90 €,
123erfasst Planung 50–60 €). Die Verwaltungs-Lizenz liegt bei
**35–70 €/Nutzer** (Plancraft Büro 39,92–49,90 €, Hero Standard 55,20–69 €).
Diese Zahlen sind **Marktanker, keine Festlegung** — die Preisfestsetzung ist
eine kaufmännische Entscheidung außerhalb dieses Dokuments.

---

## 5. Quellen und Einschränkungen

**Erhobene Primärquellen (Abruf 2026-12-09):**

| Anbieter | Abgerufene Seiten | Status |
|---|---|---|
| Clockodo | Preis-, Funktionsseite | HTTP 200, ausgewertet |
| 123erfasst | Preis-, Funktionsseite | HTTP 200, ausgewertet |
| Plancraft | Startseite, Preisseite | HTTP 200, ausgewertet |
| Craftnote | Preisseite | HTTP 200, ausgewertet |
| Hero Software | Preisseite | HTTP 200, ausgewertet |
| Personio | Preisseite (DE), Preisseite (intl.), Funktionsseite | **HTTP 429 — nicht auswertbar** |
| Personio | Entwicklerdokumentation, Doku-Index | HTTP 200, ausgewertet (nur API) |
| Clockodo | API-Dokumentationsseite | lieferte keine auswertbaren Inhalte (JS-gerenderte Seite) |

**Einschränkungen, die bei der Interpretation zu beachten sind:**

1. **Preise sind zeitpunktbezogen** (2026-12-09) und können sich jederzeit
   ändern. Aktionspreise (Craftnote „Büro Plus" 49,90 € statt 69,90 €) sind
   als solche gekennzeichnet.
2. **Marketing-Aussagen sind keine Funktionszusagen.** Formulierungen wie
   „Zeiterfassung" oder „Plantafel" sagen nichts über Tiefe, Datenmodell
   oder API-Fähigkeiten aus. Ein Funktionsvergleich auf Basis von
   Marketingseiten ist eine **Näherung**, kein technischer Benchmark.
3. **Personio ist nur API-seitig belegt.** Alle Aussagen zu Personio in
   diesem Dokument betreffen die öffentliche Entwicklerdokumentation. Der
   Produkt- und Tarifvergleich für Personio ist **offen** und bei Bedarf
   manuell zu ergänzen.
4. **Keine Kontaktdaten, keine personenbezogenen Daten** wurden in dieses
   Dokument übernommen — die Auswertung erfolgte ausschließlich über
   Produkt-, Preis- und API-Inhalte.
5. **Datenschutz-/Compliance-Aussagen** (GoBD, DSGVO, SGB VII) der Anbieter
   wurden nicht unabhängig geprüft und sind hier nur als deren eigene
   Bewerbung wiedergegeben.

---

## 6. Offene Rechercheaufträge

Für eine spätere Iteration dieses Benchmarks:

1. **Personio-Tarife und -Funktionsumfang** manuell erheben (automatisierter
   Abruf wird vom Anbieter gedrosselt).
2. **Tiefergehender Funktionsvergleich** durch Testkonten statt
   Marketingseiten — insbesondere für Schichtmodelle, Jahresarbeitszeitkonto
   und Abteilungsstrukturen, die in Marketingtexten kaum differenziert werden.
3. **API-Tiefe der Handwerks-Anbieter** (123erfasst, Plancraft, Craftnote)
   prüfen: Scopes, Versionierung, Webhooks, Idempotenz, Rate-Limits.
   Bisher ist nur die Personio-API öffentlich belastbar dokumentiert.
4. **Preis- und Lizenzmodell der Wettbewerber bei 100–500 Mitarbeitenden**
   erheben — die öffentlichen Listenpreise gelten für kleine Teams; die
   Zielgröße von TimeStamps liegt darüber.
5. **Verbleibende Anbieter** ergänzen, die im Zielsegment relevant sind
   (z. B. weitere Handwerks- und HR-Plattformen im DACH-Raum).
