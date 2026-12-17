"""Demo-Seed SüdWerk: Soll/Ist-Konflikte, Auto-Pause-Konflikte & Nachbearbeitungen."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, List, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag

from demo_seed_suedwerk.plan_2y import ZweiJahresPlan, _det_uuid

KONFLIKT_TYPEN = ("wetter", "material", "personal", "maschine", "behoerde", "nachunternehmer")


async def seed_soll_ist_konflikte(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: Sequence[Auftrag],
    plan: ZweiJahresPlan,
) -> Dict[str, int]:
    """Erzeugt AutoPauseKonflikt, NachbearbeitungAntrag & KorrekturAntrag für Soll/Ist-Abweichungen."""
    stamping = [e for e in employees if e.erfasst_eigene_zeit]
    if not stamping:
        return {"auto_pause_konflikte": 0, "nachbearbeitungen": 0, "korrektur_antraege": 0}

    admin = next((e for e in employees if e.rolle == "admin"), employees[0])
    dispo = next((e for e in employees if e.rolle == "disponent"), admin)
    kunden = [a for a in auftraege if a.typ == "kunde"] or list(auftraege)

    # 1. AutoPauseKonflikte (Wetter/Montage-Durcharbeitung)
    pause_states = (
        ("AUTO_BREAK_UNREVIEWED", None, "Betonage-Durchlauf ohne reguläre Pause — Prüfung offen"),
        ("REMINDED_EMPLOYEE", None, "Rückfrage an Monteur: tatsächliche Pausenlage nachreichen"),
        ("RESOLVED_REAL_BREAK", None, "Tatsächliche Kurzpause 12:15–12:45 bestätigt"),
        ("OVERRIDDEN_WORKED_THROUGH", "EMERGENCY_SAFETY", "Kranhub-Sicherung durchgearbeitet (Ausnahme)"),
    )
    apk_count = 0
    for idx in range(8):
        emp = stamping[(idx * 5) % len(stamping)]
        w_day = max(date(2025, 2, 1), min(date.today() - timedelta(days=4 + idx * 14), date(2026, 12, 1)))
        while w_day.weekday() >= 5:
            w_day -= timedelta(days=1)
        state, code, reason = pause_states[idx % len(pause_states)]
        auftr = kunden[idx % len(kunden)] if kunden else None
        is_resolved = state in ("RESOLVED_REAL_BREAK", "OVERRIDDEN_WORKED_THROUGH")
        res_ts = datetime.combine(w_day + timedelta(days=1), time(10, 0), tzinfo=timezone.utc)
        db.add(
            AutoPauseKonflikt(
                id=_det_uuid(f"apk-{idx}-{emp.id}"),
                tenant_id=tenant.id,
                user_id=emp.id,
                work_date=w_day,
                raw_gross_min=570,
                recorded_break_min=0,
                auto_break_min=30,
                raw_order_min=570,
                effective_order_min=540 if state != "OVERRIDDEN_WORKED_THROUGH" else 570,
                auftrag_id=auftr.id if auftr else None,
                state=state,
                override_reason_code=code,
                reason=reason,
                resolved_break_start_utc=datetime.combine(w_day, time(11, 15), tzinfo=timezone.utc) if is_resolved else None,
                resolved_break_end_utc=datetime.combine(w_day, time(11, 45), tzinfo=timezone.utc) if is_resolved else None,
                reminded_count=1 if state == "REMINDED_EMPLOYEE" else 0,
                resolved_by=dispo.id if is_resolved else None,
                resolved_at_utc=res_ts if is_resolved else None,
            )
        )
        apk_count += 1

    # 2. Nachbearbeitungen (CLOCK_OUT / MISSING_BREAK / WORKED_THROUGH_OVERRIDE)
    nb_count = 0
    nb_kinds = (
        ("CLOCK_OUT", "PENDING_APPROVAL", "Ausstempeln auf Heimfahrt im Funkloch vergessen (16:45)"),
        ("MISSING_BREAK", "APPROVED", "Kranunterbrechung 12:00–12:30 durch Kolonnenführer bestätigt"),
        ("WORKED_THROUGH_OVERRIDE", "REJECTED", "Pausenverzicht ohne Gefahr-im-Verzug abgelehnt"),
        ("CLOCK_IN", "PENDING_APPROVAL", "Baustellenbeginn vor Ort ohne Mobilfunknetz nachgemeldet"),
    )
    for idx in range(8):
        emp = stamping[(idx * 7 + 2) % len(stamping)]
        w_day = max(date(2025, 3, 10), min(date.today() - timedelta(days=3 + idx * 12), date(2026, 12, 1)))
        while w_day.weekday() >= 5:
            w_day -= timedelta(days=1)
        kind, status_val, grund = nb_kinds[idx % len(nb_kinds)]
        decided = status_val != "PENDING_APPROVAL"
        db.add(
            NachbearbeitungAntrag(
                id=_det_uuid(f"nb-{idx}-{emp.id}"),
                tenant_id=tenant.id,
                user_id=emp.id,
                work_date=w_day,
                edit_kind=kind,
                before_json={"netto_min": 450, "grund": "Rohstempel"},
                after_json={"netto_min": 480, "korrektur": grund},
                reason=grund,
                status=status_val,
                decided_by=dispo.id if decided else None,
                decided_at_utc=datetime.combine(w_day + timedelta(days=1), time(9, 15), tzinfo=timezone.utc) if decided else None,
                decision_reason="Geprüft durch Disposition SüdWerk" if decided else None,
            )
        )
        nb_count += 1

    # 3. KorrekturAnträge (Soll/Ist Abweichungen: Wetter/Material/Personal)
    ka_count = 0
    ka_specs = (
        ("offen", "timestamp", "Starkregen: Baustellenende auf 14:30 anpassen"),
        ("rueckfrage", "notiz", "Materialverzug Stahlträger — Wartezeit als produktiv markieren?"),
        ("freigegeben", "timestamp", "Stempelung Kiosk-Terminal 15 Min zu spät registriert"),
        ("abgelehnt", "notiz", "Unbelegte Fahrzeitpauschale außerhalb Dienstauftrag"),
    )
    for idx in range(6):
        emp = stamping[(idx * 4 + 1) % len(stamping)]
        status_val, feld, grund = ka_specs[idx % len(ka_specs)]
        decided = status_val in ("freigegeben", "abgelehnt")
        db.add(
            KorrekturAntrag(
                id=_det_uuid(f"korrantrag-{idx}-{emp.id}"),
                tenant_id=tenant.id,
                user_id=emp.id,
                entschieden_von=dispo.id if decided else None,
                feld=feld,
                alt_wert={"wert": "07:45"},
                neu_wert={"wert": "07:30"},
                grund=grund,
                status=status_val,
                rueckfrage="Bitte Bautagesbericht-Nummer ergänzen." if status_val == "rueckfrage" else None,
                entscheidung_notiz="Nach Bauleiter-Rücksprache entschieden." if decided else None,
                entschieden_am=datetime.now(timezone.utc) - timedelta(days=idx + 2) if decided else None,
            )
        )
        ka_count += 1

    await db.flush()
    return {
        "auto_pause_konflikte": apk_count,
        "nachbearbeitungen": nb_count,
        "korrektur_antraege": ka_count,
    }
