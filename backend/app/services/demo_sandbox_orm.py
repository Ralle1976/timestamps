"""ORM fallback cloner & deleter for Demo Sandboxes (unit tests / SQLite / non-PG)."""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from uuid import UUID, uuid4

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.antrag import Antrag
from app.models.arbeitsunfall import Arbeitsunfall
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
from app.models.export_batches import ExportBatch, ExportBatchItem, LohnartMapping
from app.models.gps_consent import GPSConsent
from app.models.hinweis import HinweisQuittung, MitarbeiterZertifikat
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.maschine import Maschine
from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.plan_qualifikation import PlanQualifikation
from app.models.planung_einstellung import PlanEinstellung
from app.models.planung_eintrag import PlanEintrag, PlanEintragRessource
from app.models.planung_serie import PlanSerie
from app.models.planungsansicht import PlanungsAnsicht
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.models.regiebericht import Regiebericht
from app.models.ressource import Ressource
from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceSperrzeit,
    RessourceStundensatz,
)
from app.models.saetze import MitarbeiterStundensatz, Verrechnungssatz, Zuschlagssatz
from app.models.schichtplan import (
    SchichtDefinition,
    SchichtGruppe,
    SchichtZuordnung,
    SchichtZyklus,
)
from app.models.stundenzettel import Stundenzettel, StundenzettelPos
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


async def clone_sandbox_orm(
    db: AsyncSession,
    *,
    tpl: Tenant,
    sandbox: Tenant,
    now: datetime,
    expires_at: datetime,
    template_slug: str,
    dialect_name: str,
    clone_attrs_fn: Callable[[Any, Dict[str, Any]], Dict[str, Any]],
    kolonne_mitglied_fks: Tuple[str, ...] = ("kolonne_id", "user_id"),
) -> None:
    """Clone all template tenant objects into ``sandbox`` via ORM."""
    new_tid = sandbox.id
    id_map: Dict[UUID, UUID] = {tpl.id: new_tid}

    async def _load_all(model: Any) -> List[Any]:
        rows = (await db.execute(select(model).where(model.tenant_id == tpl.id))).scalars().all()
        return list(rows)

    def _clone_rows(rows: Iterable[Any], model: Any, fk_cols: Tuple[str, ...] = ()) -> List[Any]:
        cloned: List[Any] = []
        for row in rows:
            new_id = uuid4()
            id_map[row.id] = new_id
            overrides: Dict[str, Any] = {"id": new_id, "tenant_id": new_tid}
            for col in fk_cols:
                if hasattr(row, col):
                    val = getattr(row, col)
                    overrides[col] = id_map.get(val, val) if val is not None else None
            cloned.append(model(**clone_attrs_fn(row, overrides)))
        return cloned

    # 1. Einstellungen & Kalender
    for row in await _load_all(TenantSettings):
        nts = uuid4()
        id_map[row.id] = nts
        db.add(
            TenantSettings(
                **clone_attrs_fn(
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
    for m in (Arbeitszeitkalender, Feiertag, Betriebsferien, LohnartMapping):
        db.add_all(_clone_rows(await _load_all(m), m))

    # 2. Basis-Stammdaten
    kolonnen_tpl = await _load_all(Kolonne)
    kolonnen_cloned: List[Kolonne] = []
    for k in kolonnen_tpl:
        nk = uuid4()
        id_map[k.id] = nk
        kolonnen_cloned.append(
            Kolonne(**clone_attrs_fn(k, {"id": nk, "tenant_id": new_tid, "kolonnenfuehrer_id": None}))
        )
    db.add_all(kolonnen_cloned)

    for m in (Qualifikation, Abwesenheitsart, Maschine, Zeitmodell, PlanQualifikation):
        db.add_all(_clone_rows(await _load_all(m), m))
    await db.flush()

    # 3. Mitarbeiter (scoped unique email)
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
                **clone_attrs_fn(
                    m,
                    {
                        "id": nm,
                        "tenant_id": new_tid,
                        "email": scoped_email,
                        "auth_user_id": uuid4() if m.auth_user_id is not None else None,
                        "kolonne_id": id_map.get(m.kolonne_id) if m.kolonne_id else None,
                        "qualifikation_id": id_map.get(m.qualifikation_id) if m.qualifikation_id else None,
                    },
                )
            )
        )
    db.add_all(mitarbeiter_cloned)
    await db.flush()

    for old_k, new_k in zip(kolonnen_tpl, kolonnen_cloned):
        if old_k.kolonnenfuehrer_id is not None:
            new_k.kolonnenfuehrer_id = id_map.get(old_k.kolonnenfuehrer_id)

    db.add_all(_clone_rows(await _load_all(KolonneMitglied), KolonneMitglied, kolonne_mitglied_fks))
    db.add_all(_clone_rows(await _load_all(SchichtDefinition), SchichtDefinition))
    db.add_all(_clone_rows(await _load_all(SchichtZyklus), SchichtZyklus))
    await db.flush()
    db.add_all(_clone_rows(await _load_all(SchichtGruppe), SchichtGruppe, ("zyklus_id", "kolonne_id")))
    db.add_all(
        _clone_rows(
            await _load_all(SchichtZuordnung),
            SchichtZuordnung,
            ("user_id", "schicht_definition_id", "tausch_partner", "created_by", "storniert_von"),
        )
    )

    # 4. Auftraege, Standorte, Leistungen, Saetze, Zeitmodelle, Konten
    db.add_all(_clone_rows(await _load_all(Auftrag), Auftrag, ("kolonne_id",)))
    await db.flush()
    db.add_all(_clone_rows(await _load_all(AuftragStandort), AuftragStandort, ("auftrag_id",)))
    await db.flush()
    for model, fks in (
        (AuftragLeistung, ("auftrag_id",)),
        (QualifikationSatz, ("qualifikation_id", "erstellt_von")),
        (Zuschlagssatz, ("qualifikation_id", "erstellt_von")),
        (Verrechnungssatz, ("auftrag_id", "erstellt_von")),
        (MitarbeiterStundensatz, ("mitarbeiter_id", "erstellt_von")),
        (TarifRateSliceModel, ("entity_id", "created_by")),
        (MitarbeiterZertifikat, ("mitarbeiter_id",)),
        (HinweisQuittung, ("entitaet_id", "quittiert_von")),
        (MitarbeiterZeitmodell, ("mitarbeiter_id", "zeitmodell_id", "angelegt_von")),
        (Arbeitszeitkonto, ("user_id", "mitarbeiter_id")),
        (Urlaubskonto, ("user_id", "mitarbeiter_id", "vertreter_id")),
        (Arbeitstag, ("user_id", "mitarbeiter_id")),
    ):
        db.add_all(_clone_rows(await _load_all(model), model, fks))
    await db.flush()

    # 4b. Planer 2.0 (Ressourcen, Serien, Eintraege, Einsaetze, Maschinenzeiten)
    db.add_all(
        _clone_rows(await _load_all(Ressource), Ressource, ("mitarbeiter_id", "kolonne_id", "benoetigte_qualifikation_id"))
    )
    await db.flush()
    for model, fks in (
        (RessourceQualifikation, ("ressource_id", "qualifikation_id")),
        (RessourceSperrzeit, ("ressource_id",)),
        (RessourceStundensatz, ("ressource_id",)),
        (PlanEinstellung, ("kolonne_id", "updated_by")),
        (PlanungsAnsicht, ("user_id",)),
    ):
        db.add_all(_clone_rows(await _load_all(model), model, fks))

    serien_tpl = await _load_all(PlanSerie)
    for ps in serien_tpl:
        nps = uuid4()
        id_map[ps.id] = nps
        rids: List[str] = []
        for raw_rid in getattr(ps, "ressourcen_ids", None) or []:
            try:
                old_rid = UUID(str(raw_rid))
                rids.append(str(id_map.get(old_rid, old_rid)))
            except (ValueError, TypeError):
                continue
        db.add(
            PlanSerie(
                **clone_attrs_fn(
                    ps,
                    {
                        "id": nps,
                        "tenant_id": new_tid,
                        "auftrag_id": id_map.get(ps.auftrag_id, ps.auftrag_id) if ps.auftrag_id else None,
                        "kolonne_id": id_map.get(ps.kolonne_id, ps.kolonne_id) if ps.kolonne_id else None,
                        "ressourcen_ids": rids,
                    },
                )
            )
        )
    await db.flush()

    eintraege_tpl = await _load_all(PlanEintrag)
    db.add_all(
        _clone_rows(
            eintraege_tpl,
            PlanEintrag,
            ("serie_id", "auftrag_id", "kolonne_id", "created_by"),
        )
    )
    await db.flush()
    if eintraege_tpl:
        per_rows = (
            await db.execute(
                select(PlanEintragRessource).where(
                    PlanEintragRessource.eintrag_id.in_([e.id for e in eintraege_tpl])
                )
            )
        ).scalars().all()
        db.add_all(
            [
                PlanEintragRessource(
                    eintrag_id=id_map.get(r.eintrag_id, r.eintrag_id),
                    ressource_id=id_map.get(r.ressource_id, r.ressource_id),
                )
                for r in per_rows
            ]
        )

    einsatz_tpl = await _load_all(Einsatz)
    valid_einsaetze = [e for e in einsatz_tpl if e.ressource_id is None or e.ressource_id in id_map]
    db.add_all(
        _clone_rows(
            valid_einsaetze,
            Einsatz,
            ("mitarbeiter_id", "ressource_id", "auftrag_id", "kolonne_id", "maschine_id"),
        )
    )
    db.add_all(
        _clone_rows(
            await _load_all(MaschinenZeiteintrag),
            MaschinenZeiteintrag,
            ("ressource_id", "auftrag_id", "plan_eintrag_id", "mitarbeiter_id"),
        )
    )
    await db.flush()

    # 5. Stempel, Zeitbuchungen, Antraege, Korrekturen, Konflikte, Monatsabschluesse
    if dialect_name == "postgresql":
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    ze_tpl = await _load_all(Zeiteintrag)
    ze_cloned: List[Zeiteintrag] = []
    for z in ze_tpl:
        nz = uuid4()
        id_map[z.id] = nz
        ze_cloned.append(
            Zeiteintrag(
                **clone_attrs_fn(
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
    db.add_all(_clone_rows(await _load_all(AussendienstBuchung), AussendienstBuchung, ("zeitbuchung_id", "auftrag_id")))
    db.add_all(_clone_rows(await _load_all(Regiebericht), Regiebericht, ("auftrag_id", "zeitbuchung_id", "erstellt_von_user_id")))
    db.add_all(_clone_rows(await _load_all(GPSConsent), GPSConsent, ("user_id", "zeiteintrag_id")))
    db.add_all(_clone_rows(await _load_all(Antrag), Antrag, ("user_id", "genehmigt_von", "gegenvorschlag_von", "storniert_von")))
    db.add_all(
        _clone_rows(
            await _load_all(KorrekturAntrag),
            KorrekturAntrag,
            ("user_id", "zeiteintrag_id", "entschieden_von", "korrigierter_eintrag_id", "gegenvorschlag_von"),
        )
    )

    for va in await _load_all(VierAugenFreigabe):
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
        db.add(
            VierAugenFreigabe(
                **clone_attrs_fn(
                    va,
                    {
                        "id": nva,
                        "tenant_id": new_tid,
                        "angefordert_von": id_map.get(va.angefordert_von, va.angefordert_von),
                        "freigegeben_von": id_map.get(va.freigegeben_von) if va.freigegeben_von else None,
                        "ziel_referenz": ref,
                    },
                )
            )
        )

    for model, fk_cols in (
        (AutoPauseKonflikt, ("user_id", "auftrag_id", "resolved_by")),
        (NachbearbeitungAntrag, ("user_id", "zeiteintrag_id", "decided_by")),
        (Monatsabschluss, ("user_id", "geprueft_von", "festgeschrieben_von")),
        (MonatsRetroDelta, ("user_id", "erstellt_von")),
        (Arbeitsunfall, ("mitarbeiter_id", "auftrag_id", "erfasst_durch_user_id", "storniert_durch_user_id")),
        (Stundenzettel, ("user_id", "abgegeben_von", "freigegeben_von", "zurueckgegeben_von", "storniert_von")),
        (StundenzettelPos, ("stundenzettel_id", "auftrag_id")),
        (ExportBatch, ("basis_batch_id", "erstellt_von")),
        (ExportBatchItem, ("batch_id", "mitarbeiter_id", "vorgaenger_item_id", "exported_in_batch_id")),
        (MerkmalDefinition, ()),
        (MerkmalWert, ("definition_id", "entitaet_id")),
        (MitarbeiterHistorie, ("mitarbeiter_id", "actor_user_id")),
        (KontoBewegung, ("user_id", "storniert_bewegung_id", "lohn_export_batch_id", "actor_user_id")),
        (AuftragAkteEintrag, ("auftrag_id", "author_user_id", "zeitbuchung_id", "regiebericht_id")),
    ):
        db.add_all(_clone_rows(await _load_all(model), model, fk_cols))
    await db.flush()

    b_root = bauakte_root()
    for d in await _load_all(AuftragDokument):
        nd = uuid4()
        id_map[d.id] = nd
        new_aid = id_map.get(d.auftrag_id, d.auftrag_id)
        dest_dir = b_root / str(new_tid) / str(new_aid)
        dest_dir.mkdir(parents=True, exist_ok=True)

        def _copy_key(old_key: Optional[str]) -> Optional[str]:
            if not old_key:
                return None
            src = b_root / old_key
            new_key = f"{new_tid}/{new_aid}/{Path(old_key).name}"
            if src.is_file():
                shutil.copy2(src, b_root / new_key)
            return new_key

        db.add(
            AuftragDokument(
                **clone_attrs_fn(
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


async def delete_sandbox_orm(db: AsyncSession, tenant_id: UUID, dialect_name: str) -> None:
    """ORM teardown for non-PostgreSQL or mock async sessions."""
    for model in (
        AuditLog, VierAugenFreigabe, RuleRiskAcknowledgementModel, GPSConsent,
        KorrekturAntrag, NachbearbeitungAntrag, AussendienstBuchung, Regiebericht,
        AuftragAkteEintrag, AuftragDokument, Zeitbuchung, Zeiteintrag,
        AuftragStandort, MaschinenZeiteintrag, StundenzettelPos, Stundenzettel,
        SchichtZuordnung, SchichtGruppe, SchichtZyklus, SchichtDefinition,
        Einsatz, PlanEintrag, PlanSerie, RessourceQualifikation,
        RessourceSperrzeit, RessourceStundensatz, Ressource, ApiToken,
        MerkmalWert, MerkmalDefinition, KontoBewegung, MitarbeiterHistorie,
    ):
        await db.execute(delete(model).where(model.tenant_id == tenant_id))

    has_audit_hist = (
        await db.execute(text("SELECT 1 FROM audit_change_history WHERE tenant_id = :tid LIMIT 1"), {"tid": tenant_id})
    ).scalar()
    if has_audit_hist:
        if dialect_name == "postgresql":
            await db.execute(text("ALTER TABLE audit_change_history DISABLE TRIGGER audit_change_history_append_only_trg"))
        try:
            from app.models.audit_change_history import AuditChangeHistory

            await db.execute(delete(AuditChangeHistory).where(AuditChangeHistory.tenant_id == tenant_id))
        finally:
            if dialect_name == "postgresql":
                await db.execute(text("ALTER TABLE audit_change_history ENABLE TRIGGER audit_change_history_append_only_trg"))

    await db.execute(delete(Tenant).where(Tenant.id == tenant_id))
    await db.flush()
