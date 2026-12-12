# MS 13 — Branchen-Presets, Projekt-Stundenzettel, Kiosk-Terminal & Mahnwesen

Stand: 2026-12-08 · Job `job-mxex2kns-ca6f00` · Branch `fleet/job-mxex2kns-ca6f00` (Basis `main` @ `a469211`)

Dieses Dokument ist Design und API-Vertrag zugleich. Umsetzer arbeiten parallel an
getrennten Dateien; was hier steht, ist die Schnittstelle zwischen ihnen.

Weicht der Code von diesem Vertrag ab: Code lesen, **bestehende Konventionen im Code
vorziehen**, die Abweichung im Abschlussbericht nennen. Den Vertrag nicht stillschweigend
ändern.

## 0. Annahmen

- **A1** Das im Auftrag genannte Konzept-Dokument `zeiterfassung-komplettkonzept-v3.md`
  ist auf diesem Rechner nicht erreichbar. Der Auftragstext ist die Spezifikation.
- **A2** Der Auftrag kam als expliziter Auto-Dispatch (Roadmap-Meilenstein MS 13). Er geht
  der Bremsen-Formel im MASTER-Block der AGENTS.md vor.
- **A3** Nichts wird deployt und nichts wird nach `main` gemergt.

## 1. Zielbild und Grenzen

| Nr | Baustein | Nutzerversprechen |
|---|---|---|
| 1 | Branchen-Presets | Der Betrieb wählt seine Branche und sieht nur die Module, die dort Sinn ergeben. |
| 2 | Projekt-Stundenzettel | Büro-/Vertrauensarbeitszeit wird wöchentlich als Auftrag × Mo–So-Matrix nachgetragen, freigegeben und als Kundennachweis gedruckt. |
| 3 | Kiosk-Terminal | Stationäres Gerät: 4-stellige PIN oder QR-Badge, dann Kommen/Pause/Gehen/Auftrag mit großen Tasten. |
| 4 | Mahnwesen | Das System meldet von sich aus vergessene Ausstempelungen, alte Anträge, ablaufende Nachweise, Auftragsbudget und Konto-Saldo. |
| 4b | Pausenautomatik | Optional wird die gesetzliche Pause (ArbZG §4) nachträglich dokumentiert. |
| 4c | Kunden-Stundennachweis | PDF aus freigegebenen Stundenzettel-Positionen. |

Nicht Ziel: Presets sind **keine Sicherheitsgrenze**. Ausgeblendete Backend-Routen bleiben
erreichbar; die Flags steuern nur die Oberfläche.

## 2. Architektur-Entscheidungen

| Entscheidung | Begründung | Alternative verworfen weil |
|---|---|---|
| `arbeitstag` hat genau einen Schreiber: der Ist-Abgleich-Recalc. Der Stundenzettel ist eine zweite **Datenquelle** dieses Recalcs. | Direkte Schreibpfade würden beim nächsten Recalc überschrieben (ON CONFLICT überschreibt alle Spalten). | Eigene Zeilen in `arbeitstag` schreiben. |
| Für Stundenzettel-Tage werden **keine Stempel erfunden**. Es gibt nur Netto-Stunden, keine Uhrzeiten. | Erfundene Kommen/Gehen-Zeiten wären nachweislich falsch und GoBD-widrig. | Synthetische Stempel erzeugen. |
| Ein Tag mit Stempel gewinnt gegen den Stundenzettel (Stempel schlägt Matrix). Abgabe wird blockiert, wenn beide Quellen denselben Tag belegen. | Keine Doppelzählung. | Stunden addieren. |
| Freigegebene Bögen werden nicht korrigiert, sondern **komplett storniert** (Grund pflichtig); danach neuer Bogen. | GoBD: kein nachträgliches Verändern freigegebener Belege. | Einzelpositionen korrigieren. |
| Kiosk nutzt einen eigenen Token-Typ (`type: "kiosk"`, 5 Minuten, nur im Speicher). | Normale Access-Token würden am gemeinsamen Terminal im Browser liegen. Middleware und `auth.py` bleiben unberührt. | Eigenen Auth-Pfad bauen. |
| PIN als HMAC-SHA-256 unter einem vom JWT-Secret abgeleiteten Schlüssel, dazu **mandantenweite** Anmeldesperre nach 5 Fehlversuchen für 60 s (Tabelle, nicht Speicher). | 4 Stellen = 10.000 Kombinationen: ohne Sperre in Sekunden ratbar. Ein falscher PIN nennt keinen Mitarbeiter, also kann nur je Mandant gezählt werden. In der DB, damit die Sperre über mehrere Worker gilt. Langsame Hashes bremsen am Schichtbeginn. | bcrypt ohne Sperre; Sperre je Zugang; Sperre nur im Prozessspeicher. |
| Pausenautomatik ist **Opt-in** (Standard aus) und erzeugt gekennzeichnete manuelle Einträge plus Audit. | Eine automatisch eingetragene Pause darf eine §4-Verletzung nicht verschweigen. | Immer aktiv. |
| Kiosk-Routen sind tokenlose Pfade (`PUBLIC_PATHS` + `PUBLIC_TAG`), geschützt durch `get_kiosk_session`. | Bestehender Vertrag für `/auth/refresh`. | Middleware ändern. |
| Hinweise werden bei Abruf berechnet, nicht gespeichert. Nur Quittungen stehen in der DB. | Kein Job, kein veralteter Zustand. | Hinweis-Tabelle mit Scheduler. |
| Presets steuern nur die Oberfläche. | Kein Bruch für bestehende Mandanten. | Rechte aus Presets ableiten. |

### Plan-Reflexion (4 Linsen)

**Experte:** Stundenzettel als zweite Recalc-Quelle; Kiosk über Token-Typ; HMAC plus Sperrung;
Storno statt Teilkorrektur. Einfacher geht es ohne Qualitätsverlust nicht.

**Blind-Spot-Scan — abgedeckt:**

- Fehlerpfade: PIN gesperrt (429), Badge widerrufen, Mitarbeiter inaktiv, Statuskonflikte (409),
  PDF ohne freigegebene Stunden (404), Recalc-Fehler rollt die Freigabe mit zurück (gleiche Transaktion).
- Tests: reine Logik mit Tabellen-Tests, Router mit Fakes, statische Wächter.
- Sicherheit: Kiosk-Scope, keine PIN/Token im Log, Vergleich in konstanter Zeit, Mandantenfilter überall.
- Leistung: Abfragen je Mandant begrenzt, Indizes im Modell.
- Abhängigkeiten: nur `qrcode` (Badge-Druck) — vom Frontend-B fest gepinnt.
- Betrieb: Migration additiv und idempotent, Standardwerte verhalten sich wie zuvor.

**Advocatus Diaboli:**

- *4-stellige PIN am gemeinsamen Terminal ist ratbar.* Richtig. Sperrung, Audit und Badge als
  stärkeres Verfahren mildern das; ein Restrisiko bleibt und wird in Hilfe und Doku benannt.
- *Die Pausenautomatik könnte eine §4-Verletzung verschönern.* Deshalb Opt-in, deutlich
  gekennzeichnete Einträge, Audit und der Hinweis in der Hilfe: Die Automatik dokumentiert die
  Soll-Pause, ersetzt aber nicht, dass der Arbeitgeber die Pause tatsächlich gewähren muss.
- *Stempel und Stundenzettel zählen doppelt.* Gemischte Tage werden bei der Abgabe abgelehnt.
- *Der Umfang ist zu groß.* Strikte Datei-Zuständigkeit, parallele Umsetzer, ehrliche Meldung
  alles Offenen.

**Bewusst akzeptiert:** Presets nur für die Oberfläche; Auswertungen der Schicht B sehen
Stundenzettel-Stunden nur über Hinweis-Abfrage und PDF; Flag `maschinen` ist für MS 9 reserviert
und hat hier keinen Verbraucher.

## 3. Schema (bereits im Repo, nicht ändern)

| Tabelle | Zweck | Besonderheit |
|---|---|---|
| `stundenzettel` | Wochenbogen je Mitarbeiter | ein lebender Bogen je (`tenant_id`, `user_id`, `kw_start`); `storniert` zählt nicht |
| `stundenzettel_pos` | Position Auftrag × Wochentag | eindeutig je (`stundenzettel_id`, `auftrag_id`, `wochentag`); `auftrag_id` RESTRICT |
| `kiosk_zugang` | PIN-Hash, Badge-Hash, Admin-Sperre (`is_gesperrt`) | eindeutig je (`tenant_id`, `mitarbeiter_id`); Badge-Hash teilweise-eindeutig |
| `kiosk_login_sperre` | mandantenweiter Zähler fehlgeschlagener Anmeldungen | eine Zeile je `tenant_id`; `gesperrt_bis` während der 60-Sekunden-Ruhe |
| `mitarbeiter_zertifikate` | Nachweise mit Ablauf | wird nur deaktiviert, nie gelöscht |
| `hinweis_quittung` | ausgeblendete Hinweise | eindeutig (`tenant_id`, `schluessel`) |
| `tenant_settings` | 7 neue Spalten | `branche_preset`, `module_flags`, `preset_gewaehlt_am`, `stundenzettel_selbstfreigabe`, `pause_automatik_platzierung`, `pause_automatik_uhrzeit`, `hinweis_regeln` |

Modelle: `app/models/stundenzettel.py`, `kiosk_zugang.py`, `hinweis.py`, `tenant.py`.

## 4. Gemeinsame Backend-Regeln

- Jede Abfrage filtert nach `tenant_id`. Fremddaten aus anderen Mandanten dürfen nie lesbar sein.
- Schreibende Routen loggen mit `AuditRepo(session).log(...)` **in derselben Transaktion** und
  committen selbst (Muster: `app/routers/zeiterfassung_secure.py`, `clock_in`).
- Statt Löschen: Storno/Deaktivieren mit Grund.
- Fehler an die Oberfläche: `HTTPException(detail={"message": "…", …})` — deutscher Text, denn
  `getErrorMessage` zeigt `detail.message` dem Nutzer. Zusatzfelder (siehe unten) transports
  Fehlerdetails.
- Rate Limit: `@limiter.limit(RATE_LIMITS["<key>"])` plus `request: Request` im Signature.
- Rollen: `get_current_user` (angemeldet), `require_admin` (admin/kolonnenführer),
  `require_tenant_admin` (nur admin), `require_stempel_berechtigung` (`erfasst_eigene_zeit`).
- Keine rohen SQL-Strings außer über das Repository-Muster, das der Code schon verwendet.
- Statische Wächter `tests/contract_check.py`: Jedes Attribut, das über eine Klasse der Anwendung
  gelesen wird, muss an ihr existieren. Kein `getattr`-Trick.
- Dateien höchstens 300 Zeilen, eine Aufgabe je Datei, keine Sammel-`utils`.
- Kommentare und Bezeichner englisch (ASCII, Umlaute als `ae/oe/ue`), Nutzertexte deutsch.
- Ein neuer Router exportiert `router` und hängt Präfix und Tags selbst an
  (`APIRouter(prefix="/<name>", tags=["<Name> (MS 13)"]`).

## 5. API-Vertrag

Dezimalwerte sind in JSON Strings (`"7.50"`). Datumsangaben ISO `YYYY-MM-DD`, Zeitstempel ISO 8601 mit Zone.

### 5.1 Branchen-Presets — `routers/branchen.py`, Präfix `/branchen`

Modul-Flags (9): `kolonnen`, `maschinen`, `gaeb`, `schichtplan`, `stempeluhr`, `stundenzettel`,
`kiosk`, `zertifikate`, `auftragsbuchung`.

| Preset | kolonnen | maschinen | gaeb | schichtplan | stempeluhr | stundenzettel | kiosk | zertifikate | auftragsbuchung |
|---|---|---|---|---|---|---|---|---|---|
| `bau_handwerk` (Standard) | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | ✓ | ✓ |
| `buero_agentur` | – | – | – | – | – | ✓ | – | – | ✓ |
| `einzelbetrieb` | – | – | – | – | ✓ | ✓ | – | ✓ | ✓ |
| `industrie_schicht` | ✓ | ✓ | – | ✓ | ✓ | – | ✓ | ✓ | ✓ |
| `gastro_pflege` | ✓ | – | – | ✓ | ✓ | – | ✓ | ✓ | – |

Wirksames Flag = Wert aus `module_flags`, sonst Preset-Matrix.

| Methode | Pfad | Rolle | Body → Response |
|---|---|---|---|
| GET | `/presets` | angemeldet | → `{presets: [{id, name, beschreibung, flags}], module: [{id, label, beschreibung}]}` |
| GET | `/einstellungen` | angemeldet | → `{preset, preset_name, flags, ueberschrieben, auswahl_offen, preset_gewaehlt_am}` |
| PUT | `/preset` | tenant admin | `{preset}` → wie GET `/einstellungen`; setzt `preset_gewaehlt_am`, **löscht** Überschreibungen |
| PUT | `/flags` | tenant admin | `{flags: {"kiosk": true}}` → wie GET; unbekannte Schlüssel → 422; setzt `preset_gewaehlt_am`, falls noch leer |

`auswahl_offen` = `preset_gewaehlt_am IS NULL`. Audit: `branchen_preset_gesetzt`,
`branchen_flags_gesetzt` (alt/neu: `{preset, flags}`). Rate Limit `history`/`update`.
Ohne `tenant_settings`-Zeile gelten Preset-Standard und leere Überschreibungen (kein Anlegen beim Lesen).

`scripts/seed_demo.py` erhält die optionale Angabe `--branche <id>`: setzt Preset und
`preset_gewaehlt_am` für den Demo-Mandanten (ohne Angabe unverändert). Die Logik liegt in einer
Funktion von `branchen_presets.py`, damit Seeder und Router dieselbe Quelle nutzen.

### 5.2 Projekt-Stundenzettel — `routers/stundenzettel.py`, Präfix `/stundenzettel`

Zustände: `entwurf → abgegeben → freigegeben` | `zurueckgegeben` (zurück zu `entwurf`, mit Grund).
`freigegeben → storniert` nur als ganzer Bogen durch Admin mit Grund. Danach neuer Bogen.

`wochentag`: 0 = Montag … 6 = Sonntag. `kw_start` ist immer ein Montag.

| Methode | Pfad | Rolle | Body → Response |
|---|---|---|---|
| GET | `/?jahr=2026[&user_id=]` | Eigentümer; `user_id` nur Admin | `[{…Kopf}]` |
| POST | `/` | Stempel-Berechtigung | `{kw_start}` → `Detail`; 409 lebender Bogen existiert; 422 kein Montag oder Woche liegt vollständig in der Zukunft |
| GET | `/inbox` | admin | Bögen mit `status=abgegeben`, ältester zuerst |
| GET | `/kundennachweis?auftrag_id=&von=&bis=` | admin | PDF `application/pdf`; 404 ohne freigegebene Stunden |
| GET | `/{id}` | Eigentümer oder admin | → `Detail` |
| PUT | `/{id}/positionen` | Eigentümer, `entwurf` | `{positionen: [{auftrag_id, wochentag, stunden, notiz?}]}` ersetzt alle Positionen; `stunden` 0 entfällt; 409 sonst |
| POST | `/{id}/abgeben` | Eigentümer, `entwurf` | `{notiz?}` → `Detail`; 409 `{"message", "stempel_tage": ["2026-12-08"]}` wenn an Tagen mit Stunden bereits Stempel liegen; 409 ohne Position; 422 Tagessumme > 16 h |
| POST | `/{id}/freigeben` | admin, Vier-Augen | `{notiz?}` → `Detail`; Recalc der Woche in derselben Transaktion |
| POST | `/{id}/zurueckgeben` | admin | `{grund}` (≥ 3 Zeichen) → `Detail` |
| POST | `/{id}/storno` | admin | `{grund}` (≥ 3 Zeichen) → `Detail`; Recalc der Woche |

Reihenfolge beachten: `/inbox` und `/kundennachweis` **vor** `/{id}` deklarieren.

Vier-Augen: Freigebender ≠ Eigentümer. Ausnahme nur mit
`tenant_settings.stundenzettel_selbstfreigabe = true` (Ein-Personen-Betrieb). Sonst 403.

**Kopf** (`StundenzettelKopf`): `id, user_id, user_name, kw_start, status, gesamt_stunden, notiz,
abgegeben_am, abgegeben_von_name, freigegeben_am, freigegeben_von_name, freigegeben_notiz,
zurueckgegeben_am, zurueckgegeben_von_name, zurueckgabe_grund, storniert_am, storniert_von_name,
storno_grund, erstellt_am, aktualisiert_am`.

**Detail** = Kopf + `positionen: [{id, auftrag_id, auftrag_nummer, auftrag_name, wochentag, stunden, notiz}]`,
`tages_summen: [7 Strings]`, `auftrag_summen: [{auftrag_id, stunden}]`.

**Recalc-Aufruf** (in `freigegeben`/`storno`, gleiche Transaktion wie die Statusänderung):

```python
await IstAbgleichService(self.session).recalc_bereich(
    tenant_id=..., user_id=bogen.user_id, von=bogen.kw_start,
    bis=bogen.kw_start + timedelta(days=6),
    grund="stundenzettel_freigegeben",   # bzw. "stundenzettel_storno"
    ausloeser_user_id=..., ip_adresse=..., user_agent=...,
)
```

**Recalc-Erweiterung (Integration, nicht Umsetzer A):** Der Recalc liest zusätzlich
`StundenzettelRepo.freigegebene_tagesummen(tenant_id=, user_id=, von=, bis=) -> Dict[date, int]`
(Netto-Sekunden je lokalem Tag aus Bögen mit `status = "freigegeben"`). Hat ein Tag keine
Schicht, aber einen Stundenzettel-Wert, übernimmt er `brutto_sek = pausen_sek = 0`,
`netto_sek = netto_gerundet_sek = Wert`, `quelle = "manuell"`, `saldierung_typ = "arbeit"`.
Die Methode gehört Umsetzer A (Signatur verbindlich).

**Repository-Leistung für A:** `StundenzettelRepo`
- `list_jahr(tenant_id, user_id, jahr)`, `list_inbox(tenant_id)`, `get(tenant_id, id)`,
- `find_lebenden(tenant_id, user_id, kw_start)` (status ≠ storniert),
- `create(...)`, `ersetze_positionen(...)`, `freigegebene_tagesummen(...)`,
- `kundennachweis_zeilen(tenant_id, auftrag_id, von, bis)` → `[NachweisZeile(datum, mitarbeiter_name, stunden)]`.

**Stempel-Konfliktprüfung bei `abgeben`:** `ZeiteintragRepo.list_for_user(tenant_id, user_id,
von_datum, bis_datum, limit, offset)` über die Woche (siehe Ist-Abgleich), lokal datieren mit
`lokales_datum`; Schnitt mit Tagen, an denen der Bogen Stunden hat.

**PDF** `app/services/stundennachweis_pdf.py`, reine Funktion
`erzeuge_kundennachweis_pdf(...) -> bytes` (reportlab, Muster `app/services/report_pdf.py`
für Text-/Zahlenhilfen). Inhalt: Kopf Mandant/Auftrag/Kunde/Zeitraum, je Mitarbeiter und Tag
die Stunden, Summen je Auftrag, Unterschriftszeilen Auftragnehmer/Auftraggeber, Belegnummer
`SN-<auftrag_nummer>-<von>-<bis>`, SHA-256-Prüfsumme des Inhalts, „Seite x von y".

Audit: `stundenzettel_angelegt`, `stundenzettel_positionen_gesetzt`, `stundenzettel_abgegeben`
(neuer_wert = vollständige Matrix), `stundenzettel_freigegeben`, `stundenzettel_zurueckgegeben`,
`stundenzettel_storniert`. Rate Limit `history` (Listen), `create`, `update`, `export` (PDF).

### 5.3 Kiosk — `routers/kiosk.py` (Präfix `/kiosk`, tokenlos) und `routers/kiosk_admin.py` (Präfix `/kiosk/verwaltung`)

**PIN/Badge** `app/services/kiosk_pin.py`:

```python
pin_zulaessig(pin: str) -> bool             # genau 4 ASCII-Ziffern; nicht alle gleich; keine auf-/absteigende Folge
pin_hash(tenant_id: UUID, mitarbeiter_id: UUID, pin: str) -> str       # HMAC-SHA-256, hex
pruefe_pin(gespeichert: str | None, tenant_id, mitarbeiter_id, pin: str) -> bool   # hmac.compare_digest
neuer_badge_token() -> str                  # secrets.token_urlsafe(24)
badge_hash(token: str) -> str               # SHA-256, hex
badge_token_aus_qr(inhalt: str) -> str | None   # akzeptiert "ZR1:<token>" und den nackten Token
```

Schlüssel: `pin_key = HMAC-SHA256(jwt_secret, b"zeitralle/kiosk-pin/v1")`,
`pin_hash = HMAC-SHA256(pin_key, f"{tenant_id}:{mitarbeiter_id}:{pin}")`.

**Service** `app/services/kiosk_service.py` — Fehler als `KioskFehler(status_code, message, **details)`:

| Methode | Verhalten |
|---|---|
| `oeffne_session(tenant_id, *, pin=None, badge=None, jetzt=None)` | genau eine Angabe (sonst 422). Läuft die mandantenweite Sperre (`gesperrt_bis > jetzt`): 429, **ohne** den PIN zu prüfen oder zu zählen. Sonst Suche im Mandant: Badge über `badge_hash` (Index), PIN durch Vergleich mit jedem Zugang der ein PIN hat. Kein Treffer: Zähler +1, ab 5 `gesperrt_bis = jetzt + 60 s` und Audit `kiosk_login_gesperrt`; immer 401 „PIN oder Badge nicht erkannt" (gleichlautend für unbekannt, falsch, entfernt). Treffer: Erfolg setzt Zähler auf 0 und `letzte_anmeldung`; Zugang `is_gesperrt`, Mitarbeiter inaktiv oder ohne `erfasst_eigene_zeit` → 403 mit jeweils eigenem Text (kein Zählen: kein Rateverfahren) |
| `status(mitarbeiter, jetzt=None)` | paart Stempel von gestern + heute: `offene_schicht`, `laufende_pause`, `letzter_stempel`, `naechster_schritt` |
| `auftraege(tenant_id)` | aktive Aufträge, höchstens 200, `[{id, nummer, name}]` |
| `stempeln(mitarbeiter, *, typ, auftrag_id=None, ip_adresse, user_agent, jetzt=None)` | Serverzeit, Mandanten-Rundung, Mandanten-Prüfung des Auftrags, ArbZG-Prüfung (422), `ZeiteintragRepo.create(..., device_info="kiosk")`, Audit `kiosk_clockin`; falscher Schritt → 409 `{"message", "naechster_schritt"}` |
| `zugaenge(tenant_id)` | alle Zugänge des Mandanten mit Namen für die Verwaltung |
| `setze_pin(tenant_id, mitarbeiter_id, pin, *, admin_id, ip_adresse, user_agent)` | legt Zugang bei Bedarf an; `pin_zulaessig` sonst 422; vergibt dieselbe PIN nie zweimal im Mandant (422 „Diese PIN ist bereits vergeben"); Audit `kiosk_pin_gesetzt` (ohne PIN) |
| `entferne_pin(...)` | Audit `kiosk_pin_entfernt` |
| `stelle_badge_aus(...)` | ersetzt ein vorhandenes Badge; gibt Klartext-Token zurück; Audit `kiosk_badge_ausgestellt` |
| `widerrufe_badge(...)` | Audit `kiosk_badge_widerrufen` |
| `sperre_zugang(...)` / `entsperre_zugang(...)` | `is_gesperrt` setzen; Audit `kiosk_zugang_gesperrt` / `kiosk_zugang_entsperrt` |

Der Zähler steht in `kiosk_login_sperre` (eine Zeile je Mandant) und wird mit **einem**
Upsert (`INSERT … ON CONFLICT (tenant_id) DO UPDATE`) fortgeschrieben, damit parallele
Fehlversuche sich nicht verlieren. Ist die Sperre abgelaufen, beginnt der Zähler beim nächsten
Fehlversuch wieder bei 1.

Erlaubte nächste Schritte: keine offene Schicht → `kommen`; offene Schicht ohne laufende Pause →
`pause_start` oder `gehen`; laufende Pause → `pause_ende`.

**Terminal-Routen** (`PUBLIC_TAG = "public"` an jeder Route; Integration trägt die Pfade in
`app/core/public_paths.py` ein):

| Methode | Pfad | Schutz | Body → Response |
|---|---|---|---|
| POST | `/session` | keine | `{tenant_id, pin?, badge?}` → `{token, expires_in: 300, mitarbeiter: {id, vorname, nachname}}`; Limit `kiosk_login` |
| GET | `/status` | Kiosk-Token | → `{mitarbeiter, offene_schicht: {kommen_am} \| null, laufende_pause: {seit} \| null, letzter_stempel: {typ, timestamp, auftrag_name} \| null, naechster_schritt}` |
| GET | `/auftraege` | Kiosk-Token | → `[{id, nummer, name}]` |
| POST | `/stempeln` | Kiosk-Token | `{typ, auftrag_id?}` → `{id, typ, timestamp, timestamp_gerundet, auftrag_id, pause_ergaenzt, warnungen: []}`; Limit `kiosk_stempeln` |
| DELETE | `/session` | Kiosk-Token | → 204 |

`pause_ergaenzt: {pause_start, pause_ende, dauer_minuten, nach_sechs_stunden} | null`. Nach einem
festgeschriebenen `gehen` läuft die Pausenautomatik **in einer zweiten Transaktion**; ihr Fehler
darf den Stempel nicht aufheben (dann `pause_ergaenzt = null`, `warnungen` mit Hinweis).

**Kiosk-Token** `app/core/kiosk_auth.py`: `get_kiosk_session` prüft
`verify_token(token, expected_type="kiosk")`, lädt den Mitarbeiter neu aus der DB und verlangt
`is_active`. Token-Erzeugung: `create_access_token({"sub": str(id), "tenant_id": str(tenant_id),
"type": "kiosk"}, expires_delta=timedelta(minutes=5))`.

**Verwaltung** (`require_tenant_admin`): `GET ""` →
`{zugaenge: [{mitarbeiter_id, vorname, nachname, pin_gesetzt, badge_ausgestellt_am, is_gesperrt,
letzte_anmeldung}], login_sperre: {fehlversuche, gesperrt_bis} | null}`,
`PUT /{mitarbeiter_id}/pin {pin}`, `DELETE /{mitarbeiter_id}/pin`,
`POST /{mitarbeiter_id}/badge` → 201 `{badge_token, qr_inhalt}`,
`DELETE /{mitarbeiter_id}/badge`, `POST /{mitarbeiter_id}/sperren`,
`POST /{mitarbeiter_id}/entsperren`.

**Nie** PIN, Badge-Klartext oder Token loggen oder in Audit-Felder schreiben.

### 5.4 Pausenautomatik — `routers/pausen_automatik.py`, Präfix `/pausen-automatik`

Wirkt nur, wenn `tenant_settings.pause_automatisch = true`. Sonst liefert `ausfuehren` ein leeres
Ergebnis mit `gepruefte_tage = 0`.

**Reine Planung** `app/services/pausen_automatik.py`:

```python
pflichtpause_sek(netto_sek: int) -> int          # > 9 h → 45 Min., > 6 h → 30 Min., sonst 0
plane_pausen(*, schicht_start, schicht_ende, vorhandene_pausen, soll_pause_sek,
              platzierung, feste_uhrzeit=None) -> PausePlan
```

Regeln: nur geschlossene Schichten. Netto ≤ 6 h → nichts tun. Fehlbedarf =
`max(pflichtpause(netto), pause_dauer) − erfasste Pause`. Platzierung `mitte`: Mittelpunkt der
längsten pausenfreien Spanne, so verschoben, dass sie nach Möglichkeit vor der 6-Stunden-Grenze
endet; `fest`: `pause_automatik_uhrzeit`, wenn sie in der Spanne liegt, sonst wie `mitte`. Der
Fehlbedarf wird in Blöcke ≥ 15 Minuten geteilt; passt kein Block, wird übersprungen.
`nach_sechs_stunden = true`, wenn die Pause erst nach 6 Arbeitsstunden beginnen müsste.
Zeitstempel auf ganze Minuten gerundet, mit Mandanten-Rundung (`runde_zeit`).

`PausePlan(pausen: [(start, ende)], nach_sechs_stunden: bool, uebersprungen_grund: str | None)`.

**Service**: `PausenAutomatikService(session).ergaenze_fuer_zeitraum(*, tenant_id, user_ids: list[UUID] | None, von: date, bis: date, ausloeser_user_id=None, trockenlauf=False) -> PausenAutomatikErgebnis`.
`user_ids = None` = alle aktiven Mitarbeiter mit Stempel-Berechtigung. Idempotent: der Fehlbedarf
wird je Lauf neu berechnet. Jede ergänzte Pause: zwei Einträge `pause_start`/`pause_ende` über
`ZeiteintragRepo.create(herkunft="manuell", is_manual=True,
notiz="Automatisch ergänzte Pause (ArbZG §4)", device_info="pausen-automatik")` und ein Audit
`pause_automatik_ergaenzt`.

| Methode | Pfad | Rolle | Body → Response |
|---|---|---|---|
| GET | `/einstellungen` | angemeldet | → `{aktiv, dauer_minuten, platzierung, feste_uhrzeit: "12:30"}` |
| PUT | `/einstellungen` | tenant admin | gleicher Body → gleiche Response; Audit `pausen_automatik_einstellungen`; `dauer_minuten` 5–120 |
| POST | `/vorschau` | admin | `{user_id?, von?, bis?}` → `Ergebnis` ohne Schreiben |
| POST | `/ausfuehren` | admin | gleicher Body → `{gepruefte_tage, ergaenzt: [{user_id, user_name, tag, pause_start, pause_ende, dauer_minuten, nach_sechs_stunden}], uebersprungen: [{user_id, user_name, tag, grund}]}` |

Standardzeitraum ohne Angabe: gestern bis heute.

### 5.5 Hinweise — `routers/hinweise.py`, Präfix `/hinweise`

**Regeln** `tenant_settings.hinweis_regeln` (NULL = Standard):

| Schlüssel | Standard | Bereich |
|---|---|---|
| `ausstempelung_stunden` | 12 | 1–72 |
| `antrag_stunden` | 48 | 1–336 |
| `zertifikat_tage` | 30 | 1–365 |
| `budget_warnung_prozent` | 80 | 50–99 |
| `budget_kritisch_prozent` | 100 | 81–200 und > Warnung |
| `ampel_gelb_stunden` | 20 | ≥ 1 |
| `ampel_rot_stunden` | 40 | > gelb |

**Auswertung** `app/services/hinweis_regeln.py` (rein, ohne DB):

| Regel | Warnung | Kritisch | Entität |
|---|---|---|---|
| `vergessene_ausstempelung` | offenes Kommen/Pause-Start seit ≥ N Stunden | Stempel vom Vortag oder ≥ 24 h | `zeiteintrag` |
| `offener_antrag` | offen/Rückfrage seit ≥ N Stunden | ≥ 2 × N | `antrag` / `korrektur_antrag` |
| `zertifikat` | läuft in ≤ N Tagen ab | abgelaufen | `mitarbeiter_zertifikat` |
| `auftragsbudget` | ≥ Warn-Prozent | ≥ Kritisch-Prozent | `auftrag` |
| `ampelkonto` | \|Saldo\| ≥ gelb | \|Saldo\| ≥ rot | `arbeitszeitkonto` |

- Budget: IST = Summe nicht stornierter Schicht-B-Buchungen + freigegebene Stundenzettel-Positionen.
  Nur Aufträge mit `budget_stunden > 0`.
- Saldo: Σ (`ist_stunden` − `soll_stunden`) über `arbeitszeitkonto`.
- Schüssel: `f"{regel}:{schwere}:{entitaet_id}"`. Ein Hinweis, der von Warnung auf Kritisch steigt,
  ist ein neuer Schlüssel.
- Quittieren blendet 7 Tage aus.
- Sichtbarkeit: admin/kolonnenführer sehen alles; andere nur eigene Ausstempelungen, eigenen
  Anträge und eigenes Konto; Zertifikate und Budget nur fürs Backoffice.

| Methode | Pfad | Rolle | Body → Response |
|---|---|---|---|
| GET | `/` | angemeldet | → `{hinweise: [{schluessel, regel, schwere, titel, text, entitaet_typ, entitaet_id, user_id, user_name, datum}], zaehler: {warnung, kritisch}, regeln, zeitpunkt}` |
| GET | `/zaehler` | angemeldet | → `{warnung, kritisch}` |
| POST | `/quittieren` | angemeldet | `{schluessel, grund?}` → 204; Audit `hinweis_quittiert` |
| GET | `/einstellungen` | angemeldet | → `regeln` |
| PUT | `/einstellungen` | tenant admin | `regeln` → `regeln`; Audit `hinweis_regeln_update` |
| POST | `/uebersicht-mail` | tenant admin | → `{gesendet_an, hinweise}`; 422 ohne Mail-Konfiguration |

Die Mail geht an die eigene Adresse des Admins: `MailSettingsService(db).smtp_for(tenant_id)`
+ `send_email(...)` (`app/services/email_service.py`). Audit `hinweis_uebersicht_mail`.
Reihenfolge: `/zaehler`, `/quittieren`, `/einstellungen`, `/uebersicht-mail` sind eigene Pfade,
`GET /` hat keinen Konflikt.

### 5.6 Zertifikate — `routers/zertifikate.py`, Präfix `/zertifikate` (alle `require_admin`)

Typen: `tuev`, `uvv`, `ersthelfer`, `schulung`, `sonstige`. Leeres `gueltig_bis` = unbefristet.

| Methode | Pfad | Body → Response |
|---|---|---|
| GET | `/?mitarbeiter_id=&ablaufend_in_tage=` | → `[{id, mitarbeiter_id, mitarbeiter_vorname, mitarbeiter_nachname, typ, bezeichnung, ausgestellt_am, gueltig_bis, notiz, is_active, status, tage_bis_ablauf}]` |
| POST | `/` | `{mitarbeiter_id, typ, bezeichnung, ausgestellt_am?, gueltig_bis?, notiz?}` → 201 Eintrag |
| PATCH | `/{id}` | Teilmenge derselben Felder → Eintrag |
| DELETE | `/{id}` | → 204; setzt `is_active = false` |

`status`: `gueltig` | `laeuft_ab` (≤ 30 Tage) | `abgelaufen`. Audit: `zertifikat_anlegen`,
`zertifikat_aendern`, `zertifikat_deaktivieren`.

### 5.7 Cron — `zeitralle/scripts/ms13_cron.py`

```
python -m scripts.ms13_cron pausen     # Pausenautomatik fuer alle Mandanten mit pause_automatisch, gestern..heute
python -m scripts.ms13_cron hinweise   # Tagesdigest an jeden Mandanten-Admin, nur wenn Hinweise offen sind
```

Abschnitt in `zeitralle/scripts/README_CRONJOB_SETUP.md` ergänzen.

## 6. Datei-Zuständigkeit

| Eigentümer | Neue Dateien | Vorhandene Dateien (einzeln erlaubt) |
|---|---|---|
| **Backend A** | `app/services/branchen_presets.py`, `app/schemas/branchen.py`, `app/routers/branchen.py`, `app/repositories/stundenzettel_repo.py`, `app/services/stundenzettel_service.py`, `app/services/stundennachweis_pdf.py`, `app/schemas/stundenzettel.py`, `app/routers/stundenzettel.py` | `scripts/seed_demo.py` (nur `--branche`) |
| **Backend B** | `app/services/kiosk_pin.py`, `app/repositories/kiosk_repo.py`, `app/services/kiosk_service.py`, `app/core/kiosk_auth.py`, `app/schemas/kiosk.py`, `app/routers/kiosk.py`, `app/routers/kiosk_admin.py`, `app/services/pausen_automatik.py`, `app/schemas/pausen_automatik.py`, `app/routers/pausen_automatik.py` | — |
| **Backend C** | `app/services/hinweis_regeln.py`, `app/repositories/hinweis_repo.py`, `app/services/hinweis_service.py`, `app/schemas/hinweise.py`, `app/routers/hinweise.py`, `app/repositories/zertifikat_repo.py`, `app/routers/zertifikate.py`, `../scripts/ms13_cron.py` | `../scripts/README_CRONJOB_SETUP.md` |
| **Integration** | Alembic-Migration | `app/api/v1/api.py`, `app/core/public_paths.py`, `app/services/ist_abgleich_service.py`, `app/models/*`, `tests/unit/test_ist_abgleich.py`, `../scripts/e2e_smoke.py` |

Tests je Eigentümer unter `tests/unit/` mit eigenen, neuen Dateinamen (`test_branchen_*`,
`test_stundenzettel_*`, `test_stundennachweis_pdf.py`, `test_kiosk_*`, `test_pausen_automatik*`,
`test_hinweis_*`, `test_zertifikat_*`). Niemand editiert fremde Dateien. Eine nötige Änderung
außerhalb der eigenen Liste wird gemeldet, nicht gemacht.

## 7. Frontend-Vertrag

Typen (Spiegel von Abschnitt 5): `src/types/ms13.ts` (Branchen, Stundenzettel),
`src/types/ms13Kiosk.ts` (Kiosk, Pausenautomatik), `src/types/ms13Hinweise.ts` (Hinweise,
Zertifikate). Design: `DESIGN.md` im Repo-Root und
Skill `anti-slop-design`. Services je Eigener (`src/services/<name>Service.ts`) mit `apiClient`
und `getErrorMessage` aus `services/api.ts`. Keine Barrel-Dateien editieren (`services/index.ts`,
`pages/index.ts`, `hooks/index.ts`, `store/index.ts`) — die Integration hängt sie ein.

| Eigentümer | Neue Dateien | Vorhandene (minimal) |
|---|---|---|
| **Frontend A** | `src/services/stundenzettelService.ts`, `src/components/branchen/*`, `src/components/stundenzettel/*`, `src/pages/BranchenPage.tsx`, `src/pages/StundenzettelPage.tsx`, `src/data/helpContentMs13A.ts`, `e2e-visual/ms13-buero.visual.spec.ts` | `src/components/time/AuftragBuchungPanel.tsx`, `KolonneModusForm.tsx`, `src/pages/IntegrationenPage.tsx` (nur Flag-Ausblendung) |
| **Frontend B** | `src/services/kioskService.ts`, `src/services/pausenAutomatikService.ts`, `src/components/kiosk/*`, `src/pages/KioskPage.tsx`, `src/pages/KioskVerwaltungPage.tsx`, `src/pages/PausenAutomatikPage.tsx`, `src/data/helpContentMs13B.ts`, `e2e-visual/ms13-kiosk.visual.spec.ts` | `package.json` (nur `qrcode`, `@types/qrcode`, exakt gepinnt) |
| **Frontend C** | `src/services/hinweisService.ts`, `src/services/zertifikatService.ts`, `src/components/hinweis/*`, `src/pages/HinweisePage.tsx`, `src/pages/ZertifikatePage.tsx`, `src/data/helpContentMs13C.ts`, `e2e-visual/ms13-hinweise.visual.spec.ts` | — |
| **Integration** | `src/store/moduleFlagsStore.ts`, `src/hooks/useModuleFlags.ts`, `src/services/branchenService.ts`, `src/routes/ms13Routes.tsx`, `src/components/settings/Ms13EinstellungenLinks.tsx` | `App.tsx`, `components/auth/ProtectedRoute.tsx`, `layouts/Navigation.tsx`, `layouts/Header.tsx`, `layouts/MainLayout.tsx`, `pages/index.ts`, `pages/EinstellungenPage.tsx`, `pages/HilfePage.tsx`, `data/helpContent.ts`, `types/ms13*.ts`, `types/index.ts` sowie je eine Zeile in `hooks/index.ts`, `store/index.ts`, `services/index.ts` |

**Routen** (Integration legt sie an und erzeugt Platzhalter-Dateien mit denselben Exportnamen;
die Umsetzer ersetzen nur ihre Platzhalter):

| Pfad | Komponente (export) | Layout | Sichtbar |
|---|---|---|---|
| `/stundenzettel` | `StundenzettelPage` | MainLayout | Flag `stundenzettel`, Stempel-Berechtigung |
| `/einstellungen/branchen` | `BranchenPage` | MainLayout | admin (Einstieg: Karte auf `/einstellungen`) |
| `/kiosk` | `KioskPage` | **ohne** MainLayout, öffentlich | Terminal-URL, bewusst ohne Flag-Gate (kein angemeldeter Nutzer) |
| `/kiosk/verwaltung` | `KioskVerwaltungPage` | MainLayout | admin, Flag `kiosk` |
| `/pausen-automatik` | `PausenAutomatikPage` | MainLayout | admin (Einstieg: Karte auf `/einstellungen`) |
| `/hinweise` | `HinweisePage` | MainLayout | alle (Einstieg: Glocke im Header) |
| `/zertifikate` | `ZertifikatePage` | MainLayout | admin + Kolonnenführer, Flag `zertifikate` |

ℹ️ Abweichung von der ersten Fassung: `/zertifikate` nannte „Backoffice“. Das Backend verlangt
`require_admin` (admin, Kolonnenführer); `projektleiter` oder `sachbearbeiter_lohn` sähen sonst
einen Tab, der nur 403 liefert, und der Kolonnenführer hätte seinen TÜV/UVV-Check nicht in der
Navigation. Die Sichtbarkeit folgt deshalb der Backend-Grenze.

Die MS-13-Routen liegen als Fragment in `src/routes/ms13Routes.tsx` und werden in `App.tsx` als
`{ms13Routes}` eingesetzt (React Router legt Fragmente flach in die Routenliste); `App.tsx` bleibt
damit unter der 300-Zeilen-Grenze.

`PresetOnboardingDialog` (`src/components/branchen/PresetOnboardingDialog.tsx`, Default-Export)
hängt in `MainLayout` statt in `App.tsx`: Das Kiosk-Terminal läuft ohne MainLayout und darf den
Dialog nie zeigen. `HinweisBell` (`src/components/hinweis/HinweisBell.tsx`, benannter Export)
hängt im Header vor dem Abmelden-Button. `HinweisBell` rendert ohne Zählerstand `null` oder nur
die stumme Glocke — nie einen leeren Badge.

### Modul-Flags (Frontend A — Vertrag an alle)

```ts
// src/hooks/useModuleFlags.ts
export function useModuleFlags(): {
  flags: ModuleFlags;        // wirksame Flags; bis zum Laden: alle true
  geladen: boolean;          // true nach erfolgreicher Antwort (auch bei Fehler → fail-open)
  istAktiv(flag: ModuleFlag): boolean;
}
```

Zustand im Zustand-Store `moduleFlagsStore` (ohne persist), geladen einmal je Sitzung über
`GET /branchen/einstellungen`. Bei Ladefehler bleiben alle Flags aktiv (fail-open), damit niemand
ausgesperrt wird. Abgemeldet werden die Flags zurückgesetzt (Abo auf `useAuthStore`); eine Antwort,
die erst nach dem Abmelden eintrifft, verwirft der Store über einen Anmelde-Zähler.

**Wo die Flags greifen (Integration, fertig):**

- `Navigation`: `NavItem.flag`; filtert Tabs per `istAktiv(flag)`. Neu: Stundenzettel (Stempel-Berechtigung),
  Zertifikate (ab Kolonnenführer), Kiosk (admin, Pfad `/kiosk/verwaltung`). Die Tab-Leiste scrollt
  jetzt horizontal (`overflow-x-auto`), weil sie für Admins ohnehin breiter als 1440 px ist.
- `ProtectedRoute` hat `moduleFlag?: ModuleFlag` und `ausweichRoute?: string` (Default `/antraege`):
  abgeschaltet und geladen → Umleitung. Gated: `/stundenzettel`, `/kiosk/verwaltung`, `/zertifikate`
  sowie die bestehenden `/teams`, `/auftraege`, `/schichtplan`, `/dashboard`, `/time-tracking`
  (Stempeluhr aus → Ausweich `/stundenzettel`, ist die auch aus → `/antraege`; keine Schleife, weil
  `/antraege` nie gegated ist).
- `ModuleGuide.flag?: ModuleFlag`: `/hilfe` blendet Anleitungen abgeschalteter Module aus (die
  fünf bestehenden Einträge für Dashboard, Zeiterfassung, Kolonnen, Aufträge und Schichtplan tragen
  ihr Flag bereits).

### Hilfe-Teildateien (alle)

```ts
import type { ModuleGuide, FaqItem } from './helpContent';
export const MODULE_GUIDES_MS13_A: ModuleGuide[] = [...];   // je Route ein Eintrag
export const FAQ_ITEMS_MS13_A: FaqItem[] = [...];
export const TOOLTIPS_MS13_A: Record<string, { title: string; text: string }> = {...};
```

Je Modul ein `ModuleGuide` mit 3–5 Schritten in der Sprache eines Nutzers, der das Modul zum
ersten Mal öffnet. Die Hilfe muss benennen: Restrisiko der 4-stelligen PIN am Gemeinschaftsterminal,
und dass die Pausenautomatik die Soll-Pause dokumentiert, aber die tatsächliche Gewährung durch
den Arbeitgeber nicht ersetzt.

### Bildnachweise (Screenshot-Dateien unter `visual-proof/`)

Desktop 1440×900 und mobil (Pixel 7). Mindestens je Seite: gefüllt, leer, Fehler.

| Eigentümer | Dateien |
|---|---|
| A | `ms13-onboarding`, `ms13-onboarding-mobil`, `ms13-stundenzettel-matrix`, `ms13-stundenzettel-matrix-mobil`, `ms13-stundenzettel-inbox`, `ms13-stundenzettel-stempelkonflikt`, `ms13-branchen-einstellungen` |
| B | `ms13-kiosk-ident`, `ms13-kiosk-ident-mobil`, `ms13-kiosk-status`, `ms13-kiosk-auftrag`, `ms13-kiosk-sperre`, `ms13-kiosk-verwaltung`, `ms13-kiosk-badge` |
| C | `ms13-hinweise`, `ms13-hinweise-mobil`, `ms13-hinweise-leer`, `ms13-hinweise-einstellungen`, `ms13-zertifikate`, `ms13-zertifikate-mobil` |

## 8. Test-Plan

| Ebene | Was | Wer |
|---|---|---|
| Reine Logik | Preset-Matrix/Flag-Vereinigung, Stundenzettel-Summen/Validierung, PIN-Regeln/HMAC, Pausenplanung (Grenz-/Split-/Überspring-Fälle), Hinweisregeln | A, B, C |
| Router | Authentifizierung/Rollen, Mandanten-Isolation, 409/422/404-Pfade, Audit-Aufruf, PDF-Header | A, B, C |
| Recalc | Stundenzettel-Tag erzeugt `quelle = "manuell"`; Stempel-Tag gewinnt; Storno rechnet zurück | Integration |
| Statisch | `test_model_*`, `test_router_importierbar`, `test_layer_contracts`, `test_public_paths`, `test_migration_chain` | Integration |
| Frontend | vitest je Komponente/Service (eigene Dateien), tsc, eslint, build | A, B, C, Integration |
| Visuell | Playwright-Screenshots plus Sichtung, danach Kritiker-Sichtung ohne Kontext | alle, Integration |

## 9. Bekannte Grenzen und Folgearbeit

- DSGVO-Export und -Löschung (`gdpr_deletion.py`, `gdpr_export.py`) kennen die neuen Tabellen
  noch nicht; Löschungen laufen über FK CASCADE.
- `app/models/tenant.py` ist mit 400 Zeilen über dem 300-Zeilen-Signal. Auslagerung von
  `TenantSettings` in ein eigenes Modul (mit Re-Export) ist offen.
- `maschinen`-Flag ohne Verbraucher bis MS 9.
- Fremdbefund MS 9 (nicht behoben, gemeldet): zweiter Alembic-Head und `qualifikationen`-Tabellen-Kollision;
  `schichtplan.router` ist in `api.py` doppelt eingehängt.
