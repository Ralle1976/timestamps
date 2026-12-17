"""Fachlogik des Nachkorrektur-Workflows (MS3).

Der Router bleibt duenn: hier liegt, wie ein Antrag als Diff dargestellt
wird und wie die ArbZG-Auswirkung berechnet wird. Alles, was den Original-
Stempel betrifft, bleibt lesend — nur `freigeben` schreibt (im Router,
atomar mit Storno und Audit).

Warum der Diff aus dem gespeicherten Snapshot kommt:
Der Antrag haelt alt_wert beim Stellen fest. Aendert sich der Eintrag
danach (z. B. durch eine andere Freigabe), zeigt die Inbox weiterhin,
wortueber entschieden wird — und markiert die Abweichung zum Ist-Stand.
"""
from datetime import date, datetime, timedelta, timezone
import re
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.audit_repo import AuditRepo
from app.repositories.korrektur_repo import KorrekturRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.schemas.korrektur import (
    ArbZGWirkung,
    KorrekturAntragResponse,
    KorrekturZeiteintragKurz,
)
from app.services.arbzg_auswirkung import arbzg_auswirkung
from app.services.arbzg_service import letztes_schichtende
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.monatsabschluss_service import ist_festgeschrieben
from app.services.tenant_rundung import lade_mandanten_rundung
from app.utils.rundung import rundung_service
from app.utils.schichtpaarung import (
    ARBEITSAUFNAHME_TYPEN,
    SCHICHTGRENZEN_TYPEN,
    lokales_datum,
)
from app.utils.zeitfenster import lokale_mitternacht

_ZUKUNFT_TOLERANZ = timedelta(minutes=5)
_ERLAUBTE_TYPEN = ("kommen", "gehen", "pause_start", "pause_ende", "dienstgang")

_FELD_LABEL = {
    "timestamp": "Zeitpunkt",
    "typ": "Stempelart",
    "notiz": "Notiz",
}


def _iso(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    return str(value)


def diff_werte(antrag: KorrekturAntrag) -> List[Dict[str, Any]]:
    """Alt-gegen-Neu als Zeilen fuer die Inbox (ein Feld je Antrag)."""
    feld = antrag.feld
    alt = (antrag.alt_wert or {}).get("wert")
    neu = (antrag.neu_wert or {}).get("wert")
    return [
        {
            "feld": feld,
            "label": _FELD_LABEL.get(feld, feld),
            "alt": _iso(alt) if feld == "timestamp" else alt,
            "neu": _iso(neu) if feld == "timestamp" else neu,
        }
    ]


def _simulierter_eintrag(entry: Zeiteintrag, antrag: KorrekturAntrag):
    """Leichtgewichtiger Eintrag mit dem beantragten Wert (kein DB-Objekt)."""
    neu = (antrag.neu_wert or {}).get("wert")
    typ = entry.typ
    timestamp = _as_datetime(entry.timestamp)
    if antrag.feld == "typ" and isinstance(neu, str):
        typ = neu
    elif antrag.feld == "timestamp":
        neu_ts = _as_datetime(neu)
        if neu_ts is not None:
            timestamp = neu_ts
    return SimpleNamespace(
        typ=typ,
        timestamp=timestamp,
        id=entry.id,
        is_storniert=False,
    )


def _as_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


async def _eintraege_des_tages(
    db: AsyncSession, *, tenant_id: UUID, user_id: UUID, tag: date
) -> List[Zeiteintrag]:
    """Alle nicht stornierten Eintraege eines Mitarbeiters am lokalen Tag."""
    repo = ZeiteintragRepo(db)
    von = lokale_mitternacht(tag)
    bis = lokale_mitternacht(tag + timedelta(days=1)) - timedelta(microseconds=1)
    return await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=user_id,
        von_datum=von,
        bis_datum=bis,
        limit=500,
    )


async def _letztes_schichtende_vortag(
    db: AsyncSession, *, tenant_id: UUID, user_id: UUID, tag: date
) -> Optional[datetime]:
    """Schichtende vor dem lokalen Tagesbeginn (fuer ArbZG §5).

    Gleiche Abfrage und Regel wie das Stempel-Gate, nur mit Tagesgrenze:
    Pausen-Stempel koennen das Gehen nicht verdraengen, eine offene Schicht
    hat kein Ende.
    """
    repo = ZeiteintragRepo(db)
    eintraege = await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=user_id,
        bis_datum=lokale_mitternacht(tag) - timedelta(microseconds=1),
        typen=SCHICHTGRENZEN_TYPEN,
        limit=2,
    )
    return _as_datetime(letztes_schichtende(eintraege))


async def arbzg_fuer_antrag(
    db: AsyncSession,
    *,
    antrag: KorrekturAntrag,
    entry: Optional[Zeiteintrag],
) -> Optional[ArbZGWirkung]:
    """ArbZG-Auswirkung des Antrags (None, wenn sie fachlich entfaellt).

    Bewertet den lokalen Tag, an dem der Stempel NACH der Korrektur liegt.
    Verschiebt der Antrag den Zeitpunkt auf einen anderen Tag, ist das der
    Tag, dessen §3/§4-Werte sich aendern — nicht der alte.
    """
    if entry is None or antrag.feld == "notiz":
        return None
    ersatz = _simulierter_eintrag(entry, antrag)
    tag = lokales_datum(ersatz.timestamp)
    tages_eintraege = await _eintraege_des_tages(
        db, tenant_id=antrag.tenant_id, user_id=entry.user_id, tag=tag
    )
    # Vorher: der Tag ohne den ersetzten Eintrag (der Original-Stempel kann
    # auf einem anderen Tag liegen und dort gar nicht enthalten sein).
    vorher = [e for e in tages_eintraege if str(e.id) != str(entry.id)]
    nachher = vorher + [ersatz]
    neuer_beginn = (
        _as_datetime(ersatz.timestamp) if ersatz.typ in ARBEITSAUFNAHME_TYPEN else None
    )
    vortag_ende = await _letztes_schichtende_vortag(
        db, tenant_id=antrag.tenant_id, user_id=entry.user_id, tag=tag
    )
    wirkung = arbzg_auswirkung(
        tag=tag,
        vorher=vorher,
        nachher=nachher,
        letztes_schichtende_vortag=vortag_ende,
        neuer_arbeitsbeginn=neuer_beginn,
    )
    return ArbZGWirkung(tag=tag, **wirkung)


async def namen_zu_ids(
    db: AsyncSession, *, tenant_id: UUID, ids: Iterable[Optional[UUID]]
) -> Dict[str, str]:
    """Mitarbeiternamen fuer die Anzeige (eine Query fuer alle Antraege)."""
    eindeutig = {str(i) for i in ids if i is not None}
    if not eindeutig:
        return {}
    rows = (
        await db.execute(
            select(Mitarbeiter.id, Mitarbeiter.name).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id.in_([UUID(i) for i in eindeutig]),
            )
        )
    ).all()
    return {str(mid): name for mid, name in rows}


def _entry_kurz(entry: Optional[Zeiteintrag]) -> Optional[KorrekturZeiteintragKurz]:
    if entry is None:
        return None
    return KorrekturZeiteintragKurz(
        id=entry.id,
        typ=entry.typ,
        timestamp=entry.timestamp,
        timestamp_gerundet=entry.timestamp_gerundet,
        notiz=entry.notiz,
        is_storniert=bool(entry.is_storniert),
        herkunft=getattr(entry, "herkunft", None),
        event_timezone=getattr(entry, "event_timezone", None),
    )


async def baue_antwort(
    db: AsyncSession,
    *,
    antrag: KorrekturAntrag,
    entry: Optional[Zeiteintrag] = None,
    namen: Optional[Dict[str, str]] = None,
    mit_arbzg: bool = True,
) -> KorrekturAntragResponse:
    """Antwort-DTO inkl. Diff, ArbZG-Folgen und Eintrags-Snapshot."""
    if entry is None and antrag.zeiteintrag_id is not None:
        entry = (
            await db.execute(
                select(Zeiteintrag).where(
                    Zeiteintrag.id == antrag.zeiteintrag_id,
                    Zeiteintrag.tenant_id == antrag.tenant_id,
                )
            )
        ).scalar_one_or_none()

    if namen is None:
        namen = await namen_zu_ids(
            db,
            tenant_id=antrag.tenant_id,
            ids=(antrag.user_id, antrag.entschieden_von, getattr(antrag, "gegenvorschlag_von", None)),
        )

    arbzg = (
        await arbzg_fuer_antrag(db, antrag=antrag, entry=entry)
        if mit_arbzg
        else None
    )

    gv_von = getattr(antrag, "gegenvorschlag_von", None)
    return KorrekturAntragResponse(
        id=antrag.id,
        zeiteintrag_id=antrag.zeiteintrag_id,
        user_id=antrag.user_id,
        user_name=namen.get(str(antrag.user_id)) if antrag.user_id else None,
        feld=antrag.feld,
        alt_wert=antrag.alt_wert or {},
        neu_wert=antrag.neu_wert or {},
        grund=antrag.grund,
        status=antrag.status,
        rueckfrage=antrag.rueckfrage,
        antwort=antrag.antwort,
        entscheidung_notiz=antrag.entscheidung_notiz,
        entschieden_von=antrag.entschieden_von,
        entschieden_von_name=(
            namen.get(str(antrag.entschieden_von)) if antrag.entschieden_von else None
        ),
        entschieden_am=antrag.entschieden_am,
        created_at=antrag.created_at,
        updated_at=antrag.updated_at,
        diff=diff_werte(antrag),
        arbzg=arbzg,
        zeiteintrag=_entry_kurz(entry),
        korrigierter_eintrag_id=getattr(antrag, "korrigierter_eintrag_id", None),
        gegenvorschlag_wert=getattr(antrag, "gegenvorschlag_wert", None),
        gegenvorschlag_grund=getattr(antrag, "gegenvorschlag_grund", None),
        gegenvorschlag_von=gv_von,
        gegenvorschlag_am=getattr(antrag, "gegenvorschlag_am", None),
        gegenvorschlag_von_name=namen.get(str(gv_von)) if gv_von else None,
    )


def antrag_ist_mit_ist_stand_identisch(
    antrag: KorrekturAntrag, entry: Optional[Zeiteintrag]
) -> bool:
    """True, wenn der gespeicherte Alt-Wert noch dem Eintrag entspricht.

    Sonst hat sich der Eintrag seit dem Antrag geaendert; die Freigabe
    wuerde einen veralteten Stand ersetzen und muss abgelehnt werden (409).
    """
    if entry is None:
        return False
    alt = (antrag.alt_wert or {}).get("wert")
    if antrag.feld == "timestamp":
        return _as_datetime(alt) == _as_datetime(entry.timestamp)
    if antrag.feld == "typ":
        return alt == entry.typ
    if antrag.feld == "notiz":
        return alt == entry.notiz
    return False


def entry_snapshot(entry: Zeiteintrag) -> dict:
    return {
        "typ": entry.typ,
        "timestamp": entry.timestamp.isoformat(),
        "timestamp_gerundet": (
            entry.timestamp_gerundet.isoformat() if entry.timestamp_gerundet else None
        ),
        "notiz": entry.notiz,
        "auftrag_id": str(entry.auftrag_id) if entry.auftrag_id else None,
        "kolonne_id": str(entry.kolonne_id) if entry.kolonne_id else None,
        "herkunft": getattr(entry, "herkunft", None),
    }


def validiere_gegenvorschlag_wert(feld: str, vorgeschlagener_wert: Any) -> Dict[str, Any]:
    """Validiert vorgeschlagener_wert gegen antrag.feld und normalisiert als {'wert': ...}."""
    if feld == "timestamp":
        if not isinstance(vorgeschlagener_wert, str):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "vorgeschlagener_wert muss bei feld='timestamp' ein ISO-8601-String sein")
        ts = _as_datetime(vorgeschlagener_wert)
        if ts is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Ungueltiger Zeitstempel")
        if ts > datetime.now(timezone.utc) + _ZUKUNFT_TOLERANZ:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Ein Zeitstempel in der Zukunft ist nicht zulaessig")
        return {"wert": ts.isoformat()}
    if feld == "typ":
        if vorgeschlagener_wert not in _ERLAUBTE_TYPEN:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"vorgeschlagener_wert muss einer von {list(_ERLAUBTE_TYPEN)} sein")
        return {"wert": vorgeschlagener_wert}
    if feld == "notiz":
        if not isinstance(vorgeschlagener_wert, str):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "vorgeschlagener_wert muss bei feld='notiz' ein Text sein")
        cleaned = re.sub(r"<[^>]+>", "", vorgeschlagener_wert).strip()
        if len(cleaned) > 500:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Notiz darf maximal 500 Zeichen haben")
        return {"wert": cleaned}
    raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unbekanntes Korrekturfeld: {feld}")


async def _pruefe_monatssperre(db: AsyncSession, *, tenant_id: UUID, user_id: UUID, timestamps: Iterable[datetime]) -> None:
    geprueft: set[tuple[int, int]] = set()
    for ts in timestamps:
        tag = lokales_datum(ts)
        key = (tag.year, tag.month)
        if key in geprueft:
            continue
        geprueft.add(key)
        if await ist_festgeschrieben(db, tenant_id, user_id, tag.year, tag.month):
            raise HTTPException(status.HTTP_409_CONFLICT, f"Monat {tag.month:02d}/{tag.year} ist bereits festgeschrieben (Lohn-Sperre)")


async def ersetze_zeiteintrag_atomar(
    db: AsyncSession,
    *,
    antrag: KorrekturAntrag,
    tenant_id: UUID,
    actor_user: Any,
    quelle: str,
    entscheidung_notiz: Optional[str],
    ip_adresse: Optional[str],
    user_agent: Optional[str],
) -> tuple[KorrekturAntrag, Zeiteintrag]:
    """Atomarer Ersatz-Stempel + Storno des Originals + GoBD-Audit (Freigabe/Gegenvorschlag)."""
    if antrag.zeiteintrag_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Der betroffene Zeiteintrag existiert nicht mehr (DSGVO-Loeschung)")
    entry = (await db.execute(select(Zeiteintrag).where(Zeiteintrag.id == antrag.zeiteintrag_id, Zeiteintrag.tenant_id == tenant_id))).scalar_one_or_none()
    if entry is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Der betroffene Zeiteintrag existiert nicht mehr")
    if entry.is_storniert:
        raise HTTPException(status.HTTP_409_CONFLICT, "Der Zeiteintrag ist bereits storniert")
    if not antrag_ist_mit_ist_stand_identisch(antrag, entry):
        raise HTTPException(status.HTTP_409_CONFLICT, "Der Zeiteintrag wurde seit dem Antrag geaendert — Antrag ablehnen und neu stellen lassen")

    wert_container = getattr(antrag, "gegenvorschlag_wert", None) if quelle == "gegenvorschlag" else antrag.neu_wert
    if not isinstance(wert_container, dict) or "wert" not in wert_container:
        raise HTTPException(status.HTTP_409_CONFLICT, "Kein gueltiger Korrekturwert vorhanden")

    ziel_wert = wert_container["wert"]
    neuer_typ, neuer_timestamp, neuer_ts_gerundet, neue_notiz = entry.typ, _as_datetime(entry.timestamp), entry.timestamp_gerundet, entry.notiz
    if antrag.feld == "timestamp":
        neuer_timestamp = _as_datetime(ziel_wert)
        if neuer_timestamp is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Antrag enthaelt keinen gueltigen Zeitstempel")
        rundung = await lade_mandanten_rundung(db, tenant_id)
        neuer_ts_gerundet = rundung_service.runde_zeit(timestamp=neuer_timestamp, rundung=rundung, richtung="mathematisch")
    elif antrag.feld == "typ":
        if ziel_wert not in _ERLAUBTE_TYPEN:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Antrag enthaelt keine gueltige Stempelart")
        neuer_typ = ziel_wert
    elif antrag.feld == "notiz":
        neue_notiz = ziel_wert

    await _pruefe_monatssperre(db, tenant_id=tenant_id, user_id=entry.user_id, timestamps=[_as_datetime(entry.timestamp), neuer_timestamp])

    jetzt = datetime.now(timezone.utc)
    alt_snapshot = entry_snapshot(entry)
    grund_text = (getattr(antrag, "gegenvorschlag_grund", None) or antrag.grund) if quelle == "gegenvorschlag" else antrag.grund
    storno_grund = f"Korrektur {'Gegenvorschlag angenommen' if quelle == 'gegenvorschlag' else 'freigegeben'} (Antrag {antrag.id}): {grund_text}"

    zeiteintrag_repo, korrektur_repo, audit_repo = ZeiteintragRepo(db), KorrekturRepo(db), AuditRepo(db)
    await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    neuer_eintrag = await zeiteintrag_repo.create(
        tenant_id=tenant_id, user_id=entry.user_id, typ=neuer_typ, timestamp=neuer_timestamp,
        timestamp_gerundet=neuer_ts_gerundet, notiz=neue_notiz, auftrag_id=entry.auftrag_id,
        kolonne_id=entry.kolonne_id, device_info=entry.device_info, is_manual=True,
        herkunft="korrektur", korrektur_von_id=entry.id, herkunft_grund=grund_text,
        erstellt_von_user_id=actor_user.user_id,
    )
    await zeiteintrag_repo.storno(
        tenant_id=tenant_id, entry_id=entry.id, user_id=entry.user_id,
        storniert_von=actor_user.user_id, storno_grund=storno_grund, storniert_am=jetzt,
    )
    await audit_repo.log(
        tenant_id=tenant_id, user_id=actor_user.user_id, aktion="storno", entitaet_typ="zeiteintrag", entitaet_id=entry.id,
        alt_wert=alt_snapshot,
        neuer_wert={"is_storniert": True, "storniert_am": jetzt.isoformat(), "storniert_von": str(actor_user.user_id), "storno_grund": storno_grund, "korrektur_antrag_id": str(antrag.id)},
        ip_adresse=ip_adresse, user_agent=user_agent,
    )
    await audit_repo.log(
        tenant_id=tenant_id, user_id=actor_user.user_id, aktion="korrektur_neueintrag", entitaet_typ="zeiteintrag", entitaet_id=neuer_eintrag.id,
        alt_wert=alt_snapshot,
        neuer_wert={**entry_snapshot(neuer_eintrag), "korrektur_von_id": str(entry.id), "korrektur_antrag_id": str(antrag.id), "grund": grund_text},
        ip_adresse=ip_adresse, user_agent=user_agent,
    )

    alt_status = antrag.status
    entschieden = await korrektur_repo.set_status(
        tenant_id=tenant_id, antrag_id=antrag.id, status="freigegeben",
        entschieden_von=actor_user.user_id, entschieden_am=jetzt, entscheidung_notiz=entscheidung_notiz,
    )
    entschieden.korrigierter_eintrag_id = neuer_eintrag.id

    aktion = "korrektur_gegenvorschlag_angenommen" if quelle == "gegenvorschlag" else "korrektur_entschieden"
    await audit_repo.log(
        tenant_id=tenant_id, user_id=actor_user.user_id, aktion=aktion, entitaet_typ="korrektur_antrag", entitaet_id=antrag.id,
        alt_wert={"status": alt_status},
        neuer_wert={"status": "freigegeben", "wert": ziel_wert, "korrigierter_eintrag_id": str(neuer_eintrag.id), "entscheidung_notiz": entscheidung_notiz},
        ip_adresse=ip_adresse, user_agent=user_agent,
    )
    await record_change_history(
        db, tenant_id=tenant_id, entity_type="korrektur_antrag", entity_id=antrag.id,
        action="ACCEPT_COUNTER_PROPOSAL" if quelle == "gegenvorschlag" else "APPROVE",
        actor_user_id=actor_user.user_id, actor_role=actor_role_for(actor_user),
        reason=grund_text, before_dict={"status": alt_status, "wert": (antrag.alt_wert or {}).get("wert")},
        after_dict={"status": "freigegeben", "wert": ziel_wert, "korrigierter_eintrag_id": str(neuer_eintrag.id)},
    )
    return entschieden, neuer_eintrag

