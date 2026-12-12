"""
TimeStamps Backend - Monatsabschluss-Service (MS 12)

3-Stufen-Monatsabschluss je Mitarbeiter und Monat:
1. Mitarbeiter-Freigabe (self-service)
2. Vorgesetzten-Prüfung gegen eine Blocker-Checkliste (offene Schichten,
   fehlende Stempel, offene Anträge/Korrekturen, unbestätigte ArbZG-
   Verstöße) — Blocker machen die Prüfung unmöglich, ArbZG-Warnungen
   brauchen eine explizite Bestätigung
3. Lohn-Festschreibung (friert den Monat ein; setzt den Urlaubs-
   Verrechnungs-Snapshot)

Zeitfenster sind Ortszeit-Europe/Berlin-Fenster, über app.utils.zeitfenster
in UTC gelöst; Stempel-/Schicht-Logik nutzt die bestehende pure
Schichtpaarung.
"""
import calendar
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional, Set
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import Arbeitszeitkalender, WOCHENTAGE
from app.models.audit_change_history import AuditChangeHistory
from app.models.audit_log import AuditLog
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag
from app.models.wave3a import MonatsRetroDelta
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services.abwesenheitskatalog_service import betriebsferien_lesen
from app.services.urlaubskonto_service import konto_holen, verbrauchte_tage
from app.utils.schichtpaarung import lokales_datum, paare_schichten
from app.utils.zeitfenster import tageszeitraum


class BlockerVorhandenError(Exception):
    """Vorgesetzten-Prüfung abgelehnt: Checkliste hat offene Blocker."""

    def __init__(self, checkliste: dict):
        self.checkliste = checkliste
        super().__init__("Blocker-Checkliste nicht erfüllt")


def monats_fenster(jahr: int, monat: int) -> tuple[date, date]:
    """Inklusives Kalendermonats-Fenster (1. bis letzter Tag)."""
    return date(jahr, monat, 1), date(jahr, monat, calendar.monthrange(jahr, monat)[1])


# =============================================================================
# Blocker-Checkliste
# =============================================================================


async def blocker_checkliste(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, jahr: int, monat: int,
    *, arbzg_bestaetigt: Optional[bool] = None, include_r8_wave3a: bool = False,
) -> dict:
    """Prüft alle Abschluss-Blocker für eine Person im Monat.
    arbzg_anzahl zählt die ArbZG-Compliance-Warnungen im Monat;
    ok=False wenn irgendein Blocker vorliegt. arbzg_bestaetigt override't
    den gespeicherten Bestätigungs-Flag (Stufe 2 mit expliziter Bestätigung)."""
    anfang, ende = monats_fenster(jahr, monat)
    start_utc, ende_utc = tageszeitraum(anfang, ende)
    blocker: List[dict] = []

    # --- 1. Offene Schichten (kommen ohne gehen) im Monat -----------------
    result = await db.execute(
        select(Zeiteintrag).where(
            Zeiteintrag.tenant_id == tenant_id,
            Zeiteintrag.user_id == user_id,
            Zeiteintrag.timestamp >= start_utc,
            Zeiteintrag.timestamp <= ende_utc,
            Zeiteintrag.is_storniert.is_(False),
        )
    )
    eintraege = list(result.scalars().all())
    schichten, _ = paare_schichten(eintraege)
    for start, ende_schicht in schichten:
        if ende_schicht is None:
            blocker.append({
                "code": "offene_schicht",
                "text": "Offene Schicht ohne Gehen-Stempel",
                "details": [lokales_datum(start).isoformat()],
            })

    tage_mit_stempel: Set[date] = {lokales_datum(e.timestamp) for e in eintraege}

    # --- 2. Fehlende Stempel auf Soll-Arbeitstagen ------------------------
    kalender: Optional[Arbeitszeitkalender] = (
        await ArbeitszeitkalenderRepo(db).get_kalender(tenant_id=tenant_id)
    )
    if kalender is not None:
        arbeitstage = frozenset(
            WOCHENTAGE.index(k) for k in kalender.arbeitstage_liste
        )
        # Vollausscheidende Feiertage des Tenants zählen als frei; halbe
        # Feiertage (z.B. 24.12.) bleiben stempelpflichtig.
        alle_feiertage = await ArbeitszeitkalenderRepo(db).list_feiertage(
            tenant_id=tenant_id
        )
        volle_feiertage = {f.datum for f in alle_feiertage if not f.halber_tag}
        tage_mit_antrag = await _antragstage(db, tenant_id, user_id, anfang, ende)
        ferien = await _betriebsferien_tage(db, tenant_id, anfang, ende)
        soll_tage = []
        tag = anfang
        while tag <= ende:
            if (
                tag.weekday() in arbeitstage
                and tag not in ferien
                and tag not in volle_feiertage
                and tag not in tage_mit_antrag
                and tag not in tage_mit_stempel
            ):
                soll_tage.append(tag)
            tag = date.fromordinal(tag.toordinal() + 1)
        if soll_tage:
            blocker.append({
                "code": "fehlende_stempel",
                "text": "Soll-Arbeitstage ohne Stempel",
                "details": [t.isoformat() for t in soll_tage],
            })

    # --- 3. Offene Anträge, die den Monat berühren ------------------------
    result = await db.execute(
        select(Antrag.von_datum, Antrag.bis_datum, Antrag.typ).where(
            Antrag.tenant_id == tenant_id,
            Antrag.user_id == user_id,
            Antrag.status == "offen",
            Antrag.von_datum <= ende,
            Antrag.bis_datum >= anfang,
        )
    )
    for von, bis, typ in result.all():
        blocker.append({
            "code": "offener_antrag",
            "text": f"Offener Antrag ({typ}): {von.isoformat()}–{bis.isoformat()}",
            "details": [],
        })

    # --- 4. Offene Korrekturanträge auf Einträgen des Monats --------------
    result = await db.execute(
        select(KorrekturAntrag.id).where(
            KorrekturAntrag.tenant_id == tenant_id,
            KorrekturAntrag.user_id == user_id,
            KorrekturAntrag.status == "offen",
            KorrekturAntrag.zeiteintrag_id.in_(
                select(Zeiteintrag.id).where(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.user_id == user_id,
                    Zeiteintrag.timestamp >= start_utc,
                    Zeiteintrag.timestamp <= ende_utc,
                )
            ),
        )
    )
    if result.scalars().first() is not None:
        blocker.append({
            "code": "offene_korrektur",
            "text": "Offener Korrekturantrag auf Stempeln des Monats",
            "details": [],
        })

    # --- 5. Unbestätigte ArbZG-Verstöße -----------------------------------
    arbzg_anzahl = await _arbzg_warnungen(db, tenant_id, user_id, start_utc, ende_utc)
    if arbzg_bestaetigt is not None:
        bestaetigt = arbzg_bestaetigt
    else:
        abschluss = await row_holen(db, tenant_id, user_id, jahr, monat)
        bestaetigt = abschluss is not None and abschluss.arbzg_verstoesse_bestaetigt
    if arbzg_anzahl > 0 and not bestaetigt:
        blocker.append({
            "code": "arbzg_unbestaetigt",
            "text": f"{arbzg_anzahl} ArbZG-Warnung(en) unbestätigt",
            "details": [],
        })

    if include_r8_wave3a:
        auto_pause_days = list(
            (
                await db.execute(
                    select(AutoPauseKonflikt.work_date).where(
                        AutoPauseKonflikt.tenant_id == tenant_id,
                        AutoPauseKonflikt.user_id == user_id,
                        AutoPauseKonflikt.work_date >= anfang,
                        AutoPauseKonflikt.work_date <= ende,
                        AutoPauseKonflikt.state.in_(
                            ("AUTO_BREAK_UNREVIEWED", "REMINDED_EMPLOYEE")
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )
        if auto_pause_days:
            blocker.append({
                "code": "auto_pause_ungeklaert",
                "text": f"{len(auto_pause_days)} ungeklärte Auto-Pause(n) in der Inbox",
                "details": sorted({d.isoformat() for d in auto_pause_days}),
            })

        pending_edits = list(
            (
                await db.execute(
                    select(NachbearbeitungAntrag.work_date).where(
                        NachbearbeitungAntrag.tenant_id == tenant_id,
                        NachbearbeitungAntrag.user_id == user_id,
                        NachbearbeitungAntrag.status == "PENDING_APPROVAL",
                        NachbearbeitungAntrag.work_date >= anfang,
                        NachbearbeitungAntrag.work_date <= ende,
                    )
                )
            )
            .scalars()
            .all()
        )
        if pending_edits:
            blocker.append({
                "code": "offene_nachbearbeitung",
                "text": "Ausstehende Zeit-/Pausen-Nachbearbeitung",
                "details": sorted({d.isoformat() for d in pending_edits}),
            })

        ziel_ma = (
            await db.execute(
                select(Mitarbeiter).where(
                    Mitarbeiter.tenant_id == tenant_id,
                    Mitarbeiter.id == user_id,
                )
            )
        ).scalar_one_or_none()
        if (
            ziel_ma is not None
            and not bool(getattr(ziel_ma, "ist_festgehalt", False))
            and getattr(ziel_ma, "stundenlohn_eur", None) is not None
            and Decimal(str(ziel_ma.stundenlohn_eur)) < Decimal("13.90")
        ):
            blocker.append({
                "code": "milog_unterschritten",
                "text": (
                    f"Stundenlohn ({ziel_ma.stundenlohn_eur} €/h) unterschreitet "
                    "gesetzlichen Mindestlohn (13,90 €/h)"
                ),
                "details": [],
            })

    return {"ok": not blocker, "blocker": blocker, "arbzg_anzahl": arbzg_anzahl}


async def _antragstage(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, anfang: date, ende: date
) -> Set[date]:
    """Tage im Monat, die von genehmigten/angezeigten Anträgen abgedeckt sind
    (gleitzeit ausgenommen — kein Abwesenheitstag)."""
    result = await db.execute(
        select(Antrag).where(
            Antrag.tenant_id == tenant_id,
            Antrag.user_id == user_id,
            Antrag.status.in_(("genehmigt", "angezeigt")),
            Antrag.typ != "gleitzeit",
            Antrag.von_datum <= ende,
            Antrag.bis_datum >= anfang,
        )
    )
    tage: Set[date] = set()
    for a in result.scalars().all():
        tag = max(a.von_datum, anfang)
        letzter = min(a.bis_datum, ende)
        while tag <= letzter:
            tage.add(tag)
            tag = date.fromordinal(tag.toordinal() + 1)
    return tage


async def _betriebsferien_tage(
    db: AsyncSession, tenant_id: UUID, anfang: date, ende: date
) -> Set[date]:
    """Betriebsferien-Tage im Monat (aus allen Ferien-Zeiträumen)."""
    ferien = await betriebsferien_lesen(db, tenant_id)
    tage: Set[date] = set()
    for ferien_zeitraum in ferien:
        if ferien_zeitraum.von_datum > ende or ferien_zeitraum.bis_datum < anfang:
            continue
        tag = max(ferien_zeitraum.von_datum, anfang)
        letzter = min(ferien_zeitraum.bis_datum, ende)
        while tag <= letzter:
            tage.add(tag)
            tag = date.fromordinal(tag.toordinal() + 1)
    return tage


async def _arbzg_warnungen(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, start_utc, ende_utc
) -> int:
    result = await db.execute(
        select(func.count(AuditLog.id)).where(
            AuditLog.tenant_id == tenant_id,
            AuditLog.user_id == user_id,
            AuditLog.aktion == "compliance_warning",
            AuditLog.entitaet_typ == "zeiteintrag",
            AuditLog.timestamp >= start_utc,
            AuditLog.timestamp <= ende_utc,
        )
    )
    return int(result.scalar() or 0)


# =============================================================================
# 3-Stufen-Transitions
# =============================================================================


async def row_holen(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, jahr: int, monat: int
) -> Optional[Monatsabschluss]:
    result = await db.execute(
        select(Monatsabschluss).where(
            Monatsabschluss.tenant_id == tenant_id,
            Monatsabschluss.user_id == user_id,
            Monatsabschluss.jahr == jahr,
            Monatsabschluss.monat == monat,
        )
    )
    return result.scalar_one_or_none()


async def row_holen_oder_neu(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, jahr: int, monat: int
) -> Monatsabschluss:
    row = await row_holen(db, tenant_id, user_id, jahr, monat)
    if row is None:
        row = Monatsabschluss(
            tenant_id=tenant_id, user_id=user_id, jahr=jahr, monat=monat
        )
        db.add(row)
        await db.flush()
    return row


async def mitarbeiter_freigabe(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    jahr: int,
    monat: int,
    kommentar: Optional[str] = None,
) -> Monatsabschluss:
    """Stufe 1: Mitarbeiter gibt seinen eigenen Monat frei.
    Bereits festgeschriebene Monate sind eingefroren."""
    abschluss = await row_holen_oder_neu(db, tenant_id, user_id, jahr, monat)
    if abschluss.stufe == "lohn":
        raise ValueError("Monat ist bereits festgeschrieben")
    abschluss.stufe = "mitarbeiter"
    abschluss.freigabe_am = datetime.now(timezone.utc)
    abschluss.freigabe_kommentar = kommentar
    await db.flush()
    return abschluss


async def vorgesetzt_pruefung(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    jahr: int,
    monat: int,
    geprueft_von: UUID,
    arbzg_bestaetigt: bool = False,
    *,
    include_r8_wave3a: bool = False,
) -> Monatsabschluss:
    """Stufe 2: Vorgesetzten-Check gegen die Blocker-Checkliste.
    Blocker → BlockerVorhandenError (HTTP 409 im Router).
    Vier-Augen-Prinzip (K-1): geprueft_von darf nie user_id sein."""
    if geprueft_von == user_id:
        raise ValueError(
            "Vier-Augen-Prinzip: Eigener Monat kann nicht selbst geprüft werden"
        )
    abschluss = await row_holen(db, tenant_id, user_id, jahr, monat)
    if abschluss is None:
        raise ValueError("Mitarbeiter-Freigabe fehlt — Stufe 1 ausstehend")
    if abschluss.stufe == "lohn":
        raise ValueError("Monat ist bereits festgeschrieben")
    if abschluss.stufe != "mitarbeiter":
        raise ValueError("Mitarbeiter-Freigabe fehlt — Stufe 1 ausstehend")
    checkliste = await blocker_checkliste(
        db,
        tenant_id,
        user_id,
        jahr,
        monat,
        arbzg_bestaetigt=arbzg_bestaetigt,
        include_r8_wave3a=include_r8_wave3a,
    )
    if not checkliste["ok"]:
        raise BlockerVorhandenError(checkliste)
    abschluss.stufe = "vorgesetzt"
    abschluss.geprueft_am = datetime.now(timezone.utc)
    abschluss.geprueft_von = geprueft_von
    abschluss.arbzg_verstoesse_bestaetigt = (
        arbzg_bestaetigt or checkliste["arbzg_anzahl"] == 0
    )
    abschluss.blocker_snapshot = checkliste
    await db.flush()
    return abschluss


async def lohn_festschreibung(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    jahr: int,
    monat: int,
    festgeschrieben_von: UUID,
    *,
    include_r8_wave3a: bool = False,
) -> Monatsabschluss:
    """Stufe 3: Monat für die Lohnabrechnung einfrieren und den
    Urlaubs-Verrechnungs-Snapshot setzen.
    Vier-Augen-Prinzip (K-1): festgeschrieben_von darf nie user_id sein."""
    if festgeschrieben_von == user_id:
        raise ValueError(
            "Vier-Augen-Prinzip: Eigener Monat kann nicht selbst festgeschrieben werden"
        )
    abschluss = await row_holen(db, tenant_id, user_id, jahr, monat)
    if abschluss is None or abschluss.stufe != "vorgesetzt":
        raise ValueError("Vorgesetzten-Prüfung fehlt — Stufe 2 ausstehend")
    if include_r8_wave3a:
        checkliste = await blocker_checkliste(
            db,
            tenant_id,
            user_id,
            jahr,
            monat,
            arbzg_bestaetigt=abschluss.arbzg_verstoesse_bestaetigt,
            include_r8_wave3a=True,
        )
        if not checkliste["ok"]:
            raise BlockerVorhandenError(checkliste)
    abschluss.stufe = "lohn"
    abschluss.festgeschrieben_am = datetime.now(timezone.utc)
    abschluss.festgeschrieben_von = festgeschrieben_von
    await db.flush()
    # Urlaubs-Snapshot: verbrauchte Tage im Urlaubs-Jahr des Monats
    konto = await konto_holen(db, tenant_id, user_id, jahr)
    if konto is not None:
        konto.verreichte_tage_snapshot = await verbrauchte_tage(
            db, tenant_id, user_id, jahr
        )
        await db.flush()
    return abschluss


async def ist_festgeschrieben(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, jahr: int, monat: int
) -> bool:
    row = await row_holen(db, tenant_id, user_id, jahr, monat)
    return row is not None and row.stufe == "lohn"


# =============================================================================
# Lese-Zusammenstellungen
# =============================================================================


def _stufe_fuer(tage_rows: dict, user_id: UUID, jahr: int, monat: int) -> str:
    row = tage_rows.get((user_id, jahr, monat))
    return row.stufe if row is not None else "keine"


async def status_fuer_user(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, jahr: int
) -> List[dict]:
    """12 Monats-Zeilen je Jahr für eine Person."""
    result = await db.execute(
        select(Monatsabschluss).where(
            Monatsabschluss.tenant_id == tenant_id,
            Monatsabschluss.user_id == user_id,
            Monatsabschluss.jahr == jahr,
        )
    )
    rows = {(r.user_id, r.jahr, r.monat): r for r in result.scalars().all()}
    return [
        {
            "jahr": jahr,
            "monat": monat,
            "stufe": _stufe_fuer(rows, user_id, jahr, monat),
            "festgeschrieben": _stufe_fuer(rows, user_id, jahr, monat) == "lohn",
        }
        for monat in range(1, 13)
    ]


async def uebersicht(
    db: AsyncSession, tenant_id: UUID, jahr: int, monat: int
) -> List[dict]:
    """Alle aktiven Mitarbeiter mit ihrer Abschluss-Stufe im Monat."""
    result = await db.execute(
        select(Mitarbeiter.id, Mitarbeiter.name).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.is_active.is_(True),
        ).order_by(Mitarbeiter.name)
    )
    mitarbeiter_liste = result.all()
    if not mitarbeiter_liste:
        return []
    result = await db.execute(
        select(Monatsabschluss).where(
            Monatsabschluss.tenant_id == tenant_id,
            Monatsabschluss.jahr == jahr,
            Monatsabschluss.monat == monat,
        )
    )
    rows = {r.user_id: r for r in result.scalars().all()}
    return [
        {
            "user_id": str(m_id),
            "name": m_name,
            "stufe": rows[m_id].stufe if m_id in rows else "keine",
            "festgeschrieben": (
                rows[m_id].stufe == "lohn" if m_id in rows else False
            ),
            "arbzg_bestaetigt": (
                rows[m_id].arbzg_verstoesse_bestaetigt if m_id in rows else False
            ),
        }
        for m_id, m_name in mitarbeiter_liste
    ]


def period_status_map(stufe: str) -> str:
    if stufe == "lohn":
        return "CLOSED_GOBD"
    if stufe == "vorgesetzt":
        return "REVIEW_LOCKED"
    return "OPEN"


async def liste_retro_deltas(
    db: AsyncSession, tenant_id: UUID, jahr: int, monat: int
) -> List[dict]:
    rows = (
        await db.execute(
            select(MonatsRetroDelta, Mitarbeiter.name)
            .join(Mitarbeiter, Mitarbeiter.id == MonatsRetroDelta.user_id)
            .where(
                MonatsRetroDelta.tenant_id == tenant_id,
                MonatsRetroDelta.ziel_jahr == jahr,
                MonatsRetroDelta.ziel_monat == monat,
            )
            .order_by(MonatsRetroDelta.created_at_utc.desc())
        )
    ).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "mitarbeiter_name": ma_name,
            "ursprung_jahr": r.ursprung_jahr,
            "ursprung_monat": r.ursprung_monat,
            "ziel_jahr": r.ziel_jahr,
            "ziel_monat": r.ziel_monat,
            "datum": r.datum.isoformat(),
            "lohnart": r.lohnart,
            "stunden_delta": float(r.stunden_delta),
            "grund": r.grund,
            "created_at_utc": r.created_at_utc,
        }
        for r, ma_name in rows
    ]


async def perioden_cockpit(
    db: AsyncSession, tenant_id: UUID, jahr: int, monat: int
) -> dict:
    """D6 Cockpit: OPEN / REVIEW_LOCKED / CLOSED_GOBD, R8-Blocker-Zahl, Festgehalt-Schutz & Retro-Deltas."""
    mitarbeiter = list(
        (
            await db.execute(
                select(Mitarbeiter)
                .where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.is_active.is_(True))
                .order_by(Mitarbeiter.name.asc())
            )
        )
        .scalars()
        .all()
    )
    abschluesse = {
        r.user_id: r
        for r in (
            await db.execute(
                select(Monatsabschluss).where(
                    Monatsabschluss.tenant_id == tenant_id,
                    Monatsabschluss.jahr == jahr,
                    Monatsabschluss.monat == monat,
                )
            )
        )
        .scalars()
        .all()
    }
    anfang, ende = monats_fenster(jahr, monat)
    start_utc, ende_utc = tageszeitraum(anfang, ende)

    autopause_by_user: Set[UUID] = set(
        (
            await db.execute(
                select(AutoPauseKonflikt.user_id).where(
                    AutoPauseKonflikt.tenant_id == tenant_id,
                    AutoPauseKonflikt.work_date >= anfang,
                    AutoPauseKonflikt.work_date <= ende,
                    AutoPauseKonflikt.state.in_(("AUTO_BREAK_UNREVIEWED", "REMINDED_EMPLOYEE")),
                )
            )
        )
        .scalars()
        .all()
    )
    pending_edit_users: Set[UUID] = set(
        (
            await db.execute(
                select(NachbearbeitungAntrag.user_id).where(
                    NachbearbeitungAntrag.tenant_id == tenant_id,
                    NachbearbeitungAntrag.status == "PENDING_APPROVAL",
                    NachbearbeitungAntrag.work_date >= anfang,
                    NachbearbeitungAntrag.work_date <= ende,
                )
            )
        )
        .scalars()
        .all()
    )

    zeilen: List[dict] = []
    festgehalt_count = 0
    for ma in mitarbeiter:
        row = abschluesse.get(ma.id)
        stufe = row.stufe if row is not None else "keine"
        codes: List[str] = []
        if ma.id in autopause_by_user:
            codes.append("auto_pause_ungeklaert")
        if ma.id in pending_edit_users:
            codes.append("offene_nachbearbeitung")
        ist_fest = bool(getattr(ma, "ist_festgehalt", False))
        if ist_fest:
            festgehalt_count += 1
        elif getattr(ma, "stundenlohn_eur", None) is not None and Decimal(str(ma.stundenlohn_eur)) < Decimal("13.90"):
            codes.append("milog_unterschritten")

        zeilen.append({
            "user_id": str(ma.id),
            "name": ma.name,
            "personalnummer": ma.personalnummer,
            "stufe": stufe,
            "periode_status": period_status_map(stufe),
            "ist_festgehalt": ist_fest,
            "employment_type": str(getattr(ma, "employment_type", "FULL_TIME") or "FULL_TIME"),
            "arbzg_bestaetigt": bool(row.arbzg_verstoesse_bestaetigt) if row is not None else False,
            "r8_blocker_count": len(codes),
            "r8_blocker_codes": codes,
        })

    deltas = await liste_retro_deltas(db, tenant_id, jahr, monat)
    return {
        "jahr": jahr,
        "monat": monat,
        "zeilen": zeilen,
        "retro_deltas": deltas,
        "festgehalt_schutz_anzahl": festgehalt_count,
    }


async def setze_festgehalt(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    ist_festgehalt: bool,
    actor_user_id: UUID,
    actor_role: str,
    grund: str,
) -> Mitarbeiter:
    ma = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == user_id,
            )
        )
    ).scalar_one_or_none()
    if ma is None:
        raise LookupError("Mitarbeiter nicht gefunden")
    alt = bool(getattr(ma, "ist_festgehalt", False))
    ma.ist_festgehalt = ist_festgehalt
    if alt != ist_festgehalt:
        db.add(
            AuditChangeHistory(
                tenant_id=tenant_id,
                entity_type="mitarbeiter",
                entity_id=str(ma.id),
                action="UPDATE",
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                reason=grund,
                before_json={"ist_festgehalt": alt},
                after_json={"ist_festgehalt": ist_festgehalt},
                changed_fields=["ist_festgehalt"],
            )
        )
    await db.flush()
    return ma


async def erstelle_retro_delta(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    ursprung_jahr: int,
    ursprung_monat: int,
    ziel_jahr: int,
    ziel_monat: int,
    datum_str: str,
    lohnart: str,
    stunden_delta: float,
    grund: str,
    actor_user_id: UUID,
    actor_role: str,
) -> dict:
    """Erstellt ein signiertes Nachberechnungs-Delta fuer einen geschlossenen GoBD-Vormonat."""
    ma = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == user_id,
            )
        )
    ).scalar_one_or_none()
    if ma is None:
        raise LookupError("Mitarbeiter nicht gefunden")

    if not await ist_festgeschrieben(db, tenant_id, user_id, ursprung_jahr, ursprung_monat):
        raise ValueError(
            "Nachberechnungs-Delta setzt einen GoBD-festgeschriebenen Ursprungsmonat voraus"
        )
    if await ist_festgeschrieben(db, tenant_id, user_id, ziel_jahr, ziel_monat):
        raise ValueError("Zielmonat ist bereits GoBD-festgeschrieben — neueres Ziel wählen")

    tag = date.fromisoformat(datum_str)
    if tag.year != ursprung_jahr or tag.month != ursprung_monat:
        raise ValueError("Delta-Datum muss im Ursprungsmonat liegen")

    delta = MonatsRetroDelta(
        tenant_id=tenant_id,
        user_id=user_id,
        ursprung_jahr=ursprung_jahr,
        ursprung_monat=ursprung_monat,
        ziel_jahr=ziel_jahr,
        ziel_monat=ziel_monat,
        datum=tag,
        lohnart=lohnart.strip(),
        stunden_delta=Decimal(str(stunden_delta)).quantize(Decimal("0.01")),
        grund=grund.strip(),
        erstellt_von=actor_user_id,
    )
    db.add(delta)
    await db.flush()
    db.add(
        AuditChangeHistory(
            tenant_id=tenant_id,
            entity_type="monats_retro_delta",
            entity_id=str(delta.id),
            action="CREATE",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason=delta.grund,
            before_json=None,
            after_json={
                "ursprung": f"{ursprung_jahr}-{ursprung_monat:02d}",
                "ziel": f"{ziel_jahr}-{ziel_monat:02d}",
                "lohnart": delta.lohnart,
                "stunden_delta": float(delta.stunden_delta),
            },
            changed_fields=["stunden_delta", "lohnart"],
        )
    )
    await db.flush()
    return {
        "id": delta.id,
        "user_id": delta.user_id,
        "mitarbeiter_name": ma.name,
        "ursprung_jahr": delta.ursprung_jahr,
        "ursprung_monat": delta.ursprung_monat,
        "ziel_jahr": delta.ziel_jahr,
        "ziel_monat": delta.ziel_monat,
        "datum": delta.datum.isoformat(),
        "lohnart": delta.lohnart,
        "stunden_delta": float(delta.stunden_delta),
        "grund": delta.grund,
        "created_at_utc": delta.created_at_utc,
    }
