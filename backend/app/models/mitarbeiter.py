"""
TimeStamps Backend - Mitarbeiter (Employee) Model
User management with role-based access control
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Date, Integer, Numeric, Text, DateTime, ForeignKey,
    CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB, UUID as PostgreSQL_UUID

from app.db.database import Base


class Mitarbeiter(Base):
    """
    Mitarbeiter Model - Represents an employee/user.

    Includes authentication, authorization, and profile information.
    """
    __tablename__ = "mitarbeiter"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Keys
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    auth_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        nullable=True,
        comment="Optional legacy external auth user ID"
    )
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
        comment="Default team for this employee"
    )
    # MS 4: Tarifgruppe/Qualifikation fuer die Nachkalkulation - der
    # Lohn-/Kostensatz kommt aus den versionierten Saetzen dieser Gruppe.
    qualifikation_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("qualifikationen.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Qualifikation/Tarifgruppe des Mitarbeiters"
    )

    # Contact Information
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False, index=True)
    email_privat: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    telefon: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    telefon_privat: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Personal Information
    name: Mapped[str] = mapped_column(Text, nullable=False)
    vorname: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    nachname: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    namenskuerzel: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    personalnummer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    eintrittsdatum: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    austrittsdatum: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Compliance identifiers (required by GoBD/SV/Lohnsteuer/Zoll exports)
    sv_nummer: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Social security number (DRV SV-Pruefung)"
    )
    steuer_id: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Tax ID (Lohnsteuer-Pruefung)"
    )
    ausweis_nummer: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="ID card number (FKS/Zoll-Pruefung)"
    )
    # MiLoG (BP-014/015): effektiver Stundenlohn für die §2-Prüfung gegen
    # den Mindestlohn. NULL = nicht hinterlegt, Prüfung nicht möglich.
    stundenlohn_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Hourly wage in EUR (MiLoG check); NULL = not maintained"
    )
    ist_festgehalt: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="TRUE = Festgehalt/Monatsgehalt (Festgehalt-Doppelzahlungs-Schutz DATEV)"
    )
    employment_type: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="FULL_TIME",
        server_default=text("'FULL_TIME'"),
        comment="FULL_TIME, PART_TIME, MINIJOB, SHORT_TERM, WERKSTUDENT, APPRENTICE, FLEXTIME, SHIFT, FIXED_SALARY"
    )

    # MS 10 Leitstand: freie organisatorische Gruppierung (Filter der
    # Planungstafel). Bewusst freitextlich — Mandanten nutzen ihre eigenen
    # Begriffe (Firma 1, Montage, Verwaltung, ...).
    abteilung: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Organizational group for the planning board filter (free text)"
    )
    stammabteilung: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Canonical home department (Stammabteilung)"
    )

    # Role & Status
    rolle: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="admin, kolonnenführer, mitarbeiter, projektleiter, sachbearbeiter_lohn, pruefer_readonly"
    )
    # TimeStamps v2 (MS 1): Stempel-Zugang ist entkoppelt von der Rolle.
    # TRUE = Nutzer darf kommen/pause/gehen selbst stempeln ("Meine Zeit").
    # Backoffice-Rollen default FALSE, Feld-Rollen TRUE (die Migration
    # backfillt Bestandsnutzer mit TRUE — kein Zugangsverlust).
    erfasst_eigene_zeit: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="TRUE = eigenes Stempeln erlaubt (Stempel-App 'Meine Zeit')"
    )
    erfassungsmodus: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="kommen_gehen",
        server_default=text("'kommen_gehen'"),
        comment="kommen_gehen | auftragsbezogen | kolonne | multikolonne (exklusiv je Mitarbeiter)",
    )
    berechtigungen_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Granulare Berechtigungs-Ueberschreibungen pro Mitarbeiter (Wave 5)",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    # Self-hosted auth: bcrypt hash for password login.
    # NULL = user cannot log in with a password (e.g. pre-migration rows).
    password_hash: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="bcrypt hash (self-hosted login; NULL = no password login)"
    )
    # Bumped on logout/password change/reset — invalidates all refresh
    # tokens with an embedded token_version lower than this value.
    token_version: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    preferred_locale: Mapped[str] = mapped_column(
        Text,
        default="de",
        server_default=text("'de'"),
        nullable=False,
    )
    notify_target_reached: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )
    notify_arbzg_warning: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    notify_forgot_clockout: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    notify_forgot_clockout_hours: Mapped[int] = mapped_column(
        Integer,
        default=11,
        server_default="11",
        nullable=False,
    )
    # Wave 7: Optionales Profilfoto (DSGVO Art. 6 Abs. 1 lit. a - keine Biometrie)
    foto_storage_key: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        default=None,
        comment="Relative WebP-Bilddatei unter mitarbeiter_fotos/ (freiwillig)",
    )
    foto_einwilligung_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Zeitstempel der freiwilligen Einwilligung zur Profilfoto-Anzeige",
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("NOW()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("NOW()"),
        onupdate=datetime.utcnow
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="mitarbeiter"
    )
    kolonne: Mapped[Optional["Kolonne"]] = relationship(
        "Kolonne",
        foreign_keys=[kolonne_id],
        back_populates="mitglieder"
    )
    gefuehrte_kolonnen: Mapped[List["Kolonne"]] = relationship(
        "Kolonne",
        foreign_keys="[Kolonne.kolonnenfuehrer_id]",
        back_populates="kolonnenfuehrer"
    )
    # ORG-014: memberships in multiple crews (kolonne_mitglied table)
    kolonne_mitgliedschaften: Mapped[List["KolonneMitglied"]] = relationship(
        "KolonneMitglied",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    zeiteintraege: Mapped[List["Zeiteintrag"]] = relationship(
        "Zeiteintrag",
        foreign_keys="[Zeiteintrag.user_id]",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    antraege: Mapped[List["Antrag"]] = relationship(
        "Antrag",
        foreign_keys="[Antrag.user_id]",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    genehmigte_antraege: Mapped[List["Antrag"]] = relationship(
        "Antrag",
        foreign_keys="[Antrag.genehmigt_von]",
        back_populates="genehmiger"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        "AuditLog",
        back_populates="mitarbeiter"
    )
    export_jobs: Mapped[List["ExportJob"]] = relationship(
        "ExportJob",
        back_populates="ersteller"
    )
    arbeitszeitkonten: Mapped[List["Arbeitszeitkonto"]] = relationship(
        "Arbeitszeitkonto",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    jugendschutz_profil: Mapped[Optional["JugendschutzProfil"]] = relationship(
        "JugendschutzProfil",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    jugendschutz_restriktion: Mapped[Optional["JugendschutzRestriktion"]] = relationship(
        "JugendschutzRestriktion",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    jugendschutz_verstoesse: Mapped[List["JugendschutzVerstoss"]] = relationship(
        "JugendschutzVerstoss",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    mutterschutz_profil: Mapped[Optional["MutterschutzProfil"]] = relationship(
        "MutterschutzProfil",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    beschaeftigungsverbote_employee: Mapped[List["Beschaeftigungsverbot"]] = relationship(
        "Beschaeftigungsverbot",
        foreign_keys="[Beschaeftigungsverbot.employee_id]",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    genehmigte_beschaeftigungsverbote: Mapped[List["Beschaeftigungsverbot"]] = relationship(
        "Beschaeftigungsverbot",
        foreign_keys="[Beschaeftigungsverbot.genehmigt_von]",
        back_populates="genehmiger"
    )
    stillzeiten: Mapped[List["Stillzeit"]] = relationship(
        "Stillzeit",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    gefaehrdungsbeurteilungen_employee: Mapped[List["Gefaehrdungsbeurteilung"]] = relationship(
        "Gefaehrdungsbeurteilung",
        foreign_keys="[Gefaehrdungsbeurteilung.employee_id]",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    genehmigte_gefaehrdungsbeurteilungen: Mapped[List["Gefaehrdungsbeurteilung"]] = relationship(
        "Gefaehrdungsbeurteilung",
        foreign_keys="[Gefaehrdungsbeurteilung.genehmigt_von]",
        back_populates="beurteiler"
    )
    einsaetze: Mapped[List["Einsatz"]] = relationship(
        "Einsatz",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    planungs_ansichten: Mapped[List["PlanungsAnsicht"]] = relationship(
        "PlanungsAnsicht",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    # MS 12: Jahres-Urlaubskonto und 3-Stufen-Monatsabschluss
    urlaubskonten: Mapped[List["Urlaubskonto"]] = relationship(
        "Urlaubskonto",
        foreign_keys="[Urlaubskonto.user_id]",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )
    monatsabschluesse: Mapped[List["Monatsabschluss"]] = relationship(
        "Monatsabschluss",
        foreign_keys="[Monatsabschluss.user_id]",
        back_populates="mitarbeiter",
        cascade="all, delete-orphan"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "rolle IS NULL OR rolle IN ("
            "'admin', 'kolonnenführer', 'mitarbeiter', 'disponent', "
            "'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly')",
            name="check_rolle_values"
        ),
        CheckConstraint(
            "preferred_locale IN ('de', 'en', 'pl', 'tr', 'el', 'ar')",
            name="check_preferred_locale_values",
        ),
        CheckConstraint(
            "employment_type IN ('FULL_TIME', 'PART_TIME', 'MINIJOB', 'SHORT_TERM', "
            "'WERKSTUDENT', 'APPRENTICE', 'FLEXTIME', 'SHIFT', 'FIXED_SALARY')",
            name="check_mitarbeiter_employment_type",
        ),
        # Strikte Trennung: Administratoren verwalten Mitarbeiter und stempeln
        # nicht im Admin-Konto; pruefer_readonly ist reines Lesekonto.
        CheckConstraint(
            "NOT (erfasst_eigene_zeit AND rolle IN ('admin', 'pruefer_readonly'))",
            name="check_admin_readonly_kein_stempel"
        ),
        CheckConstraint(
            "erfassungsmodus IN ('kommen_gehen', 'auftragsbezogen', 'kolonne', 'multikolonne')",
            name="check_erfassungsmodus_values",
        ),
        UniqueConstraint('tenant_id', 'email', name='unique_tenant_email'),
    )

    def __repr__(self) -> str:
        return f"<Mitarbeiter(id={self.id}, name={self.name}, email={self.email}, rolle={self.rolle})>"

    @property
    def is_admin(self) -> bool:
        """Check if user has admin role"""
        return self.rolle == "admin"

    @property
    def is_kolonnenfuehrer(self) -> bool:
        """Check if user is a team leader"""
        return self.rolle == "kolonnenführer"

    @property
    def ist_backoffice(self) -> bool:
        """Verwaltungs-Rollen landen nach dem Login im Cockpit, nicht in
        der Stempel-App (TimeStamps v2 MS 1)."""
        return self.rolle in (
            "admin",
            "disponent",
            "projektleiter",
            "sachbearbeiter_lohn",
            "pruefer_readonly",
        )

    @property
    def full_name(self) -> str:
        """Get full name of employee"""
        if self.vorname and self.nachname:
            return f"{self.vorname} {self.nachname}"
        return self.name
