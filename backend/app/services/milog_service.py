"""
TimeStamps Backend - MiLoG-Service (BP-014/015)

Prüfung des Mindestlohngesetzes je Mitarbeiter/Zeitraum:

- §2 MiLoG (BP-015): effektiver Stundenlohn (mitarbeiter.stundenlohn_eur)
  gegen die Prüfschwelle des Mandanten (tenant_settings.mindestlohn_eur,
  Fallback globaler Default DEFAULT_MINDESTLOHN_EUR). Der gesetzliche
  Mindestlohn ändert sich regelmäßig — der Default ist ein konfigurierbarer
  Orientierungswert, keine Gesetzeswahrheit.
- §17 Abs. 1 MiLoG (BP-014): Beginn/Ende/Pausen müssen spätestens 7 Tage
  nach dem Arbeitstag aufgezeichnet sein. Vollständigkeits-Prüfung über das
  arbeitstag-Aggregat: Tage mit Stempel, aber ohne Aggregat (fehlender
  Recalc) sind nachzuholen; älter als 7 Tage gilt als überfällig.

Reine Lese-Prüfung ohne Enforcement — Warnung/Hinweis statt Blockade
(BP-015: "Prüfung und Kennzeichnung mit Warnfunktion").
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.arbeitstag import Arbeitstag
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import TenantSettings
from app.models.zeiteintrag import Zeiteintrag
from app.services.arbzg_service import LOKALE_ZEITZONE
from app.repositories.audit_repo import AuditRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.settings import MindestlohnResponse, mindestlohn_response
from app.services.ist_abgleich_tag import lokales_datum

# §17 Abs. 1 MiLoG: Aufzeichnung spätestens am 7. Tage nach dem Arbeitstag
AUFZEICHNUNGS_FRIST_TAGE = 7

# Offizielle gesetzliche Mindestlohn-Staffel DE (5. MiLoV / BMAS)
MINDESTLOHN_MAX_GEPRUEFTES_JAHR = 2027
MINDESTLOHN_QUELLE_URL = (
    "https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Mindestlohn/mindestlohn.html"
)
MINDESTLOHN_STAFFEL_DE: Tuple[Tuple[date, Decimal], ...] = (
    (date(2026, 1, 1), Decimal("13.90")),
    (date(2027, 1, 1), Decimal("14.60")),
)

# Query-Fenster um lokale Tagesgrenzen (Europe/Berlin) wie im Export
_TAG_PUFFER = timedelta(days=1)


def gesetzlicher_mindestlohn_de(stichtag: date) -> Decimal:
    """Ermittelt den gesetzlichen DE-Referenzsatz fuer das Bezugsdatum (2026/2027)."""
    satz = MINDESTLOHN_STAFFEL_DE[0][1]
    for ab_datum, wert in MINDESTLOHN_STAFFEL_DE:
        if stichtag >= ab_datum:
            satz = wert
    return satz


def pruefe_mindestlohn_aktualitaet(
    konfiguriert_eur: Decimal, bezugsdatum: Optional[date] = None
) -> Dict[str, Any]:
    """Prueft Mandantenschwelle gegen bekannte DE-Staffel (2026: 13,90 EUR; 2027: 14,60 EUR)."""
    stichtag = bezugsdatum or datetime.now(LOKALE_ZEITZONE).date()
    gesetzlich_eur = gesetzlicher_mindestlohn_de(stichtag)
    unterschreitet_referenz = konfiguriert_eur < gesetzlich_eur
    jahr_ungeprueft = stichtag.year > MINDESTLOHN_MAX_GEPRUEFTES_JAHR

    warnung: Optional[str] = None
    if unterschreitet_referenz:
        warnung = (
            f"Hinweis MiLoG-Aktualitaet: Konfigurierte Pruefschwelle {konfiguriert_eur:.2f} EUR/h "
            f"liegt unter dem bekannten DE-Mindestlohn ab {stichtag.isoformat()} "
            f"({gesetzlich_eur:.2f} EUR/h, 5. MiLoV). Branchen- oder Ausnahmefaelle (z. B. JArbSchG) "
            "gesondert pruefen."
        )
    elif jahr_ungeprueft:
        warnung = (
            f"Hinweis MiLoG-Aktualitaet: Bezugsjahr {stichtag.year} liegt nach dem hinterlegten "
            f"Tabellenstand {MINDESTLOHN_MAX_GEPRUEFTES_JAHR} (14,60 EUR/h). Bitte neue "
            "Mindestlohnanpassungsverordnung auf bmas.de pruefen."
        )

    return {
        "bezugsdatum": stichtag.isoformat(),
        "konfiguriert_eur": f"{konfiguriert_eur:.2f}",
        "gesetzliche_referenz_de_eur": f"{gesetzlich_eur:.2f}",
        "max_geprueftes_jahr": MINDESTLOHN_MAX_GEPRUEFTES_JAHR,
        "unterschreitet_referenz": unterschreitet_referenz,
        "jahr_ungeprueft": jahr_ungeprueft,
        "warnung": warnung,
        "quelle_url": MINDESTLOHN_QUELLE_URL,
    }


@dataclass
class MiLoGStatus:
    """DTO: Ergebnis der MiLoG-Prüfung für einen Mitarbeiter/Zeitraum."""

    user_id: UUID
    von: date
    bis: date
    stundenlohn: Optional[Decimal]
    mindestlohn: Decimal
    unterschritten: bool
    aufzeichnung_vollstaendig: bool
    hinweise: List[str] = field(default_factory=list)


async def lade_mindestlohn(db: AsyncSession, tenant_id: UUID) -> Decimal:
    """Prüfschwelle des Mandanten; NULL/Fehlende Row -> globaler Default.

    Der Default (DEFAULT_MINDESTLOHN_EUR) ist ein Recherche-Wert als
    Orientierung — Stand bitte prüfen/jährlich anpassen.
    """
    wert = (await db.execute(
        select(TenantSettings.mindestlohn_eur).where(
            TenantSettings.tenant_id == tenant_id
        )
    )).scalar_one_or_none()
    if wert is None:
        return settings.DEFAULT_MINDESTLOHN_EUR
    return wert


def milog_warnung(
    stundenlohn: Optional[Decimal], mindestlohn: Decimal
) -> Optional[str]:
    """Warn-Text je Zeile/Mitarbeiter für den FKS/Zoll-Export (BP-015)."""
    if stundenlohn is None:
        return "Kein Stundenlohn hinterlegt - MiLoG-Prüfung nicht möglich"
    if stundenlohn < mindestlohn:
        return (
            f"Mindestlohn-Unterschreitung: {stundenlohn} EUR/h "
            f"< {mindestlohn} EUR/h"
        )
    return None


class MiLoGService:
    """Lese-Prüfung von §2 (Unterschreitung) und §17 (Aufzeichnung) MiLoG."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _stempel_tage(
        self, tenant_id: UUID, user_id: UUID, von: date, bis: date
    ) -> set:
        """Lokale Tage mit Schicht-Start (kommen) im Zeitraum.

        Stornierte Einträge zählen nicht (GoBD-Storno). Ein Tag mit nur
        'gehen' ist Nachtschicht-Fortsetzung des Vortags-Starts und gehört
        zu dessen Tag — kommen-basiert ist daher die korrekte Tagesmenge.
        """
        zeilen = (await self.db.execute(
            select(Zeiteintrag.timestamp).where(
                and_(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.user_id == user_id,
                    Zeiteintrag.typ == "kommen",
                    Zeiteintrag.is_storniert.is_(False),
                    func.date(Zeiteintrag.timestamp)
                    >= (von - _TAG_PUFFER),
                    func.date(Zeiteintrag.timestamp)
                    <= (bis + _TAG_PUFFER),
                )
            )
        )).all()
        tage = {lokales_datum(ts) for (ts,) in zeilen}
        return {t for t in tage if von <= t <= bis}

    async def _arbeitstag_tage(
        self, tenant_id: UUID, user_id: UUID, von: date, bis: date
    ) -> set:
        """Aufgezeichnete Tage (arbeitstag-Aggregat) des Zeitraums."""
        zeilen = (await self.db.execute(
            select(Arbeitstag.tag).where(
                and_(
                    Arbeitstag.tenant_id == tenant_id,
                    Arbeitstag.user_id == user_id,
                    Arbeitstag.tag >= von,
                    Arbeitstag.tag <= bis,
                )
            )
        )).all()
        return {t for (t,) in zeilen}

    async def berechne_milog_status(
        self, tenant_id: UUID, user_id: UUID, von: date, bis: date
    ) -> Optional[MiLoGStatus]:
        """Prüft §2-Unterschreitung + §17-Vollständigkeit.

        Returns None, wenn der Mitarbeiter im Mandanten nicht existiert
        (Tenant-Isolation: fremde IDs sind unsichtbar).
        """
        mitarbeiter = (await self.db.execute(
            select(Mitarbeiter).where(
                and_(
                    Mitarbeiter.id == user_id,
                    Mitarbeiter.tenant_id == tenant_id,
                )
            )
        )).scalar_one_or_none()
        if mitarbeiter is None:
            return None

        mindestlohn = await lade_mindestlohn(self.db, tenant_id)
        stundenlohn = mitarbeiter.stundenlohn_eur
        hinweise: List[str] = []

        # §2 MiLoG: Unterschreitung (BP-015 Warnfunktion)
        unterschritten = stundenlohn is not None and stundenlohn < mindestlohn
        warnung = milog_warnung(stundenlohn, mindestlohn)
        if warnung:
            hinweise.append(warnung)

        # §17 Abs. 1 MiLoG: Aufzeichnung binnen 7 Tagen nachvollziehbar
        stempel_tage = await self._stempel_tage(tenant_id, user_id, von, bis)
        aufgezeichnete_tage = await self._arbeitstag_tage(
            tenant_id, user_id, von, bis
        )
        fehlende_tage = sorted(stempel_tage - aufgezeichnete_tage)
        if fehlende_tage:
            tage_liste = ", ".join(t.isoformat() for t in fehlende_tage[:10])
            hinweise.append(
                f"Aufzeichnung nachholen ({len(fehlende_tage)} Tag(e) mit "
                f"Stempel ohne arbeitstag-Aggregat, Recalc ausfuehren): "
                f"{tage_liste}"
            )
        heute = datetime.now(LOKALE_ZEITZONE).date()
        ueberfaellige_tage = [
            t for t in fehlende_tage
            if (heute - t).days > AUFZEICHNUNGS_FRIST_TAGE
        ]
        if ueberfaellige_tage:
            hinweise.append(
                f"Aufzeichnungspflicht §17 Abs. 1 MiLoG: Beginn/Ende/Pausen "
                f"binnen {AUFZEICHNUNGS_FRIST_TAGE} Tagen aufzeichnen - "
                f"{len(ueberfaellige_tage)} Tag(e) ueberfaellig"
            )

        aktualitaet = pruefe_mindestlohn_aktualitaet(mindestlohn, bis)
        if aktualitaet["warnung"]:
            hinweise.append(str(aktualitaet["warnung"]))

        return MiLoGStatus(
            user_id=user_id,
            von=von,
            bis=bis,
            stundenlohn=stundenlohn,
            mindestlohn=mindestlohn,
            unterschritten=unterschritten,
            aufzeichnung_vollstaendig=not fehlende_tage,
            hinweise=hinweise,
        )


# Maintaining the threshold (settings page); lade_mindestlohn reads it.
ENTITAET = "tenant_settings"



async def lese_mindestlohn(session: AsyncSession, tenant_id: UUID) -> MindestlohnResponse:
    row = await TenantSettingsRepo(session).get(tenant_id=tenant_id)
    return mindestlohn_response(row.mindestlohn_eur if row is not None else None)


async def setze_mindestlohn(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    wert: Optional[Decimal],
    ip_adresse: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> MindestlohnResponse:
    """The tenant's threshold (None = server default); the router commits."""
    repo = TenantSettingsRepo(session)
    row = await repo.get_or_create(tenant_id=tenant_id)
    alt_wert = {"mindestlohn_eur": str(row.mindestlohn_eur) if row.mindestlohn_eur is not None else None}
    row.mindestlohn_eur = wert
    await session.flush()
    await AuditRepo(session).log(
        tenant_id=tenant_id,
        user_id=user_id,
        aktion="mindestlohn_update",
        entitaet_typ=ENTITAET,
        entitaet_id=row.id,
        alt_wert=alt_wert,
        neuer_wert={"mindestlohn_eur": str(wert) if wert is not None else None},
        ip_adresse=ip_adresse,
        user_agent=user_agent,
    )
    return mindestlohn_response(wert)
