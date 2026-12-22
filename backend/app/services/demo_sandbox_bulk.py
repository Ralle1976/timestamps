"""Fast Bulk-SQL cloning & cleanup helpers for Demo Sandbox Tenants.

Clones an entire template tenant (including Planer 2.0 resources/series/
assignments, shift definitions/cycles/groups/assignments, Bauakte documents,
and 2-year time tracking histories) in a single PostgreSQL transaction using
deterministic MD5-based UUID remapping instead of row-by-row ORM inserts.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy import Table, text
from sqlalchemy.ext.asyncio import AsyncSession

import app.models as _all_models  # noqa: F401 - ensures Base.metadata is populated
from app.core.config import settings
from app.db.tables import fehlende_tabellen
from app.models.tenant import Tenant


def remap_uuid_py(old_id: UUID, new_tid: UUID) -> UUID:
    """Deterministically map a template UUID into the target sandbox tenant.

    Matches PostgreSQL ``CAST(md5(CAST(:new_tid_text AS text) || ':' || CAST(id AS text)) AS uuid)``
    bit-for-bit.
    """
    digest = hashlib.md5(f"{new_tid}:{old_id}".encode("utf-8")).hexdigest()
    return UUID(digest)


def _quote_col(col_name: str) -> str:
    return f'"{col_name}"' if not col_name.isascii() else col_name


def _remap_uuid_sql(expr_sql: str, *, nullable: bool = True) -> str:
    cast_expr = f"CAST(md5(CAST(:new_tid_text AS text) || ':' || CAST({expr_sql} AS text)) AS uuid)"
    if not nullable:
        return cast_expr
    return f"CASE WHEN {expr_sql} IS NULL THEN NULL ELSE {cast_expr} END"


@dataclass(frozen=True)
class _CloneSpec:
    table_name: str
    overrides: Dict[str, str]
    extra_fk_cols: Tuple[str, ...] = ()
    self_fk_cols: Tuple[str, ...] = ()
    where_extra: Optional[str] = None
    via_parent_join: Optional[Tuple[str, str, str]] = None


_SANDBOX_EMAIL_EXPR = (
    "CASE WHEN position('@' IN email) > 0 "
    "THEN substr(email, 1, position('@' IN email) - 1) || '+sb-' || "
    "substr(CAST(:new_tid_text AS text), 1, 8) || substr(email, position('@' IN email)) "
    "ELSE email || '+sb-' || substr(CAST(:new_tid_text AS text), 1, 8) END"
)
_SANDBOX_BADGE_EXPR = (
    "CASE WHEN badge_hash IS NULL THEN NULL "
    "ELSE md5(CAST(:new_tid_text AS text) || ':' || badge_hash) END"
)
_SANDBOX_DOC_RAW_KEY_EXPR = (
    "CASE WHEN position(CAST(:tpl_id_text AS text) IN raw_storage_key) > 0 "
    "THEN replace(raw_storage_key, CAST(:tpl_id_text AS text), CAST(:new_tid_text AS text)) "
    "ELSE 'sandbox/' || CAST(:new_tid_text AS text) || '/' || raw_storage_key END"
)
_SANDBOX_DOC_PREV_KEY_EXPR = (
    "CASE WHEN preview_storage_key IS NULL THEN NULL "
    "WHEN position(CAST(:tpl_id_text AS text) IN preview_storage_key) > 0 "
    "THEN replace(preview_storage_key, CAST(:tpl_id_text AS text), CAST(:new_tid_text AS text)) "
    "ELSE 'sandbox/' || CAST(:new_tid_text AS text) || '/' || preview_storage_key END"
)

_CLONE_SPECS: Tuple[_CloneSpec, ...] = (
    _CloneSpec(
        "tenant_settings",
        overrides={
            "smtp_password_enc": "NULL",
            "datev_client_secret_enc": "NULL",
            "monitor_pin_hash": "NULL",
        },
    ),
    _CloneSpec("arbeitszeitkalender", {}),
    _CloneSpec("feiertag", {}),
    _CloneSpec("betriebsferien", {}),
    _CloneSpec("abwesenheitsarten", {}),
    _CloneSpec("qualifikationen", {}),
    _CloneSpec("zeitmodelle", {}),
    _CloneSpec("plan_qualifikationen", {}),
    _CloneSpec("maschinen", {}),
    _CloneSpec("schicht_definitionen", {}),
    _CloneSpec("schicht_zyklen", {}),
    _CloneSpec("merkmal_definitionen", {}),
    _CloneSpec("lohnart_mappings", {}),
    _CloneSpec("export_templates", {}),
    # Circular FK kolonnen <-> mitarbeiter: insert kolonnen with NULL leader first
    _CloneSpec("kolonnen", overrides={"kolonnenführer_id": "NULL"}),
    _CloneSpec("mitarbeiter", overrides={"auth_user_id": "NULL", "email": _SANDBOX_EMAIL_EXPR}),
    _CloneSpec("kolonne_mitglied", {}),
    _CloneSpec("auftraege", {}),
    _CloneSpec("mitarbeiter_zeitmodelle", {}),
    _CloneSpec("mitarbeiter_stundensaetze", {}),
    _CloneSpec("mitarbeiter_historie", {}),
    _CloneSpec("mitarbeiter_zertifikate", {}),
    _CloneSpec("qualifikation_saetze", {}),
    _CloneSpec("zuschlagssaetze", {}),
    _CloneSpec("tarif_rate_slices", {}, extra_fk_cols=("entity_id",)),
    _CloneSpec("bmf_pauschalen_version", {}),
    _CloneSpec("bmf_aktualitaet_bestaetigung", {}),
    _CloneSpec("jugendschutz_profil", {}),
    _CloneSpec("jugendschutz_restriktion", {}),
    _CloneSpec("jugendschutz_verstoss", {}),
    _CloneSpec("mutterschutz_profil", {}),
    _CloneSpec("beschaeftigungsverbot", {}),
    _CloneSpec("gefaehrdungsbeurteilung", {}),
    _CloneSpec("stillzeit", {}),
    _CloneSpec("kiosk_zugang", overrides={"badge_hash": _SANDBOX_BADGE_EXPR}),
    _CloneSpec("ressourcen", {}),
    _CloneSpec("schicht_gruppen", {}),
    _CloneSpec("schicht_zuordnungen", {}, extra_fk_cols=("created_by", "storniert_von")),
    _CloneSpec("plan_einstellungen", {}),
    _CloneSpec("planungs_ansichten", {}),
    _CloneSpec("hinweis_quittung", {}, extra_fk_cols=("entitaet_id",)),
    _CloneSpec("policy_risk_acknowledgements", {}, extra_fk_cols=("rule_model_id",)),
    _CloneSpec("auftrag_standort", {}),
    _CloneSpec("auftrag_leistungen", {}),
    _CloneSpec("verrechnungssaetze", {}),
    _CloneSpec("ressource_qualifikationen", {}),
    _CloneSpec("ressource_sperrzeiten", {}),
    _CloneSpec("ressource_stundensaetze", {}),
    _CloneSpec("plan_serien", overrides={"ressourcen_ids": "CAST('[]' AS jsonb)"}),
    _CloneSpec("plan_eintraege", {}),
    _CloneSpec(
        "plan_eintrag_ressourcen",
        overrides={},
        extra_fk_cols=("eintrag_id", "ressource_id"),
        via_parent_join=("plan_eintraege", "eintrag_id", "id"),
    ),
    _CloneSpec(
        "einsaetze",
        overrides={},
        where_extra=(
            "(t.ressource_id IS NULL OR EXISTS ("
            "SELECT 1 FROM ressourcen r WHERE r.tenant_id = :tpl_id AND r.id = t.ressource_id))"
        ),
    ),
    _CloneSpec("maschinen_zeiteintraege", {}),
    _CloneSpec("merkmal_werte", {}, extra_fk_cols=("entitaet_id",)),
    _CloneSpec("urlaubskonten", {}),
    _CloneSpec("arbeitszeitkonto", {}),
    _CloneSpec("arbeitstag", {}),
    _CloneSpec("antrag", {}),
    _CloneSpec("monatsabschluesse", {}),
    _CloneSpec("export_batches", {}, self_fk_cols=("basis_batch_id",)),
    _CloneSpec(
        "export_batch_items",
        {},
        extra_fk_cols=("vorgaenger_item_id",),
        self_fk_cols=("vorgaenger_item_id",),
    ),
    _CloneSpec("export_jobs", {}),
    _CloneSpec(
        "export_protokoll",
        {},
        via_parent_join=("export_jobs", "export_job_id", "id"),
    ),
    _CloneSpec(
        "archivierte_exports",
        {},
        via_parent_join=("export_jobs", "export_job_id", "id"),
    ),
    _CloneSpec(
        "konto_bewegungen",
        {},
        extra_fk_cols=("lohn_export_batch_id",),
        self_fk_cols=("storniert_bewegung_id",),
    ),
    _CloneSpec("zeiteintrag", {}, self_fk_cols=("geklont_von_zeiteintrag_id", "korrektur_von_id")),
    _CloneSpec("gps_consent", {}),
    _CloneSpec("korrektur_antrag", {}),
    _CloneSpec("nachbearbeitungen", {}),
    _CloneSpec("monats_retro_deltas", {}),
    _CloneSpec("auto_pause_konflikte", {}),
    _CloneSpec("arbeitsunfaelle", {}),
    _CloneSpec("zeiteintrag_leistungen", {}),
    _CloneSpec("aussendienst_buchungen", {}),
    _CloneSpec("regieberichte", {}),
    _CloneSpec(
        "auftrag_dokumente",
        overrides={
            "raw_storage_key": _SANDBOX_DOC_RAW_KEY_EXPR,
            "preview_storage_key": _SANDBOX_DOC_PREV_KEY_EXPR,
        },
    ),
    _CloneSpec("auftrag_akte_eintraege", {}),
    _CloneSpec(
        "stundenzettel",
        {},
        extra_fk_cols=("abgegeben_von", "freigegeben_von", "zurueckgegeben_von", "storniert_von"),
    ),
    _CloneSpec("stundenzettel_pos", {}),
    _CloneSpec("vier_augen_freigaben", {}),
)

_CLONED_TABLE_NAMES = frozenset(spec.table_name for spec in _CLONE_SPECS)

_DELETE_TABLES: Tuple[str, ...] = (
    "vier_augen_freigaben",
    "beschaeftigungsverbot",
    "gefaehrdungsbeurteilung",
    "maschinen_zeiteintraege",
    "stundenzettel_pos",
    "stundenzettel",
    "schicht_zuordnungen",
    "schicht_gruppen",
    "schicht_zyklen",
    "schicht_definitionen",
    "plan_eintraege",
    "plan_serien",
    "einsaetze",
    "ressource_qualifikationen",
    "ressource_sperrzeiten",
    "ressource_stundensaetze",
    "ressourcen",
    "auftrag_akte_eintraege",
    "auftrag_dokumente",
    "regieberichte",
    "aussendienst_buchungen",
    "zeiteintrag_leistungen",
    "zeiteintrag",
    "audit_change_history",
    "audit_log",
    "policy_risk_acknowledgements",
)


def _get_table(table_name: str) -> Table:
    return Tenant.metadata.tables[table_name]


def _build_insert_sql(spec: _CloneSpec) -> str:
    table = _get_table(spec.table_name)
    tname = table.name
    self_fks = set(spec.self_fk_cols)
    extra_fks = set(spec.extra_fk_cols)

    insert_cols: List[str] = []
    select_exprs: List[str] = []

    for col in table.columns:
        if col.computed is not None:
            continue
        cname = col.name
        qcol = _quote_col(cname)
        src_ref = f"t.{qcol}"
        insert_cols.append(qcol)

        if cname in spec.overrides:
            select_exprs.append(spec.overrides[cname])
        elif cname in self_fks:
            select_exprs.append("NULL")
        elif cname == "tenant_id":
            select_exprs.append("CAST(:new_tid AS uuid)")
        elif cname == "id" and "UUID" in str(col.type).upper():
            select_exprs.append(_remap_uuid_sql(src_ref, nullable=False))
        elif cname in extra_fks or any(fk.column.table.name in _CLONED_TABLE_NAMES for fk in col.foreign_keys):
            select_exprs.append(_remap_uuid_sql(src_ref, nullable=col.nullable))
        else:
            select_exprs.append(src_ref)

    cols_sql = ", ".join(insert_cols)
    exprs_sql = ", ".join(select_exprs)

    if spec.via_parent_join is not None:
        parent_table, local_col, parent_pk = spec.via_parent_join
        sql = (
            f"INSERT INTO {tname} ({cols_sql}) "
            f"SELECT {exprs_sql} FROM {tname} t "
            f"JOIN {parent_table} p ON p.{parent_pk} = t.{local_col} "
            "WHERE p.tenant_id = :tpl_id"
        )
    else:
        sql = f"INSERT INTO {tname} ({cols_sql}) SELECT {exprs_sql} FROM {tname} t WHERE t.tenant_id = :tpl_id"

    if spec.where_extra:
        sql = f"{sql} AND {spec.where_extra}"
    return sql


async def _set_trigger_enabled(db: AsyncSession, table_name: str, trigger_clause: str, enabled: bool) -> None:
    action = "ENABLE" if enabled else "DISABLE"
    try:
        async with db.begin_nested():
            await db.execute(text(f"ALTER TABLE {table_name} {action} TRIGGER {trigger_clause}"))
    except Exception:
        pass


async def _remap_plan_serien_ressourcen(db: AsyncSession, template_id: UUID, new_tid: UUID) -> None:
    rows = (
        await db.execute(
            text("SELECT id, ressourcen_ids FROM plan_serien WHERE tenant_id = :tpl_id"),
            {"tpl_id": template_id},
        )
    ).all()
    for old_id, rids in rows:
        if not isinstance(rids, list) or not rids:
            continue
        remapped: List[str] = []
        for raw_rid in rids:
            try:
                remapped.append(str(remap_uuid_py(UUID(str(raw_rid)), new_tid)))
            except (ValueError, TypeError):
                continue
        if remapped:
            await db.execute(
                text(
                    "UPDATE plan_serien SET ressourcen_ids = CAST(:rids AS jsonb) "
                    "WHERE tenant_id = :new_tid AND id = :sid"
                ),
                {"rids": json.dumps(remapped), "new_tid": new_tid, "sid": remap_uuid_py(old_id, new_tid)},
            )


def _copy_bauakte_files_sync(tpl_id: UUID, new_tid: UUID, rows: Sequence[Tuple[str, Optional[str]]]) -> None:
    if not rows:
        return
    root = Path(settings.EXPORT_DIR).resolve().parent / "bauakte"
    if not root.exists():
        return
    tpl_str = str(tpl_id)
    new_str = str(new_tid)
    for raw_key, prev_key in rows:
        for key in (raw_key, prev_key):
            if not key:
                continue
            src = (root / key).resolve()
            new_key = key.replace(tpl_str, new_str) if tpl_str in key else f"sandbox/{new_str}/{key}"
            dst = (root / new_key).resolve()
            if src.is_relative_to(root) and dst.is_relative_to(root) and src.exists() and src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)


async def clone_sandbox_bulk_postgres(
    db: AsyncSession,
    *,
    template: Tenant,
    new_tid: UUID,
    slug: str,
    name: str,
    now: datetime,
    expires_at: datetime,
) -> Tenant:
    """Clone ``template`` into a fresh sandbox ``Tenant`` using Bulk-SQL."""
    tpl_id = template.id
    sandbox = Tenant(
        id=new_tid,
        name=name,
        slug=slug,
        is_active=True,
        max_users=max(int(template.max_users or 150), 150),
        subscription_tier=template.subscription_tier,
        is_demo_sandbox=True,
        sandbox_expires_at=expires_at,
        created_at=now,
        updated_at=now,
    )
    db.add(sandbox)
    await db.flush()

    await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    await _set_trigger_enabled(db, "zeiteintrag", "USER", enabled=False)
    try:
        # Separate text-typed bind parameters so asyncpg never receives uuid.UUID
        # for expressions inferred as text (CAST(... AS text) / md5 / replace).
        params = {
            "tpl_id": tpl_id,
            "new_tid": new_tid,
            "tpl_id_text": str(tpl_id),
            "new_tid_text": str(new_tid),
        }
        # Older test databases still carry tables that left Base.metadata.
        fehlt = await fehlende_tabellen(db, _CLONED_TABLE_NAMES) | (
            _CLONED_TABLE_NAMES - Tenant.metadata.tables.keys()
        )
        for spec in _CLONE_SPECS:
            if spec.table_name in fehlt:
                continue
            await db.execute(text(_build_insert_sql(spec)), params)

        await db.execute(
            text(
                'UPDATE kolonnen k SET "kolonnenführer_id" = '
                + _remap_uuid_sql('tpl."kolonnenführer_id"', nullable=True)
                + " FROM kolonnen tpl "
                + "WHERE tpl.tenant_id = :tpl_id "
                + "AND k.tenant_id = :new_tid "
                + "AND k.id = "
                + _remap_uuid_sql("tpl.id", nullable=False)
                + ' AND tpl."kolonnenführer_id" IS NOT NULL'
            ),
            params,
        )

        for spec in _CLONE_SPECS:
            if not spec.self_fk_cols or spec.table_name in fehlt:
                continue
            tname = spec.table_name
            assigns = ", ".join(
                f"{col} = " + _remap_uuid_sql(f"tpl.{col}", nullable=True)
                for col in spec.self_fk_cols
            )
            non_null_cond = " OR ".join(f"tpl.{col} IS NOT NULL" for col in spec.self_fk_cols)
            await db.execute(
                text(
                    f"UPDATE {tname} dst SET {assigns} FROM {tname} tpl "
                    f"WHERE tpl.tenant_id = :tpl_id AND dst.tenant_id = :new_tid "
                    f"AND dst.id = " + _remap_uuid_sql("tpl.id", nullable=False) + f" AND ({non_null_cond})"
                ),
                params,
            )

        await _remap_plan_serien_ressourcen(db, tpl_id, new_tid)

        doc_rows = (
            await db.execute(
                text(
                    "SELECT raw_storage_key, preview_storage_key "
                    "FROM auftrag_dokumente WHERE tenant_id = :tpl_id"
                ),
                {"tpl_id": tpl_id},
            )
        ).all()
        _copy_bauakte_files_sync(tpl_id, new_tid, doc_rows)
    finally:
        await _set_trigger_enabled(db, "zeiteintrag", "USER", enabled=True)
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))

    return sandbox


async def delete_sandbox_bulk_dependencies(db: AsyncSession, tenant_id: UUID) -> None:
    """Delete RESTRICT/trigger-guarded tables before deleting sandbox ``Tenant``."""
    params = {"tid": tenant_id}
    fehlt = await fehlende_tabellen(db, _DELETE_TABLES)
    await _set_trigger_enabled(db, "zeiteintrag", "USER", enabled=False)
    await _set_trigger_enabled(db, "audit_change_history", "audit_change_history_append_only_trg", enabled=False)
    try:
        await db.execute(
            text(
                "DELETE FROM plan_eintrag_ressourcen WHERE eintrag_id IN ("
                "SELECT id FROM plan_eintraege WHERE tenant_id = :tid)"
            ),
            params,
        )
        for tbl in _DELETE_TABLES:
            if tbl in fehlt:
                continue
            await db.execute(text(f"DELETE FROM {tbl} WHERE tenant_id = :tid"), params)
    finally:
        await _set_trigger_enabled(db, "audit_change_history", "audit_change_history_append_only_trg", enabled=True)
        await _set_trigger_enabled(db, "zeiteintrag", "USER", enabled=True)

    root = Path(settings.EXPORT_DIR).resolve().parent / "bauakte"
    for sub in (root / str(tenant_id), root / "sandbox" / str(tenant_id)):
        if sub.exists():
            shutil.rmtree(sub, ignore_errors=True)
