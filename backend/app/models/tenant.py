"""
TimeStamps Backend - Tenant Models
Multi-tenant support for organization isolation
"""
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any, Dict, Optional, List
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    String, Boolean, Integer, Numeric, Text, DateTime, Time, Interval,
    CheckConstraint, ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base


class Tenant(Base):
    """
    Tenant Model - Represents an organization/company.

    Each tenant has isolated data and settings for multi-tenancy support.
    """
    __tablename__ = "tenants"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Core Fields
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, unique=True, nullable=False, index=True)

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

    # Status & Limits
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    max_users: Mapped[int] = mapped_column(Integer, default=50, server_default="50")
    subscription_tier: Mapped[str] = mapped_column(
        Text,
        default="basic",
        server_default="'basic'"
    )
    is_demo_sandbox: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    sandbox_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    settings: Mapped[Optional["TenantSettings"]] = relationship(
        "TenantSettings",
        back_populates="tenant",
        uselist=False,
        cascade="all, delete-orphan"
    )
    mitarbeiter: Mapped[List["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    kolonnen: Mapped[List["Kolonne"]] = relationship(
        "Kolonne",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    auftraege: Mapped[List["Auftrag"]] = relationship(
        "Auftrag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    zeiteintraege: Mapped[List["Zeiteintrag"]] = relationship(
        "Zeiteintrag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    antraege: Mapped[List["Antrag"]] = relationship(
        "Antrag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    # MS 12: Abwesenheitskatalog, Betriebsferien, Urlaubskonten, Monatsabschluesse
    abwesenheitsarten: Mapped[List["Abwesenheitsart"]] = relationship(
        "Abwesenheitsart",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    betriebsferien: Mapped[List["Betriebsferien"]] = relationship(
        "Betriebsferien",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    urlaubskonten: Mapped[List["Urlaubskonto"]] = relationship(
        "Urlaubskonto",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    monatsabschluesse: Mapped[List["Monatsabschluss"]] = relationship(
        "Monatsabschluss",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        "AuditLog",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    arbeitszeitkonten: Mapped[List["Arbeitszeitkonto"]] = relationship(
        "Arbeitszeitkonto",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    arbeitszeitkalender: Mapped[Optional["Arbeitszeitkalender"]] = relationship(
        "Arbeitszeitkalender",
        back_populates="tenant",
        uselist=False,
        cascade="all, delete-orphan"
    )
    feiertage: Mapped[List["Feiertag"]] = relationship(
        "Feiertag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    jugendschutz_profile: Mapped[List["JugendschutzProfil"]] = relationship(
        "JugendschutzProfil",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    jugendschutz_restriktionen: Mapped[List["JugendschutzRestriktion"]] = relationship(
        "JugendschutzRestriktion",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    jugendschutz_verstoesse: Mapped[List["JugendschutzVerstoss"]] = relationship(
        "JugendschutzVerstoss",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    mutterschutz_profile: Mapped[List["MutterschutzProfil"]] = relationship(
        "MutterschutzProfil",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    beschaeftigungsverbote: Mapped[List["Beschaeftigungsverbot"]] = relationship(
        "Beschaeftigungsverbot",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    stillzeiten: Mapped[List["Stillzeit"]] = relationship(
        "Stillzeit",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    gefaehrdungsbeurteilungen: Mapped[List["Gefaehrdungsbeurteilung"]] = relationship(
        "Gefaehrdungsbeurteilung",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    export_jobs: Mapped[List["ExportJob"]] = relationship(
        "ExportJob",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    export_templates: Mapped[List["ExportTemplate"]] = relationship(
        "ExportTemplate",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Tenant(id={self.id}, name={self.name}, slug={self.slug})>"


class TenantSettings(Base):
    """
    Tenant Settings Model - Configuration per tenant.

    Stores tenant-specific settings like rounding rules, auto-logout, etc.
    """
    __tablename__ = "tenant_settings"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Key
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        unique=True,
        nullable=False
    )

    # Time Rounding Settings
    rundung: Mapped[str] = mapped_column(
        Text,
        default="5_min",
        server_default="'5_min'",
        nullable=False
    )

    # MS 2 Zwei-Schichten-Zeitmodell: default-Buchungsmodus fuer die
    # Auftrags-/Leistungsbuchung (Schicht B). 'einzelbuchung' = 1:1,
    # 'kolonne' = fuer Kolonnenmitglieder (individuelles Ab-/Zuwählen),
    # 'multikolonne' = mehrere Kolonnen parallel (Tageswechsel).
    buchungsmodus: Mapped[str] = mapped_column(
        Text,
        default="einzelbuchung",
        server_default="'einzelbuchung'",
        nullable=False
    )

    # Auto-Logout Settings
    auto_ausstempelung: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false"
    )
    auto_ausstempelung_zeit: Mapped[time] = mapped_column(
        Time,
        default=time(18, 0, 0),
        server_default="'18:00:00'"
    )

    # Break Settings
    pause_automatisch: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false"
    )
    # Python default as timedelta: asyncpg does not bind a string to an
    # INTERVAL column - with default="30 minutes" every INSERT of this row failed.
    pause_dauer: Mapped[Optional[timedelta]] = mapped_column(
        Interval,
        default=timedelta(minutes=30),
        server_default="'30 minutes'"
    )

    # Edit Permissions
    erlaubte_edit_tage: Mapped[int] = mapped_column(
        Integer,
        default=7,
        server_default="7"
    )

    # Beginn-Tag-Prinzip (MS 8): Wem gehoert eine tagueberschreitende
    # Schicht fuer Arbeitszeitkonto/Soll? 'schichtbeginn' (Default,
    # Konvention arbeitstag.tag) oder 'kalendertag' (Ist wird um
    # Mitternacht tag-genau gesplittet). Der §3b-Zuschlags-Split ist IMMER
    # minutengenau und unabhaengig davon (sfn_3b-Engine).
    beginntag_prinzip: Mapped[str] = mapped_column(
        Text,
        default="schichtbeginn",
        server_default="'schichtbeginn'",
        nullable=False,
        comment="schichtbeginn oder kalendertag (Arbeitszeitkonto/Soll)"
    )

    # MiLoG (BP-014/015): Prüfschwelle des Mandanten für §2 MiLoG.
    # KEINE Gesetzeswahrheit: NULL = globaler Default aus Settings
    # (DEFAULT_MINDESTLOHN_EUR) — Stand bitte prüfen/jährlich anpassen.
    mindestlohn_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(6, 2),
        nullable=True,
        comment="Minimum wage threshold in EUR (MiLoG); NULL = global default"
    )

    # Mail delivery (settings page). smtp_host NULL = server defaults from
    # the environment. smtp_password_enc is a Fernet token (key
    # SETTINGS_ENCRYPTION_KEY); the password never leaves the database in plain text.
    smtp_host: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    smtp_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    smtp_user: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    smtp_password_enc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    smtp_from: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    smtp_security: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    # DATEV Lohnimportdatenservice (hr:files, MS 6). Pattern wie smtp_*
    # password: datev_client_secret_enc ist ein Fernet-Token (Schluessel
    # SETTINGS_ENCRYPTION_KEY), das Secret verlässt die DB nie im Klartext.
    # URLs sind bewusst konfigurierbar, weil DATEV-Endpunkte je nach
    # Zertifizierungsstand des Kundenkontos variieren koennen.
    datev_client_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    datev_client_secret_enc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    datev_customer_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    datev_umgebung: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    datev_token_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    datev_upload_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Pflicht-2FA (MS 7): Mandanten-Policy. FALSE-Default = der Mandant
    # schaltet die Pflicht bewusst frei (Enforcement erzwingt Setup an der
    # Anmeldung, kein Lockout des Bestands). rollen-NULL = Code-Default
    # (admin, sachbearbeiter_lohn, projektleiter).
    mfa_pflicht_aktiv: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false",
        comment="TRUE = Pflicht-2FA fuer die Policy-Rollen erzwingen"
    )
    mfa_pflicht_alle_rollen: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false",
        comment="TRUE = Pflicht-2FA fuer ALLE Rollen (optional aktivierbar)"
    )
    mfa_pflicht_rollen: Mapped[Optional[List[str]]] = mapped_column(
        JSONB, nullable=True,
        comment="Rollen-Liste (NULL = Default: admin, sachbearbeiter_lohn, projektleiter)"
    )

    # MS 10 DSGVO-Zweitmonitor: PIN-Hash (bcrypt) fuer die Monitor-Entsperrung.
    # NULL = keine PIN gesetzt; der Token-Weg bleibt gueltig, die UI weist auf
    # die empfohlene Einrichtung in der Monitor-Verwaltung hin.
    monitor_pin_hash: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Aussendienst Pro (MS 14): optionales Modul Fahrtzeit/Kilometer/VMA/
    # Ausloese + digitaler Kunden-Regiebericht. Default AUS - der Mandant
    # schaltet es explizit ueber die Einstellungen oder ein Branchen-Preset frei.
    aussendienst_pro_aktiv: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="Aussendienst Pro Modul aktiviert (Feature-Flag)",
    )

    # MS 13 Branchen-Presets. Steuern nur die sichtbare Komplexitaet der
    # Oberflaeche (Navigation, Felder) - keine Sicherheitsgrenze: die
    # Backend-Routen der ausgeblendeten Module bleiben erreichbar.
    branche_preset: Mapped[str] = mapped_column(
        Text,
        default="bau_handwerk",
        # plain string on purpose: the ORM quotes it for the DDL
        server_default="bau_handwerk",
        nullable=False,
        comment="Industry preset of the tenant (catalog: services/branchen_presets)"
    )
    module_flags: Mapped[Optional[Dict[str, bool]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Per-module overrides of the preset; NULL = preset matrix unchanged"
    )
    preset_gewaehlt_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Set once the admin chose the preset actively (NULL = onboarding open)"
    )

    # MS 13 Stundenzettel: Freigabe des eigenen Bogens, solange niemand
    # sonst im Mandant freigeben kann (Ein-Personen-Betrieb).
    stundenzettel_selbstfreigabe: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false"
    )

    # MS 13 Pausenautomatik (ArbZG §4) - wirkt nur mit pause_automatisch.
    pause_automatik_platzierung: Mapped[str] = mapped_column(
        Text,
        default="mitte",
        server_default="mitte",
        nullable=False,
        comment="mitte = centered in the longest pause-free span, fest = pause_automatik_uhrzeit"
    )
    pause_automatik_uhrzeit: Mapped[time] = mapped_column(
        Time,
        default=time(12, 30),
        server_default="12:30:00",
        nullable=False
    )

    # MS 13 Hinweisregeln; NULL = die Defaults aus schemas.hinweise.
    hinweis_regeln: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True
    )

    # GPS & OpenStreetMap Add-on (opt-in, modular)
    gps_addon_aktiv: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    gps_modus: Mapped[str] = mapped_column(
        Text, nullable=False, default="optional", server_default=text("'optional'")
    )
    gps_default_radius_green_m: Mapped[int] = mapped_column(
        Integer, nullable=False, default=100, server_default=text("100")
    )
    gps_default_radius_yellow_m: Mapped[int] = mapped_column(
        Integer, nullable=False, default=300, server_default=text("300")
    )
    gps_max_accuracy_m: Mapped[int] = mapped_column(
        Integer, nullable=False, default=150, server_default=text("150")
    )
    gps_retention_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=90, server_default=text("90")
    )
    gps_sichtbar_admin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    gps_sichtbar_zentral_hr: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    gps_sichtbar_abteilungsleiter: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    gps_sichtbar_mitarbeiter_eigene: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    # Mandanten-Branding & UI-Theme-Presets
    theme_preset: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="bau_orange",
        server_default=text("'bau_orange'"),
    )
    brand_accent_hex: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        default=None,
    )
    brand_name_override: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        default=None,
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
        back_populates="settings"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "rundung IN ('keine', '5_min', '15_min', '30_min')",
            name="check_rundung_values"
        ),
        CheckConstraint(
            "smtp_security IS NULL OR smtp_security IN ('starttls', 'ssl', 'none')",
            name="check_smtp_security_values"
        ),
        CheckConstraint(
            "datev_umgebung IS NULL OR datev_umgebung IN ('sandbox', 'produktion')",
            name="check_datev_umgebung_values"
        ),
        CheckConstraint(
            "beginntag_prinzip IN ('schichtbeginn', 'kalendertag')",
            name="check_beginntag_prinzip"
        ),
        CheckConstraint(
            "branche_preset IN ('buero_agentur', 'einzelbetrieb', 'bau_handwerk', "
            "'industrie_schicht', 'gastro_pflege')",
            name="check_branche_preset"
        ),
        CheckConstraint(
            "pause_automatik_platzierung IN ('mitte', 'fest')",
            name="check_pause_automatik_platzierung"
        ),
        CheckConstraint(
            "gps_modus IN ('aus', 'optional', 'aussendienst_pflicht', 'immer_pflicht_mit_consent')",
            name="check_gps_modus_values"
        ),
        CheckConstraint(
            "gps_default_radius_green_m >= 10 AND gps_default_radius_yellow_m > gps_default_radius_green_m "
            "AND gps_default_radius_yellow_m <= 50000",
            name="check_gps_radii_valid"
        ),
        CheckConstraint(
            "gps_max_accuracy_m >= 20 AND gps_max_accuracy_m <= 5000",
            name="check_gps_max_accuracy_valid"
        ),
        CheckConstraint(
            "gps_retention_days >= 7 AND gps_retention_days <= 3650",
            name="check_gps_retention_valid"
        ),
        CheckConstraint(
            "theme_preset IN ('bau_orange', 'industrie_blau', 'buero_smaragd', 'obsidian_gold', 'alpin_graphit')",
            name="check_theme_preset_values"
        ),
        CheckConstraint(
            "brand_accent_hex IS NULL OR brand_accent_hex ~ '^#[0-9A-Fa-f]{6}$'",
            name="check_brand_accent_hex_format"
        ),
        CheckConstraint(
            "brand_name_override IS NULL OR char_length(btrim(brand_name_override)) BETWEEN 1 AND 64",
            name="check_brand_name_override_len"
        ),
    )

    def __repr__(self) -> str:
        return f"<TenantSettings(tenant_id={self.tenant_id}, rundung={self.rundung})>"
