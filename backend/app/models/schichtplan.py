"""
TimeStamps Backend - Schichtplan Models (MS 8 Mehrschicht-Engine)

Vier Tabellen imselben Data-Layer wie der Rest des Stacks:

- schicht_definitionen: Stammdaten einer Schicht (Frueh/Spaet/Nacht/WE,
  Uebergabezeit, bezahlte/unbezahlte Kurzpausen, Mindestbesetzung und
  Pflicht-Qualifikation).
- schicht_zyklen: Schichtplan-Zyklus als Run-Length-Muster ("2F-2S-2N-4FREI"),
  deterministisch aus zyklus_startdatum aufgeloest (siehe
  schichtzyklus_engine). Deckt 2-/3-/4-Schicht und Vollkonti ab.
- schicht_gruppen: Besatzungsgruppen A-D mit Tages-Versatz (gruppen_offset)
  im Zyklus; optional an eine Kolonne gekoppelt, damit bestehende Crews als
  Gruppenmitglieder-Träger dienen.
- schicht_zuordnungen: auditierte Override-Zuordnung je (Mitarbeiter, Tag):
  manuelle Einordnung, Tausch oder Ausnahme. Storno statt Delete (GoBD).

Alle Enum-Spalten sind Text + CheckConstraint (Konvention des Projekts,
z. B. arbeitstag.saldierung_typ).
"""
from datetime import date, datetime, time, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Text,
    Time, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

SCHICHTARTEN = ("frueh", "spaet", "nacht", "wochenende")
ZUORDNUNG_TYPEN = ("manuell", "tausch", "ausnahme")


class SchichtDefinition(Base):
    """Stammdaten einer Schichtart des Mandanten (Code F/S/N/WE ...)."""

    __tablename__ = "schicht_definitionen"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Kurzcode im Zyklus-Muster und Plan-Grid (F, S, N, WE, ...)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    schichtart: Mapped[str] = mapped_column(
        Text, nullable=False, comment="frueh, spaet, nacht oder wochenende"
    )

    # Start-/Endzeit in Ortszeit; ende <= start => Schicht laeuft ueber
    # Mitternacht (z. B. Nacht 22:00-06:00).
    start_zeit: Mapped[time] = mapped_column(Time, nullable=False)
    ende_zeit: Mapped[time] = mapped_column(Time, nullable=False)

    # Uebergabezeit zur Folgeschicht (Minuten, fuer Schichtwechsel-Doku)
    uebergabe_min: Mapped[int] = mapped_column(
        Integer, default=15, server_default="15", nullable=False
    )

    # Kurzpausen-Politik: bezahlt (Arbeitszeit, §3b-Netto) vs. unbezahlt
    kurzpausen_bezahlt_min: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    kurzpausen_unbezahlt_min: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )

    # Besetzungs-Pflichten
    mindestbesetzung: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1", nullable=False
    )
    pflicht_qualifikation: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Wechselschicht-Flag: Qualifiziert diese Schicht fuer die
    # Wechselschichtzulage (§3b Abs. 1 S. 1 Nr. 2 EStG, BMF 24.2.1998).
    # Die BMF-Kriterien (monatlicher Wechsel, jahresdurchschnittlicher
    # Nachteinsatz) sind organisatorisch und werden vom Mandanten behauptet.
    ist_wechselschicht: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )

    ist_aktiv: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="unique_schicht_def_tenant_code"),
        CheckConstraint(
            f"schichtart IN ({', '.join(repr(a) for a in SCHICHTARTEN)})",
            name="check_schicht_def_schichtart",
        ),
        CheckConstraint(
            "mindestbesetzung >= 1 AND uebergabe_min >= 0 "
            "AND kurzpausen_bezahlt_min >= 0 AND kurzpausen_unbezahlt_min >= 0",
            name="check_schicht_def_minuten",
        ),
    )

    def __repr__(self) -> str:
        return f"<SchichtDefinition(tenant={self.tenant_id}, code={self.code})>"


class SchichtZyklus(Base):
    """Schichtzyklus (2/3/4-Schicht, Vollkonti) als Run-Length-Muster."""

    __tablename__ = "schicht_zyklen"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(Text, nullable=False)

    # Run-Length-Muster, z. B. "2F-2S-2N-4FREI" (Vollkonti 10 Tage) oder
    # "5F-2FREI-5S-2FREI" (2-Schicht, 14 Tage). Tokens: F, S, N, WE, FREI.
    # Die Engine validiert die Codes gegen die Definitionen des Mandanten.
    muster: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Run-length pattern, e.g. 2F-2S-2N-4FREI (tokens F/S/N/WE/FREI)",
    )
    zyklus_laenge: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="Summe der Run-Length-Anzahlen"
    )
    zyklus_startdatum: Mapped[date] = mapped_column(
        Date, nullable=False, comment="Lokales Datum, an dem Muster-Tag 1 gilt"
    )

    ist_aktiv: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="unique_schicht_zyklus_tenant_name"),
        CheckConstraint("zyklus_laenge >= 1", name="check_schicht_zyklus_laenge"),
        # Run-Length-Syntax: Anzahlen >=1, Tokens F/S/N/WE/FREI, '-'-getrennt.
        CheckConstraint(
            r"muster ~ '^[1-9][0-9]*(F|S|N|WE|FREI)(-[1-9][0-9]*(F|S|N|WE|FREI))*$'",
            name="check_schicht_zyklus_muster",
        ),
    )

    def __repr__(self) -> str:
        return f"<SchichtZyklus(tenant={self.tenant_id}, muster={self.muster!r})>"


class SchichtGruppe(Base):
    """Besatzungsgruppe A-D: laeuft denselben Zyklus mit Tages-Versatz."""

    __tablename__ = "schicht_gruppen"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        Text, nullable=False, comment="Gruppenname (A, B, C, D ...)"
    )
    zyklus_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("schicht_zyklen.id", ondelete="RESTRICT"),
        nullable=False,
    )
    # Tages-Versatz im Muster: Gruppe B mit offset=2 sieht am Tag X den
    # Muster-Tag X+2. So laufen 2F-2S-2N-4FREi-Gruppen versetzt durch.
    gruppen_offset: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    # Optionale Kopplung an eine bestehende Kolonne (Crew als Gruppe).
    kolonne_id: Mapped[UUID | None] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
    )

    ist_aktiv: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="unique_schicht_gruppe_tenant_name"),
        CheckConstraint("gruppen_offset >= 0", name="check_schicht_gruppe_offset"),
        Index(
            "ix_schicht_gruppe_tenant_zyklus", "tenant_id", "zyklus_id",
        ),
    )

    def __repr__(self) -> str:
        return f"<SchichtGruppe(tenant={self.tenant_id}, name={self.name})>"


class SchichtZuordnung(Base):
    """Auditierte Override-Zuordnung je (Mitarbeiter, Tag).

    Nur Overrides werden persistiert — die Zyklus-Basis kommt aus
    schicht_zyklen + schicht_gruppen. schicht_definition_id NULL bei
    typ='ausnahme' bedeutet: bewusst frei ( Zyklus-Platzierung aufgehoben).
    """

    __tablename__ = "schicht_zuordnungen"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Lokales Kalenderdatum des Schicht-Starts (Konvention arbeitstag.tag)
    datum: Mapped[date] = mapped_column(Date, nullable=False)

    schicht_definition_id: Mapped[UUID | None] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("schicht_definitionen.id", ondelete="RESTRICT"),
        nullable=True,
    )

    typ: Mapped[str] = mapped_column(
        Text, default="manuell", server_default="'manuell'", nullable=False,
        comment="manuell, tausch oder ausnahme",
    )
    grund: Mapped[str | None] = mapped_column(Text, nullable=True)
    tausch_partner: Mapped[UUID | None] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_by: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True), nullable=False
    )

    # Storno statt Delete (GoBD), Namenskonvention wie zeiteintrag
    is_storniert: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    storniert_am: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    storniert_von: Mapped[UUID | None] = mapped_column(
        PostgreSQL_UUID(as_uuid=True), nullable=True
    )
    storno_grund: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        CheckConstraint(
            f"typ IN ({', '.join(repr(t) for t in ZUORDNUNG_TYPEN)})",
            name="check_schicht_zuordnung_typ",
        ),
        # Ein Mitarbeiter kann denselben Tag zweimal zugeordnet bekommen
        # (Frueh + kurz Spaet); dieselbe Definition ist nur einmal AKTIV
        # zulaessig. Stornierte Zeilen zaehlen nicht, damit die erneute
        # Zuordnung die alte per Storno ersetzen kann (#232). Den Tausch-Race
        # (zwei Anforderungen derselben Schicht) faengt der Index ab.
        Index(
            "unique_schicht_zuordnung_aktiv_tenant_user_tag_def",
            "tenant_id", "user_id", "datum", "schicht_definition_id",
            unique=True,
            postgresql_where=text("is_storniert = false"),
        ),
        Index(
            "ix_schicht_zuordnung_tenant_datum",
            "tenant_id", "datum",
        ),
        Index(
            "ix_schicht_zuordnung_tenant_user_datum",
            "tenant_id", "user_id", "datum",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<SchichtZuordnung(user={self.user_id}, datum={self.datum}, "
            f"typ={self.typ})>"
        )
