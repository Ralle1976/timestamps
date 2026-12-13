"""Demo-Seed Wave 3C: Gegenvorschlag, Aussendienst (Uebernachtung + km), unproduktive Regie & Auslands-Zeitzone.

Nutzt saubere hasattr(Model, ...)-Guards fuer optionale Wave-3C-Spalten,
damit der Seed sowohl vor als auch nach Schema-Erweiterungen fehlerfrei laeuft.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.antrag import Antrag
from app.models.auftrag import Auftrag
from app.models.aussendienst import AussendienstBuchung
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.regiebericht import Regiebericht
from app.models.tenant import Tenant
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag

ZURICH_TZ = ZoneInfo("Europe/Zurich")
ATHENS_TZ = ZoneInfo("Europe/Athens")


def _set_if_column(obj: Any, attr: str, value: Any) -> bool:
    """Setzt optionale Wave-3C-Spalte nur, wenn sie am ORM-Modell existiert."""
    if hasattr(type(obj), attr):
        setattr(obj, attr, value)
        return True
    return False


async def seed_wave3c_daten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: List[Auftrag],
    zeiteintraege: List[Zeiteintrag],
    today: date,
) -> Dict[str, int]:
    """Erzeugt realistische Wave-3C-Beispiele (Gegenvorschlag, Aussendienst, Regie, Ausland-TZ)."""
    if len(employees) < 3:
        return {
            "wave3c_gegenvorschlaege": 0,
            "wave3c_aussendienst": 0,
            "wave3c_regie": 0,
            "wave3c_ausland_stempel": 0,
        }

    now = datetime.now(timezone.utc)
    admin = employees[0]
    markus = employees[1]
    lukas = employees[2]
    anna = employees[3] if len(employees) > 3 else lukas
    jan = employees[4] if len(employees) > 4 else markus
    tim = employees[5] if len(employees) > 5 else lukas
    petra = employees[6] if len(employees) > 6 else markus

    auftrag_nord = auftraege[0] if auftraege else None
    auftrag_sued = auftraege[2] if len(auftraege) > 2 else auftrag_nord

    ziel_eintrag_id: Optional[Any] = next(
        (z.id for z in zeiteintraege if z.user_id == lukas.id and z.typ == "kommen"),
        zeiteintraege[0].id if zeiteintraege else None,
    )

    werktag = today - timedelta(days=2)
    while werktag.weekday() >= 5:
        werktag -= timedelta(days=1)

    # 1. Antrags-/Korrektur-Gegenvorschlag
    korr_gegen = KorrekturAntrag(
        tenant_id=tenant.id,
        zeiteintrag_id=ziel_eintrag_id,
        user_id=lukas.id,
        entschieden_von=None,
        feld="timestamp",
        alt_wert={"wert": f"{werktag.isoformat()}T07:00:00Z"},
        neu_wert={"wert": f"{werktag.isoformat()}T07:30:00Z"},
        grund="Demo Wave 3C: Spaeterer Arbeitsbeginn durch Lieferstau angefragt",
        status="gegenvorschlag",
        rueckfrage="Gegenvorschlag Bauleitung: 07:15 Uhr laut Bautagebuch.",
    )
    _set_if_column(korr_gegen, "gegenvorschlag_wert", {"wert": f"{werktag.isoformat()}T07:15:00Z"})
    _set_if_column(korr_gegen, "gegenvorschlag_grund", "Polier-Gegenvorschlag: 07:15 Uhr bestaetigt")
    _set_if_column(korr_gegen, "gegenvorschlag_von", admin.id)
    _set_if_column(korr_gegen, "gegenvorschlag_am", now - timedelta(hours=4))
    db.add(korr_gegen)

    urlaub_von = today + timedelta(days=21)
    while urlaub_von.weekday() >= 5:
        urlaub_von += timedelta(days=1)
    urlaub_bis = urlaub_von + timedelta(days=4)
    antrag_gegen = Antrag(
        tenant_id=tenant.id,
        user_id=anna.id,
        typ="urlaub",
        von_datum=urlaub_von,
        bis_datum=urlaub_bis,
        dauer_stunden=Decimal("32.00"),
        grund="Demo Wave 3C: Urlaubswunsch mit Termin-Gegenvorschlag",
        status="gegenvorschlag",
    )
    alt_von = urlaub_von + timedelta(days=7)
    alt_bis = urlaub_bis + timedelta(days=7)
    _set_if_column(antrag_gegen, "gegenvorschlag_von_datum", alt_von)
    _set_if_column(antrag_gegen, "gegenvorschlag_bis_datum", alt_bis)
    _set_if_column(antrag_gegen, "gegenvorschlag_typ", "urlaub")
    _set_if_column(antrag_gegen, "gegenvorschlag_grund", "Vorschlag: Verschiebung um 1 Woche wegen Betonage")
    _set_if_column(antrag_gegen, "gegenvorschlag_von", admin.id)
    _set_if_column(antrag_gegen, "gegenvorschlag_am", now - timedelta(hours=2))
    db.add(antrag_gegen)

    # 2. Aussendienst mit Uebernachtung=True + Kilometer
    aussendienst_count = 0
    regie_count = 0
    if auftrag_sued is not None:
        zb_ad = Zeitbuchung(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=jan.id,
            auftrag_id=auftrag_sued.id,
            kolonne_id=jan.kolonne_id,
            start_zeit=datetime.combine(werktag, time(6, 30), tzinfo=ZoneInfo("Europe/Berlin")),
            end_zeit=datetime.combine(werktag, time(17, 30), tzinfo=ZoneInfo("Europe/Berlin")),
            notiz="Auswaertsmontage Brueckenlager inkl. Uebernachtung",
            intern_notiz="Hotelbuchung vor Ort bestaetigt; Hin- und Rueckfahrt 184,5 km",
            kunden_leistungsbeschreibung="Montage & Pruefung Brueckenlager vor Ort",
            is_storniert=False,
        )
        _set_if_column(zb_ad, "ist_produktiv", True)
        db.add(zb_ad)
        await db.flush()

        ad_buchung = AussendienstBuchung(
            tenant_id=tenant.id,
            zeitbuchung_id=zb_ad.id,
            auftrag_id=auftrag_sued.id,
            fahrtzeit_minuten=135,
            fahrtzeit_bezahlt=True,
            kilometer=Decimal("184.5"),
            vma_typ="24h",
            vma_eur=Decimal("28.00"),
            ausloese_eur=Decimal("45.00"),
            material_notiz="Auswaertseinsatz mit Hoteluebernachtung und 184,5 km Anfahrt",
        )
        _set_if_column(ad_buchung, "uebernachtung", True)
        _set_if_column(ad_buchung, "uebernachtung_pauschale_eur", Decimal("20.00"))
        _set_if_column(ad_buchung, "uebernachtung_ort", "Stuttgart (Baustelle Sued)")
        db.add(ad_buchung)
        aussendienst_count = 1

    # 3. Unproduktive Regie-/Zeitbuchung
    if auftrag_nord is not None:
        zb_unprod = Zeitbuchung(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=tim.id,
            auftrag_id=auftrag_nord.id,
            kolonne_id=tim.kolonne_id,
            start_zeit=datetime.combine(werktag, time(13, 0), tzinfo=ZoneInfo("Europe/Berlin")),
            end_zeit=datetime.combine(werktag, time(14, 30), tzinfo=ZoneInfo("Europe/Berlin")),
            notiz="Wartezeit Kranlieferung & Baustelleneinrichtung (unproduktiv)",
            intern_notiz="Interne Regiezeit: nicht fakturierbare Wartezeit bei Materialannahme",
            kunden_leistungsbeschreibung="Baustellenvorbereitung und Sicherheitsunterweisung",
            is_storniert=False,
        )
        _set_if_column(zb_unprod, "ist_produktiv", False)
        _set_if_column(zb_unprod, "unproduktiv_grund", "Wartezeit Kranlieferung & Materialannahme")
        db.add(zb_unprod)
        await db.flush()

        regie = Regiebericht(
            tenant_id=tenant.id,
            auftrag_id=auftrag_nord.id,
            zeitbuchung_id=zb_unprod.id,
            erstellt_von_user_id=markus.id,
            bericht_nummer="RG-2026-W3C-01",
            titel="Regiebericht Ruest- und Wartezeit (unproduktiv)",
            positionen=[
                {"beschreibung": "Kranwartezeit & Absperrung (unproduktiv)", "menge": 1.5, "einheit": "Std"}
            ],
            material_notiz="Keine Materialausgabe; reine Warte-/Ruestzeit",
            kunden_notiz="Verzoegerte Krananlieferung dokumentiert",
            status="offen",
        )
        _set_if_column(regie, "ist_produktiv", False)
        _set_if_column(regie, "uebernachtung", False)
        _set_if_column(regie, "kilometer", Decimal("0.0"))
        db.add(regie)
        regie_count = 1

    # 4. Auslands-Zeitzone (Europe/Zurich & Europe/Athens nahe UTC-Mitternacht)
    zurich_in = datetime.combine(werktag, time(8, 0), tzinfo=ZURICH_TZ)
    zurich_out = datetime.combine(werktag, time(16, 30), tzinfo=ZURICH_TZ)
    athens_tag = werktag - timedelta(days=1)
    while athens_tag.weekday() >= 5:
        athens_tag -= timedelta(days=1)
    athens_in = datetime.combine(athens_tag, time(23, 30), tzinfo=ATHENS_TZ)
    athens_out = datetime.combine(athens_tag + timedelta(days=1), time(3, 15), tzinfo=ATHENS_TZ)

    ausland_stempel = [
        Zeiteintrag(
            tenant_id=tenant.id,
            user_id=petra.id,
            auftrag_id=auftrag_nord.id if auftrag_nord else None,
            typ="kommen",
            timestamp=zurich_in,
            timestamp_gerundet=zurich_in,
            occurred_at_utc=zurich_in.astimezone(timezone.utc),
            server_received_at_utc=zurich_in.astimezone(timezone.utc),
            event_timezone="Europe/Zurich",
            notiz="Bauabnahme Partnerwerk Zuerich (Europe/Zurich)",
        ),
        Zeiteintrag(
            tenant_id=tenant.id,
            user_id=petra.id,
            auftrag_id=auftrag_nord.id if auftrag_nord else None,
            typ="gehen",
            timestamp=zurich_out,
            timestamp_gerundet=zurich_out,
            occurred_at_utc=zurich_out.astimezone(timezone.utc),
            server_received_at_utc=zurich_out.astimezone(timezone.utc),
            event_timezone="Europe/Zurich",
            notiz="Bauabnahme Partnerwerk Zuerich Ende",
        ),
        Zeiteintrag(
            tenant_id=tenant.id,
            user_id=petra.id,
            auftrag_id=auftrag_sued.id if auftrag_sued else None,
            typ="kommen",
            timestamp=athens_in,
            timestamp_gerundet=athens_in,
            occurred_at_utc=athens_in.astimezone(timezone.utc),
            server_received_at_utc=athens_in.astimezone(timezone.utc),
            event_timezone="Europe/Athens",
            notiz="Nachtinspektion Auslandsbaustelle (Europe/Athens)",
        ),
        Zeiteintrag(
            tenant_id=tenant.id,
            user_id=petra.id,
            auftrag_id=auftrag_sued.id if auftrag_sued else None,
            typ="gehen",
            timestamp=athens_out,
            timestamp_gerundet=athens_out,
            occurred_at_utc=athens_out.astimezone(timezone.utc),
            server_received_at_utc=athens_out.astimezone(timezone.utc),
            event_timezone="Europe/Athens",
            notiz="Nachtinspektion Auslandsbaustelle Ende",
        ),
    ]
    db.add_all(ausland_stempel)

    if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    await db.flush()
    if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))

    return {
        "wave3c_gegenvorschlaege": 2,
        "wave3c_aussendienst": aussendienst_count,
        "wave3c_regie": regie_count,
        "wave3c_ausland_stempel": len(ausland_stempel),
    }
