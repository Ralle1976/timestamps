"""
TimeStamps Backend - Test Data Factories
Factory Boy factories für strukturierte Test-Daten-Generierung
"""
import factory
from datetime import datetime, timedelta, time
from factory import Faker, LazyAttribute, Sequence, SubFactory
from typing import Optional
import random


# =============================================================================
# BASE FACTORY
# =============================================================================

class BaseFactory(factory.Factory):
    """Base factory mit common fields"""

    class Meta:
        abstract = True

    id = Sequence(lambda n: f"test-id-{n}")
    created_at = Faker("date_time_between", start_date="-30d", end_date="now")
    updated_at = LazyAttribute(lambda obj: obj.created_at)


# =============================================================================
# TENANT FACTORY
# =============================================================================

class TenantFactory(BaseFactory):
    """Factory für Tenant/Firma"""

    class Meta:
        model = dict  # Will be replaced with actual model when available

    tenant_id = Sequence(lambda n: f"tenant-{n:04d}")
    name = Faker("company")
    aktiv = True

    # Settings
    rundung_typ = "15_min"
    auto_ausstempelung = False
    max_tagesarbeitszeit_stunden = 12.0

    # Contact
    email = Faker("company_email")
    telefon = Faker("phone_number")

    # Address
    strasse = Faker("street_address")
    plz = Faker("postcode")
    stadt = Faker("city")


# =============================================================================
# USER FACTORY
# =============================================================================

class UserFactory(BaseFactory):
    """Factory für User/Mitarbeiter"""

    class Meta:
        model = dict

    user_id = Sequence(lambda n: f"user-{n:04d}")
    tenant_id = "test-tenant-0001"

    email = Faker("email")
    vorname = Faker("first_name")
    nachname = Faker("last_name")

    rolle = "mitarbeiter"  # mitarbeiter, kolonnenleiter, admin, superadmin
    aktiv = True

    # Password (hashed in real system)
    password_hash = "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LPqXN0Z0qN8/LPqXN"

    # Settings
    bevorzugte_sprache = "de"
    benachrichtigungen_email = True

    @factory.post_generation
    def set_full_name(obj, create, extracted, **kwargs):
        """Set full_name based on vorname and nachname"""
        obj["full_name"] = f"{obj['vorname']} {obj['nachname']}"


class AdminUserFactory(UserFactory):
    """Factory für Admin-User"""

    rolle = "admin"
    email = Faker("email", domain="admin.timestamps.local")


class KolonnenleiterFactory(UserFactory):
    """Factory für Kolonnenleiter"""

    rolle = "kolonnenleiter"


# =============================================================================
# KOLONNE FACTORY
# =============================================================================

class KolonneFactory(BaseFactory):
    """Factory für Kolonne (Team)"""

    class Meta:
        model = dict

    kolonne_id = Sequence(lambda n: f"kolonne-{n:04d}")
    tenant_id = "test-tenant-0001"

    name = Sequence(lambda n: f"Kolonne {chr(65 + n)}")  # Kolonne A, B, C, ...
    beschreibung = Faker("sentence")

    leiter_id = "user-0001"
    aktiv = True

    # Statistics (würden in DB berechnet)
    anzahl_mitglieder = LazyAttribute(lambda _: random.randint(3, 15))


# =============================================================================
# AUFTRAG FACTORY
# =============================================================================

class AuftragFactory(BaseFactory):
    """Factory für Auftrag/Projekt"""

    class Meta:
        model = dict

    auftrag_id = Sequence(lambda n: f"auftrag-{n:04d}")
    tenant_id = "test-tenant-0001"

    name = Sequence(lambda n: f"Projekt {n:03d} - {Faker('catch_phrase').generate({})}")
    beschreibung = Faker("paragraph")

    kunde = Faker("company")
    status = "aktiv"  # aktiv, pausiert, abgeschlossen

    start_datum = Faker("date_between", start_date="-60d", end_date="today")
    ende_datum = LazyAttribute(
        lambda obj: (obj.start_datum + timedelta(days=random.randint(30, 180))) if obj.status == "abgeschlossen" else None
    )

    # Budget/Kalkulation (optional)
    budget_stunden = LazyAttribute(lambda _: random.randint(100, 2000))
    stundensatz = 65.0


# =============================================================================
# ZEITERFASSUNG FACTORY
# =============================================================================

class ZeiterfassungFactory(BaseFactory):
    """Factory für Zeiterfassungs-Einträge"""

    class Meta:
        model = dict

    zeiterfassung_id = Sequence(lambda n: f"zeit-{n:06d}")
    tenant_id = "test-tenant-0001"
    user_id = "user-0001"

    # Type
    art = "kommen"  # kommen, gehen, pause_start, pause_ende

    # Timestamps
    start_zeit = Faker("date_time_between", start_date="-7d", end_date="now")
    start_zeit_gerundet = LazyAttribute(
        lambda obj: obj.start_zeit.replace(minute=(obj.start_zeit.minute // 15) * 15, second=0, microsecond=0)
    )

    ende_zeit = None
    ende_zeit_gerundet = None

    # Location
    ort = Faker("city")
    gps_lat = Faker("latitude")
    gps_lon = Faker("longitude")

    # Assignments
    kolonne_id = "kolonne-0001"
    auftrag_id = "auftrag-0001"

    # Notes
    notiz = Faker("sentence", nb_words=6)

    # Validation
    ist_manuell = False
    bearbeitet_von = None
    bearbeitungs_grund = None


class CompletedZeiterfassungFactory(ZeiterfassungFactory):
    """Factory für abgeschlossene Zeiterfassung (mit Ende-Zeit)"""

    ende_zeit = LazyAttribute(
        lambda obj: obj.start_zeit + timedelta(hours=random.uniform(6.0, 10.0))
    )
    ende_zeit_gerundet = LazyAttribute(
        lambda obj: obj.ende_zeit.replace(minute=(obj.ende_zeit.minute // 15) * 15, second=0, microsecond=0) if obj.ende_zeit else None
    )

    arbeitsdauer_stunden = LazyAttribute(
        lambda obj: round((obj.ende_zeit_gerundet - obj.start_zeit_gerundet).total_seconds() / 3600, 2) if obj.ende_zeit_gerundet else 0
    )


# =============================================================================
# PAUSE FACTORY
# =============================================================================

class PauseFactory(BaseFactory):
    """Factory für Pausen"""

    class Meta:
        model = dict

    pause_id = Sequence(lambda n: f"pause-{n:06d}")
    zeiterfassung_id = "zeit-000001"

    start = Faker("date_time_between", start_date="-1d", end_date="now")
    ende = LazyAttribute(lambda obj: obj.start + timedelta(minutes=random.choice([15, 30, 45])))

    dauer_minuten = LazyAttribute(
        lambda obj: int((obj.ende - obj.start).total_seconds() / 60)
    )


# =============================================================================
# ANTRAG FACTORY
# =============================================================================

class AntragFactory(BaseFactory):
    """Factory für Anträge (Urlaub, Krankheit, etc.)"""

    class Meta:
        model = dict

    antrag_id = Sequence(lambda n: f"antrag-{n:05d}")
    tenant_id = "test-tenant-0001"
    user_id = "user-0001"

    typ = "urlaub"  # urlaub, krank, sonderurlaub, unbezahlt
    status = "pending"  # pending, genehmigt, abgelehnt

    start_datum = Faker("date_between", start_date="+1d", end_date="+30d")
    ende_datum = LazyAttribute(
        lambda obj: obj.start_datum + timedelta(days=random.randint(1, 14))
    )

    anzahl_tage = LazyAttribute(
        lambda obj: (obj.ende_datum - obj.start_datum).days + 1
    )

    grund = Faker("sentence")
    notiz = Faker("paragraph", nb_sentences=3)

    # Approval
    genehmigt_von = None
    genehmigt_am = None
    ablehnungsgrund = None


class GenehmigterAntragFactory(AntragFactory):
    """Factory für genehmigte Anträge"""

    status = "genehmigt"
    genehmigt_von = "admin-0001"
    genehmigt_am = LazyAttribute(lambda obj: obj.created_at + timedelta(hours=2))


# =============================================================================
# AUDIT LOG FACTORY
# =============================================================================

class AuditLogFactory(BaseFactory):
    """Factory für Audit-Log-Einträge"""

    class Meta:
        model = dict

    audit_id = Sequence(lambda n: f"audit-{n:08d}")
    tenant_id = "test-tenant-0001"

    aktion = "zeiterfassung_create"
    entitaet = "zeiterfassung"
    entitaet_id = "zeit-000001"

    user_id = "user-0001"
    timestamp = Faker("date_time_between", start_date="-30d", end_date="now")

    alte_werte = None
    neue_werte = {"start_zeit": "2025-01-15T07:00:00"}

    ip_adresse = Faker("ipv4")
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


# =============================================================================
# FACTORY BUILDER HELPERS
# =============================================================================

class FactoryBuilder:
    """Helper class for building complex test scenarios"""

    @staticmethod
    def create_full_tenant_scenario():
        """
        Erstellt komplettes Tenant-Szenario:
        - 1 Tenant
        - 1 Admin
        - 3 Kolonnenleiter
        - 15 Mitarbeiter
        - 5 Kolonnen
        - 10 Aufträge
        """
        tenant = TenantFactory()

        # Users
        admin = AdminUserFactory(tenant_id=tenant["tenant_id"])
        kolonnenleiter = [
            KolonnenleiterFactory(tenant_id=tenant["tenant_id"])
            for _ in range(3)
        ]
        mitarbeiter = [
            UserFactory(tenant_id=tenant["tenant_id"])
            for _ in range(15)
        ]

        # Kolonnen
        kolonnen = [
            KolonneFactory(
                tenant_id=tenant["tenant_id"],
                leiter_id=kolonnenleiter[i % 3]["user_id"]
            )
            for i in range(5)
        ]

        # Aufträge
        auftraege = [
            AuftragFactory(tenant_id=tenant["tenant_id"])
            for _ in range(10)
        ]

        return {
            "tenant": tenant,
            "admin": admin,
            "kolonnenleiter": kolonnenleiter,
            "mitarbeiter": mitarbeiter,
            "kolonnen": kolonnen,
            "auftraege": auftraege
        }

    @staticmethod
    def create_workday_scenario(user_id="user-0001", date=None):
        """
        Erstellt realistischen Arbeitstag:
        - Clock-In morgens
        - 2 Pausen
        - Clock-Out abends
        """
        if date is None:
            date = datetime.now().date()

        # Clock-In
        clock_in = ZeiterfassungFactory(
            user_id=user_id,
            start_zeit=datetime.combine(date, time(7, 0)),
            start_zeit_gerundet=datetime.combine(date, time(7, 0))
        )

        # Pausen
        pausen = [
            PauseFactory(
                zeiterfassung_id=clock_in["zeiterfassung_id"],
                start=datetime.combine(date, time(9, 0)),
                ende=datetime.combine(date, time(9, 15))
            ),
            PauseFactory(
                zeiterfassung_id=clock_in["zeiterfassung_id"],
                start=datetime.combine(date, time(12, 0)),
                ende=datetime.combine(date, time(12, 30))
            )
        ]

        # Clock-Out (completed entry)
        clock_out = CompletedZeiterfassungFactory(
            zeiterfassung_id=clock_in["zeiterfassung_id"],
            user_id=user_id,
            start_zeit=datetime.combine(date, time(7, 0)),
            start_zeit_gerundet=datetime.combine(date, time(7, 0)),
            ende_zeit=datetime.combine(date, time(16, 0)),
            ende_zeit_gerundet=datetime.combine(date, time(16, 0))
        )

        return {
            "zeiterfassung": clock_out,
            "pausen": pausen
        }

    @staticmethod
    def create_multi_tenant_isolation_scenario():
        """
        Erstellt 2 Tenants für Isolation-Tests
        """
        tenant_a = TenantFactory(tenant_id="tenant-a", name="Firma A")
        tenant_b = TenantFactory(tenant_id="tenant-b", name="Firma B")

        users_a = [UserFactory(tenant_id="tenant-a") for _ in range(5)]
        users_b = [UserFactory(tenant_id="tenant-b") for _ in range(5)]

        kolonnen_a = [KolonneFactory(tenant_id="tenant-a") for _ in range(2)]
        kolonnen_b = [KolonneFactory(tenant_id="tenant-b") for _ in range(2)]

        return {
            "tenant_a": {
                "tenant": tenant_a,
                "users": users_a,
                "kolonnen": kolonnen_a
            },
            "tenant_b": {
                "tenant": tenant_b,
                "users": users_b,
                "kolonnen": kolonnen_b
            }
        }


# =============================================================================
# EXPORT HELPERS
# =============================================================================

def create_csv_export_data(days=30):
    """Erstellt Test-Daten für CSV-Export Tests"""
    data = []
    base_date = datetime.now() - timedelta(days=days)

    for i in range(days):
        current_date = base_date + timedelta(days=i)

        # Skip weekends
        if current_date.weekday() >= 5:
            continue

        entry = CompletedZeiterfassungFactory(
            start_zeit=datetime.combine(current_date.date(), time(7, 0)),
            ende_zeit=datetime.combine(current_date.date(), time(16, 0))
        )
        data.append(entry)

    return data
