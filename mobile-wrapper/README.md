# TimeStamps Mobile Wrapper (Capacitor — iOS & Android)

Produktionsstrukturierte **Capacitor-Mobile-Wrapper-Shell** rund um die TimeStamps-Web-App mit Live-Server-Update-Modus, Offline-Fallback-Screen, Biometrie-Sperrkonzept (FaceID / TouchID / Android BiometricPrompt), sicherer Token-Persistenz (iOS Keychain / Android Keystore), DSGVO-konformem Foreground-GPS-/Kamera-Zugriff sowie einer **nativen Error- & Crash-Logging-Bridge** (`POST /api/v1/client-errors`).

---

## 1. Architekturüberblick

| Komponente | Datei | Aufgabe |
|---|---|---|
| Capacitor-Konfiguration | `capacitor.config.ts` | Lädt die Server-URL ausschließlich aus `CAPACITOR_SERVER_URL` (keine hartcodierten Privat-Domains), setzt `errorPath: "offline.html"`, aktiviert `limitsNavigationsToAppBoundDomains` (iOS) und verbietet Mixed Content (Android). |
| Offline-Fallback & Shell | `www/index.html`, `www/offline.html` | Lokale WebView-Shell und Retry-Screen bei Netzwerkausfall. |
| Crash- & Error-Bridge | `src/crashReporter.ts` | Fängt `window.error`, `unhandledrejection` und native Bridge-Fehler ab, redigiert lokal alle Tokens/JWTs/Passwörter/E-Mails/Benutzerpfade, puffert Events offline und sendet Batches (`<= 20` Events) bei Reconnect an `POST /api/v1/client-errors`. |
| Native Bridge & Vault | `src/nativeBridge.ts` | Kapselt FaceID/TouchID (`BiometricAuth`), Keychain/Keystore (`SecureStoragePlugin`), Foreground-Only-GPS (`Geolocation`) und Kamera-Berechtigungen (`Camera`). |
| Bootstrap-Einstiegspunkt | `src/index.ts` | Initialisiert globale Error-Handler, Capacitor-Network-/Lifecycle-Listener und optionales Biometrie-Unlock beim App-Resume. |
| Backend-Ingest-Endpoint | `../backend/app/routers/client_errors.py` | Rate-limitierter (`30/minute`), schema-validierter Endpoint `POST /api/v1/client-errors` (`202 Accepted`) mit serverseitiger PII-Nachredaktion und `structlog`-Protokollierung. |

---

## 2. Live-Server-Updates vs. App-Store-Richtlinien (Apple 4.2 / 4.7) & MDM-Verteilung

### Live-Server-Modus (`server.url`)
Über `CAPACITOR_SERVER_URL` zeigt die native WebView auf den gehosteten TimeStamps-Server. Frontend-Updates (UI, Workflows, Bugfixes) werden damit **sofort ohne App-Store-Wartezeit** ausgerollt — solange sich native Binary-Berechtigungen oder Plugins nicht ändern.

### Apple App Store Review Guidelines 4.2 & 4.7
- **Guideline 4.2 (Minimum Functionality):** Ein reiner WebView ohne echten nativen Mehrwert wird im öffentlichen App Store abgelehnt. Dieser Wrapper liefert deshalb echte native Funktionen:
  - Biometrische Sitzungssperre (`FaceID` / `TouchID`) beim App-Resume
  - Hardware-gestützte Token-Persistenz im iOS Keychain / Android Keystore
  - Nativer Crash-/Error-Logger mit Offline-Queue
  - Native Kamera- und Foreground-GPS-Integration (z. B. Bautagebuch-Foto & Baustellen-Check-in)
- **Guideline 4.7 (HTML5 / Remote Code):** Die Ziel-Domain muss als eigene Unternehmens-App im `limitsNavigationsToAppBoundDomains`-Bereich (`WKAppBoundDomains` in `Info.plist`) deklariert sein.

### Empfohlene Verteilungswege für Betriebe (B2B)
1. **Apple Business Manager (ABM) + Custom Apps / MDM:** Zielgerichtete Verteilung über das firmeninterne MDM (Intune, Jamf, Mosyle) oder als *Unlisted App* — vermeidet öffentliche Store-Ablehnungen durch geschlossene B2B-Logins und ermöglicht automatische Konfigurationsprofile.
2. **Android Managed Google Play / Enterprise APK:** Signierte `.apk`/`.aab`-Auslieferung über Managed Google Play (EMM/MDM) oder geschützten internen Download-Link.

---

## 3. Einrichtung & Build (iOS & Android)

### Voraussetzungen
- Node.js >= 20, Xcode (für iOS auf macOS), Android Studio + JDK 17 (für Android)
- Konfigurierte Umgebungsvariablen (lokal setzen, **niemals** in Git committen):

```bash
export CAPACITOR_SERVER_URL="https://zeit.example.com"
export CAPACITOR_APP_ID="com.example.timestamps"
export CAPACITOR_APP_NAME="TimeStamps"
```

### Installation, Tests & Native Sync

```bash
cd mobile-wrapper
npm install
npm run type-check
npm run test:run
npm run build
npx cap add ios
npx cap add android
npx cap sync
```

### Plattform-spezifische Pflichtkonfiguration nach `cap add`
- **iOS (`ios/App/App/Info.plist`):**
  - `NSFaceIDUsageDescription`: Begründung für FaceID-Sitzungssperre.
  - `NSLocationWhenInUseUsageDescription`: Ausschließlich Vordergrund-Standort bei aktivem Baustellen-Check-in (kein `NSLocationAlwaysUsageDescription`).
  - `NSCameraUsageDescription`: Begründung für Baustellen-/Belegfotos.
  - `WKAppBoundDomains`: Hostname aus `CAPACITOR_SERVER_URL` eintragen.
- **Android (`android/app/src/main/AndroidManifest.xml`):**
  - `USE_BIOMETRIC`, `CAMERA`, `ACCESS_FINE_LOCATION` (kein `ACCESS_BACKGROUND_LOCATION`).
  - `android:allowBackup="false"` setzen, damit kein unverschlüsselter Backup-Abzug von App-Caches entsteht.

---

## 4. Sicherheit, Biometrie & DSGVO-Konformität

- **Keychain / Keystore statt `localStorage`:** Refresh-Tokens werden über `SecureTokenStore` ausschließlich an `capacitor-secure-storage-plugin` (iOS Keychain / Android EncryptedSharedPreferences / Keystore) delegiert.
- **Foreground-Only GPS (`BetrVG § 87 Abs. 1 Nr. 6` & DSGVO):** `requestForegroundCheckInPosition()` fragt Standortdaten ausschließlich nach expliziter Nutzeraktion ab. Es läuft **kein** Background-Tracking.
- **Double-Redaction in der Crash-Bridge:** Sowohl `CrashReporter` im Client als auch `POST /api/v1/client-errors` im Backend entfernen vor dem Speichern bzw. Loggen automatisch:
  - `Bearer` / `Basic`-Header und `Authorization`-Werte
  - JWT-Muster (`eyJ...`)
  - Query-/Key-Value-Secrets (`token`, `access_token`, `refresh_token`, `password`, `pin`, `secret`, `api_key`, `cookie`)
  - E-Mail-Adressen und lokale Benutzerverzeichnis-Pfade (Windows- und POSIX-Home-Pfade)
- **Offline-Queue & Backpressure:** Lokal maximal 50 Events (FIFO-Begrenzung auf neueste Einträge); Versand in Batches zu maximal 20 Events an `POST /api/v1/client-errors` (`HTTP 202 Accepted`, serverseitiges Rate-Limit `30/minute`).
