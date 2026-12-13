"""Demo-Seed Erweiterung: Zeitmodelle, Tarif-Stichtage, Auto-Pause-Konflikte & Nachbearbeitungen."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.audit_change_history import AuditChangeHistory, TarifRateSliceModel
from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation
from app.models.tenant import Tenant
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag
from app.models.zeiteintrag import Zeiteintrag
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell


def _recent_weekdays(count: int, today: date) -> List[date]:
    """Liefert die letzten `count` Werktage (Mo-Fr) strikt vor `today`."""
    days: List[date] = []
    cursor = today - timedelta(days=1)
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    return days


async def seed_wave2a_daten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: List[Auftrag],
    qualifikationen: List[Qualifikation],
    zeiteintraege: List[Zeiteintrag],
    today: date,
) -> Dict[str, int]:
    """Befuellt Demo-Mandant mit realistischen Mustermann-Daten fuer D1, D2, M4 & Stichtage."""
    if not employees:
        return {
            "zeitmodelle": 0,
            "tarif_slices": 0,
            "auto_pause_konflikte": 0,
            "nachbearbeitungen": 0,
            "audit_history": 0,
        }

    now = datetime.now(timezone.utc)
    admin = employees[0]
    lukas = employees[2] if len(employees) > 2 else admin
    anna = employees[3] if len(employees) > 3 else admin
    tim = employees[5] if len(employees) > 5 else admin
    silke = employees[7] if len(employees) > 7 else admin

    auftrag_nord = auftraege[0] if auftraege else None
    auftrag_sued = auftraege[2] if len(auftraege) > 2 else auftrag_nord
    days = _recent_weekdays(10, today)
    year_start = date(today.year, 1, 1)

    # 1. Zwei aktive Zeitmodelle + Mitarbeiterzuweisungen (D2)
    zm_craft = Zeitmodell(
        id=uuid4(),
        tenant_id=tenant.id,
        name="Handwerk Vollzeit (Mo-Do 8,5h, Fr 6h)",
        typ="woche",
        konfiguration={
            "soll_wochenstunden": 40.0,
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
            "tagesstunden": {"mo": 8.5, "di": 8.5, "mi": 8.5, "do": 8.5, "fr": 6.0},
        },
        is_active=True,
        version=1,
        effective_from=year_start,
        effective_to=None,
        regelwerk={
            "rule_model_id": "CRAFT_40H",
            "rule_snapshot_version": 1,
            "effective_from": year_start.isoformat(),
            "time_model_type": "SHORT_FRIDAY",
            "employment_type": "FULL_TIME",
            "rounding_mode": "NONE",
            "requested_rounding_modes": [],
            "rounding_interval_min": 1,
            "rounding_direction": "MATHEMATICAL",
            "pause_rounding_mode": "NONE",
            "requested_pause_rounding_modes": [],
            "pause_rounding_interval_min": 1,
            "pause_rounding_threshold_min": 0,
            "karenz_before_min": 15,
            "karenz_after_min": 15,
            "karenz_order_policy": "ORDER_OVERRIDES_KARENZ",
            "auto_break_enabled": True,
            "auto_break_order_policy": "STRICT_NO_FALSIFICATION",
            "auto_break_override_enabled": True,
            "allow_short_break_credit": False,
            "deduct_recorded_breaks_from_auto": True,
            "weekly_target_min_by_weekday": [510, 510, 510, 510, 360, 0, 0],
            "overtime_inclusive_hours": "0.00",
            "overtime_inclusive_cap_hours": None,
            "overtime_cap_hours": None,
            "overtime_cap_behavior": "NONE",
            "hourly_wage_eur": "24.50",
            "is_fixed_salary": False,
            "acknowledged_risks": [],
            "bv_reference_note": "",
        },
    )
    zm_flex = Zeitmodell(
        id=uuid4(),
        tenant_id=tenant.id,
        name="Gleitzeit Buero (Rahmen 06:00-20:00)",
        typ="gleitzeit",
        konfiguration={
            "soll_wochenstunden": 40.0,
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
            "rahmenzeit_von": "06:00",
            "rahmenzeit_bis": "20:00",
            "kernzeit_von": "09:30",
            "kernzeit_bis": "14:30",
            "kernzeit_tage": ["mo", "di", "mi", "do", "fr"],
        },
        is_active=True,
        version=1,
        effective_from=year_start,
        effective_to=None,
        regelwerk={
            "rule_model_id": "FLEXTIME_40H",
            "rule_snapshot_version": 1,
            "effective_from": year_start.isoformat(),
            "time_model_type": "FLEXTIME_AMPEL",
            "employment_type": "FLEXTIME",
            "rounding_mode": "NONE",
            "requested_rounding_modes": [],
            "rounding_interval_min": 1,
            "rounding_direction": "MATHEMATICAL",
            "pause_rounding_mode": "NONE",
            "requested_pause_rounding_modes": [],
            "pause_rounding_interval_min": 1,
            "pause_rounding_threshold_min": 0,
            "karenz_before_min": 0,
            "karenz_after_min": 0,
            "karenz_order_policy": "ORDER_OVERRIDES_KARENZ",
            "auto_break_enabled": True,
            "auto_break_order_policy": "STRICT_NO_FALSIFICATION",
            "auto_break_override_enabled": True,
            "allow_short_break_credit": False,
            "deduct_recorded_breaks_from_auto": True,
            "weekly_target_min_by_weekday": [480, 480, 480, 480, 480, 0, 0],
            "overtime_inclusive_hours": "0.00",
            "overtime_inclusive_cap_hours": None,
            "overtime_cap_hours": None,
            "overtime_cap_behavior": "NONE",
            "hourly_wage_eur": "23.00",
            "is_fixed_salary": False,
            "acknowledged_risks": [],
            "bv_reference_note": "",
        },
    )
    db.add_all([zm_craft, zm_flex])
    await db.flush()

    zuweisungen = [
        MitarbeiterZeitmodell(
            tenant_id=tenant.id,
            mitarbeiter_id=lukas.id,
            zeitmodell_id=zm_craft.id,
            gueltig_von=year_start,
            gueltig_bis=None,
            grund="Demo-Erstzuweisung Baustelle Nord",
            angelegt_von=admin.id,
        ),
    ]
    if anna.id != lukas.id:
        zuweisungen.append(
            MitarbeiterZeitmodell(
                tenant_id=tenant.id,
                mitarbeiter_id=anna.id,
                zeitmodell_id=zm_craft.id,
                gueltig_von=year_start,
                gueltig_bis=None,
                grund="Demo-Erstzuweisung Baustelle Nord",
                angelegt_von=admin.id,
            )
        )
    if silke.id not in {lukas.id, anna.id}:
        zuweisungen.append(
            MitarbeiterZeitmodell(
                tenant_id=tenant.id,
                mitarbeiter_id=silke.id,
                zeitmodell_id=zm_flex.id,
                gueltig_von=year_start,
                gueltig_bis=None,
                grund="Demo-Erstzuweisung Lohnbuero",
                angelegt_von=admin.id,
            )
        )
    db.add_all(zuweisungen)

    # 2. Stichtag-Saetze: Historisch (Vorjahr), Aktuell (dieses Jahr) & Geplant (ab 01.01. Folgejahr)
    maurer_id = (qualifikationen[0].id if qualifikationen else None) or uuid4()
    bauleiter_id = (
        (qualifikationen[3].id if len(qualifikationen) > 3 else None)
        or (qualifikationen[-1].id if len(qualifikationen) > 1 else None)
        or uuid4()
    )
    next_year_start = date(today.year + 1, 1, 1)
    prev_year_start = date(today.year - 1, 1, 1)
    prev_year_end = date(today.year - 1, 12, 31)
    curr_year_end = date(today.year, 12, 31)

    slices = [
        TarifRateSliceModel(
            id=uuid4(),
            tenant_id=tenant.id,
            entity_type="qualifikation_rate",
            entity_id=maurer_id,
            code="MAURER",
            label="Maurer/in Tarifsatz",
            hourly_rate_eur=Decimal("47.50"),
            valid_from=prev_year_start,
            valid_to=prev_year_end,
            reason="Tarifperiode Vorjahr",
            is_active=True,
            created_by=admin.id,
            created_at_utc=now - timedelta(days=30),
        ),
        TarifRateSliceModel(
            id=uuid4(),
            tenant_id=tenant.id,
            entity_type="qualifikation_rate",
            entity_id=maurer_id,
            code="MAURER",
            label="Maurer/in Tarifsatz",
            hourly_rate_eur=Decimal("50.00"),
            valid_from=year_start,
            valid_to=curr_year_end,
            reason="Tariferhoehung laufendes Jahr",
            is_active=True,
            created_by=admin.id,
            created_at_utc=now - timedelta(days=10),
        ),
        TarifRateSliceModel(
            id=uuid4(),
            tenant_id=tenant.id,
            entity_type="qualifikation_rate",
            entity_id=maurer_id,
            code="MAURER",
            label="Maurer/in Tarifsatz",
            hourly_rate_eur=Decimal("56.00"),
            valid_from=next_year_start,
            valid_to=None,
            reason=f"Vereinbarte Tarifanpassung ab {next_year_start.strftime('%d.%m.%Y')}",
            is_active=True,
            created_by=admin.id,
            created_at_utc=now - timedelta(days=1),
        ),
        TarifRateSliceModel(
            id=uuid4(),
            tenant_id=tenant.id,
            entity_type="qualifikation_rate",
            entity_id=bauleiter_id,
            code="BAULEITER",
            label="Bauleiter/in Stundensatz",
            hourly_rate_eur=Decimal("68.00"),
            valid_from=year_start,
            valid_to=None,
            reason="Aktueller Verrechnungssatz Bauleitung",
            is_active=True,
            created_by=admin.id,
            created_at_utc=now - timedelta(days=7),
        ),
    ]
    db.add_all(slices)

    # 3. Auto-Pause-Konflikte fuer D1 Inbox (1x offen rot + 1x erinnert gelb mit 3x in 30 Tagen + 2x geloest)
    konflikte = [
        AutoPauseKonflikt(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=lukas.id,
            work_date=days[0],
            raw_gross_min=540,
            recorded_break_min=10,
            auto_break_min=30,
            raw_order_min=540,
            effective_order_min=540,
            auftrag_id=auftrag_nord.id if auftrag_nord else None,
            state="AUTO_BREAK_UNREVIEWED",
            reminded_count=0,
            reason="Kurze Unterbrechung (10 Min.) zaehlt nach ArbZG nicht als Ruhepause",
        ),
        AutoPauseKonflikt(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=tim.id,
            work_date=days[1],
            raw_gross_min=525,
            recorded_break_min=0,
            auto_break_min=30,
            raw_order_min=525,
            effective_order_min=525,
            auftrag_id=auftrag_sued.id if auftrag_sued else None,
            state="REMINDED_EMPLOYEE",
            reminded_count=1,
            last_reminded_at_utc=now - timedelta(hours=18),
            reason="Mitarbeiter wurde an die gesetzliche 30-Minuten-Pause erinnert",
        ),
        AutoPauseKonflikt(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=tim.id,
            work_date=days[4],
            raw_gross_min=540,
            recorded_break_min=30,
            auto_break_min=30,
            raw_order_min=540,
            effective_order_min=510,
            auftrag_id=auftrag_sued.id if auftrag_sued else None,
            state="RESOLVED_REAL_BREAK",
            reminded_count=1,
            resolved_by=admin.id,
            resolved_at_utc=now - timedelta(days=4),
            reason="Reale Mittagspause (12:00-12:30) bestaetigt, Lohn und Auftrag synchron",
        ),
        AutoPauseKonflikt(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=tim.id,
            work_date=days[8],
            raw_gross_min=540,
            recorded_break_min=30,
            auto_break_min=30,
            raw_order_min=540,
            effective_order_min=510,
            auftrag_id=auftrag_sued.id if auftrag_sued else None,
            state="RESOLVED_REAL_BREAK",
            reminded_count=0,
            resolved_by=admin.id,
            resolved_at_utc=now - timedelta(days=9),
            reason="Pause vor Ort nachgewiesen",
        ),
    ]
    db.add_all(konflikte)

    # 4. Nachbearbeitungsantraege (1x PENDING_APPROVAL fuer M4 -> D1 + 1x APPROVED)
    lukas_kommen: Optional[Zeiteintrag] = next(
        (z for z in reversed(zeiteintraege) if z.user_id == lukas.id),
        None,
    )
    nachbearbeitungen = [
        NachbearbeitungAntrag(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=lukas.id,
            zeiteintrag_id=lukas_kommen.id if lukas_kommen else None,
            work_date=days[0],
            edit_kind="CLOCK_OUT",
            before_json={"start": "07:00", "end": "16:00", "break_min": 30},
            after_json={"start": "07:00", "end": "17:15", "break_min": 30},
            reason="Ausstempeln auf Baustelle Kita Sonnenblume vergessen, Material gesichert",
            status="PENDING_APPROVAL",
        ),
        NachbearbeitungAntrag(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=anna.id,
            zeiteintrag_id=None,
            work_date=days[2],
            edit_kind="MISSING_BREAK",
            before_json={"break_min": 0},
            after_json={"break_start": "12:00", "break_end": "12:30", "break_min": 30},
            reason="Mittagspause eingehalten, Pausenstempelung nachgetragen",
            status="APPROVED",
            decided_by=admin.id,
            decided_at_utc=now - timedelta(days=2),
            decision_reason="Vom Polier bestaetigt",
        ),
    ]
    db.add_all(nachbearbeitungen)

    # 5. Append-Only Aenderungshistorie fuer D2 & Stichtage
    history = [
        AuditChangeHistory(
            id=uuid4(),
            tenant_id=tenant.id,
            entity_type="tarif_rate",
            entity_id=str(maurer_id),
            action="SCHEDULE_RATE_SLICE",
            actor_user_id=admin.id,
            actor_role="admin",
            changed_at_utc=now - timedelta(days=1),
            valid_from_date=next_year_start,
            reason=f"Vereinbarte Tarifanpassung ab {next_year_start.strftime('%d.%m.%Y')}",
            before_json={
                "hourly_rate_eur": "50.00",
                "valid_from": year_start.isoformat(),
                "label": "Maurer/in Tarifsatz",
            },
            after_json={
                "hourly_rate_eur": "56.00",
                "valid_from": next_year_start.isoformat(),
                "label": "Maurer/in Tarifsatz",
            },
            changed_fields=["hourly_rate_eur", "valid_from"],
        ),
        AuditChangeHistory(
            id=uuid4(),
            tenant_id=tenant.id,
            entity_type="time_model",
            entity_id=str(zm_craft.id),
            action="UPDATE_VERSION",
            actor_user_id=admin.id,
            actor_role="admin",
            changed_at_utc=now - timedelta(days=3),
            valid_from_date=year_start,
            reason="Handwerk-Zeitmodell mit 15 Min. Karenz eingerichtet",
            before_json=None,
            after_json={
                "name": zm_craft.name,
                "karenz_before_min": 15,
                "karenz_after_min": 15,
            },
            changed_fields=["name", "karenz_before_min", "karenz_after_min"],
        ),
    ]
    db.add_all(history)
    await db.flush()

    return {
        "zeitmodelle": 2,
        "tarif_slices": len(slices),
        "auto_pause_konflikte": len(konflikte),
        "nachbearbeitungen": len(nachbearbeitungen),
        "audit_history": len(history),
    }
