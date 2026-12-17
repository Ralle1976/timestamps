"""Demo-Seed SüdWerk: 6 Abteilungen, ~100 Mitarbeiter mit Rollen, Qualifikationen, Zeitmodellen.

Abteilungen (SüdWerk Technik & Bau AG):
1. Montage & Hallenbau (Multi-Kolonnen + Fahrzeuge/Kran/Bagger) — 25 MA
2. 24/7 Anlagenservice (2/3/4-Schicht Vollkonti + Mitternachtssplit + §3b EStG) — 20 MA
3. Elektro & Solar (Zwei-Schichten Arbeitszeit/Wegezeit) — 18 MA
4. Werkstatt & Vorfertigung (Kiosk-/Wandterminal, CNC/Bedienpflicht) — 15 MA
5. Fuhrpark & Logistik (C1E/Stapler) — 12 MA
6. Büro/Dispo/Leitung (Gleitzeit/Ampelkonto, Vier-Augen) — 15 MA
---
Gesamt: ~105 MA (inkl. Führungskräfte, Azubis, Minijobs)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Tuple
from uuid import NAMESPACE_DNS, UUID, uuid4, uuid5

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation
from app.models.tenant import Tenant

BERLIN_TZ = __import__("zoneinfo").ZoneInfo("Europe/Berlin")

# Deterministische UUIDs für Reproduzierbarkeit
def _det_uuid(label: str) -> UUID:
    return uuid5(NAMESPACE_DNS, f"suedwerk-demo:{label}")


# ──────────────────────────────────────────────────────────────────────────────
# Abteilungs-Spezifikationen
# ──────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class AbteilungSpec:
    name: str
    beschreibung: str
    mitarbeiter_count: int
    rollen_verteilung: Dict[str, int]          # rolle -> anzahl
    erfassungsmodus: str                       # kommt_gehen | auftragsbezogen | kolonne | multikolonne
    qualifikation_codes: List[str]             # Codes aus Qualifikations-Katalog
    zeitmodell: str                            # gleitzeit | schicht_2 | schicht_3 | schicht_4 | vertrauensarbeitszeit | baukasten | homeoffice_hybrid
    stundenlohn_basis: Decimal
    stundenlohn_streuung: Decimal              # +/- Jitter
    abteilung_kuerzel: str                     # für Personalnummer-Präfix


ABTEILUNGEN: Tuple[AbteilungSpec, ...] = (
    # 1. Montage & Hallenbau — 25 MA
    AbteilungSpec(
        name="Montage & Hallenbau",
        beschreibung="Multi-Kolonnen mit Kran, Bagger, Flurförderzeugen; Montage Hallen, Stahlbau",
        mitarbeiter_count=25,
        rollen_verteilung={
            "kolonnenführer": 3,
            "mitarbeiter": 19,
            "disponent": 1,
            "projektleiter": 2,
        },
        erfassungsmodus="multikolonne",
        qualifikation_codes=["KRAN", "BAGGER", "STAPLER", "MONTAGE", "SCHWEISSEN", "KORROSIONSSCHUTZ"],
        zeitmodell="schicht_2",  # 2-Schicht (Früh/Spät) mit Samstags-Notdienst
        stundenlohn_basis=Decimal("22.50"),
        stundenlohn_streuung=Decimal("3.00"),
        abteilung_kuerzel="MHB",
    ),
    # 2. 24/7 Anlagenservice — 20 MA
    AbteilungSpec(
        name="24/7 Anlagenservice",
        beschreibung="Rund-um-die-Uhr Service, 2/3/4-Schicht Vollkonti, Mitternachtssplit, §3b EStG steuerfrei",
        mitarbeiter_count=20,
        rollen_verteilung={
            "kolonnenführer": 2,
            "mitarbeiter": 16,
            "disponent": 1,
            "projektleiter": 1,
        },
        erfassungsmodus="kolonne",
        qualifikation_codes=["ANLAGENMECHANIKER", "STOERUNGSDIENST", "WARTUNG", "SCHWEISSEN", "ELEKTRO_GRUNDLAGEN"],
        zeitmodell="schicht_4",  # 4-Schicht (Früh/Spät/Nacht/Wochenende)
        stundenlohn_basis=Decimal("24.00"),
        stundenlohn_streuung=Decimal("2.50"),
        abteilung_kuerzel="ANS",
    ),
    # 3. Elektro & Solar — 18 MA
    AbteilungSpec(
        name="Elektro & Solar",
        beschreibung="PV-Montage, Elektroinstallation, Zwei-Schichten Arbeitszeit/Wegezeit",
        mitarbeiter_count=18,
        rollen_verteilung={
            "kolonnenführer": 2,
            "mitarbeiter": 13,
            "disponent": 1,
            "projektleiter": 2,
        },
        erfassungsmodus="auftragsbezogen",
        qualifikation_codes=["ELEKTRO_MEISTER", "ELEKTRO_GESELLE", "PV_MONTAGE", "MESS_TECHNIK", "VERTEILERBAU"],
        zeitmodell="schicht_2",  # 2-Schicht mit Wegezeit-Erfassung
        stundenlohn_basis=Decimal("25.00"),
        stundenlohn_streuung=Decimal("3.50"),
        abteilung_kuerzel="ELS",
    ),
    # 4. Werkstatt & Vorfertigung — 15 MA
    AbteilungSpec(
        name="Werkstatt & Vorfertigung",
        beschreibung="CNC-Fertigung, Vorfertigung Hallenbauteile, Kiosk-/Wandterminal, Bedienpflicht",
        mitarbeiter_count=15,
        rollen_verteilung={
            "kolonnenführer": 1,
            "mitarbeiter": 13,
            "disponent": 1,
        },
        erfassungsmodus="kommen_gehen",
        qualifikation_codes=["CNC_DREHEN", "CNC_FRAESEN", "SCHWEISSEN", "KORROSIONSSCHUTZ", "QUALITAETSPRUEFUNG"],
        zeitmodell="baukasten",  # Baukasten-Modell (Kernzeit + flexible Randzeiten)
        stundenlohn_basis=Decimal("21.00"),
        stundenlohn_streuung=Decimal("2.00"),
        abteilung_kuerzel="WVF",
    ),
    # 5. Fuhrpark & Logistik — 12 MA
    AbteilungSpec(
        name="Fuhrpark & Logistik",
        beschreibung="LKW C1E, Stapler, Baustellenlogistik, Materialbereitstellung, Disposition",
        mitarbeiter_count=12,
        rollen_verteilung={
            "kolonnenführer": 1,
            "mitarbeiter": 9,
            "disponent": 2,
        },
        erfassungsmodus="kommen_gehen",
        qualifikation_codes=["LKW_C1E", "STAPLER", "KRAN_FUEHRER", "LADUNGSSICHERUNG", "DISPOSITION"],
        zeitmodell="gleitzeit",  # Gleitzeit mit Kernzeit
        stundenlohn_basis=Decimal("19.50"),
        stundenlohn_streuung=Decimal("1.50"),
        abteilung_kuerzel="FUL",
    ),
    # 6. Büro/Dispo/Leitung — 15 MA
    AbteilungSpec(
        name="Büro/Dispo/Leitung",
        beschreibung="Geschäftsführung, Disposition, Kalkulation, Personal, Buchhaltung, Vier-Augen-Prinzip",
        mitarbeiter_count=15,
        rollen_verteilung={
            "admin": 1,
            "projektleiter": 2,
            "disponent": 3,
            "sachbearbeiter_lohn": 3,
            "pruefer_readonly": 1,
            "mitarbeiter": 5,  # Sekretariat, Azubi, Werkstudent
        },
        erfassungsmodus="kommen_gehen",
        qualifikation_codes=["KALKULATION", "ARBEITSVORBEREITUNG", "PERSONALWESEN", "BUCHHALTUNG", "DATEV"],
        zeitmodell="homeoffice_hybrid",  # Hybrid: 3 Tage Büro, 2 Tage Homeoffice
        stundenlohn_basis=Decimal("28.00"),
        stundenlohn_streuung=Decimal("5.00"),
        abteilung_kuerzel="BDL",
    ),
)


# ──────────────────────────────────────────────────────────────────────────────
# Vornamen/Nachnamen Pools (deterministisch, fiktiv)
# ──────────────────────────────────────────────────────────────────────────────

VORNAMEN = (
    "Alexander", "Andrea", "Andreas", "Anja", "Anna", "Axel", "Barbara", "Benjamin",
    "Bettina", "Birgit", "Carsten", "Christiane", "Christina", "Christoph", "Claudia",
    "Daniel", "Daniela", "David", "Denise", "Dirk", "Dominik", "Doris", "Eva",
    "Felix", "Florian", "Franziska", "Gabriele", "Gerhard", "Heike", "Heiko", "Henning",
    "Holger", "Ingrid", "Iris", "Jan", "Jana", "Janina", "Jens", "Jessica", "Jochen",
    "Julia", "Jürgen", "Karin", "Katja", "Kay", "Kerstin", "Klaus", "Kornelia", "Lars",
    "Laura", "Lena", "Lisa", "Lothar", "Lukas", "Maik", "Manfred", "Manuel", "Marc",
    "Marco", "Marcus", "Margit", "Maria", "Mario", "Markus", "Martin", "Martina", "Matthias",
    "Melanie", "Michael", "Michaela", "Monika", "Nadine", "Nicole", "Nils", "Oliver",
    "Patrick", "Patricia", "Paul", "Petra", "Philipp", "Ralf", "Ramona", "Rainer",
    "Regina", "Reinhard", "Renate", "René", "Robert", "Roland", "Sabine", "Sandra",
    "Sascha", "Sebastian", "Simone", "Stefan", "Stefanie", "Sven", "Svenja", "Tanja",
    "Thomas", "Thorsten", "Tina", "Tobias", "Udo", "Ulf", "Ulrike", "Uwe", "Vanessa",
    "Walter", "Wolfgang",
)

NACHNAMEN = (
    "Müller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker",
    "Schulz", "Hoffmann", "Schäfer", "Koch", "Bauer", "Richter", "Klein", "Wolf",
    "Schröder", "Neumann", "Schwarz", "Zimmermann", "Braun", "Krüger", "Hofmann",
    "Hartmann", "Lange", "Schmitt", "Werner", "Schmitz", "Krause", "Meier", "Lehmann",
    "Schmid", "Schulze", "Maier", "Köhler", "Herrmann", "König", "Walter", "Mayer",
    "Huber", "Kaiser", "Fuchs", "Peters", "Lang", "Scholz", "Möller", "Weiß",
    "Jung", "Hahn", "Vogel", "Friedrich", "Keller", "Graf", "Roth", "Berger",
    "Ludwig", "Schmitt", "Baumann", "Kraft", "Böhm", "Pohl", "Hess", "Wallner",
)


# ──────────────────────────────────────────────────────────────────────────────
# Haupt-Seed-Funktion
# ──────────────────────────────────────────────────────────────────────────────

def _slugify_email_part(raw: str) -> str:
    rep = (
        raw.lower()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
        .replace("é", "e")
    )
    return "".join(ch for ch in rep if ch.isalnum())


async def seed_suedwerk_mitarbeiter(
    db: AsyncSession,
    *,
    tenant: Tenant,
    kolonnen: Sequence[Kolonne],
    qualifikationen: Sequence[Qualifikation],
    today: date,
    pw_hash: Optional[str] = None,
) -> Tuple[List[Mitarbeiter], List[Kolonne], Dict[str, int]]:
    """Erzeugt 6 Abteilungen (105 MA), Kolonnen & KolonneMitglied-Verknüpfungen."""
    if settings.ENVIRONMENT == "production" or not settings.DEMO_MODE:
        raise RuntimeError("seed_suedwerk_mitarbeiter nur bei DEMO_MODE=true & ENV!=production")

    if pw_hash is None:
        demo_pw = __import__("os").environ.get("DEMO_SEED_PASSWORD") or __import__("secrets").token_urlsafe(24)
        pw_hash = hash_password(demo_pw)

    qual_list = list(qualifikationen)

    # Bestehende Kolonnen laden/erweitern
    existing_kolonnen = {k.name: k for k in kolonnen}
    neue_kolonnen: List[Kolonne] = []

    # Für jede Abteilung eine Kolonne (plus Zusatz-Kolonnen für große Abteilungen)
    kolonne_fuer_abteilung: Dict[str, Kolonne] = {}

    for abt_spec in ABTEILUNGEN:
        # Hauptkolonne
        kol_name = f"{abt_spec.abteilung_kuerzel} Team"
        if kol_name in existing_kolonnen:
            kol = existing_kolonnen[kol_name]
        else:
            kol = Kolonne(
                id=_det_uuid(f"kol-{abt_spec.abteilung_kuerzel}"),
                tenant_id=tenant.id,
                name=kol_name,
                beschreibung=abt_spec.beschreibung,
                is_active=True,
            )
            db.add(kol)
            neue_kolonnen.append(kol)
        kolonne_fuer_abteilung[abt_spec.name] = kol

        # Bei großen Abteilungen (Montage, Anlagenservice) zweite Kolonne
        if abt_spec.abteilung_kuerzel in ("MHB", "ANS", "ELS"):
            kol2_name = f"{abt_spec.abteilung_kuerzel} Team 2"
            if kol2_name in existing_kolonnen:
                kol2 = existing_kolonnen[kol2_name]
            else:
                kol2 = Kolonne(
                    id=_det_uuid(f"kol-{abt_spec.abteilung_kuerzel}-2"),
                    tenant_id=tenant.id,
                    name=kol2_name,
                    beschreibung=f"Zweite Kolonne: {abt_spec.beschreibung}",
                    is_active=True,
                )
                db.add(kol2)
                neue_kolonnen.append(kol2)
            kolonne_fuer_abteilung[f"{abt_spec.name} 2"] = kol2

    await db.flush()

    # Alle Kolonnen sammeln
    alle_kolonnen = list(kolonnen) + neue_kolonnen

    # Mitarbeiter erzeugen
    employees: List[Mitarbeiter] = []
    kolonne_mitglieder_data: List[Dict[str, Any]] = []

    pnr_counter = 2000  # Start bei 2000 (1000-1999 sind Mustermann Bau)
    vn_idx = 0
    nn_idx = 0
    used_emails: set[str] = set()

    for abt_idx, abt_spec in enumerate(ABTEILUNGEN):
        abt_kolonnen = [k for name, k in kolonne_fuer_abteilung.items() if name.startswith(abt_spec.name)]

        rollen_liste: List[str] = []
        for rolle, count in abt_spec.rollen_verteilung.items():
            rollen_liste.extend([rolle] * count)

        while len(rollen_liste) < abt_spec.mitarbeiter_count:
            rollen_liste.append("mitarbeiter")

        for i, rolle in enumerate(rollen_liste[:abt_spec.mitarbeiter_count]):
            vorname = VORNAMEN[vn_idx % len(VORNAMEN)]
            nachname = NACHNAMEN[(nn_idx + (vn_idx // len(VORNAMEN))) % len(NACHNAMEN)]
            vn_idx += 1
            nn_idx += 1

            pnr = f"{abt_spec.abteilung_kuerzel}{pnr_counter:04d}"
            pnr_counter += 1

            email_base = f"{_slugify_email_part(vorname)}.{_slugify_email_part(nachname)}"
            email = f"{email_base}@suedwerk.demo.timestamps.local"
            if email in used_emails:
                email = f"{email_base}.{pnr.lower()}@suedwerk.demo.timestamps.local"
            used_emails.add(email)

            import hashlib
            jitter_seed = hashlib.md5(pnr.encode()).digest()[0]
            lohn = abt_spec.stundenlohn_basis + Decimal(str((jitter_seed % 100) / 100 * float(abt_spec.stundenlohn_streuung)))

            eintritt_jahr = 2020 + (jitter_seed % 5)
            eintritt_monat = 1 + (jitter_seed % 12)
            eintritt_tag = 1 + (jitter_seed % 28)
            eintrittsdatum = date(eintritt_jahr, eintritt_monat, eintritt_tag)

            employment_type = "FULL_TIME"
            if rolle == "mitarbeiter" and i >= abt_spec.mitarbeiter_count - 2:
                employment_type = "APPRENTICE" if jitter_seed % 2 == 0 else "MINIJOB"

            haupt_qual = qual_list[(abt_idx + i) % len(qual_list)] if qual_list else None
            zugewiesene_kolonne = abt_kolonnen[i % len(abt_kolonnen)]

            erfasst_eigene_zeit = rolle not in ("admin", "pruefer_readonly", "disponent", "projektleiter", "sachbearbeiter_lohn")
            if rolle == "kolonnenführer":
                erfasst_eigene_zeit = True

            emp = Mitarbeiter(
                id=_det_uuid(f"emp-{pnr}"),
                tenant_id=tenant.id,
                kolonne_id=zugewiesene_kolonne.id,
                email=email,
                name=f"{vorname} {nachname}",
                vorname=vorname,
                nachname=nachname,
                personalnummer=pnr,
                abteilung=abt_spec.name,
                stammabteilung=abt_spec.name,
                rolle=rolle,
                stundenlohn_eur=lohn.quantize(Decimal("0.01")),
                ist_festgehalt=rolle in ("admin", "projektleiter", "sachbearbeiter_lohn", "disponent"),
                employment_type=employment_type,
                erfasst_eigene_zeit=erfasst_eigene_zeit,
                erfassungsmodus=abt_spec.erfassungsmodus,
                eintrittsdatum=eintrittsdatum,
                qualifikation_id=haupt_qual.id if haupt_qual else None,
                is_active=True,
                password_hash=pw_hash,
                preferred_locale="de",
            )
            employees.append(emp)

            # KolonneMitglied für Hauptkolonne
            kolonne_mitglieder_data.append({
                "tenant_id": tenant.id,
                "kolonne_id": zugewiesene_kolonne.id,
                "user_id": emp.id,  # wird nach flush gesetzt
                "rolle": "fuehrer" if rolle == "kolonnenführer" else "mitglied",
                "ist_haupt": True,
            })

            if abt_spec.abteilung_kuerzel in ("MHB", "ELS") and len(abt_kolonnen) > 1:
                zweite_kolonne = abt_kolonnen[1] if zugewiesene_kolonne == abt_kolonnen[0] else abt_kolonnen[0]
                kolonne_mitglieder_data.append({
                    "tenant_id": tenant.id,
                    "kolonne_id": zweite_kolonne.id,
                    "user_id": emp.id,
                    "rolle": "mitglied",
                    "ist_haupt": False,
                })

    db.add_all(employees)
    await db.flush()

    from app.models.kolonne_mitglied import KolonneMitglied
    for km_data in kolonne_mitglieder_data:
        db.add(KolonneMitglied(id=_det_uuid(f"km-{km_data['kolonne_id']}-{km_data['user_id']}"), **km_data))

    for abt_spec in ABTEILUNGEN:
        abt_kolonnen = [k for name, k in kolonne_fuer_abteilung.items() if name.startswith(abt_spec.name)]
        for kol in abt_kolonnen:
            fuehrer = next(
                (e for e in employees if e.kolonne_id == kol.id and e.rolle == "kolonnenführer"),
                None,
            )
            if fuehrer is None:
                fuehrer = next(
                    (e for e in employees if e.abteilung == abt_spec.name and e.rolle == "kolonnenführer"),
                    None,
                )
            if fuehrer:
                kol.kolonnenfuehrer_id = fuehrer.id

    await db.flush()

    summary = {
        "abteilungen": len(ABTEILUNGEN),
        "mitarbeiter": len(employees),
        "kolonnen_neu": len(neue_kolonnen),
        "kolonnen_gesamt": len(alle_kolonnen),
        "kolonne_mitglieder": len(kolonne_mitglieder_data),
    }

    return employees, alle_kolonnen, summary