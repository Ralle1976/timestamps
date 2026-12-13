"""
TimeStamps Backend - Satz-Service (MS 4)
CRUD fuer die vier temporalen Satztabelle-Typen + historische Aufloesung.

Gleitregel: gueltig_bis = letzter gueltiger Tag inklusive, NULL = unbefristet.
Ueberlappende Zeitraeume verhindert der DB-Trigger (23P01); der Service
uebersetzt die DB-Ausnahme in SatzUeberschneidung (HTTP 409).

Rueckwirkende Aenderungen (gueltig_von < heute) sind kritische Aktionen und
laufen nur ueber das Vier-Augen-Prinzip: anlegen-Funktionen mit force=True
werden ausschliesslich vom vier_augen_service nach Freigabe aufgerufen.
"""
from datetime import date, datetime
from typing import List, Optional, Union
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.arbeitszeitkalender import Feiertag
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.models.saetze import (
    MitarbeiterStundensatz,
    Verrechnungssatz,
    Zuschlagssatz,
)
from app.models.mitarbeiter import Mitarbeiter
from app.schemas.saetze import (
    MitarbeiterStundensatzCreate,
    QualifikationCreate,
    QualifikationSatzCreate,
    QualifikationUpdate,
    SatzZeitraumUpdate,
    VerrechnungssatzCreate,
    ZuschlagssatzCreate,
)


class RueckwirkendeSatzAenderung(Exception):
    """gueltig_von liegt in der Vergangenheit - Vier-Augen-Freigabe noetig."""

    def __init__(self, anfang: date):
        self.anfang = anfang
        super().__init__(f"rueckwirkende Satz-Aenderung (ab {anfang})")


class SatzUeberschneidung(Exception):
    """Zeitraum ueberschneidet eine bestehende Version (Trigger 23P01)."""


class SatzMitarbeiterNichtGefunden(Exception):
    """Ziel-Mitarbeiter existiert nicht im Tenant."""


class SatzQualifikationNichtGefunden(Exception):
    """Ziel-Qualifikation existiert nicht im Tenant."""


class SatzAuftragNichtGefunden(Exception):
    """Ziel-Auftrag existiert nicht im Tenant."""


def heute_berlin() -> date:
    """Heutiges Datum in der Mandanten-Zeitzone (Europe/Berlin)."""
    return datetime.now(ZoneInfo("Europe/Berlin")).date()


async def _pruefe_referenzen(
    db: AsyncSession,
    tenant_id: UUID,
    mitarbeiter_id: Optional[UUID],
    qualifikation_id: Optional[UUID],
    auftrag_id: Optional[UUID],
) -> None:
    """Tenant-Scoping der Ziel-IDs (keine fremden Tenant-Daten verknuepfen)."""
    if mitarbeiter_id is not None:
        row = await db.scalar(
            select(Mitarbeiter.id).where(
                Mitarbeiter.id == mitarbeiter_id,
                Mitarbeiter.tenant_id == tenant_id,
            )
        )
        if row is None:
            raise SatzMitarbeiterNichtGefunden(str(mitarbeiter_id))
    if qualifikation_id is not None:
        row = await db.scalar(
            select(Qualifikation.id).where(
                Qualifikation.id == qualifikation_id,
                Qualifikation.tenant_id == tenant_id,
            )
        )
        if row is None:
            raise SatzQualifikationNichtGefunden(str(qualifikation_id))
    if auftrag_id is not None:
        row = await db.scalar(
            select(Auftrag.id).where(
                Auftrag.id == auftrag_id,
                Auftrag.tenant_id == tenant_id,
            )
        )
        if row is None:
            raise SatzAuftragNichtGefunden(str(auftrag_id))


async def _version_anlegen(db: AsyncSession, row: object) -> None:
    """Zeile einfuegen; Trigger-23P01 in SatzUeberschneidung uebersetzen."""
    db.add(row)
    try:
        await db.flush()
    except IntegrityError as fehler:
        # sqlstate statt String-Match: str() enthaelt den SQLSTATE nicht
        # (asyncpg-ExclusionViolationError), und Meldungen sind locale-abhaengig.
        if getattr(fehler.orig, "sqlstate", None) == "23P01":
            raise SatzUeberschneidung() from fehler
        raise


async def qualifikation_anlegen(
    db: AsyncSession, tenant_id: UUID, data: QualifikationCreate
) -> Qualifikation:
    row = Qualifikation(
        tenant_id=tenant_id,
        name=data.name.strip(),
        beschreibung=data.beschreibung,
        is_active=data.is_active,
    )
    db.add(row)
    await db.flush()
    return row


async def qualifikation_aktualisieren(
    db: AsyncSession, tenant_id: UUID, qualifikation_id: UUID, data: QualifikationUpdate
) -> Optional[Qualifikation]:
    row = await db.scalar(
        select(Qualifikation).where(
            Qualifikation.id == qualifikation_id,
            Qualifikation.tenant_id == tenant_id,
        )
    )
    if row is None:
        return None
    if data.name is not None:
        row.name = data.name.strip()
    if data.beschreibung is not None:
        row.beschreibung = data.beschreibung
    if data.is_active is not None:
        row.is_active = data.is_active
    await db.flush()
    return row


async def qualifikationen_auflisten(db: AsyncSession, tenant_id: UUID) -> List[Qualifikation]:
    result = await db.execute(
        select(Qualifikation)
        .where(Qualifikation.tenant_id == tenant_id)
        .order_by(Qualifikation.name)
    )
    return list(result.scalars().all())


def _rueckwirkend_pruefen(gueltig_von: date, force: bool) -> None:
    if not force and gueltig_von < heute_berlin():
        raise RueckwirkendeSatzAenderung(gueltig_von)


async def qualifikation_satz_anlegen(
    db: AsyncSession,
    tenant_id: UUID,
    benutzer_id: Optional[UUID],
    data: QualifikationSatzCreate,
    *,
    force: bool = False,
) -> QualifikationSatz:
    await _pruefe_referenzen(db, tenant_id, None, data.qualifikation_id, None)
    _rueckwirkend_pruefen(data.gueltig_von, force)
    satz = QualifikationSatz(
        tenant_id=tenant_id,
        qualifikation_id=data.qualifikation_id,
        lohnsatz_eur=data.lohnsatz_eur,
        kostensatz_eur=data.kostensatz_eur,
        gueltig_von=data.gueltig_von,
        gueltig_bis=data.gueltig_bis,
        erstellt_von=benutzer_id,
        grund=data.grund,
    )
    await _version_anlegen(db, satz)
    return satz


async def mitarbeiter_stundensatz_anlegen(
    db: AsyncSession,
    tenant_id: UUID,
    benutzer_id: Optional[UUID],
    data: MitarbeiterStundensatzCreate,
    *,
    force: bool = False,
) -> MitarbeiterStundensatz:
    await _pruefe_referenzen(db, tenant_id, data.mitarbeiter_id, None, None)
    _rueckwirkend_pruefen(data.gueltig_von, force)
    satz = MitarbeiterStundensatz(
        tenant_id=tenant_id,
        mitarbeiter_id=data.mitarbeiter_id,
        lohnsatz_eur=data.lohnsatz_eur,
        kostensatz_eur=data.kostensatz_eur,
        gueltig_von=data.gueltig_von,
        gueltig_bis=data.gueltig_bis,
        erstellt_von=benutzer_id,
        grund=data.grund,
    )
    await _version_anlegen(db, satz)
    return satz


async def verrechnungssatz_anlegen(
    db: AsyncSession,
    tenant_id: UUID,
    benutzer_id: Optional[UUID],
    data: VerrechnungssatzCreate,
    *,
    force: bool = False,
) -> Verrechnungssatz:
    await _pruefe_referenzen(db, tenant_id, None, None, data.auftrag_id)
    _rueckwirkend_pruefen(data.gueltig_von, force)
    satz = Verrechnungssatz(
        tenant_id=tenant_id,
        auftrag_id=data.auftrag_id,
        leistung=data.leistung.strip(),
        satz_eur=data.satz_eur,
        gueltig_von=data.gueltig_von,
        gueltig_bis=data.gueltig_bis,
        erstellt_von=benutzer_id,
        grund=data.grund,
    )
    await _version_anlegen(db, satz)
    return satz


async def zuschlagssatz_anlegen(
    db: AsyncSession,
    tenant_id: UUID,
    benutzer_id: Optional[UUID],
    data: ZuschlagssatzCreate,
    *,
    force: bool = False,
) -> Zuschlagssatz:
    await _pruefe_referenzen(db, tenant_id, None, data.qualifikation_id, None)
    _rueckwirkend_pruefen(data.gueltig_von, force)
    satz = Zuschlagssatz(
        tenant_id=tenant_id,
        typ=data.typ,
        qualifikation_id=data.qualifikation_id,
        prozent=data.prozent,
        fix_eur=data.fix_eur,
        gueltig_von=data.gueltig_von,
        gueltig_bis=data.gueltig_bis,
        erstellt_von=benutzer_id,
        grund=data.grund,
    )
    await _version_anlegen(db, satz)
    return satz


async def satz_zeitraum_update(
    db: AsyncSession,
    tenant_id: UUID,
    satz_typ: str,
    satz_id: UUID,
    data: SatzZeitraumUpdate,
) -> Optional[object]:
    """gueltig_bis einer bestehenden Version setzen (Schliessen/Aufteilen).

    Neue Werte = neue Version (via *_anlegen), rueckwirkend mit Vier-Augen.
    """
    modell = _SATZ_TYP_ZU_MODELL.get(satz_typ)
    if modell is None:
        return None
    row = await db.scalar(
        select(modell).where(modell.id == satz_id, modell.tenant_id == tenant_id)
    )
    if row is None:
        return None
    if data.gueltig_bis is not None and data.gueltig_bis < row.gueltig_von:
        raise SatzUeberschneidung("gueltig_bis vor gueltig_von")
    row.gueltig_bis = data.gueltig_bis
    row.grund = data.grund
    await db.flush()
    return row


_SATZ_TYP_ZU_MODELL = {
    "mitarbeiter_stundensatz": MitarbeiterStundensatz,
    "qualifikation_satz": QualifikationSatz,
    "verrechnungssatz": Verrechnungssatz,
    "zuschlagssatz": Zuschlagssatz,
}


async def aufloesen_stundensatz(
    db: AsyncSession,
    tenant_id: UUID,
    mitarbeiter_id: UUID,
    am: date,
) -> Optional[MitarbeiterStundensatz]:
    """Historisch gueltiger Mitarbeiter-Satz fuer einen Tag (Trigger: max. 1 Zeile)."""
    return await db.scalar(
        select(MitarbeiterStundensatz).where(
            MitarbeiterStundensatz.tenant_id == tenant_id,
            MitarbeiterStundensatz.mitarbeiter_id == mitarbeiter_id,
            MitarbeiterStundensatz.gueltig_von <= am,
            (MitarbeiterStundensatz.gueltig_bis.is_(None))
            | (MitarbeiterStundensatz.gueltig_bis >= am),
        )
    )


async def aufloesen_stundensatz_fuer_qualifikation(
    db: AsyncSession, tenant_id: UUID, qualifikation_id: UUID, am: date
) -> Optional[QualifikationSatz]:
    """Historisch gueltiger Tarifgruppen-Satz fuer einen Tag."""
    return await db.scalar(
        select(QualifikationSatz).where(
            QualifikationSatz.tenant_id == tenant_id,
            QualifikationSatz.qualifikation_id == qualifikation_id,
            QualifikationSatz.gueltig_von <= am,
            (QualifikationSatz.gueltig_bis.is_(None))
            | (QualifikationSatz.gueltig_bis >= am),
        )
    )


async def aufloesen_verrechnungssatz(
    db: AsyncSession, tenant_id: UUID, leistung: str, am: date,
    auftrag_id: Optional[UUID] = None,
) -> Optional[Verrechnungssatz]:
    """Historisch gueltiger Verrechnungssatz: auftragsspezifisch vor mandantenweit.

    leistung-Schluessel ist der Auftragsname; kein Treffer -> None (Nachkalkulation
    warnt ehrlich, verrechnet 0).
    """
    return await db.scalar(
        select(Verrechnungssatz)
        .where(
            Verrechnungssatz.tenant_id == tenant_id,
            Verrechnungssatz.leistung == leistung,
            Verrechnungssatz.gueltig_von <= am,
            (Verrechnungssatz.gueltig_bis.is_(None))
            | (Verrechnungssatz.gueltig_bis >= am),
            (Verrechnungssatz.auftrag_id.is_(None))
            | (Verrechnungssatz.auftrag_id == auftrag_id),
        )
        .order_by(Verrechnungssatz.auftrag_id.nulls_last())
        .limit(1)
    )


async def aufloesen_zuschlaege(
    db: AsyncSession, tenant_id: UUID, am: date,
    qualifikation_id: Optional[UUID] = None,
) -> List[Zuschlagssatz]:
    """Alle historisch gueltigen Zuschlaege eines Tages (qualifikations- und mandantenweit)."""
    return list(
        (
            await db.execute(
                select(Zuschlagssatz)
                .where(
                    Zuschlagssatz.tenant_id == tenant_id,
                    Zuschlagssatz.gueltig_von <= am,
                    (Zuschlagssatz.gueltig_bis.is_(None))
                    | (Zuschlagssatz.gueltig_bis >= am),
                    (Zuschlagssatz.qualifikation_id.is_(None))
                    | (Zuschlagssatz.qualifikation_id == qualifikation_id),
                )
            )
        ).scalars().all()
    )


async def ist_feiertag(db: AsyncSession, tenant_id: UUID, am: date) -> bool:
    """Feiertagspruefung aus der Kalendertabelle (tenant-scoped)."""
    row = await db.scalar(
        select(Feiertag.id).where(
            Feiertag.tenant_id == tenant_id,
            Feiertag.datum == am,
        )
    )
    return row is not None
