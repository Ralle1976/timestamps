# Architekturentscheidung: Native Mobile-App (Flutter / Capacitor) vs. Offline-PWA für TimeStamps

Stand: 2026-12-14 · Antwort auf die Bewertung: *„Flutter-App / Wrapper für Google Play & Apple App Store vs. reine Web-App / PWA — Vor- und Nachteile, GPS-Rechte, lokale Datenbank-Sicherheit und iOS- vs. Android-Verteilung“.*

---

## 1. Kurz-Fazit (3D-Bewertung)

Ein nativer App-Wrapper bietet **echten technischen Mehrwert bei GPS-Berechtigungen, sicherem Keystore-Token-Schutz und verschlüsselter Offline-Warteschlange (SQLite + SQLCipher statt `localStorage`)** — birgt aber ein hohes **Apple-App-Store-Ablehnungsrisiko (Guideline 4.2)**, wenn er nur eine 1:1-WebView ohne eigenständige native Gerätefunktionen ist.

**Empfohlene Strategie:**
1. Die bestehende **Offline-PWA behalten** (null Store-Gebühren, sofortiger Docker-Self-Host-Einstieg).
2. Für den Store-Gang (insbesondere Handwerk/Außendienst mit GPS & Kiosk-Scanner) **keinen nackten WebView-Wrapper**, sondern eine schlanke **hybride Shell (Capacitor um das React-Bundle *oder* fokussierte Flutter-Companion-App über unsere bestehende `/api/v1` REST-API)** mit klaren nativen Mehrwerten bauen.

---

## 2. Vor- und Nachteile im Direktvergleich

| Kriterium | Aktuelle Offline-PWA (React + IndexedDB) | Flutter / Capacitor WebView-Wrapper | Reine native Flutter Companion-App |
| :--- | :--- | :--- | :--- |
| **Apple App Store (Guideline 4.2 „Minimum Functionality“)** | Entfällt (Browser-Installation *Zum Home-Bildschirm*) | **Hohes Ablehnungsrisiko**, sofern nur Webseite im Frame geladen wird | **Sehr gute Chance**, da echte native Screens & Hardware-APIs |
| **Entwicklungs- & Wartungsaufwand** | **1 Codebase** (sofort aktuell bei jedem Docker-Deploy) | **Mittel:** 1 UI-Codebase + Native Plugins + Store-Builds/Signaturen | **Hoch:** Zweite komplette UI in Dart neben React-Web-App |
| **GPS-Berechtigung & Zuverlässigkeit** | Abhängig vom Mobile-Browser (iOS Safari fragt teils öfter nach, kein Hintergrund-Status) | **Deutlich besser:** Sauberer OS-Dialog („Bei Nutzung erlauben“), direkter Link in App-Einstellungen, stabileres GPS | **Optimal:** Native FusedLocation (Android) / CoreLocation (iOS) + optionale Baustellen-Ankunftserinnerung |
| **Lokaler Datenspeicher vs. Manipulation** | `localStorage` / IndexedDB (im Browser leichter löschbar/einsehbar) | Container-App mit **SQLite (SQLCipher)** + **iOS Keychain / Android Keystore** über Bridge | Container-App mit nativer **SQLite (SQLCipher)** + **Keychain/Keystore** + optionalem App-Lock |
| **Server-Auswahl für Self-Hoster** | Automatisch durch eigene Domain | Erfordert **Mandanten-/Server-URL-Einrichtung** (QR-Code oder manuelle Eingabe beim Erststart) | Wie links (QR-Onboarding ideal) |

---

## 3. Sicherheits-Realitätscheck: Was schützt die App-Datenbank wirklich — und was nicht?

### Was im nativen App-Container wirklich sicherer wird
1. **Keine angreifbaren Browser-Speicher (`localStorage`):** Refresh-/Access-Tokens und Kiosk-/Geräte-Geheimnisse wandern in den hardwaregeschützten **Android Keystore** bzw. die **iOS Keychain** — andere Apps und der Browser haben darauf keinen Zugriff.
2. **Verschlüsselte Offline-Outbox (`SQLCipher`):** Offline gestempelte Zeiten inklusive GPS/Notizen überleben Browser-Cache-Löschungen zuverlässig und liegen AES-verschlüsselt in einer eigenen App-SQLite-Datei statt unverschlüsselt in IndexedDB.
3. **Device Attestation (Optional Stufe 2):** Über **Apple App Attest** / **Google Play Integrity API** kann das Backend prüfen, ob ein Stempel-Request tatsächlich von unserer signierten Store-App stammt statt von einem selbstgeschriebenen `curl`-Skript.

### Wo ehrliche Grenzen bleiben (Wichtig!)
- **Systemzeit bleibt am Gerät manipulierbar:** Auch in einer nativen App kann ein Nutzer ohne Root die Systemuhr umstellen. Die einzig verlässliche Abwehr bleibt unsere bereits gebaute **serverseitige Zeitnahme + Wave-6 Clock-Drift-Policy** (`clock_drift_warn_sec` / `clock_drift_block_sec`).
- **Root/Jailbreak:** Gegen manipulierte Endgeräte hilft kein rein lokaler Client-Code vollständig — nur Serverseitige Plausibilitäts-, Audit-Chain- und Attestation-Prüfungen.
- **Arbeitsrecht & GPS (DSGVO / BetrVG § 87 Abs. 1 Nr. 6):** Hintergrund-Dauertracking ist in Deutschland im Regelfall **unzulässig**! GPS gehört rechtssicher nur **punktuell beim Stempeln** (Kommen/Gehen mit Consent) — genau dafür genügt OS-Foreground-GPS („Bei Nutzung der App erlauben“) völlig.

---

## 4. Android vs. Apple iOS: Realität der Verteilung

| Plattform | Veröffentlichung & Optionen | Kosten & Hürden | Empfehlung für TimeStamps |
| :--- | :--- | :--- | :--- |
| **Android (Google Play)** | **1)** Google Play Store (regulär)<br>**2)** Signierte `.apk` direkt über eigene Webseite / MDM (ohne Play Store möglich) | $25 einmalig; bei privaten Developer-Accounts Pflicht zu 12/20 Closed-Testern vor Release (bei Firmenkonto mit D-U-N-S nicht). | Firmen-Account registrieren; signierte `.apk` zusätzlich als **Enterprise/Direct-Download** für geschlossene Firmenhandys bereitstellen. |
| **Apple iOS (App Store)** | **Kein freies Sideloading** im Firmeneinsatz.<br>**1)** Öffentlicher App Store *(oder „Nicht gelistet“ via Link)*<br>**2)** **Apple Business Manager (ABM)** als *Custom App* exklusiv für Firmenkunden-MDMs. | $99/Jahr Apple Developer Program; strenges manuelles App-Review (Guideline 4.2 gegen reine WebViews). | Store-App **nur mit echten nativen Mehrwerten** einreichen (Keychain/FaceID-Unlock, nativer QR/Badge-Scanner, native GPS-Prüfung, Push-Erinnerungen, verschlüsselte Offline-SQLite-Queue). |

---

## 5. Konkrete Empfehlung: Capacitor vs. Flutter (Was passt besser zu diesem Stack?)

- **Option A — Capacitor-Shell um `frontend/` *(Empfehlung für schnellen Store-Einstieg)*:**
  - Nutzt unsere fertige React/Tailwind-Oberfläche inklusive aller **4 optischen Varianten** und **Offline-Tests** ohne Neuschreiben einer zweiten UI.
  - Native Plugins ergänzen gezielt: `@capacitor-community/sqlite` (SQLCipher), `capacitor-secure-storage-plugin` (Keychain/Keystore), `@capacitor/geolocation` (OS-Permission + Settings-Jump), `@capacitor/camera` / MLKit (QR-Badge & Baustellenfoto), Biometric Auth.
  - **Self-Hosted-URL-Onboarding:** Erste App-Ansicht fragt Server-Domain ab (oder scannt Setup-QR aus der Web-App → merkt sich den Server sicher im Keystore).
- **Option B — Flutter Companion App *(Empfehlung nur falls gezielt schlanke Feld-/Kiosk-App gewünscht)*:**
  - Sinnvoll, wenn Baustellen-Mitarbeiter *ausschließlich* eine extrem schnelle Stempel-, Fotodoku- und Kiosk-App bekommen sollen, während Admin/Auswertung im Browser bleiben.
  - Vorteil: Sehr starke Native-UI-Anmutung -> besteht Apple Guideline 4.2 mühelos.
  - Nachteil: Doppelte Pflege von Logik, Übersetzungen und UI neben React.

**Nächster sinnvoller Ausbauschritt (sobald Store-Accounts vorliegen):**
1. Option A (Capacitor-Projekt `mobile-shell/` mit QR-Server-Pairing + nativem Keystore/Geolocation/SQLCipher) als eigenes Build-Target ansetzen — kein Bruch an Web-App oder Docker-Betrieb!
