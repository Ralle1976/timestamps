"""Per-Session Isolierte Demo-Sandbox (§ 10.4).

Erzeugt fuer jeden Besucher im DEMO_MODE=true in < 300 ms eine eigene
geklonte Mustermann-Sandbox (eigene tenant_id + signiertes HttpOnly-Cookie +
60-Minuten-TTL + automatische Bereinigung), sodass sich Demo-Nutzer nie
gegenseitig Daten ueberschreiben oder fremde Test-Eingaben sehen.
"""
from __future__ import annotations

import hashlib
import hmac
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from uuid import UUID, uuid4

from fastapi import Request, Response
from sqlalchemy import delete, func, inspect as sa_inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.config import settings
from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.arbeitstag import Arbeitstag
from app.models.audit_change_history import RuleRiskAcknowledgementModel, TarifRateSliceModel
from app.models.audit_log import AuditLog
from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragLeistung
from app.models.auftrag_standort import AuftragStandort
from app.models.aussendienst import AussendienstBuchung
from app.models.einsatz import Einsatz
from app.models.gps_consent import GPSConsent
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.maschine import Maschine
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.models.regiebericht import Regiebericht
from app.models.saetze import MitarbeiterStundensatz
from app.models.schichtplan import (
    SchichtDefinition,
    SchichtGruppe,
    SchichtZuordnung,
    SchichtZyklus,
)
from app.models.tenant import Tenant, TenantSettings
from app.models.urlaubskonto import Urlaubskonto
from app.models.vier_augen import VierAugenFreigabe
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag
from app.models.wave3a import AuftragAkteEintrag, AuftragDokument, MonatsRetroDelta
from app.models.wave5 import (
    ApiToken,
    KontoBewegung,
    MerkmalDefinition,
    MerkmalWert,
    MitarbeiterHistorie,
)
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.audit_repo import AuditRepo
from app.services.bauakte_service import bauakte_root

logger = structlog.get_logger()

DEMO_TEMPLATE_SLUG = "mustermann-bau"
SANDBOX_COOKIE_NAME = "timestamps_demo_sandbox"
SANDBOX_TTL_SECONDS = 3600
MAX_ACTIVE_SANDBOXES = 50
SANDBOX_PRIVACY_NOTICE = (
    "Ihre private Test-Sandbox zur Visualisierung — bitte keine echten "
    "personenbezogenen Daten eingeben; automatische Löschung nach 60 Min."
)


class DemoSandboxCapacityError(Exception):
    """Zu viele aktive Sandboxes (Missbrauchsschutz)."""


class DemoTemplateMissingError(Exception):
    """Master-Demo-Template (mustermann-bau) fehlt."""


def _sandbox_hmac_secret() -> bytes:
    return hashlib.sha256(
        f"demo-sandbox:{settings.JWT_SECRET}".encode("utf-8")
    ).digest()


def sign_sandbox_cookie(tenant_id: UUID, expires_at: datetime) -> str:
    exp_ts = int(expires_at.timestamp())
    payload = f"{tenant_id}.{exp_ts}"
    sig = hmac.new(
        _sandbox_hmac_secret(), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"{payload}.{sig}"


def verify_sandbox_cookie(raw_cookie: Optional[str]) -> Optional[Tuple[UUID, datetime]]:
    if not raw_cookie or raw_cookie.count(".") != 2:
        return None
    tid_str, exp_str, sig = raw_cookie.split(".", 2)
    try:
        tid = UUID(tid_str)
        exp_ts = int(exp_str)
    except (ValueError, TypeError):
        return None
    expected = hmac.new(
        _sandbox_hmac_secret(), f"{tid}.{exp_ts}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    exp_dt = datetime.fromtimestamp(exp_ts, tz=timezone.utc)
    if exp_dt <= datetime.now(timezone.utc):
        return None
    return tid, exp_dt


def attach_sandbox_cookie(
    response: Response, request: Request, tenant_id: UUID, expires_at: datetime
) -> None:
    forwarded_proto = (request.headers.get("x-forwarded-proto") or "").lower()
    is_https = request.url.scheme == "https" or forwarded_proto == "https"
    response.set_cookie(
        key=SANDBOX_COOKIE_NAME,
        value=sign_sandbox_cookie(tenant_id, expires_at),
        max_age=SANDBOX_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )


def clear_sandbox_cookie(response: Response) -> None:
    response.delete_cookie(key=SANDBOX_COOKIE_NAME, path="/")


def _dialect_name(db: AsyncSession) -> str:
    bind = getattr(db, "bind", None)
    if bind is None and hasattr(db, "get_bind"):
        try:
            bind = db.get_bind()
        except Exception:
            bind = None
    return str(getattr(getattr(bind, "dialect", None), "name", "") or "")


async def apply_demo_tenant_rls(db: AsyncSession, tenant_id: UUID) -> None:
    """Bindet PostgreSQL-Session-Variable app.current_tenant_id fuer Sandbox-Isolation."""
    if _dialect_name(db) == "postgresql":
        await db.execute(
            select(func.set_config("app.current_tenant_id", str(tenant_id), True))
        )


def _clone_attrs(obj: Any, overrides: Dict[str, Any]) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    for attr in sa_inspect(type(obj)).mapper.column_attrs:
        col = attr.columns[0]
        if getattr(col, "computed", None) is not None:
            continue
        key = attr.key
        data[key] = overrides[key] if key in overrides else getattr(obj, key)
    return data


async def delete_sandbox_tenant(db: AsyncSession, tenant_id: UUID) -> None:
    """Entfernt einen isolierten Sandbox-Mandanten sauber (nur in DEMO_MODE != production)."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise RuntimeError("delete_sandbox_tenant ist ausserhalb von DEMO_MODE gesperrt")

    # Nie versehentlich das Master-Template loeschen
    tenant_row = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalar_one_or_none()
    if tenant_row is None or not tenant_row.is_demo_sandbox:
        return

    await db.execute(delete(AuditLog).where(AuditLog.tenant_id == tenant_id))
    await db.execute(delete(VierAugenFreigabe).where(VierAugenFreigabe.tenant_id == tenant_id))
    await db.execute(
        delete(RuleRiskAcknowledgementModel).where(
            RuleRiskAcknowledgementModel.tenant_id == tenant_id
        )
    )
    await db.execute(delete(GPSConsent).where(GPSConsent.tenant_id == tenant_id))
    await db.execute(delete(KorrekturAntrag).where(KorrekturAntrag.tenant_id == tenant_id))
    await db.execute(delete(NachbearbeitungAntrag).where(NachbearbeitungAntrag.tenant_id == tenant_id))
    await db.execute(delete(AussendienstBuchung).where(AussendienstBuchung.tenant_id == tenant_id))
    await db.execute(delete(Regiebericht).where(Regiebericht.tenant_id == tenant_id))
    await db.execute(delete(Zeitbuchung).where(Zeitbuchung.tenant_id == tenant_id))
    await db.execute(delete(Zeiteintrag).where(Zeiteintrag.tenant_id == tenant_id))
    await db.execute(delete(AuftragStandort).where(AuftragStandort.tenant_id == tenant_id))
    await db.execute(delete(SchichtZuordnung).where(SchichtZuordnung.tenant_id == tenant_id))
    await db.execute(delete(SchichtGruppe).where(SchichtGruppe.tenant_id == tenant_id))
    await db.execute(delete(SchichtZyklus).where(SchichtZyklus.tenant_id == tenant_id))
    await db.execute(delete(SchichtDefinition).where(SchichtDefinition.tenant_id == tenant_id))
    await db.execute(delete(ApiToken).where(ApiToken.tenant_id == tenant_id))
    await db.execute(delete(MerkmalWert).where(MerkmalWert.tenant_id == tenant_id))
    await db.execute(delete(MerkmalDefinition).where(MerkmalDefinition.tenant_id == tenant_id))
    await db.execute(delete(KontoBewegung).where(KontoBewegung.tenant_id == tenant_id))
    await db.execute(delete(MitarbeiterHistorie).where(MitarbeiterHistorie.tenant_id == tenant_id))

    dialect_name = _dialect_name(db)
    has_audit_hist = (
        await db.execute(
            text("SELECT 1 FROM audit_change_history WHERE tenant_id = :tid LIMIT 1"),
            {"tid": tenant_id},
        )
    ).scalar()
    if has_audit_hist:
        if dialect_name == "postgresql":
            await db.execute(
                text("ALTER TABLE audit_change_history DISABLE TRIGGER audit_change_history_append_only_trg")
            )
        try:
            from app.models.audit_change_history import AuditChangeHistory

            await db.execute(
                delete(AuditChangeHistory).where(AuditChangeHistory.tenant_id == tenant_id)
            )
        finally:
            if dialect_name == "postgresql":
                await db.execute(
                    text("ALTER TABLE audit_change_history ENABLE TRIGGER audit_change_history_append_only_trg")
                )

    await db.execute(delete(Tenant).where(Tenant.id == tenant_id))
    await db.flush()

    for base_dir in (
        Path(settings.EXPORT_DIR) / str(tenant_id),
        bauakte_root() / str(tenant_id),
    ):
        shutil.rmtree(base_dir, ignore_errors=True)


async def cleanup_expired_sandboxes(db: AsyncSession, *, limit: int = 10) -> int:
    """Bereinigt abgelaufene Demo-Sandboxes sperrfrei (Advisory-Lock + SKIP LOCKED)."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        return 0
    dialect_name = _dialect_name(db)
    if dialect_name == "postgresql":
        got_lock = (
            await db.execute(text("SELECT pg_try_advisory_xact_lock(72839104)"))
        ).scalar()
        if not got_lock:
            return 0
    now = datetime.now(timezone.utc)
    stmt = (
        select(Tenant.id)
        .where(
            Tenant.is_demo_sandbox.is_(True),
            Tenant.sandbox_expires_at.isnot(None),
            Tenant.sandbox_expires_at < now,
        )
        .order_by(Tenant.sandbox_expires_at.asc())
        .limit(limit)
    )
    if dialect_name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)
    expired_ids = list((await db.execute(stmt)).scalars().all())
    for tid in expired_ids:
        await delete_sandbox_tenant(db, tid)
    return len(expired_ids)


async def resolve_active_sandbox(
    db: AsyncSession, request: Request
) -> Optional[Tenant]:
    if not settings.DEMO_MODE:
        return None
    verified = verify_sandbox_cookie(request.cookies.get(SANDBOX_COOKIE_NAME))
    if verified is None:
        return None
    tid, _ = verified
    now = datetime.now(timezone.utc)
    tenant = (
        await db.execute(
            select(Tenant).where(
                Tenant.id == tid,
                Tenant.is_demo_sandbox.is_(True),
                Tenant.is_active.is_(True),
                Tenant.sandbox_expires_at > now,
            )
        )
    ).scalar_one_or_none()
    return tenant


async def clone_sandbox_from_template(
    db: AsyncSession, template_slug: str = DEMO_TEMPLATE_SLUG
) -> Tuple[Tenant, float]:
    """Klont die Mustermann-Template-Firma inkl. vorgehashter Passwoerter in < 300 ms."""
    t0 = time.perf_counter()
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise RuntimeError("clone_sandbox_from_template ist nur im DEMO_MODE erlaubt")

    await cleanup_expired_sandboxes(db, limit=1)

    now = datetime.now(timezone.utc)
    active_count = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Tenant)
                .where(
                    Tenant.is_demo_sandbox.is_(True),
                    Tenant.sandbox_expires_at > now,
                )
            )
        ).scalar()
        or 0
    )
    if active_count >= MAX_ACTIVE_SANDBOXES:
        raise DemoSandboxCapacityError(
            "Derzeit sind zu viele Demo-Sandboxes aktiv — bitte in einigen Minuten erneut versuchen."
        )

    tpl = (
        await db.execute(select(Tenant).where(Tenant.slug == template_slug))
    ).scalar_one_or_none()
    if tpl is None:
        raise DemoTemplateMissingError("Demo-Vorlage ist noch nicht initialisiert.")

    new_tid = uuid4()
    expires_at = now + timedelta(seconds=SANDBOX_TTL_SECONDS)
    sandbox = Tenant(
        id=new_tid,
        name=f"{tpl.name} (Sandbox)",
        slug=f"sandbox-{uuid4().hex[:12]}",
        is_active=True,
        max_users=tpl.max_users,
        subscription_tier=tpl.subscription_tier,
        is_demo_sandbox=True,
        sandbox_expires_at=expires_at,
    )
    db.add(sandbox)
    await db.flush()
    await apply_demo_tenant_rls(db, new_tid)

    id_map: Dict[UUID, UUID] = {tpl.id: new_tid}

    async def _load_all(model) -> List[Any]:
        rows = (
            await db.execute(select(model).where(model.tenant_id == tpl.id))
        ).scalars().all()
        return list(rows)

    def _clone_rows(rows: Iterable[Any], model, fk_cols: Tuple[str, ...] = ()) -> List[Any]:
        cloned: List[Any] = []
        for row in rows:
            new_id = uuid4()
            id_map[row.id] = new_id
            overrides: Dict[str, Any] = {"id": new_id, "tenant_id": new_tid}
            for col in fk_cols:
                if hasattr(row, col):
                    val = getattr(row, col)
                    overrides[col] = id_map.get(val, val) if val is not None else None
            cloned.append(model(**_clone_attrs(row, overrides)))
        return cloned

    # 1. Einstellungen & Kalender
    ts_rows = await _load_all(TenantSettings)
    ts_cloned: List[TenantSettings] = []
    for row in ts_rows:
        nts = uuid4()
        id_map[row.id] = nts
        ts_cloned.append(
            TenantSettings(
                **_clone_attrs(
                    row,
                    {
                        "id": nts,
                        "tenant_id": new_tid,
                        "branche_preset": row.branche_preset or "bau_handwerk",
                        "preset_gewaehlt_am": row.preset_gewaehlt_am or now,
                    },
                )
            )
        )
    db.add_all(ts_cloned)

    for m in (Arbeitszeitkalender, Feiertag, Betriebsferien):
        rows = await _load_all(m)
        db.add_all(_clone_rows(rows, m))

    # 2. Basis-Stammdaten (Kolonne vor Mitarbeiter ohne FK auf kolonnenfuehrer)
    kolonnen_tpl = await _load_all(Kolonne)
    kolonnen_cloned: List[Kolonne] = []
    for k in kolonnen_tpl:
        nk = uuid4()
        id_map[k.id] = nk
        kolonnen_cloned.append(
            Kolonne(**_clone_attrs(k, {"id": nk, "tenant_id": new_tid, "kolonnenfuehrer_id": None}))
        )
    db.add_all(kolonnen_cloned)

    for m in (Qualifikation, Abwesenheitsart, Maschine, Zeitmodell):
        rows = await _load_all(m)
        db.add_all(_clone_rows(rows, m))
    await db.flush()

    # 3. Mitarbeiter (vorgehashte Passwoerter direkt uebernehmen -> 0 ms bcrypt!)
    # Global unique constraint mitarbeiter_email_key (UNIQUE email) requires per-sandbox scoping.
    mitarbeiter_tpl = await _load_all(Mitarbeiter)
    sandbox_tag = new_tid.hex[:10]
    mitarbeiter_cloned: List[Mitarbeiter] = []
    for m in mitarbeiter_tpl:
        nm = uuid4()
        id_map[m.id] = nm
        raw_email = m.email or f"user-{nm.hex[:6]}@demo.local"
        if "@" in raw_email:
            local, domain = raw_email.split("@", 1)
            scoped_email = f"{local}+{sandbox_tag}@{domain}"
        else:
            scoped_email = f"{raw_email}+{sandbox_tag}"
        mitarbeiter_cloned.append(
            Mitarbeiter(
                **_clone_attrs(
                    m,
                    {
                        "id": nm,
                        "tenant_id": new_tid,
                        "email": scoped_email,
                        "auth_user_id": uuid4() if m.auth_user_id is not None else None,
                        "kolonne_id": id_map.get(m.kolonne_id) if m.kolonne_id else None,
                        "qualifikation_id": id_map.get(m.qualifikation_id)
                        if m.qualifikation_id
                        else None,
                    },
                )
            )
        )
    db.add_all(mitarbeiter_cloned)
    await db.flush()

    for old_k, new_k in zip(kolonnen_tpl, kolonnen_cloned):
        if old_k.kolonnenfuehrer_id is not None:
            new_k.kolonnenfuehrer_id = id_map.get(old_k.kolonnenfuehrer_id)

    db.add_all(
        _clone_rows(
            await _load_all(KolonneMitglied),
            KolonneMitglied,
            ("kolonne_id", "user_id"),
        )
    )
    db.add_all(_clone_rows(await _load_all(SchichtDefinition), SchichtDefinition))
    db.add_all(_clone_rows(await _load_all(SchichtZyklus), SchichtZyklus))
    await db.flush()
    db.add_all(
        _clone_rows(await _load_all(SchichtGruppe), SchichtGruppe, ("zyklus_id", "kolonne_id"))
    )
    db.add_all(
        _clone_rows(
            await _load_all(SchichtZuordnung),
            SchichtZuordnung,
            ("user_id", "schicht_definition_id", "tausch_partner", "created_by"),
        )
    )

    # 4. Auftraege, Standorte, Leistungen, Saetze, Zeitmodelle, Konten
    auftraege_tpl = await _load_all(Auftrag)
    db.add_all(_clone_rows(auftraege_tpl, Auftrag, ("kolonne_id",)))
    await db.flush()

    db.add_all(_clone_rows(await _load_all(AuftragStandort), AuftragStandort, ("auftrag_id",)))
    await db.flush()

    db.add_all(_clone_rows(await _load_all(AuftragLeistung), AuftragLeistung, ("auftrag_id",)))
    db.add_all(_clone_rows(await _load_all(QualifikationSatz), QualifikationSatz, ("qualifikation_id",)))
    db.add_all(_clone_rows(await _load_all(MitarbeiterStundensatz), MitarbeiterStundensatz, ("mitarbeiter_id",)))
    db.add_all(_clone_rows(await _load_all(TarifRateSliceModel), TarifRateSliceModel, ("entity_id", "created_by")))
    db.add_all(
        _clone_rows(
            await _load_all(MitarbeiterZeitmodell),
            MitarbeiterZeitmodell,
            ("mitarbeiter_id", "zeitmodell_id"),
        )
    )
    db.add_all(_clone_rows(await _load_all(Arbeitszeitkonto), Arbeitszeitkonto, ("user_id", "mitarbeiter_id")))
    db.add_all(
        _clone_rows(
            await _load_all(Urlaubskonto),
            Urlaubskonto,
            ("user_id", "mitarbeiter_id", "vertreter_id"),
        )
    )
    db.add_all(_clone_rows(await _load_all(Arbeitstag), Arbeitstag, ("user_id", "mitarbeiter_id")))
    await db.flush()

    # 5. Stempel, Zeitbuchungen, Antraege, Korrekturen, Konflikte, Monatsabschluesse
    # Historische Stempelzeitpunkte aus der Vorlage beim Klonen unverfaelscht uebernehmen.
    dialect_name = _dialect_name(db)
    if dialect_name == "postgresql":
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    ze_tpl = await _load_all(Zeiteintrag)
    ze_cloned: List[Zeiteintrag] = []
    for z in ze_tpl:
        nz = uuid4()
        id_map[z.id] = nz
        ze_cloned.append(
            Zeiteintrag(
                **_clone_attrs(
                    z,
                    {
                        "id": nz,
                        "tenant_id": new_tid,
                        "user_id": id_map.get(z.user_id, z.user_id),
                        "auftrag_id": id_map.get(z.auftrag_id) if z.auftrag_id else None,
                        "kolonne_id": id_map.get(z.kolonne_id) if z.kolonne_id else None,
                        "matched_standort_id": id_map.get(z.matched_standort_id)
                        if getattr(z, "matched_standort_id", None)
                        else None,
                        "erstellt_von_user_id": id_map.get(z.erstellt_von_user_id)
                        if z.erstellt_von_user_id
                        else None,
                        "korrektur_von_id": None,
                        "geklont_von_zeiteintrag_id": None,
                    },
                )
            )
        )
    db.add_all(ze_cloned)
    await db.flush()
    if dialect_name == "postgresql":
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))

    db.add_all(
        _clone_rows(
            await _load_all(Zeitbuchung),
            Zeitbuchung,
            (
                "user_id",
                "auftrag_id",
                "auftrag_leistung_id",
                "kolonne_id",
                "zeiteintrag_id",
                "start_matched_standort_id",
                "end_matched_standort_id",
            ),
        )
    )
    await db.flush()
    db.add_all(
        _clone_rows(
            await _load_all(AussendienstBuchung),
            AussendienstBuchung,
            ("zeitbuchung_id", "auftrag_id"),
        )
    )
    db.add_all(
        _clone_rows(
            await _load_all(Regiebericht),
            Regiebericht,
            ("auftrag_id", "zeitbuchung_id", "erstellt_von_user_id"),
        )
    )
    db.add_all(
        _clone_rows(
            await _load_all(GPSConsent),
            GPSConsent,
            ("user_id", "zeiteintrag_id"),
        )
    )
    db.add_all(_clone_rows(await _load_all(Antrag), Antrag, ("user_id", "approved_by", "genehmigt_von")))
    db.add_all(
        _clone_rows(
            await _load_all(KorrekturAntrag),
            KorrekturAntrag,
            ("user_id", "zeiteintrag_id", "entschieden_von"),
        )
    )

    va_tpl = await _load_all(VierAugenFreigabe)
    va_cloned: List[VierAugenFreigabe] = []
    for va in va_tpl:
        nva = uuid4()
        id_map[va.id] = nva
        ref = dict(va.ziel_referenz or {})
        if "mitarbeiter_id" in ref:
            try:
                old_mid = UUID(str(ref["mitarbeiter_id"]))
                if old_mid in id_map:
                    ref["mitarbeiter_id"] = str(id_map[old_mid])
            except (ValueError, TypeError):
                pass
        va_cloned.append(
            VierAugenFreigabe(
                **_clone_attrs(
                    va,
                    {
                        "id": nva,
                        "tenant_id": new_tid,
                        "angefordert_von": id_map.get(va.angefordert_von, va.angefordert_von),
                        "freigegeben_von": id_map.get(va.freigegeben_von)
                        if va.freigegeben_von
                        else None,
                        "ziel_referenz": ref,
                    },
                )
            )
        )
    db.add_all(va_cloned)

    db.add_all(
        _clone_rows(
            await _load_all(AutoPauseKonflikt),
            AutoPauseKonflikt,
            ("user_id", "auftrag_id", "resolved_by"),
        )
    )
    db.add_all(
        _clone_rows(
            await _load_all(NachbearbeitungAntrag),
            NachbearbeitungAntrag,
            ("user_id", "zeiteintrag_id", "decided_by"),
        )
    )
    db.add_all(
        _clone_rows(
            await _load_all(Monatsabschluss),
            Monatsabschluss,
            ("user_id", "geprueft_von", "festgeschrieben_von"),
        )
    )
    db.add_all(
        _clone_rows(await _load_all(MonatsRetroDelta), MonatsRetroDelta, ("user_id", "erstellt_von"))
    )
    db.add_all(
        _clone_rows(await _load_all(Einsatz), Einsatz, ("mitarbeiter_id", "auftrag_id", "kolonne_id", "maschine_id"))
    )

    # 5b. Wave 5: Merkmale, Mitarbeiter-Historie & Konto-Bewegungen (+/-)
    m_defs_tpl = await _load_all(MerkmalDefinition)
    db.add_all(_clone_rows(m_defs_tpl, MerkmalDefinition))
    await db.flush()
    db.add_all(
        _clone_rows(
            await _load_all(MerkmalWert),
            MerkmalWert,
            ("definition_id", "entitaet_id"),
        )
    )
    db.add_all(
        _clone_rows(
            await _load_all(MitarbeiterHistorie),
            MitarbeiterHistorie,
            ("mitarbeiter_id", "actor_user_id"),
        )
    )
    db.add_all(
        _clone_rows(
            await _load_all(KontoBewegung),
            KontoBewegung,
            ("user_id", "storniert_bewegung_id", "actor_user_id"),
        )
    )
    await db.flush()

    # 6. Auftrags-Bauakte + Dateien
    db.add_all(
        _clone_rows(
            await _load_all(AuftragAkteEintrag),
            AuftragAkteEintrag,
            ("auftrag_id", "author_user_id"),
        )
    )
    doks_tpl = await _load_all(AuftragDokument)
    b_root = bauakte_root()
    doks_cloned: List[AuftragDokument] = []
    for d in doks_tpl:
        nd = uuid4()
        id_map[d.id] = nd
        new_aid = id_map.get(d.auftrag_id, d.auftrag_id)
        dest_dir = b_root / str(new_tid) / str(new_aid)
        dest_dir.mkdir(parents=True, exist_ok=True)

        def _copy_key(old_key: Optional[str]) -> Optional[str]:
            if not old_key:
                return None
            src = b_root / old_key
            fname = Path(old_key).name
            new_key = f"{new_tid}/{new_aid}/{fname}"
            dst = b_root / new_key
            if src.is_file():
                shutil.copy2(src, dst)
            return new_key

        doks_cloned.append(
            AuftragDokument(
                **_clone_attrs(
                    d,
                    {
                        "id": nd,
                        "tenant_id": new_tid,
                        "auftrag_id": new_aid,
                        "uploaded_by": id_map.get(d.uploaded_by, d.uploaded_by),
                        "storniert_von": id_map.get(d.storniert_von, d.storniert_von),
                        "raw_storage_key": _copy_key(d.raw_storage_key),
                        "preview_storage_key": _copy_key(d.preview_storage_key),
                    },
                )
            )
        )
    db.add_all(doks_cloned)

    actor_id = id_map.get(mitarbeiter_tpl[0].id) if mitarbeiter_tpl else None
    await AuditRepo(db).log(
        tenant_id=new_tid,
        user_id=actor_id,
        aktion="demo_sandbox_created",
        entitaet_typ="tenant",
        entitaet_id=new_tid,
        neuer_wert={"template": template_slug, "expires_at": expires_at.isoformat()},
    )
    await db.flush()

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    logger.info(
        "demo_sandbox_cloned",
        sandbox_id=str(new_tid),
        duration_ms=elapsed_ms,
    )
    return sandbox, elapsed_ms
