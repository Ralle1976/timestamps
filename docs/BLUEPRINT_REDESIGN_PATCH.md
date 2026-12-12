# Blueprint-Redesign-Patch — Stage 2 (2026-12-10)

**Status:** Verbindlicher Stage-2-Patch. Ersetzt die in §0.3 genannten
Abschnitte von `ENTERPRISE_BLUEPRINT.md`, `RBAC_MATRIX.md`, `SPEC_WALL.md`
und `DESIGN.md`. Kein Produktivcode, kein Deployment.

**Auftrag:** Drei Architektur-Korrekturen vor Stage 3:

1. **Ein Login, Selbst-Stempeln im Workspace** — die 403-Blockade
   (`app/core/stempel_gate.py:40-50`) und die tote `darf_stempeln()`-Logik
   werden durch ein Rollen-/Flag-Modell ersetzt, in dem jede berechtigte
   Person mit **einem** Konto im Backoffice stempeln darf.
2. **Branche & Schichtplan als Domäne** — Schluss mit Placebo-Flags und
   ungedeckten `SchichtZyklusFehler`-500ern; typisiertes Muster,
   Vorlagen-Editor, Vorschau, Konfliktprüfung, serverseitige Pflichtregeln,
   plus verbindliche Fixes für `P0-6` bis `P0-11`.
3. **Anti-Slop-UI/UX-Redesign** — ein implementierbares
   Handwerk-/Bau-Cockpit-Designsystem mit Tokens, 44px-Zielen,
   WCAG-AA-Kontrast und einer harten Slop-Veto-Liste.

**Geltung:** Die Entscheidungen in §0.4 gelten, solange der Auftraggeber
nicht widerspricht. Offene Punkte stehen in §6.3 mit Default.

**Zero-Leak:** Alle Beispiele sind synthetisch. Keine Kunden-, Lohn- oder
Personendaten, keine Secrets, keine Zugangsdaten.

---

## 0. Einordnung

### 0.1 Quellen und Prüfbasis

| Quelle | Verwendung |
|---|---|
| `docs/ENTERPRISE_BLUEPRINT.md` | Zielbild, Bausteine A–F, §10 Entscheidungen |
| `docs/BLUEPRINT_EGM_VETO.md` | Stage-2-Veto, P0-6…P0-11, §7 Maßnahmenreihenfolge |
| `docs/RBAC_MATRIX.md` | Rollenmatrix, Kontentrennung |
| `docs/SPEC_WALL.md` | Bauumfang V1, Security-Grenzen |
| `docs/GAP_AUDIT.md` | Ist-Befunde P0-1…P2-20 |
| `docs/DATA_MODEL.md` | Entitäten, Konten, Zuschläge |
| `zeitralle/backend/app/` | Ist-Code, Zeilennummern in §1.1/§2.1 |
| `zeitralle/frontend/src/` | Ist-UI, Tokens, Hooks |
| `~/.agents/skills/{anti-slop-design,hallmark,unslop,ui-ux-pro-max}` | Design-Floor und Prüfkriterien |
| `~/.agents/skills/reflective-planning` | Vier-Linsen-Reflexion in §5 |

### 0.2 Was dieser Patch nicht tut

- Er ändert **keinen** Produktivcode und keine Migration.
- Er führt **kein** Deployment aus (kein `deploy_project`, kein Push auf
  `main`).
- Er ersetzt keine Rechtsberatung. §3b EStG, ArbZG, BetrVG und GoBD sind
  benannt, nicht rechtlich gewürdigt.
- Er misst keine Laufzeit. Alle Performance-Aussagen sind Zielwerte.

### 0.3 Was ersetzt wird

| Dokument | Abschnitt | Wirkung |
|---|---|---|
| `ENTERPRISE_BLUEPRINT.md` | C.1 (Lizenz-/Kontenmodell) | Rollen- und Stempelspalte korrigiert |
| `ENTERPRISE_BLUEPRINT.md` | C.2 (Der stempelnde Admin) | Zwei-Konten-Regel **aufgehoben**, Ein-Konto-Modell |
| `ENTERPRISE_BLUEPRINT.md` | B.2 (Mandanten-/Branchen-Schalter) | Pflichtregel-Ebene ergänzt |
| `ENTERPRISE_BLUEPRINT.md` | §13 (Stage-2-Gegenprüfung) | Patch-Ergebnis angehängt |
| `RBAC_MATRIX.md` | §1.1, §1.2, §3.1 | „Stempelt?" und Kontentrennung nachgezogen |
| `SPEC_WALL.md` | §1.1, S4 | Kontotypen → Rechtebündel |
| `DESIGN.md` | gesamt | Ziel-Tokens v2 (Stage-3-Vertrag) |

### 0.4 Entscheidungsregister

| ID | Entscheidung | Status | Begründung (kurz) |
|---|---|---|---|
| **D-R1** | **Eine Person = ein Konto.** Selbst-Stempeln ist ein Recht am Konto, kein Kontotyp. | entschieden | Zwei Konten erzeugen Schattenkonten, geteilte Passwörter und Supportlast; der Markt führt ein Konto je Person. |
| **D-R2** | Lizenz = benannter Nutzer mit Rechtebündeln. Selbst-Stempeln ist in jedem Bündel enthalten, keine zweite Lizenz. | entschieden | Die alte Zwei-Lizenz-Logik war an die Zwei-Konten-Regel gekoppelt; ohne sie ist sie nicht haltbar. |
| **D-R3** | DB-CHECK `check_backoffice_kein_stempel` wird **entfernt**; ein engerer CHECK `check_readonly_kein_stempel` bleibt. | entschieden | Die alte Sperre ist die technische Ursache der 403-Blockade. `pruefer_readonly` bleibt hart ausgeschlossen. |
| **D-R4** | „Disponent" ist **keine neue Rolle**, sondern die Anzeige für `projektleiter` (Disposition/Einsatzplanung). | entschieden (ℹ️ Annahme) | Das Rollen-Enum hat sechs Werte; ein neues Enum ohne Migrationsbedarf wäre Overengineering. |
| **D-R5** | Branchen-Presets steuern weiter die **UI-Komplexität** (fail-open). Zusätzlich gibt es **Pflichtregeln** (fail-closed), die nur verschärfen, nie Gesetzesminimum unterschreiten. | entschieden | Trennt Konfiguration und Sicherheit (Blueprint B.1); macht Branche zur Domäne statt zum Toggle. |
| **D-R6** | `muster` bleibt als kanonischer String gespeichert, wird aber **typisiert geparst** (Segmente) und vor dem Speichern validiert. | entschieden | Rückwärtskompatibel, ohne eine zweite Wahrheit in der DB. |
| **D-R7** | Domänenfehler erben von **einem** `FachFehler` mit `fehler_code`; ein globaler Handler mappt auf 4xx. Kein Domänenfehler wird 500. | entschieden | Behebt die Fehlerklasse, nicht nur den Einzelfall `SchichtZyklusFehler`. |
| **D-R8** | CRDT-Stack wird **gelöscht**, nicht verdrahtet. | entschieden | Toter Code mit eigener `Base`, Simulation statt Sync; die funktionierende Outbox bleibt. |
| **D-R9** | `muschutz`-Router wird **gelöscht**, bis ein echter MuSchG-Service mit JArbSchG-Wächter existiert. | entschieden | Latenter Cross-Tenant-IDOR auf Art.-9-Daten; Nicht-Mounten ist keine Sicherheitsentscheidung, Löschen ist eine. |
| **D-R10** | UI-Richtung: **Handwerk-/Bau-Cockpit**, warme Stein-Neutrale, Safety-Orange als einziger Akzent, DIN-nahe Schrift, 1px-Kanten, 4/6/8px-Radien. | entschieden | Unterscheidbar von generischem SaaS-Blau; passt zu Baustelle, Planunterlagen, Prüfprotokoll. |

---

## 1. Arbeitspaket A — Ein Login, Selbst-Stempeln im Workspace

### 1.1 Ist-Befund (belegt)

| Befund | Beleg | Wirkung |
|---|---|---|
| Gate blockiert jede Backoffice-Rolle | `app/core/stempel_gate.py:40-50` | `403 „Verwaltungsrollen haben keinen Stempel-Zugang"` — auch bei `erfasst_eigene_zeit=true` |
| Flag allein reicht nicht | `app/core/stempel_gate.py:27-38` | Ohne Flag ebenfalls `403` |
| `darf_stempeln()` ist im Backend ohne Aufrufer | `app/models/rollen.py:50-58`; `grep -rn "darf_stempeln" app/` → nur Definition | Zweite Wahrheit neben dem Gate; nur Tests rufen sie |
| DB-CHECK erzwingt die Trennung | `app/models/mitarbeiter.py:291-295` (`check_backoffice_kein_stempel`) | Ein Admin mit Flag kann gar nicht angelegt werden |
| Frontend spiegelt die Regel | `frontend/src/hooks/useAuth.ts:26,46` (`canStampTime = flag && !backoffice`) | Stempel-UI wird auch bei Flag ausgeblendet |
| Startroute trennt die Welten | `frontend/src/types/api.ts:82-84` (`/cockpit` vs. `/dashboard`) | Ein Admin landet im Cockpit und hat dort keine Stempel-Fläche |
| Stempel-Endpunkte hängen am Gate | `app/routers/zeiterfassung_secure.py:81-86`; `app/routers/stundenzettel.py:79,135,190,235` | Clock-in und Stundenzettel sind für Backoffice unerreichbar |
| Tests zementieren die alte Regel | `backend/tests/unit/test_ms11_admin_trennung.py:45-57` | `admin + flag` muss `False` sein; `None + flag` muss `True` sein |

**Kern des Problems:** Die Sperre ist nicht „ein Bug", sondern eine
**Architekturentscheidung aus MS 11** (Zwei-Konten-Trennung). Sie wird jetzt
bewusst durch D-R1 ersetzt. Ohne diese Entscheidung wäre jede Lockerung ein
Sicherheitsbruch; mit ihr braucht es **Ersatzkontrollen** (§1.4).

### 1.2 Zielmodell: Identität statt Kontotyp

**Regel in einem Satz:** Jede aktive Person mit `erfasst_eigene_zeit=true`
darf ihre **eigene** Arbeitszeit stempeln — unabhängig von ihrer Rolle.
Ausgeschlossen sind nur Rollen, die per Definition nicht schreiben
(`pruefer_readonly`), und Konten ohne Flag.

| Rolle | Anzeige | Selbst-Stempeln | Default `erfasst_eigene_zeit` | Begründung |
|---|---|---|---|---|
| `admin` | Verwaltung · Administration | ◐ optional | `false` (opt-in) | Inhaber/Geschäftsführung arbeitet oft mit; Flag ist eine persönliche Entscheidung |
| `projektleiter` | Projektleitung / **Disposition** | ◐ optional | `false` (opt-in) | „Disponent" aus dem Auftrag = diese Rolle (D-R4) |
| `sachbearbeiter_lohn` → `lohn_uebertraeger` | Lohn | ◐ optional | `false` (opt-in) | Lohn-Sachbearbeitung ist ein Arbeitsplatz wie jeder andere |
| `freigeber` (neu) | Freigabe | ◐ optional | `false` (opt-in) | Freigabe ist eine Zusatzfunktion, kein Personenmerkmal |
| `stempel_pruefer` (neu) | Stempelprüfung | ◐ optional | `false` (opt-in) | Prüft fremde Stempel; eigene bleiben eigene |
| `pruefer_readonly` | Prüfer (read-only) | **nein** | `false` | Read-only ist eine Schreibgrenze, keine Rollenlaune |
| `kolonnenfuehrer` | Kolonnenführung | ● ja | `true` | Feld-Rolle, stempelt als Hauptfunktion |
| `mitarbeiter` | Mitarbeiter | ● ja | `true` | Feld-Rolle |

Legende: ● Default an, ◐ opt-in, — nie.

**Kein Zweitkonto, kein Kontowechsel, keine Zweit-App.** Der Wechsel
zwischen „verwalten" und „eigene Zeit" ist ein **Kontextwechsel in der
Oberfläche**, kein Identitätswechsel.

### 1.3 Technisches Zielmodell

#### 1.3.1 `darf_stempeln()` wird die einzige Quelle

```python
# app/models/rollen.py (Ziel)
def darf_stempeln(rolle: Optional[str], erfasst_eigene_zeit: bool) -> bool:
    """Selbst-Stempeln: Flag UND keine reine Lese-Rolle.

    Die Backoffice-Rolle blockiert NICHT mehr. Die Trennung von Verwaltung
    und Stempelung passiert ab hier auf der Ebene der Rechte pro Endpunkt
    und über Vier-Augen bei Freigaben, nicht über den Kontotyp.
    """
    if not erfasst_eigene_zeit:
        return False
    return rolle != MitarbeiterRolle.PRUEFER_READONLY.value
```

- `ist_backoffice_rolle()` bleibt — aber nur für **Startroute, Navigation
  und Cockpit-Default**, nicht für die Stempel-Berechtigung.
- `STANDARD_STEMPEL_ROLES` bleibt — als Default-Regel beim Anlegen, nicht
  als Recht.
- `BACKOFFICE_ROLLEN_SQL` entfällt; ersetzt durch
  `NICHT_STEMPEL_ROLLEN_SQL = "'pruefer_readonly'"`.

#### 1.3.2 Gate

```python
# app/core/stempel_gate.py (Ziel)
from app.models.rollen import darf_stempeln

async def require_stempel_berechtigung(
    current_user: TokenPayload = Depends(get_current_user),
) -> None:
    m = current_user.mitarbeiter
    if m is None or not darf_stempeln(m.rolle, m.erfasst_eigene_zeit):
        logger.warning("clockin_blocked", user_id=..., tenant_id=..., rolle=...)
        raise HTTPException(403, detail={
            "fehler_code": "SELBST_STEMPELN_NICHT_FREIGEGEBEN",
            "hinweis": "Selbst-Stempeln ist für dieses Konto nicht aktiviert.",
            "aktion": "/einstellungen/meine-zeit",
        })
```

Das Gate prüft **keine** Backoffice-Rolle mehr. Es bleibt serverseitig, wird
auf jedem Stempel-Endpunkt erzwungen und ist die einzige Wahrheit; das
Frontend blendet nur zusätzlich aus.

#### 1.3.3 DB-Migration

| Schritt | SQL / Alembic | Begründung |
|---|---|---|
| 1 | `ALTER TABLE mitarbeiter DROP CONSTRAINT check_backoffice_kein_stempel;` | Hebt die alte Kontotyp-Sperre auf |
| 2 | `ALTER TABLE mitarbeiter ADD CONSTRAINT check_readonly_kein_stempel CHECK (NOT (erfasst_eigene_zeit AND rolle = 'pruefer_readonly'));` | Enge, unmissverständliche Schreibgrenze bleibt |
| 3 | Keine Massen-Updates an `erfasst_eigene_zeit` | Bestandskonten behalten ihren Wert; Admins bleiben `false`, bis sie opt-in wählen |
| 4 | Audit-Trigger/Service für Flag-Änderungen | Wer sein eigenes Stempelrecht aktiviert, ist nachvollziehbar |

**Reihenfolge:** Migration vor Code-Rollout. Ein alter Code mit neuer DB
(Check weg) ist unkritisch; ein neuer Code mit alter DB (Check aktiv) würde
beim Aktivieren eines Admin-Flags mit `23514` scheitern. Deshalb:
`expand → migrate → deploy code → contract` (der CHECK wird erst in der
letzten Phase ersetzt).

#### 1.3.4 API-Vertrag (eigene Zeit)

| Endpunkt | Methode | Guard | Regel |
|---|---|---|---|
| `/zeiterfassung/clockin` | POST | `get_current_user` + `require_stempel_berechtigung` | `user_id` ausschließlich aus dem Token; kein Body-Feld |
| `/zeiterfassung/meine/einstellungen` | PUT | `get_current_user` | Darf `erfasst_eigene_zeit` **nur für sich** setzen; Audit `aktion="stempel_recht_geaendert"` |
| `/zeiterfassung/meine/status` | GET | `get_current_user` | Eigener Status; keine fremden IDs |
| `/stundenzettel/*` | GET/PUT | Gate wie bisher | Eigene Blätter; Fremdzugriff bleibt Rollenrecht |

**Fehlercodes statt Prosa:**

| Code | HTTP | Bedeutung |
|---|---|---|
| `SELBST_STEMPELN_NICHT_FREIGEGEBEN` | 403 | Flag aus oder Read-only-Rolle |
| `STEMPEL_KONTO_INAKTIV` | 403 | `is_active=false` |
| `STEMPEL_KONFLIKT_OFFEN` | 409 | Es läuft bereits eine offene Stempelung |
| `NACHBUCHUNG_ZU_ALT` | 422 | Siehe P0-8 (§2.6.3) |

#### 1.3.5 Frontend-Vertrag

| Ort | Änderung |
|---|---|
| `useAuth.ts` | `canStampTime = darfStempeln(rolle, flag)` — gespiegelte Regel, keine Sonderlogik |
| `/cockpit` | Panel **„Meine Zeit"** in der rechten Kontextspalte: Status, laufende Dauer, eine Primäraktion |
| `/dashboard` | Bleibt für Feld-Rollen; dieselbe Komponente, größere Fläche |
| `/time-tracking` | Für alle Flag-Träger erreichbar; keine Rollen-Route mehr |
| Startroute | Bleibt rollenbasiert (`/cockpit` vs. `/dashboard`), aber beide enthalten „Meine Zeit" |
| Kontextbanner | Nur bei Backoffice + Flag: „Sie stempeln als *Name* — nicht für andere." |
| Kiosk | Unverändert getrenntes Terminal (Badge/PIN), kein Teil des Ein-Login-Modells |

### 1.4 Ersatzkontrollen (die eigentliche Sicherheitsgrenze)

Die Zwei-Konten-Regel war eine **Trennung durch Identität**. Sie wird
ersetzt durch **Trennung durch Recht und Verfahren**. Diese Kontrollen sind
nicht optional; ohne sie ist D-R1 nicht vertretbar.

| # | Bedrohung | Kontrolle | Durchsetzung |
|---|---|---|---|
| K-1 | Admin stempelt und genehmigt die eigene Zeit | **Vier-Augen:** `geprueft_von != erstellt_von`; `festgeschrieben_von != geprueft_von`; eigene Monatsstufe nie selbst | Service + DB-Constraint; Tests |
| K-2 | Admin korrigiert eigene Rohstempel | Eigene Stempel sind **unveränderlich**; Korrektur nur als Antrag mit anderem Entscheider | `zeiteintrag`-Trigger/Service; Audit |
| K-3 | Admin nutzt Stempelkontext für Verwaltungsdaten | Stempel-Endpunkte liefern **nur eigene** Daten; keine administrative Query im selben Handler | Endpunkt-Segregation, keine gemeinsamen Service-Pfade |
| K-4 | Lohn-Export durch Stempelrolle | Lohn-Export hängt an der Lohn-Kette, nie am Stempel-Flag | `require_*` der Lohn-Routen (P0-1) |
| K-5 | Nachträgliche Manipulation | `erfasst_am`, `empfangen_am`, Geräte-ID, Audit-Snapshot; Rohdaten unveränderlich | P0-8; GoBD-Kette |
| K-6 | Stilles Umstellen des eigenen Flags | Flag-Änderung auditiert; Tenant-Admin kann Flag zentral sperren | Audit + optionales `stempel_recht_gesperrt` |
| K-7 | Kolonnenführer stempelt für andere | `clockin` hat kein `mitarbeiter_id`-Feld; Fremdstempel nur über Kiosk/Admin-Pfad mit eigener Audit-Aktion | Schema + Handler |

**Bewusst akzeptiert:** Ein kompromittiertes Admin-Token kann sowohl
verwalten als auch selbst stempeln. Das ist die inhärente Folge von D-R1.
Die Kontrollen verhindern **stille** Vorteilsnahme, nicht jede Handlung
eines kompromittierten Kontos. Wer das nicht akzeptiert, braucht
Step-up-Authentisierung für Verwaltungsaktionen (Passkey erneut), nicht
zwei Konten.

### 1.5 Lizenz- und Preismodell (D-R2)

| | **Bündel „Verwaltung"** | **Bündel „Selbst-Zeit"** |
|---|---|---|
| Enthalten | Verwalten, prüfen, freigeben, Lohn übertragen | Eigenes Stempeln, eigene Zeiten, eigene Anträge |
| Preisanker | 35–70 €/Nutzer | 5–9 €/Nutzer |
| Konto | **dasselbe Konto** | **dasselbe Konto** |
| Zählung | benannter Nutzer | benannter Nutzer |

**Die Regel:** Ein Konto kann beide Bündel tragen. Die Stempel-Bündel ist
kein separater Account und keine separate Lizenz; sie ist ein Recht, das
im Preis des Verwaltungs-Bündels enthalten ist, wenn die Person auch
stempelt. Wer nur stempelt, kauft nur das Stempel-Bündel.

**Konsequenz für den Vertrieb:** Der Satz „ein stempelnder Admin braucht
einen zweiten Account" fällt aus dem Verkaufsgespräch. Das ist eine
Preisentscheidung, keine technische — sie ist in §6.3 O-2 als
Auftraggeber-Entscheidung markiert.

### 1.6 Arbeitspakete A (Stage 3)

| ID | Paket | Dateien | DoD | Tests |
|---|---|---|---|---|
| **W-A1** | DB-Migration | neue Alembic-Revision | CHECK ersetzt, keine Datenänderung, Down-Migration vorhanden | Migration up/down auf Test-DB; `23514`-Fall schlägt nicht mehr zu |
| **W-A2** | Gate & Rollenlogik | `core/stempel_gate.py`, `models/rollen.py` | `darf_stempeln` einzige Quelle; Backoffice blockiert nicht; Read-only blockiert | Unit: alle 8 Rollen × Flag; bestehender MS-11-Test **umgeschrieben** |
| **W-A3** | Endpunkte & Audit | `routers/zeiterfassung_secure.py`, `stundenzettel.py`, `schemas` | Eigenes Flag setzbar; Audit; keine Fremd-ID im Body | API: Selbst-Flag, Fremd-Flag 403, Read-only 403, inaktiv 403 |
| **W-A4** | Cockpit-Panel | `CockpitPage.tsx`, `useAuth.ts`, neue `MeineZeitPanel.tsx` | Ein Login, eine Primäraktion, Kontextbanner, 44px | Component + Playwright: Admin stempelt im Cockpit |
| **W-A5** | Tests & Doku | `tests/unit`, `tests/security`, Hilfe | Alte Regel-Tests ersetzt; Hilfe „Meine Zeit im Cockpit" | `pytest`, `vitest`, Hilfe-Eintrag vorhanden |
| **W-A6** | Rollout | Tenant-Flag `self_stamp_enabled` (Default an) | Bestandskonten unverändert; Notfall-Aus per Tenant | Smoke: Flag aus → 403 mit Code |

**Abnahmekriterium für A:** Ein `admin` mit `erfasst_eigene_zeit=true`
stempelt im Cockpit mit **einem** Login; ein `pruefer_readonly` mit Flag
erhält `403 SELBST_STEMPELN_NICHT_FREIGEGEBEN`; ein Admin kann seinen
eigenen Monat nicht selbst freigeben.

### 1.7 Risiken A

| Risiko | Wirkung | Mitigation |
|---|---|---|
| Bestandskunden haben Admin-Flag durch Alt-Backfill | Plötzlich stempelnde Admins | Default bleibt `false`; Flag ist opt-in; Rollout-Flag pro Tenant |
| Vier-Augen fehlt im Monatsabschluss (P2-17) | D-R1 wird sofort angreifbar | K-1 **vor** W-A4 umsetzen; sonst A nicht ausliefern |
| Frontend und Backend driften | UI zeigt Stempel, API 403 | Gemeinsame Regel als generierter Typ/Contract-Test |
| Support: „Warum sehe ich Stempeln nicht?" | Ticketlast | Hilfe-Eintrag + Flag-Status im Profil sichtbar |

---

## 2. Arbeitspaket B — Branche & Schichtplan als Domäne

### 2.1 Ist-Befund (belegt)

| Befund | Beleg | Wirkung |
|---|---|---|
| Presets sind reine UI-Flags | `app/services/branchen_presets.py:8-9` (Docstring), `:149-156` | Keine fachliche Pflichtregel; ausgeblendete Route bleibt erreichbar |
| Frontend fail-open | `frontend/src/hooks/useModuleFlags.ts:27` (`flags[flag] !== false`) | Netzwerkfehler zeigt alle Module |
| Kein serverseitiges Modul-Gate | Veto §1.7; nur `aussendienst_pro_aktiv` prüft serverseitig | Flags sind keine Grenze — bewusst, aber Branche braucht eine zweite Ebene |
| Muster ist Freitext | `frontend/src/components/schichtplan/StammdatenSektion.tsx:39,134`; `services/schichtzyklus_engine.py:63-81` | Tippfehler werden erst beim Speichern/Planen entdeckt |
| 422 nur beim Anlegen | `routers/schichtplan.py:151-154` | `create_zyklus` fängt `SchichtZyklusFehler` |
| 500 im Plan-Pfad | `routers/schichtplan.py:256-259` fängt nur `SchichtplanFehler`; `SchichtZyklusFehler` ist eine **Schwesterklasse** (`services/schichtzyklus_engine.py:28`, `services/schichtplan_service.py:42`) | Alt-Zyklus mit ungültigem Muster oder `von < zyklus_startdatum` → 500 |
| 500 im Zuschlagspfad | `routers/schichtplan.py:397-414` ohne `try`; `services/schicht_zuschlaege.py:71,78` | §3b-Feed bricht bei einem einzigen Alt-Zyklus |
| Kein Vorschau-/Validierungsendpunkt | `routers/schichtplan.py` (nur CRUD + Plan) | Kein Weg, ein Muster vor dem Speichern zu prüfen |
| Keine Konfliktprüfung | `services/schichtplan_service.py` | Doppelzuordnung, Ruhezeit, Qualifikation, Besetzung ungeprüft |
| P0-6…P0-11 offen | `docs/BLUEPRINT_EGM_VETO.md` §1.4, §1.6, §2.10 | Lohn-, Offline- und Security-Pfad fehlerhaft |

**Kern des Problems:** Es gibt zwei Ebenen, die vermischt werden:
**UI-Komplexität** (darf fail-open sein) und **fachliche Pflicht**
(muss fail-closed sein). Der Patch trennt sie.

### 2.2 Zielmodell: zwei Ebenen, ein Profil

```text
BranchenProfil (versioniert, unveränderlich je Version)
├── ui_module: { kolonnen, maschinen, gaeb, schichtplan, ... }   → fail-open
└── pflichtregeln: [ R-01, R-02, ... ]                          → fail-closed
        │
        ├── Klasse L (Legal): ArbZG/JArbSchG/MuSchG-Minimum, nicht unterschreitbar
        └── Klasse B (Branch): branchentypische Zusatzregel, tenant-überschreibbar
```

**Die Regel:** Ein Preset darf **nie** eine Legal-Regel abschalten. Es darf
sie verschärfen (z. B. 12 h Ruhezeit statt 11 h) und Branch-Regeln setzen.
Ein Tenant darf Branch-Regeln überschreiben, Legal-Regeln nur verschärfen.

**Wirksame Sicht je Tenant:**

```python
class WirksameRegel(BaseModel):
    id: str                  # "R-02"
    version: int
    klasse: Literal["L", "B"]
    stufe: Literal["hinweis", "warnung", "block"]
    parameter: dict[str, JsonValue]
    quelle: Literal["legal", "preset", "tenant"]
    rechtsgrundlage: str | None
    wirksam_ab: date | None
```

### 2.3 Datenmodell

| Entität | Felder | Zweck |
|---|---|---|
| `branchen_profil` | `id`, `version`, `name`, `ui_module JSONB`, `pflichtregeln JSONB`, `status` (`draft`/`active`/`retired`), `veroeffentlicht_am` | Versioniertes Preset; alte Versionen bleiben lesbar |
| `tenant_branchen_profil` | `tenant_id`, `profil_id`, `profil_version`, `regel_overrides JSONB`, `gewaehlt_am`, `gewaehlt_von` | Wirksame Wahl je Tenant; Audit |
| `schicht_zyklus` (Erweiterung) | `muster` (kanonisch), `muster_roh` (Alt), `muster_segmente JSONB`, `validierungsstatus` (`ok`/`legacy_ungueltig`/`reparatur_offen`), `validiert_am` | Kein 500 bei Alt-Daten; Reparatur sichtbar |
| `schicht_muster_vorschau` | kurzlebig, `validierung_id`, `tenant_id`, `muster`, `parameter_hash`, `erstellt_am`, `gueltig_bis` | „Vorschau = Speichern"-Garantie |
| `zuschlag_satz` | `tenant_id`, `zeitart`, `satz_prozent`, `grundlohn_quelle`, `grundlohn_stunde`, `cap_stunde`, `wirksam_ab` | P0-7 |
| `zuschlag_berechnung` | `tenant_id`, `mitarbeiter_id`, `periode`, `zeitart`, `minuten`, `basis_stunden`, `betrag`, `gedeckelt` | P0-7, persistiert |
| `lohnart_mapping` | `tenant_id`, `zeitart`, `zielsystem`, `lohnart`, `bezeichnung` | Ein Vertrag, ein Mapping |

**Kein Regel-DSL.** Die Regeln sind typisierte Python-Validatoren mit
ID und Parameter; die DB hält nur Parameter und Versionen. Ein
generischer JSON-Ausdrucksbaum wäre Overengineering und ein
Sicherheitsrisiko (Evaluator).

### 2.4 Regelkatalog (Auszug, verbindlich)

| ID | Klasse | Regel | Parameter | Stufe | Rechtsgrundlage |
|---|---|---|---|---|---|
| **R-01** | B | Jede aktive Schichtgruppe hat einen gültigen Zyklus | – | block | – |
| **R-02** | L | Ruhezeit zwischen Schichten | `stunden >= 11` | block | ArbZG §5 |
| **R-03** | L | Tägliche Arbeitszeit | `stunden <= 10` | block | ArbZG §3 |
| **R-04** | L | Pausen | `ab_6h=30min`, `ab_9h=45min` | block | ArbZG §4 |
| **R-05** | L | Nachtfenster getrennt führen | `arbzg=23-06`, `3b=20-04` | block | ArbZG §2, §3b EStG |
| **R-06** | B | Sonntagsarbeit | `erlaubt`, `ausgleich_pflicht` | block/warn | ArbZG §9 |
| **R-07** | B | Feiertagsarbeit | `erlaubt`, `ausgleich_pflicht` | block/warn | ArbZG §9 |
| **R-08** | B | Fahrzeit getrennt erfassen | `pflicht_ab_standortwechsel=true` | warn | – |
| **R-09** | B | Stundenzettel-Modus | `stempeluhr`/`vertrauensarbeitszeit` | block bei Konflikt | – |
| **R-10** | B | Bezahlte Kurzpausen | `max_minuten=15` | hinweis | – |
| **R-11** | B | Qualifikation bei Schichtzuordnung | `pflicht=true` | block | – |
| **R-12** | B | Kolonne für Feldbuchung | `pflicht=true` | warn | – |
| **R-13** | B | §3b-Sätze vor Lohn-Export | `pflicht=true` | block | §3b EStG |
| **R-14** | B | Jahresarbeitszeitkonto | `pflicht=true` | warn | – |

**Preset-Matrix (Default, nicht Gesetz):**

| Regel | `bau_handwerk` | `industrie_schicht` | `gastro_pflege` | `buero_agentur` | `einzelbetrieb` |
|---|---|---|---|---|---|
| R-01 | – | ● | ● | – | – |
| R-02…R-05 | ● | ● | ● | ● | ● |
| R-06/R-07 | ◐ | ● | ● | ○ | ○ |
| R-08 | ● | – | – | – | – |
| R-09 | stempeluhr | stempeluhr | stempeluhr | wahlbar | stempeluhr |
| R-10 | – | – | ● | – | – |
| R-11 | – | ● | ● | – | – |
| R-12 | ● | ● | – | – | – |
| R-13 | – | ● | ● | – | – |
| R-14 | – | ● | – | – | – |

**Validierung des Regelwerks beim Speichern (fail-closed):**

| Fehler | Code | HTTP |
|---|---|---|
| Regel verlangt Modul, das per Flag aus ist | `REGEL_MODUL_KONFLIKT` | 422 |
| Parameter unterschreitet Legal-Minimum | `REGEL_UNTER_MINIMUM` | 422 |
| Zwei Regeln widersprechen sich (z. B. Vertrauensarbeitszeit + Stempeluhrpflicht) | `REGEL_WIDERSPRUCH` | 422 |
| Unbekannte Regel-ID/Version | `REGEL_UNBEKANNT` | 422/409 |

### 2.5 Schichtplan: typisiertes Muster, Vorschau, Konfliktprüfung

#### 2.5.1 Kanonische Grammatik

```ebnf
muster      = segment, { "-", segment } ;
segment     = anzahl, token ;
anzahl      = ("1"…"9"), { "0"…"9" } ;        (* 1..99 *)
token       = "F" | "S" | "N" | "WE" | "FREI" ;
```

- Gesamtlänge: 1…366 Tage; Segmente: 1…24.
- Kanonisch: Großbuchstaben, keine Leerzeichen, genau ein Bindestrich
  zwischen Segmenten, keine führenden Nullen.
- Akzeptiert **nicht**: `2f`, `2 F`, `2F-`, `-2F`, `2F--2S`, `2F,2S`,
  `2-2-2-4`, `2F/2S`, `F`, `0F`, `100F`.
- `FREI` ist ein Token, kein Sonderfall; die Reihenfolge bleibt erhalten.

#### 2.5.2 Validierungspipeline

| Stufe | Prüfung | Ergebnis |
|---|---|---|
| 1 | Syntax/Grammatik | `MUSTER_*` |
| 2 | Semantik: Token → `SchichtDefinition` des Mandanten | `SCHICHT_DEFINITION_FEHLT` |
| 3 | Kalender: Länge, Startdatum, Offset | `MUSTER_ZU_LANG`, `OFFSET_AUSSERHALB` |
| 4 | Konflikte (C-01…C-14) | `KONFLIKT_*` |
| 5 | Legal/Branch-Regeln (R-01…R-14) | `REGEL_*` |
| 6 | Vorschau 28 Tage | immer, wenn 1–3 bestehen |

#### 2.5.3 Fehlervertrag

```json
{
  "fehler_code": "MUSTER_TOKEN",
  "feld": "muster",
  "position": 4,
  "wert": "2X",
  "hinweis": "Unbekannter Token 'X'. Erlaubt: F, S, N, WE, FREI.",
  "beispiel": "2F-2S-2N-4FREI",
  "dokumentation": "/hilfe/schichtplan#muster"
}
```

- **422** für Validierungsfehler (kein Speichern).
- **409** für Konflikte mit vorhandenen Daten (Doppelzuordnung,
  Vorschau abgelaufen).
- **400** nur für kaputte Requests (fehlendes Feld, falscher Typ).
- **500** ist für Domänenfehler verboten. D-R7 setzt das technisch durch:
  `FachFehler`-Basisklasse + globaler Handler in `main.py`.

#### 2.5.4 Vorschau-Endpunkt

```http
POST /schichtplan/zyklen/validieren
Content-Type: application/json

{
  "muster": "2F-2S-2N-4FREI",
  "zyklus_startdatum": "2026-12-01",
  "gruppen_offset": 0
}
```

```json
{
  "status": "ok",
  "normalisiert": "2F-2S-2N-4FREI",
  "laenge": 10,
  "segmente": [
    {"anzahl": 2, "token": "F"},
    {"anzahl": 2, "token": "S"},
    {"anzahl": 2, "token": "N"},
    {"anzahl": 4, "token": "FREI"}
  ],
  "vorschau": [
    {"datum": "2026-12-01", "wochentag": "Di", "code": "F",
     "von": "06:00", "bis": "14:30", "netto_stunden": 8.0, "hinweise": []}
  ],
  "befunde": [],
  "validierung_id": "v_01J...",
  "gueltig_bis": "2026-12-10T18:15:00Z"
}
```

- `status`: `ok` | `warnung` | `fehler`.
- `befunde` enthält **alle** Findings, sortiert nach Schwere und Datum.
- `validierung_id` ist 15 Minuten gültig; `POST /schichtplan/zyklen` mit
  dieser ID speichert nur, wenn Muster und Parameter unverändert sind.
  Sonst `409 VORSCHAU_ABGELAUFEN`.

#### 2.5.5 Konfliktkatalog

| ID | Konflikt | Stufe |
|---|---|---|
| C-01 | Muster-Syntax | block |
| C-02 | Token ohne aktive `SchichtDefinition` | block |
| C-03 | Zykluslänge 0 oder > 366 | block |
| C-04 | Gruppen-Offset außerhalb 0…Länge−1 | warn (normalisierbar) |
| C-05 | Gruppe ohne Zyklus | block (R-01) |
| C-06 | Mitarbeiter in zwei Gruppen mit überschneidenden Schichten | block |
| C-07 | Ruhezeit < 11 h (auch über Zyklusgrenze) | block (R-02) |
| C-08 | > 6 aufeinanderfolgende Arbeitstage / > 7 Nächte | warn/block |
| C-09 | Qualifikation fehlt | block (R-11) |
| C-10 | Mindestbesetzung unterschritten | warn |
| C-11 | Abwesenheit (Urlaub/Krank) kollidiert mit Schicht | warn |
| C-12 | Sonntag/Feiertag ohne erlaubte Regel | block (R-06/R-07) |
| C-13 | Planhorizont > 62 Tage | block |
| C-14 | Zyklus startet nach dem Planbeginn | warn + `blocker` im Plan |

#### 2.5.6 Alt-Daten und Plan-Verhalten

- `GET /schichtplan/plan` liefert **200** mit
  `status: "unvollstaendig"` und `blocker: [{zyklus_id, name, fehler_code,
  hinweis, reparatur_url}]`, wenn ein Alt-Zyklus ungültig ist. Kein 500.
- `GET /schichtplan/plan?strict=true` liefert **409** mit denselben Blockern.
- `POST /schichtplan/zyklen/{id}/reparatur` nimmt ein kanonisches Muster,
  validiert vollständig, schreibt `muster_roh` fort und auditiert.
- Eine Migration markiert alle nicht parsebaren Bestandszeilen als
  `validierungsstatus="legacy_ungueltig"`; sie werden nicht stillschweigend
  gelöscht.

### 2.6 P0-6 bis P0-11: verbindliche Fixes

Diese Befunde sind **S0**. Stage-3-Feature-Arbeit (A/B/C) startet erst,
wenn P0-6, P0-7 und P0-10 gemerged sind; P0-8, P0-9 und P0-11 laufen im
selben S0-Block.

#### 2.6.1 P0-6 — Doppelzählung im Lohnlauf

**Ist:** `datev_export.py:76-85` bucht `ist_stunden` als 1000 **und**
`nacht/sonntag/feiertag` zusätzlich als 1010/1020/1030. Die drei sind
Teilmengen derselben Schichten (`analytics_auswertung.py:211-222`).

**Ziel:** Disjunkte Zeitanteile, zentrale Berechnung, keine Doppelzählung.

```python
class Zeitanteile(BaseModel):
    netto_stunden: Decimal          # gearbeitete Nettozeit
    urlaub_stunden: Decimal
    krank_stunden: Decimal
    basis_stunden: Decimal          # netto minus alle Zuschlags-Minuten
    buckets: dict[ZuschlagBit, Decimal]  # 8 disjunkte Kombinationen
```

- Jede Minute trägt ein Flag-Bitmask `nacht | sonntag | feiertag`.
- `basis_stunden = netto - sum(buckets)`; `buckets` sind **disjunkt**.
- Lohnart 1000 = `basis_stunden` (nicht `ist`).
- 1010/1020/1030 = **Zuschlagsbasis** je Kriterium; Überlappungen zwischen
  ihnen sind erlaubt und werden als „Basis, nicht Summe" dokumentiert.
- Invariante (Property-Test auf `Zeitanteile`):
  `basis_stunden + sum(buckets) == netto_stunden`. Im Export gilt
  `1000 + sum(disjunkte_buckets) == netto`; 1010/1020/1030 dürfen sich
  gegenseitig überlappen und sind deshalb **keine** Summe.
- `urlaub`/`krank` bleiben aus 1000 heraus (wie heute).

**Abnahme:** Golden-CSV mit einer Sonntagsnachtschicht an einem Feiertag:
1000 enthält keine dieser Minuten; 1010/1020/1030 enthalten sie je einmal;
die Summe der disjunkten Buckets ergibt netto.

#### 2.6.2 P0-7 — §3b-Lohnarten

**Ist:** `LOHNART_SFN_*` (`datev_export.py:37-40`) sind definiert, aber
`grep` findet **keinen** Aufrufer; der Export hat keinen Grundlohn und
keine Geldbeträge (`:108-116`, Einheit immer `"STD"`). Zusätzlich: zwei
Nachtfenster (ArbZG 23–06 vs. §3b 20–04) werden vermischt.

**Ziel:**

| Baustein | Inhalt |
|---|---|
| `ZuschlagSatz` | `zeitart`, `satz_prozent`, `grundlohn_quelle`, `grundlohn_stunde`, `cap_stunde=50`, `wirksam_ab` |
| `ZuschlagBerechnung` | je Mitarbeiter/Periode/Zeitart: Minuten, Basisstunden, Prozent, Betrag, `gedeckelt` |
| `LohnartMapping` | intern `nacht_3b` → Ziel-Lohnart 1040 usw., je Zielsystem |
| Fenster | `nachtstunden_arbzg` (23–06) und `zuschlagsbasis_3b` (20–04) **getrennte Felder**; keine Quelle speist die andere |
| Emission | 1040–1070 nur aus `sfn_3b` + `ZuschlagBerechnung`; fehlt eine Konfiguration → `R-13` blockiert den Export mit 409, keine stille Nullzeile |

**Abnahme:** Schicht 22:00–06:00, Grundlohn 20 €, Nachtzuschlag 25 %:
3b-Basis 6 h (22–04), ArbZG-Nacht 7 h (23–06), Betrag 6 × 5 € = 30 €,
Cap 50 €/h nicht erreicht. Sonntagsanteil separat, nicht in 1040.

#### 2.6.3 P0-8 — Offline-Stempel mit echter Erfassungszeit

**Ist:** Outbox speichert `createdAt` (`frontend/src/offline/outbox.ts:10,19`),
sendet es aber nicht; der Server setzt `now()` (`zeiterfassung_secure.py:102`).

**Ziel:**

| Feld | Quelle | Regel |
|---|---|---|
| `erfasst_am` | Gerätezeit inkl. Offset | wird Stempelzeit, wenn plausibel |
| `empfangen_am` | Serverzeit | immer gesetzt, unveränderlich |
| `geraet_id` | Gerät | Pflicht bei Offline-Replay |
| `client_uuid` | Gerät | Idempotenzschlüssel |
| `nachbuchung_sek` | `empfangen_am - erfasst_am` | Audit; > 5 min → eigener Aktionscode |

- Plausibilität: `0 ≤ nachbuchung ≤ 24 h`; Zukunft > 5 min → 422.
- Außerhalb: `422 NACHBUCHUNG_ZU_ALT` → Korrekturantrag, keine
  Direktbuchung.
- Audit: `aktion="clockin"` bei ≤ 5 min, `aktion="clockin_nachgebucht"`
  bei > 5 min, mit beiden Zeitstempeln.
- UI: Badge „nachgebucht: erfasst 06:30, empfangen 12:00".
- Der Satz „Server-Timestamp, Client kann nicht manipulieren" wird
  ersetzt durch: **„Server hält beide Zeiten unveränderlich und prüft die
  Plausibilität."**

**Abnahme:** Outbox-Replay im Funkloch; DST-Wechsel Europe/Berlin;
24-h-Grenze; doppeltes Replay mit gleicher `client_uuid` erzeugt keinen
zweiten Eintrag.

#### 2.6.4 P0-9 — CRDT-Stack

**Entscheidung D-R8: löschen.** `models/crdt.py`, `routers/sync.py`,
`services/sync_service.py` und die zugehörigen Tests entfallen. Die
funktionierende IndexedDB-Outbox bleibt die einzige Offline-Wahrheit.
Begründung: eigener `Base`, nicht registriert, nicht migriert, Service ist
eine Simulation; zwei Sync-Systeme sind ein Risiko, kein Feature.

**Abnahme:** `grep -rn "crdt\|sync_service\|/sync" backend/app` → leer;
Test-Suite grün; kein toter Import.

#### 2.6.5 P0-10 — Admin-Passwort-Reset

**Ist:** `routers/auth.py:381-386` hängt an `require_admin`
(= `admin` **oder** `kolonnenführer`); ein Kolonnenführer kann damit
Lohn-Konten übernehmen.

**Ziel:**

| Maßnahme | Detail |
|---|---|
| Guard | `require_tenant_admin` statt `require_admin` |
| Vier-Augen | Reset eines Kontos mit Lohn-/Admin-Rechten nur mit zweitem Berechtigten |
| Passwort | Der Aufrufer kennt das neue Passwort nie; Einmal-Token, Änderungszwang beim ersten Login |
| Audit | `aktion="passwort_reset_admin"` mit Ziel, Auslöser, Vier-Augen-ID |
| Test | Kolonnenführer → 403; Tenant-Admin → 200; Cross-Tenant → 404 |

#### 2.6.6 P0-11 — MuSchG-Router

**Entscheidung D-R9: löschen.** `routers/muschutz.py` ist nicht gemountet,
ruft nicht existierende Service-Methoden auf (500) und hat keinen
`tenant_id`-Filter (Art.-9-IDOR). Bis ein echter MuSchG-Service mit
JArbSchG-Wächter (`routers/jarbschg.py:32-50`) existiert, bleibt das Modul
außerhalb des Repos. Ein kaputter Router mit Schwangerschaftsdaten ist eine
Verwechslungsfalle, kein Feature.

**Abnahme:** Datei und Imports entfernt; `grep -rn "muschutz" backend/app`
→ leer; Backlog-Eintrag mit Rechtsanforderung.

### 2.7 Arbeitspakete B (Stage 3)

| ID | Paket | Dateien | DoD |
|---|---|---|---|
| **W-B1** | Fehler-Envelope | `core/errors.py`, `main.py`, `routers/*` | `FachFehler` + globaler Handler; kein Domänen-500; Tests für 422/409 |
| **W-B2** | Muster-Engine | `services/schichtzyklus_engine.py`, `schemas/schichtplan.py` | Segment-Parser, kanonische Form, `fehler_code`, Property-Tests |
| **W-B3** | Validierung/Vorschau | `routers/schichtplan.py`, `services/schichtplan_service.py` | `POST /validieren`, `validierung_id`, Konflikte C-01…C-14, 28-Tage-Vorschau |
| **W-B4** | Lohn-Buckets (P0-6) | `services/analytics_auswertung.py`, `datev_export.py` | Disjunkte Buckets, Invariante, Golden-CSV |
| **W-B5** | §3b (P0-7) | `services/sfn_3b.py`, `datev_export.py`, neue Modelle | Sätze, Grundlohn, Cap, Mapping, Export 1040–1070 |
| **W-B6** | Offline (P0-8) | `offline/outbox.ts`, `syncEngine.ts`, `zeiterfassung_secure.py` | Beide Zeitstempel, Plausibilität, Audit, UI-Badge |
| **W-B7** | CRDT löschen (P0-9) | `models/crdt.py`, `routers/sync.py`, `services/sync_service.py` | Dateien/Tests weg, Suite grün |
| **W-B8** | MuSchG löschen (P0-11) | `routers/muschutz.py` | Datei/Imports weg, Backlog-Eintrag |
| **W-B9** | Branchenprofil | `services/branchen_presets.py` → `branchen_profile.py`, Modelle | Zwei Ebenen, Versionierung, Regel-Validierung, Audit |
| **W-B10** | Plan-Blocker | `routers/schichtplan.py`, UI | 200 + `blocker` statt 500; Reparaturpfad; `strict=true` → 409 |

**Reihenfolge:** W-B1 → W-B2 → W-B3 → W-B9 → W-B10; parallel W-B4/W-B5
(Lohn) und W-B6/W-B7/W-B8 (S0). W-B4/W-B5 dürfen nicht nach W-B9 warten.

### 2.8 Risiken B

| Risiko | Wirkung | Mitigation |
|---|---|---|
| Legal-Regel wird per Preset „abgeschaltet" | Rechtsverstoß | Klasse L ist nicht überschreibbar; nur Verschärfung; Tests |
| Regelwerk wird zum DSL | Komplexität, Evaluator-Risiko | Nur typisierte Validatoren + Parameter-JSONB |
| Alt-Zyklen blockieren den Plan | Kunden können nicht planen | 200 + `blocker` + Reparaturpfad; kein harter Ausfall |
| Vorschau und Speichern driften | „Grün gesehen, rot gespeichert" | `validierung_id` + Parameter-Hash + 15-min-Ablauf |
| P0-6/P0-7 werden „später" gemacht | Lohnfehler bleibt | S0-Gate: A/B/C starten erst nach Merge |
| §3b-Rechtslage falsch modelliert | Steuerrisiko | Rechtsgrundlage je Regel; anwaltliche Prüfung in §6.2 offen |

---

## 3. Arbeitspaket C — Anti-Slop-UI/UX-Designsystem

### 3.1 Ist-Befund (UI)

| Befund | Beleg | Wirkung |
|---|---|---|
| Generisches Blau/Grau | `frontend/tailwind.config.js` (primary `#2563eb`, gray) | Sieht aus wie jedes SaaS-Template; keine Domänensprache |
| Systemschrift ohne Charakter | `fontFamily.sans: Segoe UI/system-ui` | Keine Hierarchie-Spannung, keine Zahlensprache |
| Tokens nur in Tailwind | `tailwind.config.js`, `src/index.css` | Kein `:root`-Vertrag; Komponenten nutzen Rohwerte |
| Gemischte Radien/Schatten | `rounded-lg`, `shadow`, `shadow-card` in Komponenten | Uneinheitliche Tiefe |
| 44px nur punktuell | `min-h-[44px]` in Navigation | Nicht systematisch; Touch-Ziele variieren |
| Kein Fokus-Vertrag | Kein `:focus-visible`-Token in `index.css` | Tastaturbedienung inkonsistent |
| Kein Slop-Gate | Kein Visual-Proof, kein Kontrast-Test | Regressionen werden nicht gesehen |

### 3.2 Richtung (unslop: fünf Zeilen)

- **Produkt:** Zeiterfassung, Schichtplan und Lohnvorbereitung für Bau- und
  Handwerksbetriebe — vom Stempel bis zur prüfbaren Abrechnung.
- **Charakter:** ruhig, präzise, robust — wie ein gut beschriftetes
  Werkzeugbrett, nicht wie ein Marketing-Dashboard.
- **Welt:** Werkstatt, Baucontainer, Planunterlagen, Sicherheitskennzeichnung;
  warmes Papier, Graphit, Safety-Orange.
- **Momente:** (1) das Stempel-Panel mit laufender Dauer als ein ruhiger,
  großer Zeitkörper; (2) das Schichtraster mit klaren Bändern und Legende;
  (3) die Lohn-/Prüf-Tabelle mit tabellarischen Zahlen.
- **Signatur:** die **Schichtkante** — eine 3px-Kante links an Zeilen,
  Karten und Schichtblöcken, die den Status trägt und immer mit Text
  gepaart ist. Ein Detail, überall gleich.

### 3.3 Tokens (Licht / Dunkel)

Alle Werte sind Kontrast-geprüft (WCAG 2.2 AA). Rohwerte dürfen **nur** im
Token-Block stehen.

| Token | Licht | Kontrast | Dunkel | Kontrast |
|---|---|---|---|---|
| `--zr-canvas` | `#F7F5F0` | – | `#14161A` | – |
| `--zr-surface` | `#FFFFFF` | – | `#1B1E23` | – |
| `--zr-surface-sunken` | `#EFEBE3` | – | `#101216` | – |
| `--zr-border` | `#D8D2C6` | dekorativ | `#2E333A` | dekorativ |
| `--zr-border-strong` | `#8A8375` | 3,45:1 auf Canvas | `#6B7484` | 3,84:1 auf Canvas |
| `--zr-text` | `#1C1B18` | 15,70:1 | `#ECEBE6` | 15,17:1 |
| `--zr-text-muted` | `#5E5A50` | 6,29:1 | `#A8A69E` | 7,43:1 |
| `--zr-accent` | `#C2410C` | 5,18:1 mit Weiß | `#FB923C` | 8,00:1 mit `#14161A` |
| `--zr-accent-hover` | `#9A3412` | 7,31:1 mit Weiß | `#FDBA74` | – |
| `--zr-accent-subtle` | `#FDF0E7` | – | `#2A1A10` | – |
| `--zr-success` | `#15803D` | 5,02:1 mit Weiß | `#86EFAC` | 12,90:1 auf Canvas |
| `--zr-warning` | `#A16207` | 4,92:1 mit Weiß | `#FCD34D` | 12,56:1 auf Canvas |
| `--zr-danger` | `#B91C1C` | 6,47:1 mit Weiß | `#FCA5A5` | 9,54:1 auf Canvas |
| `--zr-focus` | `#1C1B18` | 15,70:1 | `#ECEBE6` | 15,17:1 |

**Regeln:**

1. **Ein Akzent.** Safety-Orange nur für Primäraktion, aktiven Zustand und
   Fokus-nahe Hinweise. Kein zweiter Markenakzent.
2. **Signalfarben nur für Status.** Success/Warning/Danger nie dekorativ.
3. **Kontrast:** Fließtext ≥ 4,5:1; große Schrift und UI-Grenzen ≥ 3:1;
   interaktive Grenzen nutzen `--zr-border-strong`, nicht `--zr-border`.
4. **Kein Verlauf, kein Glow, kein Glas.** Keine Ausnahme.
5. **Fokus:** `outline: 2px solid var(--zr-focus); outline-offset: 2px;`
   sofort sichtbar, nie entfernt.

### 3.4 Typografie

| Rolle | Größe / Zeile | Gewicht | Tracking | Einsatz |
|---|---|---|---|---|
| Display | 32 / 36 | 600 | −0,02em | Seitentitel, ein pro Seite |
| H2 | 24 / 30 | 600 | −0,01em | Abschnitt |
| H3 | 18 / 24 | 600 | 0 | Karte/Panel |
| Body | 16 / 24 | 400 | 0 | Standard |
| Dense | 14 / 20 | 400 | 0 | Tabellen, Nebentext |
| Label | 13 / 18 | 500 | 0 | Feldlabels, Chips |
| Zahl | 16–40 / 1,1 | 600 | 0 | `font-variant-numeric: tabular-nums` |
| Code/ID | 13 / 18 | 400 | 0 | `ui-monospace` |

- **Familie:** `Barlow` (DIN-1451-nah, OFL), selbst gehostet als variable
  WOFF2 (400/500/600/700). Fallback: `"Segoe UI", system-ui, sans-serif`.
- **Keine** Inter/Poppins/„Space Grotesk"-Monokultur.
- **Keine** gesperrten Großbuchstaben-Labels, keine Eyebrows, keine
  kursive Einzelwort-Betonung in Überschriften.
- Zahlen stehen rechtsbündig in einer Spalte; Einheiten sind eine Stufe
  kleiner und `--zr-text-muted`.
- Zeilenlänge 60–75 Zeichen; keine Blocksätze.

### 3.5 Layout & Hierarchie

```text
Desktop ≥ 1280
┌──────────┬────────────────────────────────────────────┬──────────────┐
│ Rail 232 │ Hauptbereich (max 1120)                    │ Kontext 320  │
│ Module   │ Seitentitel · KPI-Zeile · Arbeitsfläche     │ Meine Zeit   │
│          │ Tabelle/Raster/Formular                    │ Heute/Alert  │
└──────────┴────────────────────────────────────────────┴──────────────┘

Tablet 768–1279: Rail 64 (Icons + Label on hover), Kontext unter dem Inhalt
Mobil < 768: Header 56, Bottom-Nav ≤ 5, Inhalt einspaltig, Primäraktion sticky
```

- **Grid:** 12 Spalten, Gutter 24; Seite 16/24/32; max 1440.
- **Karten:** nur wo sie gruppieren; keine „Cardocalypse". Dichte Tabellen
  und asymmetrische Splits (2:1) statt gleichförmiger 3er-Grids.
- **Radien:** 4px Inputs/Chips, 6px Buttons, 8px Panels, 12px nur Dialog.
- **Tiefe:** 1px-Kante + maximal `0 1px 2px rgba(0,0,0,.06)`; Dialog darf
  einen größeren Schatten haben. Kein `shadow-xl`/`shadow-2xl`-Mush.
- **Bewegung:** 150ms `color`/`transform`, 200ms Overlay; nie
  `transition: all`; `prefers-reduced-motion` ist Pflicht.

### 3.6 Touch & Interaktion

| Element | Minimum | Empfehlung |
|---|---|---|
| Primäraktion (Stempeln) | 48×48 | volle Breite auf Mobil, 56 hoch |
| Sekundäraktion | 44×44 | 44 hoch, 12 Abstand |
| Icon-Button | 44×44 | sichtbares Label oder `aria-label` |
| Tabellenzeile | 40 Desktop | 48 Mobil (Karte) |
| Bottom-Nav | 56 + Safe-Area | max. 5 Einträge |
| Abstand zwischen Zielen | 8 | 12 bei Primär/Destruktiv |

- **Sticky Action Bar** auf Mobil: eine Primäraktion, Safe-Area
  `env(safe-area-inset-bottom)`.
- **Feedback:** sofort (<100ms) visuell; Ladezustand als Text + Spinner,
  nie nur Farbe; Erfolg als `role="status"`, Fehler als `role="alert"`.
- **Destruktiv:** Storno/Stempel löschen immer mit Bestätigung und
  Begründung; nie Long-Press als einziger Weg.

### 3.7 Status-Rhythmik

Vier Zustände, überall gleiche Reihenfolge und Bedeutung:

| Zustand | Bedeutung | Farbe | Icon | Text |
|---|---|---|---|---|
| `ruht` | keine laufende Zeit | neutral | Strich | „Nicht gestempelt" |
| `läuft` | Arbeitszeit läuft | success | Play/Quadrat | „Arbeitszeit läuft" |
| `prüfen` | unvollständig/auffällig | warning | Ausrufezeichen | „Prüfen: Pause fehlt" |
| `blockiert` | gesperrt/Verstoß | danger | Schloss | „Gesperrt: Ruhezeit" |

- Status steht **an derselben Stelle** (Chips in Tabellen führend, in
  Karten oben), immer mit Icon **und** Text — nie nur Farbe.
- Die **Schichtkante** (3px links) trägt denselben Status; sie ist die
  Signatur, kein Dekor.
- Keine dekorativen Status-Punkte ohne Text; keine pulsierenden Elemente.

### 3.8 Komponentenverträge

| Komponente | Anatomie | Zustände | A11y |
|---|---|---|---|
| `AppShell` | Rail, Header, Haupt, Kontext | aktiv, collapsed, mobil | Skip-Link, `nav`-Label, Fokusreihenfolge |
| `PageHeader` | Titel, Meta, Aktionen | default, mit Zurück | `h1` genau einmal |
| `StatusChip` | Icon, Label, optional Zähler | 4 Zustände | Text, `aria-label` bei Zähler |
| `Metric` | Label, Wert, Einheit, Delta | default, warn | Wert tabellarisch, Delta mit Vorzeichen + Text |
| `StampPanel` | Status, Dauer, eine Primäraktion, Sekundäres | ruht/läuft/Pause/Fehler/offline | `aria-live="polite"` für Statuswechsel; 48px |
| `ShiftGrid` | sticky Namen, Tage, Legende | Plan, Vorschau, Blocker | `role="grid"`, Pfeiltasten, Legende als Text |
| `DataTable` | Kopf, Zeilen, Zahlen rechts | default, leer, Fehler | `caption`, `scope`, Fokuszeile |
| `FormField` | Label oben, Hilfe, Fehler | default, error, disabled | Label verknüpft; Fehler bei Feld; `aria-describedby` |
| `InlineAlert` | Icon, Titel, Text, Aktion | info/warn/error/success | `role="status"`/`"alert"` |
| `EmptyState` | Titel, ein Satz, eine Aktion | leer, keine Rechte | Keine Illustration ohne Funktion |
| `Dialog` | Titel, Inhalt, Aktionen | offen/geschlossen | Fokusfalle, Esc, Rückgabe des Fokus |
| `HelpDrawer` | Modulhilfe, Suche | offen | `aria-modal`, kein Autofokus-Diebstahl |

**Verboten in Komponenten:** Roh-Hex außerhalb der Tokens, `transition-all`,
`rounded-2xl` als Default, Emoji als Icon, Icon ohne Label, Farbe als
einziger Bedeutungsträger, Platzhalter als Label.

### 3.9 Barrierefreiheit (Abnahme)

| Kriterium | Ziel | Prüfung |
|---|---|---|
| 1.4.3 Kontrast Text | ≥ 4,5:1 | Kontrast-Skript + manuelle Stichprobe |
| 1.4.11 UI-Kontrast | ≥ 3:1 | Inputs, Fokus, Chips |
| 2.4.7 Fokus sichtbar | immer | Tastaturdurchlauf |
| 2.4.11 Fokus nicht verdeckt | sticky Header/Bar | Scroll-Test |
| 2.5.8 Zielgröße | ≥ 24, hier 44 | Measure-Skript |
| 1.4.10 Reflow | 320px ohne H-Scroll | Playwright 320×800 |
| 1.4.12 Textabstand | 200 % | Zoom-Test |
| 3.3.1/3.3.3 Fehler | identifiziert + Vorschlag | Formular-Test |
| 4.1.3 Statusmeldungen | `aria-live` | Stempel-Test |
| 2.2.2/2.3.3 Bewegung | pausierbar/reduziert | `reduced-motion` |
| Tastatur | alles erreichbar | Tab/Shift-Tab, Grid-Pfeile |

### 3.10 Anti-Slop-Veto (harte Liste)

Ein Screen wird **abgelehnt**, wenn eines davon zutrifft:

- Blau-Lila-/Indigo-Verlauf, Gradient-Text, Glow, Glas-Stapel.
- Emoji als Icon, „✨"-Badge, Sparkle-Hero, 3-gleiche-Karten-Reihe.
- `rounded-2xl` auf verschachtelten Containern, `shadow-xl`/`shadow-2xl`
  als Standard, „Shadow Mush".
- Uniforme KPI-Karten ohne echte Daten, Fake-Charts, dekorative Pills.
- Gesperrte Großbuchstaben-Labels, Eyebrows, zentrierte Marketing-Hero
  in einer Arbeitsanwendung.
- `transition: all`, Bounce-Hover, Animation von `width`/`height`/`top`.
- Farbe als einziger Status-Träger; Icon-Button ohne Label.
- Inter/Poppins als einzige Stimme ohne Begründung.

**Prüfverfahren (Visual Proof):**

1. Echte App bauen/starten; Screenshots bei 1440×900 und 390×844 für
   Cockpit, Zeiterfassung, Schichtplan, Fehler- und Leerzustand.
2. Zero-Context-Kritiker (Goldfish) bekommt **nur** die PNGs und die
   sichtbaren Überschriften; kein Code, keine Entschuldigung.
3. Ergebnis `REJECT: AI-SLOP` bei ≥ 2 Veto-Punkten; Fix vor Merge.
4. Kontrast-Skript und 44px-Messung laufen in CI (Stage 3).

### 3.11 Arbeitspakete C (Stage 3)

| ID | Paket | Inhalt | DoD |
|---|---|---|---|
| **W-C1** | Tokens & Primitives | `:root`-Tokens, Tailwind-Mapping, Fokus, Reduced Motion | Kein Roh-Hex außerhalb Tokens; Kontrast-Test grün |
| **W-C2** | App-Shell & Navigation | Rail, Header, Bottom-Nav, Skip-Link | 44px, Tastatur, aktiver Zustand, ≤ 5 mobil |
| **W-C3** | StampPanel & Status | Eine Primäraktion, Dauer, 4 Zustände, offline | `aria-live`, 48px, Fehler-/Offline-Zustand |
| **W-C4** | Datenflächen | DataTable, ShiftGrid, Legende, Schichtkante | Sticky, tabellarisch, 44px mobil, Tastatur-Grid |
| **W-C5** | Formulare & Fehler | FormField, InlineAlert, Fehlervertrag | Label oben, Fehler am Feld, 3.3.1/3.3.3 |
| **W-C6** | Hilfe & Leerzustände | Modulhilfe, EmptyState, Onboarding | Jedes Modul hat Hilfe-Eintrag; eine Aktion |
| **W-C7** | Visual Proof & CI | Screenshots, Goldfish, Kontrast, 44px | Kein Veto; Artefakte im Repo |

**Reihenfolge:** W-C1 → W-C2 → W-C3/C4/C5 parallel → W-C6 → W-C7.
Kein Big-Bang: Die Tokens können vor dem Shell-Rollout gemerged werden,
die alten Komponenten bleiben bis zur Migration lesbar.

### 3.12 Risiken C

| Risiko | Wirkung | Mitigation |
|---|---|---|
| Design wird als reine Kosmetik verstanden | Kein Nutzen für den Arbeitsalltag | Jedes Paket hat ein Arbeitsziel (stempeln, planen, prüfen) |
| Kontrastwerte werden „schöner" gemacht | AA verletzt | Tokens sind Vertrag; CI prüft |
| Font self-hosted vergrößert Bundle | LCP | Variable WOFF2 ≤ 60 KB, `font-display: swap`, Subset |
| Grid wird auf Mobil unbedienbar | Feld-Nutzer blockiert | Kartenansicht + 48px, eigener Mobile-Proof |
| Visueller Proof wird übersprungen | Slop schleicht zurück | W-C7 ist Merge-Gate, nicht Optional |

---

## 4. Querschnitt: Reihenfolge und Dokumenten-Sync

### 4.1 Release-Train

| Stufe | Inhalt | Gate |
|---|---|---|
| **S0** | P0-6, P0-7, P0-10, P0-8, P0-9, P0-11 | Lohn-Golden-Test, Reset-Test, Offline-Replay, `grep`-Sauberkeit |
| **S1** | W-A1…W-A6 (Ein Login) | Admin stempelt im Cockpit; Vier-Augen belegt |
| **S2** | W-B1…W-B10 (Branche/Schicht) | Vorschau = Speichern; kein Domänen-500; Regelwerk validiert |
| **S3** | W-C1…W-C7 (Design) | Kontrast, 44px, Goldfish, Screenshots |

S0 ist **vor** jedem Stage-3-Feature verpflichtend (Veto §9). S1–S3 dürfen
innerhalb ihrer Stufe parallel laufen, aber S2 darf S1 nicht blockieren,
wenn nur Schichtplan-Themen betroffen sind.

### 4.2 Dokumenten-Sync

| Dokument | Abschnitt | Änderung | Status |
|---|---|---|---|
| `ENTERPRISE_BLUEPRINT.md` | C.1, C.2, B.2, §13 | Ein-Konto-Modell, Pflichtregeln, Patch-Historie | **in diesem Commit** |
| `RBAC_MATRIX.md` | §1.1, §1.2, §3.1 | „Stempelt?" optional; ein Konto; Matrix | **in diesem Commit** |
| `SPEC_WALL.md` | §1.1, S4 | Kontotypen → Rechtebündel | **in diesem Commit** |
| `DESIGN.md` | gesamt | Tokens v2, Veto-Liste | **in diesem Commit** |
| `DATA_MODEL.md` | §3 | `BranchenProfil`, `SchichtMuster`, `ZuschlagSatz`, `LohnartMapping` | Stage 3 (W-B4/B5/B9) |
| `OPENAPI_CONTRACT.md` | §4 | `POST /zyklen/validieren`, Fehler-Envelope, Blocker | Stage 3 (W-B3) |
| `GAP_AUDIT.md` | §1 | Befunde bleiben; Status wird im S0-PR gepflegt | unverändert |

### 4.3 Was ausdrücklich **nicht** geändert wird

- `P3` (jede Grenze serverseitig) bleibt.
- Modul-Flags bleiben fail-open und **keine** Sicherheitsgrenze.
- Kiosk bleibt ein getrenntes Terminal mit eigener Authentisierung.
- `pruefer_readonly` bleibt ohne Schreibrecht.
- Die Lohn-Kette bleibt rollengetrennt; Stempel-Flag ersetzt keine
  Lohn-Berechtigung.

---

## 5. 🪞 Plan-Reflexion (4 Linsen)

### Plan-Zusammenfassung

Der Patch ersetzt die Zwei-Konten-Trennung durch ein Ein-Konto-Modell mit
Ersatzkontrollen, macht Branche und Schichtplan zu einer typisierten Domäne
mit serverseitigen Pflichtregeln und definiert ein kontrastgeprüftes
Handwerk-Cockpit-Designsystem.

### 🔍 Experten-Linse

| Befund | Änderung |
|---|---|
| Eine Capability-Tabelle für alle Rechte wäre Overengineering | **Verworfen.** Nur `darf_stempeln` + bestehende Rollenmatrix; keine neue Rechte-Engine |
| Ein generischer Regel-DSL für Branchenregeln wäre ein Evaluator-Risiko | **Verworfen.** Typisierte Validatoren, Parameter in JSONB |
| Pro Route `try/except` wäre fehleranfällig | **Ersetzt** durch globalen `FachFehler`-Handler |
| Ein neues UI-Framework (Astryx/StyleX) würde React 18 + Tailwind verdoppeln | **Verworfen.** Tailwind + Tokens; A11y-Muster übernehmen, keine Dependency |
| Ein zweiter Sync-Stack neben der Outbox ist ein Risiko | **Entfernt** (P0-9) |

### 🕳️ Blind-Spot-Scan

| Kategorie | Status | Hinweis |
|---|---|---|
| Error paths | ✅ | Domänen-500 technisch ausgeschlossen; Alt-Daten als `blocker`, nicht als Crash |
| Testing | ✅ | Property-Test Buckets, Golden-CSV, Migrations-Test, API-Tests, Visual Proof |
| Security | ⚠️ | Ein kompromittiertes Admin-Token kann beides; bewusst akzeptiert, K-1…K-7 mildern |
| Performance | ⚠️ | Plan-Validierung O(Tage×Gruppen); 62-Tage-Deckel, Vorschau 28 Tage; keine Messung |
| Dependencies | ✅ | Keine neue Runtime-Dependency; Font optional self-hosted |
| State/Migration | ✅ | CHECK-Reihenfolge expand→migrate→contract; keine Flag-Massenänderung |
| Concurrency | ⚠️ | Zwei parallele Stempelungen: offener-Stempel-Constraint + `client_uuid`; Test nötig |
| Operational | ✅ | Tenant-Rollout-Flag, Audit, Reparaturpfad, keine stillen Löschungen |

### 🌐 3D-Blick

- **[near]** `darf_stempeln` wird einzige Quelle; der alte MS-11-Test wird
  bewusst umgeschrieben, nicht gelöscht. Fehlercodes statt Prosa.
- **[middle]** Identität und Recht werden getrennt: ein Konto, Rechte pro
  Endpunkt, Vier-Augen bei Freigaben. Branche wird zwei Ebenen (UI/Pflicht).
- **[far]** Das Preismodell verliert die Zwei-Konten-Logik; der Vertrieb
  muss umlernen. Der Betriebsrat sieht ein Konto mit zwei Rollen — die
  Mitbestimmungsdokumentation muss das erklären. Die Design-Umstellung ist
  ein sichtbarer Bruch, kein stilles Refactoring.

### 😈 Advocatus Diaboli

| Failure Mode | Mitigation |
|---|---|
| **Admin stempelt und gibt eigenen Monat frei** → D-R1 wird zum Selbstbedienungsladen | K-1 als DB-Constraint + Service-Test **vor** W-A4; eigene Stufe nie selbst |
| **Branchenregeln werden zur zweiten Wahrheit neben ArbZG** → Kunde glaubt, Preset sei Recht | Klasse L ist nicht überschreibbar; jede Regel trägt Rechtsgrundlage; UI zeigt „Legal" vs. „Branche" |
| **P0-8 öffnet Rückdatierung** → „Ich war gestern 10 Stunden da" | Beide Zeitstempel unveränderlich, 24-h-Grenze, Audit, außerhalb → Korrekturantrag |
| **Design wird Big-Bang** → halbe App alt, halbe neu | Tokens zuerst, Shell dann, Flächen paketweise; alte Komponenten bleiben bis Migration |
| **Löschen von CRDT/MuSchG bricht versteckte Importe** | `grep`-Gate + Import-Test + CI; keine „vielleicht"-Referenzen |

### 📋 Ergebnis der Reflexion

- **Übernommen:** globaler Fehlerhandler, DB-Vier-Augen, `validierung_id`,
  Tenant-Rollout-Flag, Klasse-L/B-Regeltrennung, Token-Vertrag, kein
  neues UI-Framework.
- **Bewusst akzeptiert:** Ein kompromittiertes Admin-Token kann verwalten
  und stempeln; die Kontrollen verhindern stille Vorteilsnahme, nicht jede
  Handlung. Performance ist ungemessen.
- **Plan-Status:** überarbeitet (nicht unverändert).

---

## 6. Verifikation und offene Punkte

### 6.1 Was in diesem Patch geprüft wurde

- Jede Code-Aussage ist mit Datei und Zeile belegt und wurde gegen den
  Arbeitsstand `fleet/job-mxhqx4kh-5740ef` gelesen.
- Die Kontrastwerte in §3.3 wurden rechnerisch geprüft (WCAG-Formel,
  sRGB, Relative Luminance).
- Die Widersprüche zwischen Blueprint, RBAC-Matrix, Spec-Wall und Code
  wurden durch Zitatvergleich geprüft, nicht durch Zusammenfassung.
- Die Design-Kriterien folgen `anti-slop-design` (harte Verbote, Tokens,
  Visual Proof), `hallmark` (Token-Floor, keine Eyebrows, keine
  `transition: all`) und `ui-ux-pro-max` (Kontrast, 44px, semantische
  Tokens, keine Emoji-Icons).

### 6.2 Was **nicht** geprüft wurde

- Laufzeitverhalten — es wurde kein Code ausgeführt.
- Performance — keine Messung; alle Zahlen sind Zielwerte.
- Rechtliche Würdigung — §3b EStG, ArbZG, BetrVG, MuSchG und GoBD
  brauchen anwaltliche/steuerberaterliche Prüfung.
- Visuelle Wirkung — es gibt noch keine Implementierung; der Visual Proof
  ist W-C7.

### 6.3 Offene Entscheidungen (Default gilt)

| ID | Frage | Default | Auswirkung |
|---|---|---|---|
| **O-1** | Braucht ein Admin für sein eigenes Stempeln eine Vorab-Freigabe? | **Nein**, aber Nachprüfung + Vier-Augen bei Korrekturen | Sonst wird das Stempeln bürokratisch |
| **O-2** | Ist Selbst-Stempeln im Verwaltungs-Preis enthalten? | **Ja**, ein benannter Nutzer, ein Preis | Kaufmännische Entscheidung; siehe D-R2 |
| **O-3** | Dark Mode in Stage 3? | **Ja, Tokens definiert, Rollout optional** | Nachtschicht-Komfort; kein Blocker |
| **O-4** | Barlow self-hosted oder Systemschrift? | **Barlow**, wenn ≤ 60 KB variabel | Sonst System-Fallback, Tokens bleiben |
| **O-5** | `betriebsrat_readonly` (Veto §2.3) stempelt? | **Nein** — aggregierte Lesesicht | Mitbestimmung, keine Personendaten |
| **O-6** | Kiosk in das Ein-Login-Modell integrieren? | **Nein** — getrenntes Terminal | Sonst wird geteilte Identität möglich |
| **O-7** | Wer pflegt den AT/CH-Feiertagskalender? | **Plattform-Betreiber**, jährlich versioniert | Veto §2.11 a |

### 6.4 Abnahmegates für Stage 3

1. P0-6 und P0-7: Golden-CSV + Property-Test grün.
2. P0-10: Kolonnenführer → 403, Tenant-Admin → 200, Test belegt.
3. P0-8: Offline-Replay mit beiden Zeitstempeln + Audit.
4. P0-9/P0-11: `grep` sauber, Suite grün, Backlog-Eintrag.
5. W-A: Admin stempelt im Cockpit mit einem Login; Read-only 403;
   Vier-Augen im Monatsabschluss belegt.
6. W-B: `POST /zyklen/validieren` liefert Vorschau; Speichern ohne
   Vorschau → 409; Alt-Zyklus → 200 + `blocker`, kein 500.
7. W-C: Kontrast, 44px, 320px-Reflow, Goldfish ohne `REJECT`.

**Status dieses Dokuments:** Stage-2-Patch, bereit für die
Stage-3-Umsetzung. Es ändert keinen Code; es macht die Änderungen
baubar, prüfbar und begründet.
