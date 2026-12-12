"""Wave 3A: Auftrags-Bauakte Service (§5.4) — Isolation, Magic-Byte/EXIF-Haertung & DSGVO-Schwaerzung."""
from __future__ import annotations

import base64
import hashlib
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.core.config import settings
from app.models.audit_change_history import AuditChangeHistory
from app.models.auftrag import Auftrag
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.planung_eintrag import PlanEintrag
from app.models.regiebericht import Regiebericht
from app.models.wave3a import AuftragAkteEintrag, AuftragDokument
from app.models.zeitbuchung import Zeitbuchung

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
Image.MAX_IMAGE_PIXELS = 25_000_000

BACKOFFICE_BAUAKTE_ROLLEN = ("admin", "disponent", "projektleiter")
GESPERRTE_BAUAKTE_ROLLEN = ("sachbearbeiter_lohn", "pruefer_readonly")


def bauakte_root() -> Path:
    root = Path(settings.EXPORT_DIR).resolve().parent / "bauakte"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_path(storage_key: str) -> Path:
    root = bauakte_root()
    target = (root / storage_key).resolve()
    if not target.is_relative_to(root):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ungültiger Dokumentenpfad")
    return target


def sniff_magic(data: bytes) -> Tuple[str, str, str]:
    """Prueft echte Magic-Bytes (nie Header/Dateiendung) und blockt SVG/HTML/Makros mit 415."""
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Leere Datei abgelehnt")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Datei größer als 10 MB")

    head_lower = data[:512].lstrip().lower()
    if (
        head_lower.startswith(b"<svg")
        or head_lower.startswith(b"<?xml")
        or head_lower.startswith(b"<!doctype html")
        or head_lower.startswith(b"<html")
        or head_lower.startswith(b"<script")
    ):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "SVG/HTML/Skript-Dateien sind in der Bauakte gesperrt",
        )

    if data.startswith(b"%PDF-"):
        return "application/pdf", ".pdf", "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png", "foto"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg", "foto"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp", "foto"

    raise HTTPException(
        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        "Ungültiges Dateiformat — erlaubt sind ausschließlich JPEG, PNG, WebP oder PDF",
    )


def strip_exif_image(raw_bytes: bytes, mime: str) -> bytes:
    """Dekodiert das Bild per Pillow und entfernt saemtliche EXIF-/GPS-Metadaten."""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            clean = ImageOps.exif_transpose(img)
            out = io.BytesIO()
            if mime == "image/jpeg":
                if clean.mode not in ("RGB", "L"):
                    clean = clean.convert("RGB")
                clean.save(out, format="JPEG", quality=92, optimize=True)
            elif mime == "image/webp":
                if clean.mode not in ("RGB", "RGBA"):
                    clean = clean.convert("RGBA")
                clean.save(out, format="WEBP", quality=90)
            else:
                if clean.mode not in ("RGB", "RGBA", "L"):
                    clean = clean.convert("RGBA")
                clean.save(out, format="PNG", optimize=True)
            return out.getvalue()
    except Exception as exc:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Bilddatei beschädigt oder nicht decodierbar: {exc}",
        ) from exc


async def pruefe_auftragszugriff(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    auftrag_id: UUID,
    current_user: TokenPayload,
) -> Tuple[Auftrag, bool]:
    """Erzwingt mandantengerechte Auftrags-Isolation (need-to-know)."""
    ma = current_user.mitarbeiter
    if ma is None or not ma.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kein aktiver Mitarbeiter")
    if ma.rolle in GESPERRTE_BAUAKTE_ROLLEN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Kein Zugriff auf Auftrags-Bauakte / Projekt-Chat für diese Rolle",
        )

    auftrag = (
        await db.execute(
            select(Auftrag).where(Auftrag.tenant_id == tenant_id, Auftrag.id == auftrag_id)
        )
    ).scalar_one_or_none()
    if auftrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag nicht gefunden")

    if ma.rolle in BACKOFFICE_BAUAKTE_ROLLEN:
        return auftrag, True

    kolonnen_ids: Set[UUID] = set()
    if ma.kolonne_id:
        kolonnen_ids.add(ma.kolonne_id)
    km_rows = (
        await db.execute(
            select(KolonneMitglied.kolonne_id).where(
                KolonneMitglied.user_id == ma.id,
            )
        )
    ).scalars().all()
    kolonnen_ids.update(km_rows)

    if auftrag.kolonne_id and auftrag.kolonne_id in kolonnen_ids:
        return auftrag, False

    hat_buchung = (
        await db.execute(
            select(Zeitbuchung.id)
            .where(
                Zeitbuchung.tenant_id == tenant_id,
                Zeitbuchung.user_id == ma.id,
                Zeitbuchung.auftrag_id == auftrag_id,
                Zeitbuchung.is_storniert.is_(False),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if hat_buchung is not None:
        return auftrag, False

    if kolonnen_ids:
        hat_plan = (
            await db.execute(
                select(PlanEintrag.id)
                .where(
                    PlanEintrag.tenant_id == tenant_id,
                    PlanEintrag.auftrag_id == auftrag_id,
                    PlanEintrag.kolonne_id.in_(list(kolonnen_ids)),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if hat_plan is not None:
            return auftrag, False

    raise HTTPException(
        status.HTTP_403_FORBIDDEN,
        "Kein Zugriff auf diesen Auftrag (nicht Ihrer Kolonne oder Buchung zugewiesen)",
    )


async def speichere_dokument_direkt(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    auftrag_id: UUID,
    uploaded_by: Optional[UUID],
    filename: str,
    raw_bytes: bytes,
    sichtbarkeit: str = "intern",
    titel: Optional[str] = None,
    zeitbuchung_id: Optional[UUID] = None,
    regiebericht_id: Optional[UUID] = None,
    rendered_preview_bytes: Optional[bytes] = None,
    annotation_json: Optional[Any] = None,
    enthaelt_schwaerzung: bool = False,
) -> Tuple[AuftragDokument, AuftragAkteEintrag]:
    """Persistiert Dokument + Roh-Hash + Akten-Eintrag (auch fuer Seed nutzbar)."""
    mime, ext, datei_typ = sniff_magic(raw_bytes)
    clean_bytes = strip_exif_image(raw_bytes, mime) if datei_typ == "foto" else raw_bytes
    raw_sha = hashlib.sha256(clean_bytes).hexdigest()

    rel_dir = Path(str(tenant_id)) / str(auftrag_id)
    (bauakte_root() / rel_dir).mkdir(parents=True, exist_ok=True)
    raw_key = (rel_dir / f"{uuid4().hex}_raw{ext}").as_posix()
    _safe_path(raw_key).write_bytes(clean_bytes)

    preview_key: Optional[str] = None
    preview_sha: Optional[str] = None
    if rendered_preview_bytes is not None:
        p_mime, p_ext, p_typ = sniff_magic(rendered_preview_bytes)
        if p_typ != "foto":
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Vorschau muss Bild sein")
        clean_prev = strip_exif_image(rendered_preview_bytes, p_mime)
        preview_sha = hashlib.sha256(clean_prev).hexdigest()
        preview_key = (rel_dir / f"{uuid4().hex}_prev{p_ext}").as_posix()
        _safe_path(preview_key).write_bytes(clean_prev)

    sich = "kundenrelevant" if sichtbarkeit == "kundenrelevant" else "intern"
    dok = AuftragDokument(
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        uploaded_by=uploaded_by,
        zeitbuchung_id=zeitbuchung_id,
        regiebericht_id=regiebericht_id,
        datei_typ=datei_typ,
        datei_name=Path(filename or f"datei{ext}").name[:180],
        mime_type=mime,
        groesse_bytes=len(clean_bytes),
        raw_storage_key=raw_key,
        raw_sha256=raw_sha,
        preview_storage_key=preview_key,
        preview_sha256=preview_sha,
        annotation_json=annotation_json,
        enthaelt_schwaerzung=bool(enthaelt_schwaerzung),
        sichtbarkeit=sich,
        lesebestaetigungen_json=[],
    )
    db.add(dok)
    await db.flush()

    eintrag = AuftragAkteEintrag(
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        author_user_id=uploaded_by,
        typ="foto" if datei_typ == "foto" else "pdf_dokument",
        sichtbarkeit=sich,
        titel=(titel or dok.datei_name)[:200],
        inhalt_text=(
            "DSGVO-geschwärztes Beweisfoto abgelegt"
            if enthaelt_schwaerzung
            else ("Foto hochgeladen" if datei_typ == "foto" else "Bauplan / PDF abgelegt")
        ),
        dokument_id=dok.id,
        zeitbuchung_id=zeitbuchung_id,
        regiebericht_id=regiebericht_id,
    )
    db.add(eintrag)
    await db.flush()
    return dok, eintrag


async def erstelle_annotation(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    auftrag_id: UUID,
    dok_id: UUID,
    rendered_png_base64: str,
    annotation_json: Dict[str, Any],
    enthaelt_schwaerzung: bool,
    actor_user_id: UUID,
    actor_role: str,
) -> AuftragDokument:
    dok = (
        await db.execute(
            select(AuftragDokument).where(
                AuftragDokument.tenant_id == tenant_id,
                AuftragDokument.auftrag_id == auftrag_id,
                AuftragDokument.id == dok_id,
                AuftragDokument.is_storniert.is_(False),
            )
        )
    ).scalar_one_or_none()
    if dok is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dokument nicht gefunden")
    if dok.datei_typ != "foto":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Annotation nur auf Fotos möglich")

    payload = rendered_png_base64.split(",", 1)[-1].strip()
    try:
        raw_img = base64.b64decode(payload, validate=True)
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Ungültige Bilddaten: {exc}") from exc

    mime, ext, typ = sniff_magic(raw_img)
    if typ != "foto":
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Vorschau muss PNG/JPEG/WebP sein")
    clean_prev = strip_exif_image(raw_img, mime)

    rel_dir = Path(str(tenant_id)) / str(auftrag_id)
    (bauakte_root() / rel_dir).mkdir(parents=True, exist_ok=True)
    preview_key = (rel_dir / f"{uuid4().hex}_annotated{ext}").as_posix()
    _safe_path(preview_key).write_bytes(clean_prev)

    alt_schwaerz = bool(dok.enthaelt_schwaerzung)
    dok.preview_storage_key = preview_key
    dok.preview_sha256 = hashlib.sha256(clean_prev).hexdigest()
    dok.annotation_json = annotation_json
    if enthaelt_schwaerzung:
        dok.enthaelt_schwaerzung = True

    db.add(
        AuditChangeHistory(
            tenant_id=tenant_id,
            entity_type="auftrag_dokument",
            entity_id=str(dok.id),
            action="ANNOTATE",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason="Foto-Annotation / DSGVO-Schwärzung gespeichert",
            before_json={"enthaelt_schwaerzung": alt_schwaerz},
            after_json={
                "enthaelt_schwaerzung": bool(dok.enthaelt_schwaerzung),
                "preview_sha256": dok.preview_sha256,
                "raw_sha256": dok.raw_sha256,
            },
            changed_fields=["preview_storage_key", "enthaelt_schwaerzung"],
        )
    )
    await db.flush()
    return dok


def lade_dokument_bytes(
    dok: AuftragDokument, *, variant: str, actor_role: str
) -> Tuple[bytes, str, str]:
    """Liefert Datei-Bytes (`file` bevorzugt preview; `raw` sperrt DSGVO-geschwaerzte Fotos fuer Feldrollen)."""
    if variant == "raw":
        if dok.enthaelt_schwaerzung and actor_role not in BACKOFFICE_BAUAKTE_ROLLEN:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Rohbild enthält DSGVO-Schwärzung und ist für Feldrollen gesperrt",
            )
        pfad = _safe_path(dok.raw_storage_key)
        mime = dok.mime_type
    else:
        key = dok.preview_storage_key or dok.raw_storage_key
        pfad = _safe_path(key)
        mime = "image/png" if dok.preview_storage_key and key.endswith(".png") else dok.mime_type

    if not pfad.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dokumentdatei nicht auf Datenträger")
    return pfad.read_bytes(), mime, dok.datei_name


async def lade_bauakte_uebersicht(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    auftrag: Auftrag,
    is_backoffice: bool,
) -> Dict[str, Any]:
    eintraege = list(
        (
            await db.execute(
                select(AuftragAkteEintrag)
                .where(
                    AuftragAkteEintrag.tenant_id == tenant_id,
                    AuftragAkteEintrag.auftrag_id == auftrag.id,
                )
                .order_by(AuftragAkteEintrag.created_at_utc.desc())
            )
        )
        .scalars()
        .all()
    )
    dokumente = list(
        (
            await db.execute(
                select(AuftragDokument)
                .where(
                    AuftragDokument.tenant_id == tenant_id,
                    AuftragDokument.auftrag_id == auftrag.id,
                    AuftragDokument.is_storniert.is_(False),
                )
                .order_by(AuftragDokument.created_at_utc.desc())
            )
        )
        .scalars()
        .all()
    )
    regieberichte = list(
        (
            await db.execute(
                select(Regiebericht)
                .where(
                    Regiebericht.tenant_id == tenant_id,
                    Regiebericht.auftrag_id == auftrag.id,
                    Regiebericht.status != "storniert",
                )
                .order_by(Regiebericht.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    user_ids: Set[UUID] = set()
    for e in eintraege:
        if e.author_user_id:
            user_ids.add(e.author_user_id)
    for d in dokumente:
        if d.uploaded_by:
            user_ids.add(d.uploaded_by)
    namen: Dict[UUID, str] = {}
    if user_ids:
        ma_rows = (
            await db.execute(
                select(Mitarbeiter.id, Mitarbeiter.name).where(Mitarbeiter.id.in_(list(user_ids)))
            )
        ).all()
        namen = {uid: name for uid, name in ma_rows}

    dok_by_id = {d.id: d for d in dokumente}

    def _dok_dict(d: AuftragDokument) -> Dict[str, Any]:
        return {
            "id": str(d.id),
            "datei_typ": d.datei_typ,
            "datei_name": d.datei_name,
            "mime_type": d.mime_type,
            "groesse_bytes": d.groesse_bytes,
            "raw_sha256": d.raw_sha256,
            "preview_sha256": d.preview_sha256,
            "hat_preview": bool(d.preview_storage_key),
            "enthaelt_schwaerzung": bool(d.enthaelt_schwaerzung),
            "raw_gesperrt_fuer_rolle": bool(d.enthaelt_schwaerzung and not is_backoffice),
            "sichtbarkeit": d.sichtbarkeit,
            "annotation_json": d.annotation_json,
            "lesebestaetigungen": d.lesebestaetigungen_json or [],
            "uploaded_by_name": namen.get(d.uploaded_by, "Team") if d.uploaded_by else "System",
            "created_at_utc": d.created_at_utc.isoformat(),
        }

    return {
        "auftrag": {
            "id": str(auftrag.id),
            "name": auftrag.name,
            "nummer": auftrag.nummer,
            "kunde": auftrag.kunde,
            "adresse": auftrag.adresse,
            "status": auftrag.status,
            "typ": auftrag.typ,
            "start_datum": auftrag.start_datum.isoformat() if auftrag.start_datum else None,
            "ende_datum": auftrag.ende_datum.isoformat() if auftrag.ende_datum else None,
            # Kaufmaennische Werte nur fuer Backoffice, nie fuer Feldrollen
            "budget_stunden": (
                float(auftrag.budget_stunden)
                if is_backoffice and auftrag.budget_stunden is not None
                else None
            ),
            "is_backoffice": is_backoffice,
        },
        "eintraege": [
            {
                "id": str(e.id),
                "typ": e.typ,
                "sichtbarkeit": e.sichtbarkeit,
                "titel": e.titel,
                "inhalt_text": e.inhalt_text,
                "author_name": namen.get(e.author_user_id, "System") if e.author_user_id else "System",
                "dokument": _dok_dict(dok_by_id[e.dokument_id])
                if e.dokument_id and e.dokument_id in dok_by_id
                else None,
                "is_storniert": e.is_storniert,
                "storno_grund": e.storno_grund,
                "created_at_utc": e.created_at_utc.isoformat(),
            }
            for e in eintraege
        ],
        "dokumente": [_dok_dict(d) for d in dokumente],
        "regieberichte": [
            {
                "id": str(rb.id),
                "bericht_nummer": rb.bericht_nummer,
                "titel": rb.titel,
                "status": rb.status,
                "kunden_notiz": getattr(rb, "kunden_notiz", None),
                "unterschrift_zeitpunkt": (
                    rb.unterschrift_zeitpunkt.isoformat()
                    if rb.unterschrift_zeitpunkt
                    else None
                ),
                "created_at": rb.created_at.isoformat() if rb.created_at else None,
            }
            for rb in regieberichte
        ],
    }


async def nachricht_erstellen(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    auftrag_id: UUID,
    actor_user_id: UUID,
    actor_role: str,
    inhalt_text: str,
    sichtbarkeit: str = "intern",
    titel: Optional[str] = None,
) -> AuftragAkteEintrag:
    sich = "kundenrelevant" if sichtbarkeit == "kundenrelevant" else "intern"
    eintrag = AuftragAkteEintrag(
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        author_user_id=actor_user_id,
        typ="nachricht",
        sichtbarkeit=sich,
        titel=(titel or "").strip()[:200] or None,
        inhalt_text=inhalt_text.strip(),
    )
    db.add(eintrag)
    await db.flush()
    db.add(
        AuditChangeHistory(
            tenant_id=tenant_id,
            entity_type="auftrag_akte_eintrag",
            entity_id=str(eintrag.id),
            action="CREATE",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason=f"Bauakte-Nachricht ({sich})",
            before_json=None,
            after_json={"sichtbarkeit": sich, "titel": eintrag.titel},
            changed_fields=["inhalt_text", "sichtbarkeit"],
        )
    )
    await db.flush()
    return eintrag


async def lesebestaetigung_hinzufuegen(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    auftrag_id: UUID,
    dok_id: UUID,
    user_id: UUID,
    user_name: str,
) -> List[Dict[str, Any]]:
    dok = (
        await db.execute(
            select(AuftragDokument).where(
                AuftragDokument.tenant_id == tenant_id,
                AuftragDokument.auftrag_id == auftrag_id,
                AuftragDokument.id == dok_id,
                AuftragDokument.is_storniert.is_(False),
            )
        )
    ).scalar_one_or_none()
    if dok is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dokument nicht gefunden")
    liste = list(dok.lesebestaetigungen_json or [])
    if not any(str(item.get("user_id")) == str(user_id) for item in liste):
        liste.append(
            {
                "user_id": str(user_id),
                "name": user_name,
                "zeitpunkt_utc": datetime.now(timezone.utc).isoformat(),
            }
        )
        dok.lesebestaetigungen_json = liste
        await db.flush()
    return liste


async def eintrag_stornieren(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    auftrag_id: UUID,
    eintrag_id: UUID,
    actor_user_id: UUID,
    actor_role: str,
    is_backoffice: bool,
    grund: str,
) -> AuftragAkteEintrag:
    eintrag = (
        await db.execute(
            select(AuftragAkteEintrag).where(
                AuftragAkteEintrag.tenant_id == tenant_id,
                AuftragAkteEintrag.auftrag_id == auftrag_id,
                AuftragAkteEintrag.id == eintrag_id,
            )
        )
    ).scalar_one_or_none()
    if eintrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Eintrag nicht gefunden")
    if not is_backoffice and eintrag.author_user_id != actor_user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Nur eigene Einträge stornierbar")
    if eintrag.is_storniert:
        raise HTTPException(status.HTTP_409_CONFLICT, "Eintrag bereits storniert")

    eintrag.is_storniert = True
    eintrag.storniert_am = datetime.now(timezone.utc)
    eintrag.storniert_von = actor_user_id
    eintrag.storno_grund = grund.strip()
    db.add(
        AuditChangeHistory(
            tenant_id=tenant_id,
            entity_type="auftrag_akte_eintrag",
            entity_id=str(eintrag.id),
            action="STORNO",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason=eintrag.storno_grund,
            before_json={"is_storniert": False},
            after_json={"is_storniert": True},
            changed_fields=["is_storniert", "storno_grund"],
        )
    )
    await db.flush()
    return eintrag
