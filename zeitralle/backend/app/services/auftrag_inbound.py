"""
TimeStamps Backend - Auftrags-Inbound (Persistenz)

Idempotentes Anlegen/Aktualisieren von Auftraegen aus externen Quellen.
Zwei Schluessel:

  - API/Webhook: (extern_quelle, extern_id) - der Schluessel im Herkunftssystem
  - CSV/Excel-Import: Auftragsnummer (tenantweit eindeutig)

Ein zweiter identischer Aufruf aendert nichts und meldet "unveraendert".
Aenderungen werden feldweise verglichen, damit die Antwort ehrlich sagt,
was passiert ist - und damit ein Webhook-Retry kein Audit-Rauschen erzeugt.
"""
import logging
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.repositories.auftrag_repo import AUFTRAG_STATUSES, AuftragRepo
from app.services.order_import import ImportZeile

logger = logging.getLogger(__name__)

STATUS_ANGELEGT = "angelegt"
STATUS_AKTUALISIERT = "aktualisiert"
STATUS_UNVERAENDERT = "unveraendert"
STATUS_FEHLER = "fehler"

_STAMMDATEN = ("name", "nummer", "beschreibung", "kunde", "adresse",
               "start_datum", "ende_datum")


@dataclass(frozen=True)
class SyncAuftrag:
    """Ein Auftrag aus der API/Webhook-Lieferung."""

    extern_id: str
    name: str
    nummer: Optional[str] = None
    beschreibung: Optional[str] = None
    kunde: Optional[str] = None
    adresse: Optional[str] = None
    start_datum: Optional[date] = None
    ende_datum: Optional[date] = None
    status: Optional[str] = None


@dataclass(frozen=True)
class InboundErgebnis:
    referenz: str
    status: str
    auftrag_id: Optional[UUID] = None
    aenderungen: Tuple[str, ...] = field(default_factory=tuple)
    fehler: Optional[str] = None

    def als_dict(self) -> Dict[str, Any]:
        return {
            "referenz": self.referenz,
            "status": self.status,
            "auftrag_id": str(self.auftrag_id) if self.auftrag_id else None,
            "aenderungen": list(self.aenderungen),
            "fehler": self.fehler,
        }


def _differenzen(auftrag: Auftrag, gewuenscht: Dict[str, Any]) -> List[str]:
    """Nur tatsaechliche Aenderungen; None im Payload heisst 'nicht setzen'."""
    geaendert: List[str] = []
    for feld, wert in gewuenscht.items():
        if wert is None:
            continue
        if getattr(auftrag, feld) != wert:
            geaendert.append(feld)
    return geaendert


def _wende_an(auftrag: Auftrag, gewuenscht: Dict[str, Any]) -> None:
    for feld, wert in gewuenscht.items():
        if wert is not None:
            setattr(auftrag, feld, wert)


async def synchronisiere(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    extern_quelle: str,
    auftraege: Sequence[SyncAuftrag],
) -> List[InboundErgebnis]:
    """Anlegen/Aktualisieren je extern_id; idempotent bei Wiederholung."""
    repo = AuftragRepo(session)
    ergebnisse: List[InboundErgebnis] = []
    gesehen = set()

    for eintrag in auftraege:
        if eintrag.extern_id in gesehen:
            ergebnisse.append(
                InboundErgebnis(
                    referenz=eintrag.extern_id, status=STATUS_FEHLER,
                    fehler="extern_id kommt im selben Aufruf mehrfach vor",
                )
            )
            continue
        gesehen.add(eintrag.extern_id)

        if not eintrag.name.strip():
            ergebnisse.append(
                InboundErgebnis(
                    referenz=eintrag.extern_id, status=STATUS_FEHLER, fehler="Name fehlt"
                )
            )
            continue
        if eintrag.status is not None and eintrag.status not in AUFTRAG_STATUSES:
            ergebnisse.append(
                InboundErgebnis(
                    referenz=eintrag.extern_id, status=STATUS_FEHLER,
                    fehler=f"Status {eintrag.status!r} ungueltig",
                )
            )
            continue

        gewuenscht = {
            "name": eintrag.name.strip(),
            "nummer": eintrag.nummer,
            "beschreibung": eintrag.beschreibung,
            "kunde": eintrag.kunde,
            "adresse": eintrag.adresse,
            "start_datum": eintrag.start_datum,
            "ende_datum": eintrag.ende_datum,
        }
        try:
            vorhanden = await repo.get_by_extern(
                tenant_id=tenant_id, extern_quelle=extern_quelle, extern_id=eintrag.extern_id
            )
            if vorhanden is not None:
                ergebnisse.append(
                    await _aktualisiere(repo, vorhanden, gewuenscht, eintrag)
                )
                continue

            # Nummer bereits vorhanden (manuell angelegt)? Dann uebernehmen,
            # statt am Unique-Constraint zu scheitern.
            if eintrag.nummer:
                ueber_nummer = await repo.get_by_nummer(
                    tenant_id=tenant_id, nummer=eintrag.nummer
                )
                if ueber_nummer is not None:
                    ueber_nummer.extern_quelle = extern_quelle
                    ueber_nummer.extern_id = eintrag.extern_id
                    await session.flush()
                    ergebnisse.append(
                        await _aktualisiere(repo, ueber_nummer, gewuenscht, eintrag)
                    )
                    continue

            neuer = await repo.create(
                tenant_id=tenant_id,
                name=gewuenscht["name"],
                nummer=eintrag.nummer,
                beschreibung=eintrag.beschreibung,
                kunde=eintrag.kunde,
                adresse=eintrag.adresse,
                start_datum=eintrag.start_datum,
                ende_datum=eintrag.ende_datum,
                extern_quelle=extern_quelle,
                extern_id=eintrag.extern_id,
            )
            if eintrag.status:
                neuer.status = eintrag.status
            await session.flush()
            ergebnisse.append(
                InboundErgebnis(
                    referenz=eintrag.extern_id, status=STATUS_ANGELEGT,
                    auftrag_id=neuer.id,
                    aenderungen=tuple(k for k, v in gewuenscht.items() if v is not None),
                )
            )
        except IntegrityError:
            await session.rollback()
            ergebnisse.append(
                InboundErgebnis(
                    referenz=eintrag.extern_id, status=STATUS_FEHLER,
                    fehler="Konflikt: Nummer oder externe Kennung bereits vergeben",
                )
            )
    return ergebnisse


async def _aktualisiere(
    repo: AuftragRepo, auftrag: Auftrag, gewuenscht: Dict[str, Any], eintrag: SyncAuftrag
) -> InboundErgebnis:
    aenderungen = _differenzen(auftrag, gewuenscht)
    if eintrag.status and auftrag.status != eintrag.status:
        aenderungen.append("status")
    if not aenderungen:
        return InboundErgebnis(
            referenz=eintrag.extern_id, status=STATUS_UNVERAENDERT,
            auftrag_id=auftrag.id,
        )

    _wende_an(auftrag, gewuenscht)
    if eintrag.status:
        auftrag.status = eintrag.status
    auftrag.updated_at = _jetzt()
    await repo.session.flush()
    return InboundErgebnis(
        referenz=eintrag.extern_id, status=STATUS_AKTUALISIERT,
        auftrag_id=auftrag.id, aenderungen=tuple(aenderungen),
    )


def _jetzt():
    from datetime import datetime

    return datetime.utcnow()


async def import_vorschau(
    session: AsyncSession, *, tenant_id: UUID, zeilen: Sequence[ImportZeile]
) -> List[Dict[str, Any]]:
    """Dry-Run: je Zeile 'anlegen', 'aktualisieren' oder 'fehler'."""
    repo = AuftragRepo(session)
    vorschau: List[Dict[str, Any]] = []
    for zeile in zeilen:
        aktion = "fehler"
        hinweis = None
        if zeile.gueltig:
            vorhanden = await repo.get_by_nummer(tenant_id=tenant_id, nummer=zeile.nummer)
            aktion = "aktualisieren" if vorhanden is not None else "anlegen"
            hinweis = None if vorhanden is None else "Auftragsnummer existiert bereits"
        vorschau.append(
            {
                "zeilennummer": zeile.zeilennummer,
                "name": zeile.name,
                "nummer": zeile.nummer,
                "kunde": zeile.kunde,
                "adresse": zeile.adresse,
                "start_datum": zeile.start_datum.isoformat() if zeile.start_datum else None,
                "ende_datum": zeile.ende_datum.isoformat() if zeile.ende_datum else None,
                "status": zeile.status,
                "aktion": aktion,
                "hinweis": hinweis,
                "fehler": list(zeile.fehler),
            }
        )
    return vorschau


async def importiere(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    zeilen: Sequence[ImportZeile],
    extern_quelle: str = "csv-import",
) -> Dict[str, int]:
    """Upsert per Auftragsnummer; ungueltige Zeilen werden uebersprungen."""
    repo = AuftragRepo(session)
    angelegt = aktualisiert = fehler = 0

    for zeile in zeilen:
        if not zeile.gueltig:
            fehler += 1
            continue
        vorhanden = await repo.get_by_nummer(tenant_id=tenant_id, nummer=zeile.nummer)
        if vorhanden is None:
            auftrag = await repo.create(
                tenant_id=tenant_id,
                name=zeile.name,
                nummer=zeile.nummer,
                beschreibung=zeile.beschreibung or None,
                kunde=zeile.kunde or None,
                adresse=zeile.adresse or None,
                start_datum=zeile.start_datum,
                ende_datum=zeile.ende_datum,
                extern_quelle=extern_quelle,
                extern_id=zeile.extern_id or zeile.nummer,
            )
            auftrag.status = zeile.status
            angelegt += 1
        else:
            gewuenscht = {
                "name": zeile.name,
                "beschreibung": zeile.beschreibung or None,
                "kunde": zeile.kunde or None,
                "adresse": zeile.adresse or None,
                "start_datum": zeile.start_datum,
                "ende_datum": zeile.ende_datum,
                "status": zeile.status,
            }
            aenderungen = _differenzen(vorhanden, gewuenscht)
            _wende_an(vorhanden, gewuenscht)
            if aenderungen:
                vorhanden.updated_at = _jetzt()
            aktualisiert += 1
        await session.flush()

    return {"angelegt": angelegt, "aktualisiert": aktualisiert, "fehler": fehler}
