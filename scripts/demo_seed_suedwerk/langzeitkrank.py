"""Demo-Seed SüdWerk: Langzeitkrank-Fälle (>6 Wochen, EFZG-Aussteuerung).

EFZG (§3 Entgeltfortzahlungsgesetz): Lohnfortzahlung bis max. 6 Wochen (42 Kalendertage).
Ab Tag 43: Krankengeld (krank_ohne_lfz), kein AG-LFZ mehr.
Pro Fall werden ZWEI Anträge erzeugt:
1. krank (angezeigt) — von AU-Beginn bis lfz_ende (Tag 42 = au_beginn + 41 Tage)
2. krank_ohne_lfz (angezeigt) — von lfz_ende+1 bis AU-Ende
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Set, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant

from demo_seed_suedwerk.plan_2y import ZweiJahresPlan, _det_uuid


@dataclass(frozen=True)
class LangzeitkrankFall:
    emp_idx: int
    au_beginn: date
    au_ende: date
    lfz_ende: date
    grund: str


STANDARD_FAELLE: Tuple[LangzeitkrankFall, ...] = (
    LangzeitkrankFall(
        emp_idx=12,
        au_beginn=date(2025, 3, 1),
        au_ende=date(2025, 9, 30),
        lfz_ende=date(2025, 4, 11),  # Exakt Tag 42 (01.03. + 41 Tage)
        grund="Bandscheibenvorfall OP, stationäre Reha",
    ),
    LangzeitkrankFall(
        emp_idx=28,
        au_beginn=date(2025, 7, 15),
        au_ende=date(2026, 2, 28),
        lfz_ende=date(2025, 8, 25),  # Exakt Tag 42 (15.07. + 41 Tage)
        grund="Schwere Verbrennung Baustellenunfall, Langzeit-Reha",
    ),
    LangzeitkrankFall(
        emp_idx=45,
        au_beginn=date(2026, 1, 10),
        au_ende=date(2026, 7, 31),
        lfz_ende=date(2026, 2, 20),  # Exakt Tag 42 (10.01. + 41 Tage)
        grund="Krebserkrankung, Chemotherapie-Zyklen",
    ),
)


def collect_langzeitkrank_blocked_days(
    faelle: Sequence[LangzeitkrankFall],
) -> Set[Tuple[int, date]]:
    blocked: Set[Tuple[int, date]] = set()
    for fall in faelle:
        for d in _daterange(fall.au_beginn, fall.au_ende):
            blocked.add((fall.emp_idx, d))
    return blocked


async def seed_langzeitkrank(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    plan: ZweiJahresPlan,
    faelle: Sequence[LangzeitkrankFall],
    seen_arbeitstage: Optional[Set[Tuple[UUID, date]]] = None,
    today: Optional[date] = None,
) -> Dict[str, int]:
    """Erzeugt pro Fall 2 Anträge: krank (42 Tage LFZ) + krank_ohne_lfz (ab Tag 43)."""
    stamping = [e for e in employees if e.erfasst_eigene_zeit]
    if not stamping:
        return {"faelle": 0, "antraege_krank": 0, "antraege_krank_ohne_lfz": 0}

    from demo_seed_suedwerk.seed_2y import _empty_arbeitstag

    seen = seen_arbeitstage if seen_arbeitstage is not None else set()
    antraege_krank = 0
    antraege_krank_ohne_lfz = 0
    krank_tage = 0

    for fall in faelle:
        if fall.emp_idx >= len(stamping):
            continue
        emp = stamping[fall.emp_idx]

        if fall.au_beginn <= fall.lfz_ende:
            tage_lfz = (fall.lfz_ende - fall.au_beginn).days + 1
            db.add(
                Antrag(
                    id=_det_uuid(f"lzk-krank-{fall.emp_idx}-{fall.au_beginn.isoformat()}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    genehmigt_von=None,
                    typ="krank",
                    von_datum=fall.au_beginn,
                    bis_datum=fall.lfz_ende,
                    dauer_stunden=Decimal(tage_lfz * 8).quantize(Decimal("0.01")),
                    grund=f"{fall.grund} (LFZ bis Tag 42)",
                    status="angezeigt",
                )
            )
            antraege_krank += 1

        krank_ohne_lfz_start = fall.lfz_ende + timedelta(days=1)
        if krank_ohne_lfz_start <= fall.au_ende:
            tage_krankengeld = (fall.au_ende - krank_ohne_lfz_start).days + 1
            db.add(
                Antrag(
                    id=_det_uuid(f"lzk-krank-ohne-lfz-{fall.emp_idx}-{krank_ohne_lfz_start.isoformat()}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    genehmigt_von=None,
                    typ="krank_ohne_lfz",
                    von_datum=krank_ohne_lfz_start,
                    bis_datum=fall.au_ende,
                    dauer_stunden=Decimal(tage_krankengeld * 8).quantize(Decimal("0.01")),
                    grund=f"{fall.grund} (Krankengeld ab Tag 43, §44 SGB V)",
                    status="angezeigt",
                )
            )
            antraege_krank_ohne_lfz += 1

        ref_today = today or date.today()
        for d in _daterange(fall.au_beginn, fall.au_ende):
            if d >= ref_today:
                break
            if d.weekday() < 5 and d not in plan.holidays and (emp.id, d) not in seen:
                seen.add((emp.id, d))
                db.add(_empty_arbeitstag(tenant.id, emp.id, d, Decimal("8.00"), "krank"))
                krank_tage += 1

    await db.flush()
    return {
        "faelle": len(faelle),
        "antraege_krank": antraege_krank,
        "antraege_krank_ohne_lfz": antraege_krank_ohne_lfz,
        "arbeitstage_krank": krank_tage,
    }


def _daterange(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)
