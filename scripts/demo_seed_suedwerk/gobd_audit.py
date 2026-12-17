"""Demo-Seed SüdWerk: GoBD-Audit-Chain, Lohnart-Mappings, DATEV-Export-Batches & Stundenzettel."""
from __future__ import annotations

import hashlib
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.auftrag import Auftrag
from app.models.export_batches import ExportBatch, ExportBatchItem, LohnartMapping
from app.models.mitarbeiter import Mitarbeiter
from app.models.stundenzettel import Stundenzettel, StundenzettelPos
from app.models.tenant import Tenant
from app.models.vier_augen import VierAugenFreigabe

from demo_seed_suedwerk.plan_2y import ZweiJahresPlan, _det_uuid


async def seed_gobd_audit(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    plan: ZweiJahresPlan,
    auftraege: Sequence[Auftrag] = (),
) -> Dict[str, int]:
    """Erzeugt DATEV-Lohnart-Mappings, ExportBatches 2025/2026, Stundenzettel, Vier-Augen & AuditLog."""
    stamping = [e for e in employees if e.erfasst_eigene_zeit]
    if not stamping:
        return {
            "stornos": 0, "korrekturen": 0, "vier_augen_freigaben": 0,
            "export_batches": 0, "stundenzettel": 0,
        }

    admin = next((e for e in employees if e.rolle == "admin"), employees[0])
    lohn = next((e for e in employees if e.rolle == "sachbearbeiter_lohn" and e.id != admin.id), admin)
    dispo = next((e for e in employees if e.rolle == "disponent" and e.id != admin.id), lohn)

    # 1. DATEV Lohnart-Mappings
    for quelle, schluessel, bez, kst in (
        ("normalstunden", "1001", "Tariflohn Stunden (Bau/Metall)", "KST-100"),
        ("ueberstunden", "1200", "Überstunden +25% Zuschlag", "KST-100"),
        ("nachtzuschlag", "1310", "Nachtschicht §3b EStG steuerfrei", "KST-200"),
        ("sonntagszuschlag", "1320", "Sonntagszuschlag 24/7 Service", "KST-200"),
        ("krank_lfz", "2100", "Entgeltfortzahlung Krankheit (LFZ)", "KST-900"),
        ("urlaub", "2200", "Urlaubsentgelt", "KST-900"),
        ("vma_8h", "4100", "Verpflegungsmehraufwand 8h steuerfrei", "KST-300"),
    ):
        db.add(
            LohnartMapping(
                id=_det_uuid(f"lohnart-{quelle}"),
                tenant_id=tenant.id,
                quelle=quelle,
                ziel_schluessel=schluessel,
                ziel_bezeichnung=bez,
                kostenstelle=kst,
                gueltig_ab=date(2025, 1, 1),
                aktiv=True,
            )
        )

    # 2. ExportBatches (monatliche DATEV-LODAS-Läufe über 2025 & 2026)
    batches_count = 0
    batch_items_count = 0
    for b_idx, m_start in enumerate(plan.closed_months[:12], start=1):
        m_end = (m_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        batch_id = _det_uuid(f"exp-batch-{b_idx}")
        sum_val = Decimal(str(len(stamping) * 164))
        sha = hashlib.sha256(f"{tenant.id}:{b_idx}:{m_start.isoformat()}".encode()).hexdigest()
        db.add(
            ExportBatch(
                id=batch_id,
                tenant_id=tenant.id,
                batch_nummer=b_idx,
                profil_code="datev_lodas",
                format_code="datev_csv",
                zeitraum_von=m_start,
                zeitraum_bis=m_end,
                lauf_typ="ECHTLAUF",
                status="ABGESCHLOSSEN",
                positionen_anzahl=min(10, len(stamping)),
                summe_wert=sum_val,
                datei_name=f"datev_lodas_{m_start.strftime('%Y_%m')}.csv",
                pruefsumme_sha256=sha,
                erstellt_von=lohn.id,
                notiz=f"SüdWerk Monatsabschluss Lohn {m_start.strftime('%m/%Y')}",
            )
        )
        batches_count += 1
        for emp in stamping[:6]:
            qhash = hashlib.sha256(f"{batch_id}:{emp.id}:1001".encode()).hexdigest()
            db.add(
                ExportBatchItem(
                    id=_det_uuid(f"exp-item-{b_idx}-{emp.id}"),
                    batch_id=batch_id,
                    tenant_id=tenant.id,
                    mitarbeiter_id=emp.id,
                    personalnummer=emp.personalnummer or f"MA{b_idx}",
                    mitarbeiter_name=emp.name,
                    lohnart="1001",
                    bezeichnung="Tariflohn Stunden",
                    kostenstelle="KST-100",
                    einheit="STD",
                    zeitraum_von=m_start,
                    zeitraum_bis=m_end,
                    wert=Decimal("168.00"),
                    voll_wert=Decimal("168.00"),
                    korrektur_typ="ORIGINAL",
                    quell_hash=qhash,
                    exported_in_batch_id=batch_id,
                )
            )
            batch_items_count += 1

    # 3. Wöchentliche Stundenzettel (entwurf / abgegeben / freigegeben)
    sz_count = 0
    kunden_auftr = [a for a in auftraege if a.typ == "kunde"] or list(auftraege)
    base_mon = date(2026, 1, 5)
    while base_mon < min(date.today() - timedelta(days=7), date(2026, 12, 15)) and sz_count < 36:
        for sub_e in range(3):
            emp = stamping[(sz_count + sub_e) % len(stamping)]
            st_val = "freigegeben" if base_mon < date.today() - timedelta(days=21) else "abgegeben"
            sz_id = _det_uuid(f"stundenzettel-{emp.id}-{base_mon.isoformat()}")
            sz_dt = datetime.combine(base_mon + timedelta(days=5), time(16, 0), tzinfo=timezone.utc)
            db.add(
                Stundenzettel(
                    id=sz_id,
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    kw_start=base_mon,
                    status=st_val,
                    gesamt_stunden=Decimal("40.00"),
                    notiz=f"Wochenbericht KW {base_mon.isocalendar().week}",
                    abgegeben_am=sz_dt,
                    abgegeben_von=emp.id,
                    freigegeben_am=sz_dt + timedelta(hours=12) if st_val == "freigegeben" else None,
                    freigegeben_von=dispo.id if st_val == "freigegeben" else None,
                )
            )
            if kunden_auftr:
                auftr = kunden_auftr[(sz_count + sub_e) % len(kunden_auftr)]
                for wd in range(5):
                    db.add(
                        StundenzettelPos(
                            id=_det_uuid(f"szpos-{sz_id}-{wd}"),
                            tenant_id=tenant.id,
                            stundenzettel_id=sz_id,
                            auftrag_id=auftr.id,
                            wochentag=wd,
                            stunden=Decimal("8.00"),
                            notiz=f"Auftrag {auftr.nummer}",
                            is_active=True,
                        )
                    )
            sz_count += 1
        base_mon += timedelta(days=28)

    # 4. Vier-Augen-Freigaben + GoBD AuditLog
    storno_shifts = [sh for sh in plan.shifts if sh.has_storno]
    va_count = 0
    for idx_s, sh in enumerate(storno_shifts[:8]):
        emp = stamping[sh.emp_idx]
        req_ts = datetime.combine(sh.tag, time(17, 15), tzinfo=timezone.utc)
        approved = idx_s < 6
        actor_req = dispo if dispo.id != admin.id else emp
        db.add(
            VierAugenFreigabe(
                id=_det_uuid(f"va-storno-{sh.emp_idx}-{sh.tag.isoformat()}"),
                tenant_id=tenant.id,
                aktion="sammel_storno" if idx_s % 2 == 0 else "satz_aenderung",
                ziel_referenz={"mitarbeiter_id": str(emp.id), "datum": sh.tag.isoformat()},
                payload={"grund": sh.storno_grund or "GoBD-Korrektur", "tag": sh.tag.isoformat()},
                grund=sh.storno_grund or "Korrektur nach Stornierung (GoBD)",
                angefordert_von=actor_req.id,
                freigegeben_von=admin.id if (approved and admin.id != actor_req.id) else None,
                status="freigegeben" if (approved and admin.id != actor_req.id) else "offen",
                angefordert_am=req_ts,
                entschieden_am=req_ts + timedelta(hours=2) if (approved and admin.id != actor_req.id) else None,
                ablauf_am=req_ts + timedelta(days=7),
            )
        )
        va_count += 1

    db.add(
        AuditLog(
            id=_det_uuid("audit-suedwerk-seed"),
            tenant_id=tenant.id,
            user_id=admin.id,
            aktion="suedwerk_2y_seeded",
            entitaet_typ="tenant",
            entitaet_id=tenant.id,
            neuer_wert={"stornos": len(storno_shifts), "batches": batches_count},
            hash_version=2,
        )
    )

    await db.flush()
    return {
        "stornos": len(storno_shifts),
        "korrekturen": len(storno_shifts),
        "vier_augen_freigaben": va_count,
        "export_batches": batches_count,
        "export_batch_items": batch_items_count,
        "stundenzettel": sz_count,
    }
