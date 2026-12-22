"""Fachlogik fuer Antraege: Feiertags-/Zeitmodell-Vorschau, Kontingent & Gegenvorschlag."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re
from typing import Any, Dict, List, Optional
import uuid

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import ADMIN_ROLES, TokenPayload
from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import WOCHENTAGE
from app.models.schemas import MAX_ABWESENHEIT_TAGE, AntragResponse, AntragTyp
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services import urlaubskonto_service
from app.services.feiertagskalender import (
    FeiertagInfo,
    _normalisiere_region,
    feiertage_bundesweit,
    feiertage_fuer_jahr,
    region_gueltig,
)
from app.services.zeitmodell_service import tages_soll

_DEFAULT_ARBEITSTAGE = frozenset({0, 1, 2, 3, 4})
_DEFAULT_TAGES_SOLL = Decimal("8.00")


class FeiertagImZeitraumItem(BaseModel):
    datum: str
    bezeichnung: str
    halber_tag: bool


class VorschauTageResponse(BaseModel):
    von_datum: date
    bis_datum: date
    arbeitstage_netto: float
    kalender_tage: int
    feiertage_im_zeitraum: List[FeiertagImZeitraumItem]
    betriebsferien_tage: float
    geschaetzte_stunden: float
    zeitmodell_name: Optional[str] = None
    wochen_arbeitstage: List[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])


class AntragGegenvorschlagRequest(BaseModel):
    von_datum: date
    bis_datum: date
    typ: Optional[AntragTyp] = None
    grund: str = Field(..., min_length=5, max_length=1000)

    @field_validator("grund")
    @classmethod
    def _clean_grund(cls, v: str) -> str:
        cleaned = re.sub(r"<[^>]+>", "", v).strip()
        if len(cleaned) < 5:
            raise ValueError("Begruendung muss mindestens 5 Zeichen enthalten")
        return cleaned

    @model_validator(mode="after")
    def _check_dates(self) -> "AntragGegenvorschlagRequest":
        if self.bis_datum < self.von_datum:
            raise ValueError("bis_datum darf nicht vor von_datum liegen")
        if (self.bis_datum - self.von_datum).days + 1 > MAX_ABWESENHEIT_TAGE:
            raise ValueError(f"Zeitraum max. {MAX_ABWESENHEIT_TAGE} Tage")
        return self


class AntragGegenvorschlagAnnehmenRequest(BaseModel):
    notiz: Optional[str] = Field(None, max_length=1000)

    @field_validator("notiz")
    @classmethod
    def _clean_notiz(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return re.sub(r"<[^>]+>", "", v).strip() or None


class AntragGegenvorschlagAblehnenRequest(BaseModel):
    grund: Optional[str] = Field(None, max_length=1000)

    @field_validator("grund")
    @classmethod
    def _clean_grund(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return re.sub(r"<[^>]+>", "", v).strip() or None


def ist_admin_user(current_user: TokenPayload) -> bool:
    mitarbeiter = getattr(current_user, "mitarbeiter", None)
    return bool(
        mitarbeiter
        and getattr(mitarbeiter, "is_active", True)
        and getattr(mitarbeiter, "rolle", None) in ADMIN_ROLES
    )


def antrag_audit_dict(antrag: Antrag) -> dict:
    return {
        "typ": antrag.typ,
        "von_datum": antrag.von_datum,
        "bis_datum": antrag.bis_datum,
        "dauer_stunden": antrag.dauer_stunden,
        "grund": antrag.grund,
        "status": antrag.status,
        "genehmigt_von": antrag.genehmigt_von,
        "genehmigt_am": antrag.genehmigt_am,
        "ablehnungsgrund": antrag.ablehnungsgrund,
        "storniert_von": getattr(antrag, "storniert_von", None),
        "storniert_am": getattr(antrag, "storniert_am", None),
        "storno_grund": getattr(antrag, "storno_grund", None),
        "gegenvorschlag_von_datum": getattr(antrag, "gegenvorschlag_von_datum", None),
        "gegenvorschlag_bis_datum": getattr(antrag, "gegenvorschlag_bis_datum", None),
        "gegenvorschlag_typ": getattr(antrag, "gegenvorschlag_typ", None),
        "gegenvorschlag_grund": getattr(antrag, "gegenvorschlag_grund", None),
        "gegenvorschlag_von": getattr(antrag, "gegenvorschlag_von", None),
        "gegenvorschlag_am": getattr(antrag, "gegenvorschlag_am", None),
    }


def antrag_response(
    antrag: Antrag,
    *,
    warnungen: Optional[List[str]] = None,
    efzg_hinweis: Optional[Dict[str, Any]] = None,
) -> AntragResponse:
    return AntragResponse(
        id=antrag.id,
        typ=antrag.typ,
        von_datum=antrag.von_datum,
        bis_datum=antrag.bis_datum,
        dauer_stunden=float(antrag.dauer_stunden) if antrag.dauer_stunden is not None else None,
        grund=antrag.grund,
        status=antrag.status,
        genehmigt_von=antrag.genehmigt_von,
        genehmigt_am=antrag.genehmigt_am,
        ablehnungsgrund=antrag.ablehnungsgrund,
        storniert_von=getattr(antrag, "storniert_von", None),
        storniert_am=getattr(antrag, "storniert_am", None),
        storno_grund=getattr(antrag, "storno_grund", None),
        gegenvorschlag_von_datum=getattr(antrag, "gegenvorschlag_von_datum", None),
        gegenvorschlag_bis_datum=getattr(antrag, "gegenvorschlag_bis_datum", None),
        gegenvorschlag_typ=getattr(antrag, "gegenvorschlag_typ", None),
        gegenvorschlag_grund=getattr(antrag, "gegenvorschlag_grund", None),
        gegenvorschlag_von=getattr(antrag, "gegenvorschlag_von", None),
        gegenvorschlag_am=getattr(antrag, "gegenvorschlag_am", None),
        warnungen=list(warnungen or []),
        efzg_hinweis=efzg_hinweis,
        created_at=antrag.created_at,
    )


async def _lade_mitarbeiter_zeitmodelle(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    mitarbeiter_id: Optional[uuid.UUID],
    von_datum: date,
    bis_datum: date,
) -> list[tuple[Any, Any]]:
    if mitarbeiter_id is None:
        return []
    try:
        res = await db.execute(
            select(MitarbeiterZeitmodell, Zeitmodell)
            .join(Zeitmodell, MitarbeiterZeitmodell.zeitmodell_id == Zeitmodell.id)
            .where(
                MitarbeiterZeitmodell.tenant_id == tenant_id,
                MitarbeiterZeitmodell.mitarbeiter_id == mitarbeiter_id,
                Zeitmodell.tenant_id == tenant_id,
                Zeitmodell.is_active.is_(True),
                MitarbeiterZeitmodell.gueltig_von <= bis_datum,
                or_(
                    MitarbeiterZeitmodell.gueltig_bis.is_(None),
                    MitarbeiterZeitmodell.gueltig_bis >= von_datum,
                ),
            )
            .order_by(MitarbeiterZeitmodell.gueltig_von.desc())
        )
        rows = res.all()
    except (TypeError, AttributeError):
        return []

    valid: list[tuple[Any, Any]] = []
    for row in rows:
        if isinstance(row, tuple) or (hasattr(row, "__len__") and not isinstance(row, (str, bytes)) and len(row) == 2):
            mz, zm = row[0], row[1]
            if hasattr(mz, "gueltig_von") and hasattr(zm, "typ") and isinstance(getattr(zm, "konfiguration", None), dict):
                valid.append((mz, zm))
    return valid


def _arbeitstage_aus_zeitmodell(zm: Any) -> Optional[frozenset[int]]:
    konfig = getattr(zm, "konfiguration", None) or {}
    tage = konfig.get("arbeitstage")
    if isinstance(tage, (list, tuple, set, frozenset)) and tage:
        indizes = {WOCHENTAGE.index(t) for t in tage if t in WOCHENTAGE}
        if indizes:
            return frozenset(indizes)
    return None


async def lade_jahres_kontext(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    jahr: int,
    *,
    region: Optional[str] = None,
    urlaubskonto_svc: Any = urlaubskonto_service,
) -> tuple[frozenset[int], list[FeiertagInfo], list[tuple[date, date]]]:
    arbeitstage_set: Optional[frozenset[int]] = None
    feiertage: list[FeiertagInfo] = []
    betriebsferien: list[tuple[date, date]] = []

    try:
        kontext = await urlaubskonto_svc.konto_kontext(db, tenant_id, jahr)
        if isinstance(kontext, dict):
            raw_at = kontext.get("arbeitstage_set")
            if isinstance(raw_at, (frozenset, set)):
                arbeitstage_set = frozenset(raw_at)
            raw_ft = kontext.get("feiertage")
            if isinstance(raw_ft, list):
                feiertage = [f for f in raw_ft if isinstance(f, FeiertagInfo)]
            raw_bf = kontext.get("betriebsferien")
            if isinstance(raw_bf, list):
                betriebsferien = list(raw_bf)
    except (TypeError, AttributeError):
        pass

    if arbeitstage_set is None:
        arbeitstage_set = _DEFAULT_ARBEITSTAGE

    if region:
        norm = _normalisiere_region(region)
        if not region_gueltig(norm):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail=f"Unbekannte Feiertagsregion: {region}",
            )
        vorhandene = {f.datum for f in feiertage}
        for ft in feiertage_fuer_jahr(norm, jahr):
            if ft.datum not in vorhandene:
                feiertage.append(ft)
    elif not feiertage:
        feiertage = feiertage_bundesweit(jahr)

    return arbeitstage_set, feiertage, betriebsferien


async def tages_soll_laden(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    kalender_repo_cls: Any = ArbeitszeitkalenderRepo,
) -> Decimal:
    try:
        kalender = await kalender_repo_cls(db).get_kalender(tenant_id=tenant_id)
        cand = getattr(kalender, "tages_soll", None) if kalender is not None else None
        if (
            isinstance(cand, (Decimal, int, float))
            and not isinstance(cand, bool)
            and Decimal(str(cand)) > 0
        ):
            return Decimal(str(cand))
    except (TypeError, AttributeError):
        pass
    return _DEFAULT_TAGES_SOLL


def _match_modell_fuer_tag(mz_rows: list[tuple[Any, Any]], tag: date) -> Optional[Any]:
    return next(
        (
            zm
            for mz, zm in mz_rows
            if mz.gueltig_von <= tag and (mz.gueltig_bis is None or mz.gueltig_bis >= tag)
        ),
        None,
    )


async def berechne_abwesenheit(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    von_datum: date,
    bis_datum: date,
    *,
    region: Optional[str] = None,
    mitarbeiter_id: Optional[uuid.UUID] = None,
    urlaubskonto_svc: Any = urlaubskonto_service,
    kalender_repo_cls: Any = ArbeitszeitkalenderRepo,
) -> dict:
    """Compute net working days, holidays, Betriebsferien, and target hours (incl. Zeitmodell)."""
    if (bis_datum - von_datum).days + 1 > MAX_ABWESENHEIT_TAGE:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Zeitraum max. {MAX_ABWESENHEIT_TAGE} Tage",
        )
    mz_rows = await _lade_mitarbeiter_zeitmodelle(
        db, tenant_id, mitarbeiter_id, von_datum, bis_datum
    )
    prim_zm = mz_rows[0][1] if mz_rows else None
    zm_arbeitstage = _arbeitstage_aus_zeitmodell(prim_zm) if prim_zm is not None else None

    netto_gesamt = Decimal("0")
    ferien_tage_gesamt = Decimal("0")
    stunden_gesamt = Decimal("0")
    tage_je_jahr: Dict[int, Decimal] = {}
    feiertage_treffer: Dict[date, FeiertagInfo] = {}
    effektive_arbeitstage: frozenset[int] = zm_arbeitstage or _DEFAULT_ARBEITSTAGE

    fallback_soll: Optional[Decimal] = None

    for jahr in range(von_datum.year, bis_datum.year + 1):
        sub_von = max(von_datum, date(jahr, 1, 1))
        sub_bis = min(bis_datum, date(jahr, 12, 31))
        base_at, feiertage, betriebsferien = await lade_jahres_kontext(
            db, tenant_id, jahr, region=region, urlaubskonto_svc=urlaubskonto_svc
        )
        arbeitstage_set = zm_arbeitstage or base_at
        effektive_arbeitstage = arbeitstage_set

        kontext_ohne_ferien = {
            "arbeitstage_set": arbeitstage_set,
            "feiertage": feiertage,
            "betriebsferien": [],
        }
        kontext_voll = {
            "arbeitstage_set": arbeitstage_set,
            "feiertage": feiertage,
            "betriebsferien": betriebsferien,
        }
        ohne_ferien = urlaubskonto_svc.arbeitstage_im_zeitraum(
            sub_von, sub_bis, kontext_ohne_ferien
        )
        netto_y = urlaubskonto_svc.arbeitstage_im_zeitraum(
            sub_von, sub_bis, kontext_voll
        )
        tage_je_jahr[jahr] = netto_y
        netto_gesamt += netto_y
        ferien_tage_gesamt += ohne_ferien - netto_y
        for ft in feiertage:
            if sub_von <= ft.datum <= sub_bis:
                feiertage_treffer[ft.datum] = ft

        if mz_rows:
            ft_by_date = {ft.datum: ft for ft in feiertage}
            for offset in range((sub_bis - sub_von).days + 1):
                cursor = sub_von + timedelta(days=offset)
                zm = _match_modell_fuer_tag(mz_rows, cursor)
                day_at = (_arbeitstage_aus_zeitmodell(zm) if zm is not None else None) or arbeitstage_set
                in_ferien = any(b_von <= cursor <= b_bis for b_von, b_bis in betriebsferien)
                ft_info = ft_by_date.get(cursor)
                if cursor.weekday() not in day_at or in_ferien:
                    gewicht = Decimal("0")
                elif ft_info is not None:
                    gewicht = Decimal("0.5") if ft_info.halber_tag else Decimal("0")
                else:
                    gewicht = Decimal("1")
                if gewicht > 0:
                    if zm is not None:
                        konfig_ohne_bl = {**(zm.konfiguration or {}), "bundesland": None}
                        day_hours = tages_soll(zm.typ, konfig_ohne_bl, cursor)
                    else:
                        if fallback_soll is None:
                            fallback_soll = await tages_soll_laden(db, tenant_id, kalender_repo_cls=kalender_repo_cls)
                        day_hours = fallback_soll
                    stunden_gesamt += gewicht * day_hours

    if not mz_rows:
        tages_soll_val = await tages_soll_laden(db, tenant_id, kalender_repo_cls=kalender_repo_cls)
        stunden_gesamt = netto_gesamt * tages_soll_val

    geschaetzte_stunden = stunden_gesamt.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    feiertage_liste = [
        FeiertagImZeitraumItem(
            datum=ft.datum.isoformat(),
            bezeichnung=ft.bezeichnung,
            halber_tag=ft.halber_tag,
        )
        for ft in sorted(feiertage_treffer.values(), key=lambda item: item.datum)
    ]
    return {
        "arbeitstage_netto": netto_gesamt,
        "kalender_tage": (bis_datum - von_datum).days + 1,
        "feiertage_im_zeitraum": feiertage_liste,
        "betriebsferien_tage": ferien_tage_gesamt,
        "geschaetzte_stunden": geschaetzte_stunden,
        "tage_je_jahr": tage_je_jahr,
        "zeitmodell_name": getattr(prim_zm, "name", None) if prim_zm is not None else None,
        "wochen_arbeitstage": sorted(effektive_arbeitstage),
    }


async def pruefe_urlaubskontingent(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    tage_je_jahr: Dict[int, Decimal],
    *,
    urlaubskonto_svc: Any = urlaubskonto_service,
) -> None:
    for jahr, netto_y in tage_je_jahr.items():
        if netto_y <= 0:
            continue
        konto = await urlaubskonto_svc.konto_holen(db, tenant_id, user_id, jahr)
        if konto is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail=f"Kein Urlaubskonto für Jahr {jahr} vorhanden. Bitte Konto anlegen lassen.",
            )
        if (
            isinstance(getattr(konto, "jahr", None), int)
            and not isinstance(getattr(konto, "jahr", None), bool)
        ):
            stand = await urlaubskonto_svc.konto_stand(db, tenant_id, konto)
            verbleibend = Decimal(str(stand["verbleibend_tage"]))
            if netto_y > verbleibend:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Nicht genügend Resturlaub für {jahr}: "
                        f"angefragt {netto_y} Tage, verfügbar {verbleibend} Tage"
                    ),
                )
