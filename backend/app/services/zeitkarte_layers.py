"""Wave 3A: 3-Schichten-Zeitkarte (Rohstempel Layer 1, Lohn Layer 2, Auftrags-Rohzeit Layer 3) & bedingte Konten."""
from __future__ import annotations

import hashlib
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Set, Tuple
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave2a import AutoPauseKonflikt
from app.models.wave3a import MonatsRetroDelta
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.utils.schichtpaarung import lokales_datum, paare_pausen, paare_schichten
from app.utils.zeitfenster import tageszeitraum

BERLIN_TZ = ZoneInfo("Europe/Berlin")
_TWO = Decimal("0.01")


def _r2(val: Decimal) -> Decimal:
    return val.quantize(_TWO, rounding=ROUND_HALF_UP)


def _fmt_de(val: float | Decimal, digits: int = 2, signed: bool = False) -> str:
    fmt = f"{'+' if signed else ''}.{digits}f"
    return format(float(val), fmt).replace(".", ",")


def _hhmm_local(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    lokal = dt.astimezone(BERLIN_TZ) if dt.tzinfo else dt
    return lokal.strftime("%H:%M")


def _hhmm_in_tz(dt: Optional[datetime], tz_name: Optional[str]) -> Optional[str]:
    if dt is None:
        return None
    target_tz = BERLIN_TZ
    if tz_name:
        try:
            target_tz = ZoneInfo(tz_name)
        except Exception:
            target_tz = BERLIN_TZ
    lokal = dt.astimezone(target_tz) if dt.tzinfo else dt
    return lokal.strftime("%H:%M")


async def lade_zeitkarte_layers(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    ziel: Mitarbeiter,
    von: date,
    bis: date,
    sum_soll: Decimal,
    sum_ist: Decimal,
    sum_saldo: Decimal,
    vortrag_stunden: Decimal,
    urlaub_tage: int,
) -> dict:
    """Laedt Layer-1 Rohstempel, Layer-3 raw_order_min, Zwei-Ebenen-Notizen, Retro-Deltas & bedingte Konten."""
    start_utc, ende_utc = tageszeitraum(von, bis)

    raw_rows = list(
        (
            await db.execute(
                select(Zeiteintrag)
                .where(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.user_id == ziel.id,
                    Zeiteintrag.timestamp >= start_utc,
                    Zeiteintrag.timestamp <= ende_utc,
                    Zeiteintrag.is_storniert.is_(False),
                )
                .order_by(Zeiteintrag.timestamp.asc(), Zeiteintrag.id.asc())
            )
        )
        .scalars()
        .all()
    )

    raw_by_day: Dict[date, List[Zeiteintrag]] = {}
    for entry in raw_rows:
        raw_by_day.setdefault(lokales_datum(entry.timestamp), []).append(entry)

    buchungen = list(
        (
            await db.execute(
                select(Zeitbuchung)
                .where(
                    Zeitbuchung.tenant_id == tenant_id,
                    Zeitbuchung.user_id == ziel.id,
                    Zeitbuchung.start_zeit >= start_utc,
                    Zeitbuchung.start_zeit <= ende_utc,
                    Zeitbuchung.is_storniert.is_(False),
                )
                .order_by(Zeitbuchung.start_zeit.asc())
            )
        )
        .scalars()
        .all()
    )

    order_raw_min_by_day: Dict[date, int] = {}
    notes_intern_by_day: Dict[date, List[str]] = {}
    notes_kunde_by_day: Dict[date, List[str]] = {}

    def _add_note(bucket: Dict[date, List[str]], tag: date, text_val: Optional[str]) -> None:
        cleaned = (text_val or "").strip()
        if not cleaned:
            return
        lst = bucket.setdefault(tag, [])
        if cleaned not in lst:
            lst.append(cleaned)

    for tag, entries in raw_by_day.items():
        for entry in entries:
            _add_note(notes_intern_by_day, tag, getattr(entry, "intern_notiz", None) or entry.notiz)
            _add_note(notes_kunde_by_day, tag, getattr(entry, "kunden_leistungsbeschreibung", None))

    for b in buchungen:
        tag = lokales_datum(b.start_zeit)
        if b.end_zeit is not None and b.end_zeit > b.start_zeit:
            mins = max(0, int(round((b.end_zeit - b.start_zeit).total_seconds() / 60)))
            order_raw_min_by_day[tag] = order_raw_min_by_day.get(tag, 0) + mins
        _add_note(notes_intern_by_day, tag, getattr(b, "intern_notiz", None) or b.notiz)
        _add_note(notes_kunde_by_day, tag, getattr(b, "kunden_leistungsbeschreibung", None))

    # Layer-1 Metriken je Tag
    raw_metrics_by_day: Dict[date, dict] = {}
    for tag, entries in raw_by_day.items():
        schichten, _ = paare_schichten(entries)
        pausen = paare_pausen(entries)
        gross_sec = sum(
            max(0, int((ende - start).total_seconds()))
            for start, ende in schichten
            if ende is not None
        )
        pause_sec = sum(
            max(0, int((p_end - p_start).total_seconds()))
            for p_start, p_end in pausen
            if p_end is not None
        )
        raw_net_sec = max(0, gross_sec - pause_sec)
        komm_entries = [e for e in entries if e.typ == "kommen"]
        geh_entries = [e for e in entries if e.typ == "gehen"]
        first_kommen = min(komm_entries, key=lambda e: e.timestamp) if komm_entries else None
        last_gehen = max(geh_entries, key=lambda e: e.timestamp) if geh_entries else None
        event_timezones: List[str] = []
        for entry in entries:
            tz_val = getattr(entry, "event_timezone", None) or "Europe/Berlin"
            if tz_val not in event_timezones:
                event_timezones.append(tz_val)
        digest_src = "|".join(f"{e.id}:{e.typ}:{e.timestamp.isoformat()}" for e in entries)
        raw_metrics_by_day[tag] = {
            "roh_kommen": _hhmm_local(first_kommen.timestamp) if first_kommen else None,
            "roh_gehen": _hhmm_local(last_gehen.timestamp) if last_gehen else None,
            "roh_pause_minuten": int(round(pause_sec / 60)),
            "roh_stunden": float(_r2(Decimal(raw_net_sec) / Decimal(3600))),
            "roh_hash_prefix": hashlib.sha256(digest_src.encode("utf-8")).hexdigest()[:8],
            "event_timezones": event_timezones,
            "ortszeit_kommen": (
                _hhmm_in_tz(first_kommen.timestamp, getattr(first_kommen, "event_timezone", None))
                if first_kommen
                else None
            ),
            "ortszeit_gehen": (
                _hhmm_in_tz(last_gehen.timestamp, getattr(last_gehen, "event_timezone", None))
                if last_gehen
                else None
            ),
        }

    # Ungeloeste Auto-Pausen-Konflikte (R8/R3 Verknuepfung zu D1)
    offene_konflikte = set(
        (
            await db.execute(
                select(AutoPauseKonflikt.work_date).where(
                    AutoPauseKonflikt.tenant_id == tenant_id,
                    AutoPauseKonflikt.user_id == ziel.id,
                    AutoPauseKonflikt.work_date >= von,
                    AutoPauseKonflikt.work_date <= bis,
                    AutoPauseKonflikt.state.in_(("AUTO_BREAK_UNREVIEWED", "REMINDED_EMPLOYEE")),
                )
            )
        )
        .scalars()
        .all()
    )

    # Resturlaub fuer bedingte Kachel
    konto = (
        await db.execute(
            select(Urlaubskonto).where(
                Urlaubskonto.tenant_id == tenant_id,
                Urlaubskonto.user_id == ziel.id,
                Urlaubskonto.jahr == von.year,
            )
        )
    ).scalar_one_or_none()

    # Retro-Deltas im Ziel-Zeitraum
    retro_rows = list(
        (
            await db.execute(
                select(MonatsRetroDelta)
                .where(
                    MonatsRetroDelta.tenant_id == tenant_id,
                    MonatsRetroDelta.user_id == ziel.id,
                    MonatsRetroDelta.ziel_jahr == von.year,
                    MonatsRetroDelta.ziel_monat == von.month,
                )
                .order_by(MonatsRetroDelta.created_at_utc.desc())
            )
        )
        .scalars()
        .all()
    )

    # Bedingte Konten (Blueprint Stufe 8 / UI Spec D4):
    # Nur rendern wenn enabled == true || balance_end != 0 || movement != 0
    konten: List[dict] = []
    if sum_soll != 0 or sum_ist != 0:
        konten.append(
            {
                "key": "soll_ist",
                "label": "Soll / Ist",
                "enabled": True,
                "wert": f"{_fmt_de(_r2(sum_ist))} / {_fmt_de(_r2(sum_soll))} Std",
                "untertitel": f"Saldo {_fmt_de(_r2(sum_saldo), signed=True)} Std",
                "ampel": "gruen" if sum_saldo >= 0 else "gelb",
            }
        )

    emp_type = str(getattr(ziel, "employment_type", "FULL_TIME") or "FULL_TIME")
    kumuliert = _r2(vortrag_stunden + sum_saldo)
    if kumuliert != 0 or sum_saldo != 0 or emp_type == "FLEXTIME":
        konten.append(
            {
                "key": "ueberstundenkonto",
                "label": "Überstundenkonto",
                "enabled": True,
                "wert": f"{_fmt_de(kumuliert, signed=True)} Std",
                "untertitel": f"Periode {_fmt_de(_r2(sum_saldo), signed=True)} Std · Vortrag {_fmt_de(_r2(vortrag_stunden), signed=True)} Std",
                "ampel": "gruen" if kumuliert >= 0 else "gelb",
            }
        )

    if konto is not None:
        try:
            from app.services.urlaubskonto_service import konto_stand

            stand = await konto_stand(db, tenant_id, konto, stichtag=bis)
            rest_tage = Decimal(str(stand.get("verbleibend_tage", 0)))
        except Exception:
            rest_tage = Decimal(str(getattr(konto, "jahresanspruch_tage", 0) or 0)) + Decimal(
                str(getattr(konto, "uebertrag_tage", 0) or 0)
            ) - Decimal(str(getattr(konto, "verbrauchte_tage", 0) or 0))
        if rest_tage != 0 or urlaub_tage > 0:
            konten.append(
                {
                    "key": "resturlaub",
                    "label": f"Resturlaub {von.year}",
                    "enabled": True,
                    "wert": f"{_fmt_de(_r2(rest_tage), digits=1)} Tage",
                    "untertitel": f"Genommen in Periode: {_fmt_de(urlaub_tage, digits=1)} Tage",
                    "ampel": "gruen",
                }
            )

    if emp_type == "MINIJOB":
        lohn = Decimal(str(getattr(ziel, "stundenlohn_eur", None) or Decimal("13.90")))
        verdienst = _r2(sum_ist * lohn)
        pct = float((verdienst / Decimal("603.00")) * Decimal("100"))
        ampel = "rot" if verdienst > Decimal("603.00") else ("gelb" if pct >= 80 else "gruen")
        konten.append(
            {
                "key": "minijob_603",
                "label": "Minijob-603€-Ampel",
                "enabled": True,
                "wert": f"{_fmt_de(verdienst)} / 603,00 €",
                "untertitel": f"Auslastung {_fmt_de(pct, digits=1)} % (Satz {_fmt_de(lohn)} €/h)",
                "ampel": ampel,
            }
        )

    if emp_type == "WERKSTUDENT":
        ampel = "rot" if sum_ist > Decimal("80.00") else "gruen"
        konten.append(
            {
                "key": "werkstudent_20h",
                "label": "Werkstudent-20h-Wächter",
                "enabled": True,
                "wert": f"{_fmt_de(_r2(sum_ist))} Std",
                "untertitel": "20h/Woche-Vorlesungszeitgrenze",
                "ampel": ampel,
            }
        )

    if bool(getattr(ziel, "ist_festgehalt", False)):
        konten.append(
            {
                "key": "festgehalt_schutz",
                "label": "Festgehalt-Schutz",
                "enabled": True,
                "wert": "Aktiv",
                "untertitel": "Keine Lohnart-200/1000-Doppelzahlung im DATEV-Export",
                "ampel": "gruen",
            }
        )

    return {
        "raw_metrics_by_day": raw_metrics_by_day,
        "order_raw_min_by_day": order_raw_min_by_day,
        "notes_intern_by_day": notes_intern_by_day,
        "notes_kunde_by_day": notes_kunde_by_day,
        "offene_autopause_tage": offene_konflikte,
        "konten": konten,
        "retro_deltas": [
            {
                "id": str(r.id),
                "ursprung_periode": f"{r.ursprung_jahr}-{r.ursprung_monat:02d}",
                "datum": r.datum.isoformat(),
                "lohnart": r.lohnart,
                "stunden_delta": float(r.stunden_delta),
                "grund": r.grund,
            }
            for r in retro_rows
        ],
    }
