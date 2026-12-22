"""
TimeStamps Backend - Ueberstunden-Saldo des Arbeitszeitkontos

Kumulierter Saldo je Jahresende aus Monatsbilanz (IST minus Soll) und Ledger-
Bewegungen. Er ist die Grundlage der Saldogrenze fuer Auszahlungen (#104).
"""
import uuid
from decimal import Decimal

from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.wave5 import KontoBewegung


async def ueberstunden_salden_je_jahresende(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[int, Decimal]:
    """Kumulativer Ueberstunden-Saldo am Ende jedes Jahres, das Daten hat."""
    jahr = extract("year", Arbeitszeitkonto.monat)
    jahreserfolge: dict[int, Decimal] = {}
    for stmt in (
        select(jahr, func.sum(Arbeitszeitkonto.ist_stunden - Arbeitszeitkonto.soll_stunden))
        .where(
            Arbeitszeitkonto.tenant_id == tenant_id,
            Arbeitszeitkonto.user_id == user_id,
        )
        .group_by(jahr),
        select(KontoBewegung.periode_jahr, func.sum(KontoBewegung.betrag))
        .where(
            KontoBewegung.tenant_id == tenant_id,
            KontoBewegung.user_id == user_id,
            KontoBewegung.konto_typ == "ueberstunden",
        )
        .group_by(KontoBewegung.periode_jahr),
    ):
        for jahr, wert in (await db.execute(stmt)).all():
            jahr = int(jahr)
            jahreserfolge[jahr] = jahreserfolge.get(jahr, Decimal("0")) + Decimal(str(wert or 0))
    salden: dict[int, Decimal] = {}
    saldo = Decimal("0")
    for jahr in sorted(jahreserfolge):
        saldo += jahreserfolge[jahr]
        salden[jahr] = saldo.quantize(Decimal("0.01"))
    return salden


def engster_jahresende(salden: dict[int, Decimal], ab_jahr: int) -> tuple[int, Decimal]:
    """Das niedrigste Jahresende ab dem Buchungsjahr.

    Eine rueckdatierte Auszahlung muss in jedes spaetere Jahresende passen: ist
    der Saldo dort inzwischen abgebaut, ist er auch fuer fruehere Jahre nicht
    mehr verfuegbar. Liegt das Buchungsjahr hinter allen Jahresenden, gilt der
    letzte Stand weiter.
    """
    fruehere = [jahr for jahr in salden if jahr < ab_jahr]
    grenzen = {ab_jahr: salden[max(fruehere)] if fruehere else Decimal("0.00")}
    grenzen.update({jahr: saldo for jahr, saldo in salden.items() if jahr >= ab_jahr})
    grenz_jahr = min(grenzen, key=grenzen.get)
    return grenz_jahr, grenzen[grenz_jahr]
