"""
TimeStamps Backend - Vier-Augen-Service (MS 4)

Workflow fuer kritische Aktionen: anfordern -> entscheiden (nur eine zweite
Person, DB-CHECK check_vier_augen_fremd ist die harte Schranke) ->
ausfuehren (Delegation an bestehende Services; die DB-Zeile bleibt als
Nachweis). ablauf_am: Anforderungen verfallen nach 14 Tagen.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vier_augen import VierAugenFreigabe
from app.models.zeiteintrag import Zeiteintrag
from app.schemas.saetze import (
    MitarbeiterStundensatzCreate,
    QualifikationSatzCreate,
    VerrechnungssatzCreate,
    ZuschlagssatzCreate,
)
from app.schemas.vier_augen import (
    FreigabeAnfordern,
    FreigabeEntscheidung,
)
from app.services import satz_service
from app.services import auth_service
from app.services import mfa_service
from app.services.gdpr_deletion import GDPRDeletionService

FREIGABE_ABLAUF_TAGE = 14

class FreigabeNichtGefunden(Exception):
    """Freigabe-ID gehoert nicht zum Tenant / existiert nicht."""

class FreigabeBereitsEntschieden(Exception):
    """Freigabe ist nicht mehr offen (bereits entschieden)."""

class FreigabeAbgelaufen(Exception):
    """Anforderung ist abgelaufen (ablauf_am erreicht) - neu anfordern."""

class SelbstfreigabeVerboten(Exception):
    """Antragsteller darf nicht selbst freigeben (auch DB-CHECK erzwingt das)."""

class FreigabeNichtFreigegeben(Exception):
    """Ausfuehren nur nach Freigabe durch eine zweite Person."""

class AktionUnbekannt(Exception):
    """aktion ist kein bekannter Vier-Augen-Typ."""


async def anfordern(
    db: AsyncSession,
    tenant_id: UUID,
    antragsteller_id: UUID,
    data: FreigabeAnfordern,
) -> VierAugenFreigabe:
    """Neue Freigabe-Anforderung (status offen, Ablauf +14 Tage)."""
    freigabe = VierAugenFreigabe(
        tenant_id=tenant_id,
        aktion=data.aktion.value,
        ziel_referenz=data.ziel_referenz,
        payload=data.payload,
        grund=data.grund,
        angefordert_von=antragsteller_id,
        ablauf_am=datetime.now(timezone.utc) + timedelta(days=FREIGABE_ABLAUF_TAGE),
    )
    db.add(freigabe)
    await db.flush()
    return freigabe


async def auflisten(db: AsyncSession, tenant_id: UUID, nur_offen: bool) -> list:
    """Anforderungen des Mandanten, neueste zuerst; veraltete vorher abschliessen."""
    await veraltet_abschliessen(db, tenant_id)
    stmt = select(VierAugenFreigabe).where(VierAugenFreigabe.tenant_id == tenant_id)
    if nur_offen:
        stmt = stmt.where(VierAugenFreigabe.status == "offen")
    result = await db.execute(stmt.order_by(VierAugenFreigabe.angefordert_am.desc()))
    return list(result.scalars().all())


async def veraltet_abschliessen(db: AsyncSession, tenant_id: UUID) -> int:
    """Offene Anforderungen mit abgelaufenem ablauf_am -> abgelaufen."""
    result = await db.execute(
        select(VierAugenFreigabe)
        .where(
            VierAugenFreigabe.tenant_id == tenant_id,
            VierAugenFreigabe.status == "offen",
            VierAugenFreigabe.ablauf_am < datetime.now(timezone.utc),
        )
    )
    anzahl = 0
    for row in result.scalars().all():
        row.status = "abgelaufen"
        anzahl += 1
    if anzahl:
        await db.flush()
    return anzahl


async def entscheiden(
    db: AsyncSession,
    tenant_id: UUID,
    entscheidender_id: UUID,
    freigabe_id: UUID,
    data: FreigabeEntscheidung,
) -> VierAugenFreigabe:
    """Zweite Person entscheidet. SELECT ... FOR UPDATE gegen Doppel-Entscheid.
    Die DB-CHECKs (fremd + status-freigabe) sind die harte Schranke."""
    result = await db.execute(
        select(VierAugenFreigabe)
        .where(
            VierAugenFreigabe.id == freigabe_id,
            VierAugenFreigabe.tenant_id == tenant_id,
        )
        .with_for_update()
    )
    freigabe = result.scalar_one_or_none()
    if freigabe is None:
        raise FreigabeNichtGefunden(str(freigabe_id))
    if freigabe.status == "offen" and freigabe.ablauf_am < datetime.now(timezone.utc):
        freigabe.status = "abgelaufen"
        await db.flush()
        raise FreigabeAbgelaufen()
    if freigabe.status != "offen":
        raise FreigabeBereitsEntschieden()
    if entscheidender_id == freigabe.angefordert_von:
        raise SelbstfreigabeVerboten()
    if data.entscheidung == "freigegeben":
        freigabe.status = "freigegeben"
        freigabe.freigegeben_von = entscheidender_id
    else:
        freigabe.status = "abgelehnt"
        freigabe.ablehnungsgrund = data.ablehnungsgrund
    freigabe.entschieden_am = datetime.now(timezone.utc)
    await db.flush()
    return freigabe


async def ausfuehren(
    db: AsyncSession,
    tenant_id: UUID,
    ausfuehrer_id: UUID,
    freigabe_id: UUID,
) -> tuple[VierAugenFreigabe, Dict[str, object]]:
    """Freigegebene Aktion ausfuehren. Dispatch je aktion:

    - sammel_storno: Zeiteintraege stornieren (GoBD: Flags statt Loeschung)
    - satz_aenderung: rueckwirkende Satz-Versionen (satz_service, force=True)
    - dsgvo_anonymisierung: GDPRDeletionService.execute_pseudonymization
    - export_wiedereroeffnung: wird vom Export-Gate verbraucht; ausfuehrung_
      ergbnis bleibt leer bis zur Verwendung (Gutschein-Modell).
    """
    result = await db.execute(
        select(VierAugenFreigabe)
        .where(
            VierAugenFreigabe.id == freigabe_id,
            VierAugenFreigabe.tenant_id == tenant_id,
        )
        .with_for_update()
    )
    freigabe = result.scalar_one_or_none()
    if freigabe is None:
        raise FreigabeNichtGefunden(str(freigabe_id))
    if freigabe.status != "freigegeben":
        raise FreigabeNichtFreigegeben()
    if freigabe.ausfuehrung_ergbnis is not None:
        raise FreigabeNichtFreigegeben()
    if freigabe.aktion == "sammel_storno":
        ergebnis = await _storno_ausfuehren(db, tenant_id, ausfuehrer_id, freigabe.payload or {})
    elif freigabe.aktion == "satz_aenderung":
        ergebnis = await _satz_aenderung_ausfuehren(db, tenant_id, ausfuehrer_id, freigabe.payload or {})
    elif freigabe.aktion == "dsgvo_anonymisierung":
        ergebnis = await _dsgvo_ausfuehren(db, tenant_id, ausfuehrer_id, freigabe.payload or {})
    elif freigabe.aktion == "mfa_reset":
        ergebnis = await _mfa_reset_ausfuehren(db, tenant_id, freigabe.payload or {})
    else:  # export_wiedereroeffnung: verbraucht der Export-Create-Pfad
        ergebnis = {
            "hinweis": "Wird beim naechsten Export-Create fuer diesen Zeitraum verbraucht"
        }
    if freigabe.aktion != "export_wiedereroeffnung":
        freigabe.ausfuehrung_ergbnis = (
            f"ausgefuehrt am {datetime.now(timezone.utc).isoformat()} durch {ausfuehrer_id}"
        )
        await db.flush()
    return freigabe, ergebnis


async def _mfa_reset_ausfuehren(
    db: AsyncSession,
    tenant_id: UUID,
    payload: Dict[str, object],
) -> Dict[str, object]:
    """mfa_reset: TOTP + Recovery-Codes loeschen; Refresh-Tokens entwerten.

    payload: {"mitarbeiter_id": ...}. Der Admin-Reset setzt das Konto auf
    "Setup erforderlich" zurueck (Forced-Setup an der naechsten Anmeldung,
    wenn die Pflicht fuer die Rolle gilt).
    """
    roh = payload.get("mitarbeiter_id")
    if not roh:
        raise AktionUnbekannt("payload braucht mitarbeiter_id")
    ziel = await auth_service.get_tenant_scoped(db, tenant_id, UUID(str(roh)))
    if ziel is None:
        raise AktionUnbekannt("mitarbeiter_id gehoert nicht zum Tenant")
    await mfa_service.reset_ausfuehren(db, ziel.id)
    await auth_service.bump_token_version(db, ziel)
    return {"mfa_reset": True, "mitarbeiter_id": str(ziel.id)}


async def _storno_ausfuehren(
    db: AsyncSession,
    tenant_id: UUID,
    ausfuehrer_id: UUID,
    payload: Dict[str, object],
) -> Dict[str, object]:
    """Sammel-Storno: zeiteintrag_ids + storno_grund; GoBD: Flags statt Loeschung."""
    ids_raw = payload.get("zeiteintrag_ids") or []
    if not ids_raw or not payload.get("storno_grund"):
        raise AktionUnbekannt("payload braucht zeiteintrag_ids und storno_grund")
    ids = [UUID(str(i)) for i in ids_raw]
    storno_grund = str(payload["storno_grund"])
    now = datetime.now(timezone.utc)
    rows = list(
        (
            await db.execute(
                select(Zeiteintrag)
                .where(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.id.in_(ids),
                    Zeiteintrag.is_storniert.is_(False),
                )
                .with_for_update()
            )
        ).scalars().all()
    )
    gestornot = 0
    for row in rows:
        row.is_storniert = True
        row.storniert_am = now
        row.storniert_von = ausfuehrer_id
        row.storno_grund = storno_grund
        gestornot += 1
    return {"gestornot": gestornot, "nicht_gefunden": len(ids) - gestornot}


async def _satz_aenderung_ausfuehren(
    db: AsyncSession,
    tenant_id: UUID,
    ausfuehrer_id: UUID,
    payload: Dict[str, object],
) -> Dict[str, object]:
    """Rueckwirkende Satz-Versionen: payload enthaelt satz_typ + Create-Felder."""
    satz_typ = payload.get("satz_typ")
    felder = payload.get("felder")
    if not satz_typ or not isinstance(felder, dict):
        raise AktionUnbekannt("payload braucht satz_typ und felder")
    benutzer_id: Optional[UUID] = ausfuehrer_id
    if satz_typ == "mitarbeiter_stundensatz":
        satz = await satz_service.mitarbeiter_stundensatz_anlegen(
            db, tenant_id, benutzer_id,
            MitarbeiterStundensatzCreate(**felder), force=True,
        )
    elif satz_typ == "qualifikation_satz":
        satz = await satz_service.qualifikation_satz_anlegen(
            db, tenant_id, benutzer_id,
            QualifikationSatzCreate(**felder), force=True,
        )
    elif satz_typ == "verrechnungssatz":
        satz = await satz_service.verrechnungssatz_anlegen(
            db, tenant_id, benutzer_id,
            VerrechnungssatzCreate(**felder), force=True,
        )
    elif satz_typ == "zuschlagssatz":
        satz = await satz_service.zuschlagssatz_anlegen(
            db, tenant_id, benutzer_id,
            ZuschlagssatzCreate(**felder), force=True,
        )
    else:
        raise AktionUnbekannt(f"unbekannter satz_typ: {satz_typ}")
    return {"satz_typ": satz_typ, "satz_id": str(satz.id)}


async def _dsgvo_ausfuehren(
    db: AsyncSession,
    tenant_id: UUID,
    ausfuehrer_id: UUID,
    payload: Dict[str, object],
) -> Dict[str, object]:
    """DSGVO-Pseudonymisierung: payload braucht mitarbeiter_id."""
    mitarbeiter_id = payload.get("mitarbeiter_id")
    if not mitarbeiter_id:
        raise AktionUnbekannt("payload braucht mitarbeiter_id")
    erg = await GDPRDeletionService(db).execute_pseudonymization(
        user_id=UUID(str(mitarbeiter_id)), tenant_id=tenant_id
    )
    return dict(erg)


def _iso_dt(wert) -> Optional[datetime]:
    """ISO-String (JSONB) -> datetime; None wenn nicht parsebar."""
    if wert is None:
        return None
    try:
        return datetime.fromisoformat(str(wert).replace("Z", "+00:00"))
    except ValueError:
        return None


async def verbrauchen_export_freigabe(
    db: AsyncSession,
    tenant_id: UUID,
    export_typ: str,
    zeitraum_von: datetime,
    zeitraum_bis: datetime,
    export_job_id: Optional[UUID] = None,
) -> Optional[VierAugenFreigabe]:
    """Gutschein-Modell: freigegebene, unbenutzte Wiedereroeffnung verbrauchen.

    Sucht eine Freigabe (aktion=export_wiedereroeffnung, status=freigegeben,
    ausfuehrung_ergbnis IS NULL) deren ziel_referenz den export_typ und einen
    ueberlappenden Zeitraum nennt; Verbrauch = ausfuehrung_ergbnis setzen.
    """
    ziel = {
        "export_typ": export_typ,
        "zeitraum_von": zeitraum_von.isoformat(),
        "zeitraum_bis": zeitraum_bis.isoformat(),
    }
    rows = (
        await db.scalars(
            select(VierAugenFreigabe)
            .where(
                VierAugenFreigabe.tenant_id == tenant_id,
                VierAugenFreigabe.aktion == "export_wiedereroeffnung",
                VierAugenFreigabe.status == "freigegeben",
                VierAugenFreigabe.ausfuehrung_ergbnis.is_(None),
            )
            .with_for_update()
        )
    ).all()
    for freigabe in rows:
        ziel_alt = freigabe.ziel_referenz or {}
        if ziel_alt.get("export_typ") != export_typ:
            continue
        alt_von = _iso_dt(ziel_alt.get("zeitraum_von"))
        alt_bis = _iso_dt(ziel_alt.get("zeitraum_bis"))
        if alt_von is None or alt_bis is None:
            continue
        ueberlappt = alt_von <= zeitraum_bis and alt_bis >= zeitraum_von
        if not ueberlappt:
            continue
        job_ref = (
            f"ExportJob {export_job_id}" if export_job_id
            else "Export-Job wird im Anschluss angelegt"
        )
        freigabe.ausfuehrung_ergbnis = (
            f"verbraucht durch {job_ref} "
            f"({export_typ} {zeitraum_von.date()} - {zeitraum_bis.date()})"
        )
        await db.flush()
        return freigabe
    return None
