# System-Checkliste & Abdeckungsmatrix (Wave 5)

Vollständige Nachweisführung über Backend, Frontend-UI, Live-Hilfe (`/hilfe`), Video-Abdeckung (`/videos/*.webm`) und automatisierte Qualitäts-Gates.

| Bereich | Modul / Funktion | Backend-API & Tests | Frontend-UI & Fix-Stand | Hilfe & Kurs (`/hilfe`) | Video-Guide | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Zeiterfassung (Schicht A)** | Kommen / Pause / Gehen, Vortag-Warnung, Stern-Schnellwahl | `zeiterfassung_secure`, `auto_pause` (`pytest`) | Exklusive Modus-Trennung, Berlin-UTC Pause-Resolve Fix (`InboxPage.tsx`) | Stufe 1 + Modul-Guide | `01`, `02` | ✅ |
| **Aufträge & Leistungen (Schicht B)** | 4-Quadranten (`ist_produktiv × ist_bezahlt`), interne Gemeinkosten | `leistungen.py`, `buchung_service.py` (`test_compute_kategorie_all_four_quadrants`, inheritance test) | `LeistungenPanel.tsx` Checkboxen & Badges, `AuftragBuchungPanel.tsx` Vererbung & Chips | Stufe 1/2 + Tooltip | `02`, `10` | ✅ |
| **Kolonne & Multikolonne** | Team-Sammelstempeln, individuelle Abwahl, Fahrer-/Führersync | `teams.py`, `kolonne_stempeln.py` (`pytest`) | `TeamsPage.tsx`, `KolonnenStempelPanel.tsx`, `AuftragBuchungPanel.tsx` | Stufe 1 + Kolonnen-Guide | `03`, `05` | ✅ |
| **Mitarbeiter-Stammdaten** | PNr., Kürzel, Abteilung/Stammabt., Qualifikation, Start-Zeitmodell, private Kontakte (nur Admin/Lohn), Ausscheiden + Wiedereintritt | `mitarbeiter.py` (`/voraussetzungen`, `/{id}/historie`, closed zeitmodell, `token_version++`) | `MitarbeiterPage.tsx` (Voraussetzungs-Banner, Karten/Tabelle, Spaltenwahl, Detail-Drawer) | Stufe 1 (Reihenfolge) + Stufe 2 | `04`, `06` | ✅ |
| **Flexible Merkmale** | Custom-Attribute für Mitarbeiter & Aufträge (`text/boolean/select`), Filter, Sichtbarkeit, DSGVO-Cleanup | `merkmale.py`, `gdpr_deletion.py` (`pytest` Unit + Scope + GDPR) | `MerkmalePage.tsx` (`/merkmale`), `MitarbeiterPage.tsx`, `AuftraegePage.tsx` + `AuftragMerkmaleBox.tsx` | Stufe 2 + Anleitung | `06` | ✅ |
| **Granulare Berechtigungen** | 12 Einzelrechte je Mitarbeiter, Rollen-Invarianten (`admin`, `pruefer_readonly`) | `core/berechtigungen.py`, `auftraege.py`, `analytics_service.py` | `MitarbeiterDetailDrawer.tsx` Tab 4 (Pro/Contra Datenschutz + 12 Schalter) | Stufe 2 + FAQ | `07` | ✅ |
| **Urlaubskonten & Abwesenheits-Matrix (Skalierung #124)** | O(1)-Batch-Stand (`konten_staende_batch`), Suche (`q`), Paging (`limit`/`offset`, `X-Total-Count`), vollständige Scope-Kollisionen | `urlaubskonten.py`, `urlaubskonto_service.py`, `urlaubskonto_matrix_service.py` (`test_urlaubskonto_batch_scaling.py`) | `UrlaubskontoPage.tsx`, `AbwesenheitsMatrix.tsx`, `ListenPagingLeiste.tsx` (Default 20/Seite, 20/50/100, Scroll-Container `460px` / `62vh`) | Stufe 1/2 | — | ✅ |
| **Konten-Ledger (+/-)** | Überstunden & Urlaub (`auszahlung`, `korrektur`, `uebertrag`, `verfall`, GoBD-Storno), `CLOSED_GOBD` 409-Lock | `arbeitszeitkonto.py`, `urlaubskonten.py` / `urlaubskonten_bewegungen.py`, `urlaubskonto_service.py` (`test_urlaubskonten_ledger_rbac.py`) | `MitarbeiterDetailDrawer.tsx` Tab 3 + `UrlaubskontoPage.tsx` (`UrlaubBewegungenSection`) | Stufe 2 | `07` | ✅ |
| **Zeitmodelle & D2-Simulator** | Woche/Monat/Jahr/Saison/Gleitzeit, Arbeitstage, Zuweisungs-Befristung (`PATCH`), 10-Phasen-Regelsimulator | `zeitmodelle.py`, `zeitmodell_service.py` (`jahr` Arbeitstage, `gleitzeit <=0`) | `ZeitmodellForm.tsx` (Gleitzeit Sollstunden + Arbeitstage), `ZuweisungenCard.tsx` (Befristen), `ZeitmodellePage.tsx` (`isAdmin` Guard) | Stufe 1 + Modul-Guide | `08` | ✅ |
| **SOLL-Planer & Zweitmonitor** | Drag-Serien, Konflikt-Vorschau, lokales Datum (`isoHeute` fix), eigenständiger Monitor `/planer/monitor` | `planungstafel.py`, `monitor.py` | `PlanerPage.tsx`, `EinsatzDialog.tsx` (Error-Display bei Konflikt), `App.tsx` (`/planer/monitor` ohne Login-Gate) | Modul-Guide + Monitor-Guide | `09` | ✅ |
| **SOLL-Planer: Assistent (Planer 2.0, Slice 2)** | Woche kopieren (Vorschau → Übernehmen; jeder Einsatz serverseitig geprüft gegen Urlaub/Krankheit `genehmigt`/`angezeigt`, Feiertag, Doppelbelegung, Maschine, 11 h Ruhezeit, Wegezeit, Bedienpflicht; Übersprungene mit Grund, AuditLog `woche_kopiert`), 1-Klick-Ersatz-Assistent im Konfliktbanner, Badges Bedienpflicht/Wegezeit/Horizont (Icon + Symbol + Text, nie nur Farbe) | `planungstafel_assistent.py` (`POST /planungstafel/woche-kopieren`, `GET /planungstafel/ersatzvorschlag`, `GET /planungstafel/hinweise`), `planungstafel_klon.py`, `planungstafel_ersatz.py`, `planungstafel_hinweise.py`, `planungstafel_bedienpflicht.py`, `planungstafel_gruende.py` — Wiederverwendung: `planung_konflikt.bediener_pruefen` (MS-9), `planungstafel_zuweisung.pruefe_konflikte` (`test_planungstafel_klon.py`, `test_planungstafel_klon_gruende.py`, `test_planungstafel_ersatz.py`, `test_planungstafel_hinweise.py`, `test_planungstafel_assistent_router.py`, `test_planungstafel_assistent_regeln.py`) | `WochenKlonenDialog.tsx`, `KonfliktBanner.tsx`, `ErsatzAssistent.tsx`, `TafelBadge.tsx` + `hinweise.ts` (Tafel-Chip, Monatsband, Auftragsplaner, Legende), `planungstafelAssistentService.ts` (`hinweise.test.ts`, `TafelBadge.test.tsx`, `WochenKlonenDialog.test.tsx`, `ErsatzAssistent.test.tsx`; e2e `planer2-slice2.spec.ts`) | Modul-Guide „SOLL-Ressourcenplaner (Planungstafel)“ + Leitfaden „Ersatzplanung“ / „Woche kopieren“ | — | ✅ |
| **Schichtplan & Außendienst Pro** | 4-Gruppen-Zyklus-Defaults, TzBfG §12 / ArbZG §5/§6, Regiebericht inkl. Read-Only Guard | `schichtplan.py`, `aussendienst.py`, `audit*.py` | `SchichtplanPage.tsx` (`iso` Fix), `StammdatenSektion.tsx`, `RegieberichtPage.tsx` (`pruefer_readonly` Guard) | Modul-Guides | `09` | ✅ |
| **Bauakte, Auswertung & Lohn** | Upload-Ordner-Fix, Analytics-Team-Scopes, Sachbearbeiter Lohn in Monatsabschluss/Audit, DATEV LODAS/LuG | `bauakte.py`, `analytics*.py`, `monatsabschluesse.py`, `lohn_export.py` | `AuftragAktePage.tsx`, `AnalyticsPage.tsx`, `MonatsabschlussPage.tsx` (`canWriteLohn`) | Modul-Guides + Export-Guide | `05`, `10` | ✅ |
| **Kiosk, SGB VII & GoBD Audit** | Terminal PIN/Badge + Mandanten-ID Hinweis, Unfallmeldung, Hash-Chain Verifikation | `kiosk.py`, `arbeitsunfaelle.py`, `audit.py` | `KioskPage.tsx` (DE Typ-Labels), `KioskVerwaltungPage.tsx`, `AuditPage.tsx` | Modul-Guides | `11` | ✅ |
| **REST-API (`X-API-Key`)** | SHA-256 gehashte Token, Scopes (`read`, `read_write`, `admin`), Pull & Push & Bidirektional | `integrations.py`, `core/auth.py` (`test_x_api_key_*`) | `IntegrationenPage.tsx` Tab 3 (`ApiKeysTabPanel.tsx` + Einmal-Reveal + curl) | Stufe 2 + FAQ + REST-Handbuch | `12` | ✅ |
| **Zeitzone, Drift & Outbox (Wave 6)** | Konfigurierbare ArbZG-Zeitzone (`Europe/Berlin`/pro Auftrag), Clock-Drift Warn/Block, IndexedDB Quota-Guard | `settings_arbzg.py`, `schichtpaarung.py`, `drift_policy.py` (`pytest`) | `ArbzgDriftSettingsCard.tsx`, `QuotaRecoveryBanner.tsx` | Hilfe + Admin-Guides | — | ✅ |
| **Audit-Forensik (Wave 11)** | Zeitstempel-korrelierte Zeitachse: Stempel, Stornos, Korrekturen, 4-Augen, Sätze, Zeitmodelle, Stammdaten, Konten, Abschlüsse. Deterministische Anomalie-Marker (Icon+Shape+Text, niemals nur Farbe): NACH_FESTSCHREIBUNG, RUECKWIRKEND, SPAET_ERFASST, DRIFT_SPITZE, NACHTSTEMPEL, EIGENENTSCHEID, HAEUFUNG_STORNO, HAEUFUNG_KORREKTUREN. RBAC: admin / pruefer_readonly. | `audit_forensik.py`, `forensik_service.py`, `forensik_regeln.py`, `forensik_stempel.py`, `forensik_aenderungen.py`, `forensik_historie.py`, `forensik_helfer.py` (`pytest` Unit + Integration) | `AuditPage.tsx` + `ForensikTimeline.tsx` (Timeline mit Filter, Vorselektion in SQL, Budget-Management) | Modul-Guide + Tooltip + FAQ | — | ✅ |
| **Wunschbericht-Builder (Wave 11)** | Typisierter, sicherer Builder: frei kombinierbare Spalten, Filter, Gruppierungen, Zeiträume (max. 366 Tage) über whitelisted Spec. 0 Roh-SQL, 100 % SQLAlchemy-Whitelist + Tenant-Isolation. Export CSV/XLSX/PDF mit GoBD-Hinweiskopf. RBAC: admin / pruefer_readonly. | `analytics_wunschbericht.py`, `wunschbericht_service.py`, `wunschbericht_filter.py`, `wunschbericht_spalten.py`, `wunschbericht_export.py` (`pytest` Unit + Integration) | `AnalyticsPage.tsx` + `WunschberichtBuilder.tsx` (Spalten-Picker, Filter-Builder, Gruppierung, Live-Preview, Export) | Modul-Guide + Tooltip + FAQ | — | ✅ |
| **Mitarbeiterfoto, 4 Optik-Varianten & DACH-Compliance (Wave 7)** | Optionales EXIF-freies WebP-Profilfoto (Art. 6 DSGVO + Art. 17 Löschung), 4 UI-Stilvarianten (`werkbank_klar` bis `kontrast_barrierefrei`), Benchmark & Mobile-Wrapper Analyse | `mitarbeiter_foto_service.py`, `mitarbeiter.py` (`/foto`), `branding_service.py` (`ui_variant`), `kiosk.py` (`test_mitarbeiter_foto.py`, `test_tenant_branding.py`) | `EmployeeAvatar.tsx`, `MitarbeiterPage.tsx`, `MitarbeiterDetailDrawer.tsx`, `KioskTerminal.tsx`, `DesignBrandingCard.tsx`, `DemoLandingGuide.tsx` | Stufe 2 + FAQ + Landingpage + Benchmark-Doku | `13` | ✅ |
| **5. Optik-Variante Brushed Graphite (Wave 9, Opt-in-Prototyp)** | Schaltbares Studio-Design im bestehenden Design-Umschalter: Graphit-Grund, feine Haarlinien, Satin-Flächen, Chrom-Lichtkante, Terrakotta/Cyan-Status — Standarddesign unverändert | `UiVariant.BRUSHED_GRAPHITE`, `branding_service.py` (`UI_VARIANTS`), Migration `c8d9e0f1a2b3` (CHECK), `e2e_smoke.py` Head (`test_tenant_branding.py`, `test_ui_variant_guard.py`) | `theme/brushedGraphite.ts` + `.css`, `presets.ts` (`isDarkBase`), `UiVariantSelector.tsx`, `DesignBrandingCard.tsx`, `DemoLandingGuide.tsx` (`brushedGraphite.test.tsx`) | Stufe 2 (Design & Kunden-Branding) + `DESIGN.md` | — (Schulungsvideos bewusst unverändert) | ✅ Prototyp |
| **Hell/Dunkel-Konsistenz (Wave 10A)** | Ohne gespeicherte Wahl folgt die Oberfläche dem Betriebssystem (`prefers-color-scheme`), ein Klick überschreibt; einheitlicher Schalter „Hell / Dunkel" (Icon, `aria-pressed`, 44 px, ≥ 4,5:1) in allen Kopfzeilen und in der API-Sandbox; statische Token-Blöcke = Default-Preset; nur das 3D-Canvas im VR-Cockpit ist eine dunkle, beschriftete Bühne mit den Dunkel-Tokens des Mandanten-Presets | — (rein Frontend; `pytest` unverändert grün) | `theme/context.ts`, `theme/domTheme.ts`, `index.html` (Pre-Paint inkl. `theme-color`), `ThemeModeToggle.tsx`, `PublicHeader.tsx`, `BrandMark.tsx`, `index.css`, `VrStage.tsx`, `VrQuickPortals.tsx`, `RechtsKompassSection.tsx`, `legalCompassContent.ts`, `MfaSetupFlow.tsx`, `VideoGuidesSection.tsx`, `HinweisBell.tsx`, `landing/LandingPillars.tsx`, `api-showcase/static/*` (`theme.css`, `controls.css`, `theme.js`, `--surface-hover`) (`lightDarkMode.test.tsx`, `themeParity.test.tsx`, `wave10aVisualGuards.test.tsx`) | Tooltip am Schalter + FAQ „optische Design-Varianten" + `DESIGN.md` | — | ✅ |
| **BMF-Reisepauschalen & Prüfung vor Auswertung/Export (Wave 10B)** | Registry der Verpflegungs- und Übernachtungspauschalen mit Stichtagsversionierung (Inland, EU- und Drittländer, Länder mit Städten; je Stand `gueltig_ab`, `stand_datum`, `quelle_hinweis`, Prüfsumme), Jahres-Bestätigung je Tabellenstand durch den Admin, automatische Prüfung im Leistungsnachweis (der Auswertung mit den Ländersätzen) und vor jedem seiner Exporte mit dem Wortlaut „Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr“ | `routers/vma.py` (`GET /vma/aktualitaet`, `POST /vma/sync`, `POST /vma/aktualitaet/bestaetigen`), `routers/aussendienst.py` (`GET /vma-pauschalen`), `services/bmf_registry.py`, `bmf_bewertung.py`, `bmf_sync.py`, `tabellen_export.py`, `gobd_verfahrensdoku_service.py`, Migration `d9e0f1a2b3c4` (`test_bmf_registry.py`, `test_bmf_zeitraum.py`, `test_bmf_sync.py`, `test_bmf_schreiben.py`, `test_vma_router.py`, `test_tabellen_export.py`, `test_bmf_migration_parity.py`; Integration `test_bmf_registry.py`) | `settings/BmfPauschalenCard.tsx` (Jahres-Ampel, Bestätigen, JSON-Import, Abruf), `analytics/LeistungsnachweisPanel.tsx` (Status-Banner, Ländersätze mit Suche, Warnung vor dem Export), `services/bmfService.ts` (`bmfService.test.ts`, `bmfFormat.test.ts`, `bmfComponents.test.tsx`, `bmfVorExport.test.ts`) | Tooltip „BMF-Reisepauschalen“ + Modul-Guide + FAQ | — (Video `16` noch nicht produziert) | ✅ |

## Wave 10A — Vereinheitlichter Hell/Dunkel-Modus

**Rangfolge** — `readStoredColorMode()`, die Pre-Paint-Skripte der App (`frontend/index.html`) und der API-Sandbox (`api-showcase/static/index.html`) sowie `getStoredColorMode()` in `api-showcase/static/theme.js` werten gleich aus:

1. Der gespeicherte Wert `timestamps_color_mode` (`light` | `dark`) gewinnt.
2. Ohne Wert — auch bei gesperrtem Speicher — folgt die Oberfläche `prefers-color-scheme`.
3. Ohne `matchMedia` (oder ohne `window`) gilt `light`.

Beide Pre-Paint-Skripte setzen `data-theme`, bevor React bzw. `app.js` laufen, und stellen `meta[name="theme-color"]` gleich mit um (Dunkel `#14161A`, Hell Akzent `#C2410C`); die Browser-Leiste zeigt beim Laden nicht die falsche Farbe.

Der Schalter „Hell / Dunkel" steht in jeder Kopfzeile (Landingpage, Login, Admin-Login, Rechtskompass, Demo-Videos, Hauptnavigation, API-Sandbox) und speichert die Wahl unter demselben Schlüssel; die API-Sandbox liest ihn ohne Build-Step. `aria-pressed` meldet den Dunkelmodus, der `aria-label` bleibt beim Umschalten gleich. Unter 640 px zeigen Login, Admin-Login, Rechtskompass und Demo-Videos die Worte weiter (`PublicHeader` mit `showLabelOnMobile`); Landingpage, Hauptnavigation und API-Sandbox sind auf dem Handy voll und zeigen nur das Icon.

| Gate | Nachweis |
| :--- | :--- |
| Rangfolge, Pre-Paint, Schalter, Kopfzeilen, keine rohen Paletten-Klassen auf den öffentlichen Routen | `frontend/src/theme/__tests__/lightDarkMode.test.tsx` |
| Statische Blöcke = Laufzeit-Tokens, Sandbox = Preset + Hover, Scrim, Dunkel-Tokens der Bühne folgen dem Mandanten-Preset | `frontend/src/theme/__tests__/themeParity.test.tsx` |
| Schrittleiste und Normalschreibung der Sandbox, Video-Startfläche, asymmetrisches Landing-Raster, gemeinsame linke Kante der Landingpage, ein Erscheinungsbild von Sandbox, App-Header und Schalter | `frontend/src/theme/__tests__/wave10aVisualGuards.test.tsx` |
| Build | `npm run build` endet mit `check-css: OK` |
| Visuell | `frontend/visual-proof/wave10a-*.png` (29 Aufnahmen): sechs Routen je Hell und Dunkel, 1440×900 und 390×844; VR-Bühne zusätzlich als eigener Ausschnitt, ein gestartetes Video |

**Aufbau** — `theme/domTheme.ts` löst die `--zr-*`-Variablen eines Farbschemas auf (`buildThemeVariables`) und schreibt sie auf `<html>` (`applyTenantThemeToDom`); `presets.ts` bleibt Farbmathematik und Presets. Die VR-Bühne ist `components/cockpit/VrStage.tsx`, die 2D-Schnellportale `VrQuickPortals.tsx`.

**Nacharbeit aus dem unabhängigen Review** — drei Befunde, behoben und mit Tests abgesichert: (1) Der Hover der sekundären Sandbox-Buttons war seit der Token-Umstellung wirkungslos → eigener Token `--surface-hover`. (2) Der statische Dunkel-Block überschrieb in der VR-Bühne das Preset und die Akzentfarbe des Mandanten → die Bühne trägt die Dunkel-Tokens inline. (3) `theme-color` wurde erst nach dem React-Mount umgestellt → das Pre-Paint setzt ihn gleich mit. Zusätzlich fällt ein gesperrter Speicher nun auf das Betriebssystem statt pauschal auf Hell.

**Beim Prüfen der Aufnahmen nachgezogen** — Hinweiskasten, Status-Badges und Icons des Rechtskompasses sowie der 2FA-Flow auf dem Login nutzten rohe `amber`/`emerald`/`rose`/`red`-Klassen; sie behielten im Dunkelmodus ihren hellen Grund bzw. ihre Licht-Farbe. Jetzt Signal-Tokens (`success`/`warning`/`danger`), die in beiden Modi ≥ 4,5:1 halten.

**Nebenbefund behoben** — `/demo-videos` leitete schon im ersten Render auf `/login` weiter, bevor die Demo-Status-Abfrage geantwortet hatte: Neuladen oder ein Lesezeichen warf Nutzer im Demo-Modus auf den Login. Die Seite wartet jetzt die Auflösung ab (`resolved` aus `useDemoModeState`); Nachweis `frontend/src/components/__tests__/demoUxAndTimezoneGuard.test.tsx`.

**Video-Anleitungen** — Die Karten zeigten einen ungeladenen, schwarzen Spieler, und der Hinweis „Video wird bereitgestellt" war unerreichbar: Ein fehlgeschlagenes `<source>`-Element feuert den Fehler nie an `<video>`. Bis zum Klick steht jetzt eine getheme Startfläche, der Player wird erst dann gemountet, `src` liegt direkt am Video. Die Anzahl im Titel zählt aus den Daten (15, nicht die festgeschriebene 13).

**Unabhängige Kritik — zwei Runden, je ein Desktop- und ein Mobil-Blick auf den Aufnahmen**

- Runde 1: Mobil bestanden. Desktop lehnte mit drei Vetos ab (Großschreibung der Sandbox-Labels, drei gleiche Kästen im Schnellstart, vier gleiche Kästen auf der Landingpage). Behoben: Normalschreibung, eine gemeinsame Schrittleiste, asymmetrisches Raster 7/5 und 5/7.
- Runde 2: Desktop bestanden. Mobil lehnte mit zwei Vetos ab. (1) „Dunkle Schrift auf Orange bei Primärbuttons" — durch Messung im Build widerlegt: Auf Landing, Login, Rechtskompass und Sandbox liegt kein Text und kein Bedienelement unter 4,5:1, am Handy und am Desktop, in beiden Modi; die Buttons tragen weiße Schrift auf `#C2410C` (5,2:1). (2) „Die API-Sandbox wirkt wie eine Fremd-Site" — beim eigenen Hinsehen bestätigt und behoben: derselbe Schrift-Stack wie die App, dieselbe „TS"-Kachel statt „API", Nav am Handy in drei Spalten statt mit umgebrochenem letzten Punkt, DSGVO-Hinweis als eingezogener Kasten statt Vollbreite-Streifen, Karten mit Seitenabstand, Buttons ohne Unterstrich, Radien 6 px (Bedienelemente) und 8 px (Karten).
- Beide Kritiker sahen am Schalter nur fett gedruckten Text: Das aktive Wort trägt jetzt zusätzlich eine Kante (wie ein Tab), in der App und in der Sandbox.
- Aus den Notizen übernommen: Der AR-Button graut wie der VR-Button auf 70 % ab statt auf 50 % (6,4:1 bzw. 7,5:1, gleiche Behandlung); der Haupt-Header zeigt die „TS"-Kachel der öffentlichen Seiten statt einer Uhr; Filter-Chips auf Demo-Videos und Rechtskompass sind 40 px hoch.
- Beim erneuten Sichten der 29 Aufnahmen bestätigt: Hero und Fußstreifen der Landingpage begannen am Desktop 16 px weiter links als Marke und Abschnittstitel — das Seitenpolster lag am randvollen Abschnitt statt am zentrierten Container. Jetzt hat jedes Band dieselbe linke Kante. Das Suchfeld des Rechtskompass füllt am Handy die Zeile statt bei 256 px zu enden.

**Nicht bestätigt** — Die Kontrast-Schätzungen der Kritiker aus den PNGs (Weiß auf Orange ≈ 3,2:1, gedämpfter Text ≈ 3,4:1) traf die Messung nicht; die „gepunktete Outline" am Sprachwähler des Cockpits ist dessen solider Rahmen, derselbe wie am Schalter.

**Bewusst nicht enthalten (Folgeaufträge)**

- Wechselt das Betriebssystem sein Farbschema während einer laufenden Sitzung, folgt die Oberfläche erst nach dem Neuladen.
- Die Stufen `text-*-700` und `bg-*-100` der Signalfarben sind im Tailwind-Setup nicht definiert (vorbestehend); die wenigen Stellen, die sie nutzen, erhalten dort keine Farbe.
- `App.tsx` (545 Zeilen) und `MerkmalePage.tsx` (617) liegen über der 500-Zeilen-Grenze (vorbestehend); das Aufteilen ist nicht Teil dieses Pakets. `LandingPage.tsx` ist durch das Auslagern der Module bei 441, `VrAdminCockpitPage.tsx` bei 496, das Sandbox-Stylesheet in `theme.css` (Tokens), `controls.css` (Bedienelemente) und `styles.css` (Seite) geteilt.
- Textlinks unter 40 px Höhe (Karten-Buttons der Landingpage, „Passwort vergessen?", „Zurück zum Verwaltungs-Cockpit", Nav-Links der Sandbox): mindestens 24 px nach WCAG 2.2, aber unter dem 40 px der Schaltfläche.
- Die Glocke und „Abmelden" im Haupt-Header sind auf dem Handy nur Icons (mit `aria-label`, die Glocke nennt die Zahl der offenen Hinweise zusätzlich im `title`); der Sprachwähler ist dieselbe eingrenzende Schaltfläche wie der Theme-Schalter, darum wirkt der Header dort voller als auf den öffentlichen Seiten.
- Abgeblendete Buttons sind von der Kontrast-Anforderung ausgenommen. „DSGVO Sofort löschen" in der Sandbox liegt ohne aktive Sitzung bei 2,4:1 (Hell) und 3,2:1 (Dunkel).
- Die Schrift Barlow wird nicht als Webfont ausgeliefert (vorbestehend): App und Sandbox nutzen denselben Stack `Barlow → Segoe UI → system-ui`; ohne lokale Installation fällt beides auf die Systemschrift zurück. Proof-Screenshots hängen damit von den lokal installierten Schriften ab: Die #124-Proofs vom 2026-12-18 zeigen die Fallback-Schrift `Segoe UI` (ohne Barlow ist der Seitenkopf auf Desktop eine Zeile höher, auf Mobil bricht das Jahresfeld in die zweite Zeile).
- `MonitorPage` (Wandanzeige) behält ihr festes dunkles Farbschema, und der Toaster in `App.tsx` hat eine festgeschriebene Grundfarbe — beides außerhalb dieses Pakets.
- Das Sichtfeld der 3D-Kamera ist auf Querformat ausgelegt (vorbestehend): Im Hochformat bleibt die obere Hälfte der Bühne leer und die rechten Wände sind beschnitten. Die Rahmung der Bühne ist davon nicht betroffen.

## Wave 10B — Ergänzungen zu den BMF-Reisepauschalen

**Endpunkte** (`/api/v1`, mandantenbezogen)

| Endpunkt | Wer | Zweck |
| :--- | :--- | :--- |
| `GET /vma/aktualitaet?von_datum&bis_datum` | jede Rolle | Zustand des Zeitraums (schlimmster Tag) samt `warnung`, `hinweis`, wirksamem Stand, Abschnitten je Stichtag; ohne Zeitraum: heute (Berliner Zeit); Zeitspanne wie bei den Auswertungen höchstens 366 Tage, sonst 422 |
| `GET /aussendienst/vma-pauschalen?bezugsdatum` | jede Rolle | Ländersätze des wirksamen Standes, alle Tabellenstände, Bestätigungen, `quelle_konfiguriert` |
| `POST /vma/sync` `{quelle: "url"}` | Admin | Abruf der am Server konfigurierten Quelle (`BMF_PAUSCHALEN_QUELLE_URL`, nur über `https://`, in den Compose-Dateien an den Backend-Container durchgereicht); 409, wenn keine hinterlegt ist. Die Abruf-URL ist Server-Konfiguration und wird nicht am Tabellenstand gespeichert |
| `POST /vma/sync` `{quelle: "dokument", dokument}` | Admin | JSON-Dokument als Tabellenstand (Upsert über die Kennung); 422 mit Grund, ohne dass etwas verändert wird |
| `POST /vma/aktualitaet/bestaetigen` `{jahr, kennung}` | Admin | Bestätigung genau dieses Standes für das Jahr; 404 bei unbekannter Kennung, 409 wenn der Stand im Jahr nicht wirkt |

Jeder Schreibaufruf steht mit Audit-Eintrag in derselben Transaktion.

**Import-Dokument (JSON)**

```json
{
  "kennung": "bmf-2027-reform",
  "gueltig_ab": "2027-01-01",
  "stand_datum": "2026-11-28",
  "quelle_hinweis": "BMF-Schreiben vom 28.11.2026",
  "quelle_url": "https://www.bundesfinanzministerium.de/",
  "pauschalen": [
    { "code": "AT", "land": "Österreich", "vma_24h_eur": "50.00", "vma_8h_eur": "33.00", "uebernachtung_eur": "117.00" },
    { "code": "CH-BERN", "land": "Schweiz", "stadt": "Bern", "vma_24h_eur": "82.00", "vma_8h_eur": "55.00", "uebernachtung_eur": "195.00" }
  ]
}
```

Unbekannte Felder lehnt der Server ab. Fehlt die Inland-Zeile (`DE`), ergänzt er sie. Die Kennung folgt dem Muster Kleinbuchstaben, Ziffern und Bindestrich, der Ländercode `XX` oder `XX-Teil` (z. B. `CH-BERN`). Kennungen ab `bmf-standard-` sind den mitgelieferten Ständen vorbehalten: ein Import darunter würde den Standard verdrängen und seine Bestätigung entwerten. Der mitgelieferte Standard umfasst 20 Sätze: Inland, Österreich, Schweiz (Übriges, Bern, Genf), Frankreich (Übriges, Paris), Italien (Übriges, Rom, Mailand), Niederlande, Belgien, Luxemburg, Dänemark, Polen, Tschechien, Spanien, Großbritannien (Übriges, London) und USA.

**Geltungsbereich der Prüfung**

- Der Hinweis gehört zu jedem Bericht, der die Ländersätze zeigt oder daraus rechnet: Leistungsnachweis (JSON und CSV/XLSX/PDF) sowie GoBD-Verfahrensdokumentation.
- Arbeitsnachweis und Fehlzeitenstatistik enthalten keine Pauschalen und tragen daher weder Prüfung noch Fußnote. Der VMA-Vorschlag des Außendienstes rechnet mit den dort fixierten Inlandssätzen nach R 9.11 (siehe Folgeaufträge).

**Verhalten ohne Netz oder Quelle**

- Ist die Registry nicht lesbar, gilt der mitgelieferte Standard, und der Hinweis lautet „Registry nicht lesbar“ (in Auswertung, Export, Fußnote und GoBD-Verfahrensdokumentation).
- Ohne konfigurierte Quelle bleibt der JSON-Import; der Knopf „Aus Quelle laden“ ist in den Einstellungen dann außer Kraft.
- Der Hinweis blockiert nie: Auswertung und Export laufen immer, die Fußnote des Exports nennt denselben Stand.
- Ein unter gleicher Kennung neu geladener Stand ersetzt den vorhandenen. Eine frühere Bestätigung dafür gilt nur weiter, wenn die Beträge unverändert sind (Prüfsummenvergleich); bei anderen Beträgen entfällt sie.
- Der Hinweis und die Fußnote des Exports nennen jeden unbestätigten Stand des Zeitraums, auch wenn im selben Jahr zwei gelten (z. B. ein Nachtrag ab 1. Juli).

**Bewusst nicht enthalten (Folgeaufträge)**

- Die Ländersätze fließen nicht in die Buchung: An der Buchung bleiben die dort fixierten Sätze nach R 9.11; die Tabelle dient Auskunft, Leistungsnachweis und Fußnote. Folgeauftrag: Versionsstempel (`land` + `bmf_version_kennung`) an der Buchung.
- Schulungsvideo `16` zu den BMF-Reisepauschalen ist noch nicht produziert; die Hilfe deckt das Modul bisher über Tooltip, Modul-Guide und FAQ ab.

## Urlaubskonto & Abwesenheits-Matrix — Skalierung und Grenzen (#124)

- **Query-Budget (O(1) Batch):** `GET /api/v1/urlaubskonten` (`get_konten`) und `GET /api/v1/urlaubskonten/matrix` (`lade_abwesenheits_matrix`) berechnen alle Urlaubsstände über `konten_staende_batch` (eigene Datei `urlaubskonto_batch_service.py`; die Rechenregeln liegen in `urlaubskonto_engine`) in konstanter Query-Anzahl (Kalender, Feiertage, Betriebsferien, Mitarbeiter-Zeitmodelle, genehmigte Urlaubsanträge und `SUM/GROUP BY` auf `konto_bewegungen` im Batch) statt je Mitarbeiter einzeln (`konto_stand`).
- **API-Suche, Paging & Abwärtskompatibilität:**
  - `GET /api/v1/urlaubskonten?jahr=YYYY` (Rolle Admin) unterstützt optional `q` (Suche nach Mitarbeitername oder Personalnummer, `max_length=120`, ILIKE-escaped), `limit` (`1..500`) und `offset` (`>= 0`). Die Antwort bleibt `List[KontoMitStandResponse]`; die Gesamtanzahl passender Konten steht im CORS-exponierten Header `X-Total-Count`. Jede Zeile führt `konto.mitarbeiter_aktiv` (`Mitarbeiter.is_active` aus demselben JOIN, `null` ohne Stammsatz) für den Ehemaligen-Hinweis (#125).
  - `GET /api/v1/urlaubskonten/matrix` unterstützt neben `MAX_MATRIX_TAGE = 62` und `kolonne_id` optional `q` (`max_length=120`), `limit` (`1..500`) und `offset` (`>= 0`) und ergänzt `total_zeilen`, `limit` sowie `offset`. Team-/Vertreter-Kollisionen (`kollisionen`) werden immer über alle Mitarbeiter im Rollen-Scope berechnet, nicht nur über die aktuelle Seite.
- **UI-Grenzen (Desktop & Mobil):** `AbwesenheitsMatrix` und die Admin-Kontentabelle (`KontenTabelle` in der `UrlaubskontenAdminSection`) auf `/urlaubskonto` nutzen `ListenSuche` (250 ms Debounce) + `ListenPagingLeiste` (Standard `20` Zeilen/Seite, umschaltbar auf `20 / 50 / 100`, Steuer-Elemente mindestens 40 px hoch auf Desktop und 44 px auf Mobil) sowie begrenzte Scroll-Container (`ResizableMaximizeCanvas defaultHeight={560}` bzw. `max-h-[55vh]` auf Mobil sowie `max-h-[460px]` mit sticky Tabellenkopf für die Admin-Tabelle), damit die Kontoverwaltung ohne langes Scrollen erreichbar bleibt. Anlage und Bearbeitung (#123) laden die Liste nach dem Speichern vom Server neu; die Seite bricht dabei die Bearbeitung ab, sobald Suchbegriff oder Seite wechseln.
- **Grenzen der Sichtung:** Die Höhe der Seite auf Mobil hängt am #123-Formular (gemessen 4573 px bei 311 Konten, Grenze des Skalierungs-Tests 4800 px). Ein Paging-Ausfall zeigt sich dort nicht in der Seitenhöhe, weil die Tabelle bei 460 px scrollt, sondern am DOM-Knoten-Limit (`< 3000`) desselben Tests.
