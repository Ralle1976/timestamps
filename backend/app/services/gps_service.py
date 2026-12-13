"""TimeStamps Backend - GPS Geo-Math, W3C/Fused-Klassifikation, RBAC-Sichtbarkeit & Routenauswertung."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
from typing import Dict, Iterable, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    DepartmentScope,
    assert_target_user_access,
    resolve_department_scope,
)
from app.core.auth import TokenPayload
from app.models.auftrag import Auftrag
from app.models.auftrag_standort import AuftragStandort
from app.models.tenant import TenantSettings
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.auftrag_standort_repo import AuftragStandortRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.gps import (
    GpsModus,
    GpsPolicyResponse,
    GpsSchichtAuswertungResponse,
    GpsSchichtStandortItem,
    GpsWegpunktItem,
)

EARTH_RADIUS_M = 6_371_000.0
DEFAULT_GREEN_M = 100
DEFAULT_YELLOW_M = 300
DEFAULT_MAX_ACCURACY_M = 150
MOBILE_GNSS_ACCURACY_THRESHOLD_M = 65.0
DESKTOP_GNSS_ACCURACY_THRESHOLD_M = 25.0

NON_COORDINATE_STATUSES = frozenset({
    "permission_denied",
    "signal_unavailable",
    "timeout",
    "not_supported",
    "skipped_by_user",
    "disabled_by_policy",
})


@dataclass(frozen=True)
class GpsResolvedCapture:
    gps_lat: Optional[float]
    gps_lng: Optional[float]
    gps_accuracy_m: Optional[float]
    gps_status: str
    gps_source_hint: str
    gps_platform: Optional[str]
    gps_zone_status: str
    distance_to_target_m: Optional[float]
    matched_standort_id: Optional[UUID]
    coords_stored: bool


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle Haversine distance between two WGS84 coordinates in meters."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(EARTH_RADIUS_M * c, 2)


def classify_gps_capture(
    *,
    lat: Optional[float],
    lng: Optional[float],
    accuracy_m: Optional[float],
    raw_status: Optional[str],
    raw_source_hint: Optional[str],
    platform: Optional[str],
    max_accuracy_m: int = DEFAULT_MAX_ACCURACY_M,
) -> Tuple[Optional[float], Optional[float], Optional[float], str, str, Optional[str]]:
    """Normalize client telemetry into honest W3C/Fused/iOS status & source_hint."""
    if lat is None or lng is None:
        status = raw_status if raw_status in NON_COORDINATE_STATUSES else "signal_unavailable"
        return None, None, accuracy_m, status, "unavailable", platform

    eff_platform = platform or "desktop"
    threshold = (
        MOBILE_GNSS_ACCURACY_THRESHOLD_M
        if eff_platform in ("android", "ios")
        else DESKTOP_GNSS_ACCURACY_THRESHOLD_M
    )
    if raw_source_hint == "fused_or_network_possible":
        source_hint = "fused_or_network_possible"
    elif accuracy_m is not None and accuracy_m <= threshold:
        source_hint = "gnss_candidate"
    else:
        source_hint = "fused_or_network_possible"

    if (
        source_hint == "gnss_candidate"
        and (accuracy_m is None or accuracy_m <= max_accuracy_m)
    ):
        status = "captured_high_accuracy"
    else:
        status = "captured_coarse_or_fused"

    return float(lat), float(lng), accuracy_m, status, source_hint, platform


def evaluate_geofence_zone(
    *,
    lat: Optional[float],
    lng: Optional[float],
    accuracy_m: Optional[float],
    standorte: Iterable[AuftragStandort],
    default_green_m: int = DEFAULT_GREEN_M,
    default_yellow_m: int = DEFAULT_YELLOW_M,
    max_accuracy_m: int = DEFAULT_MAX_ACCURACY_M,
) -> Tuple[str, Optional[float], Optional[UUID]]:
    """Evaluate distance to closest active site pin with accuracy-circle anti-false-red guard."""
    if lat is None or lng is None:
        return "unknown", None, None

    active = [s for s in standorte if getattr(s, "is_active", True)]
    if not active:
        return "unknown", None, None

    best_site: Optional[AuftragStandort] = None
    best_dist = float("inf")
    for site in active:
        dist = haversine_distance_m(lat, lng, float(site.lat), float(site.lng))
        if dist < best_dist or (
            dist == best_dist and getattr(site, "is_primary", False) and not getattr(best_site, "is_primary", False)
        ):
            best_dist = dist
            best_site = site

    assert best_site is not None
    eff_green = best_site.radius_green_m if best_site.radius_green_m is not None else default_green_m
    eff_yellow = best_site.radius_yellow_m if best_site.radius_yellow_m is not None else default_yellow_m
    if eff_yellow <= eff_green:
        eff_yellow = eff_green + 50

    if accuracy_m is not None and accuracy_m > max_accuracy_m:
        return "uncertain_accuracy", best_dist, best_site.id

    if (
        best_dist > eff_yellow
        and accuracy_m is not None
        and (best_dist - accuracy_m) <= eff_yellow
    ):
        # Confidence circle intersects the allowed tolerance zone: protect against false red.
        return "uncertain_accuracy", best_dist, best_site.id

    if best_dist <= eff_green:
        return "green", best_dist, best_site.id
    if best_dist <= eff_yellow:
        return "yellow", best_dist, best_site.id
    return "red", best_dist, best_site.id


def resolve_gps_visibility(
    settings_row: Optional[TenantSettings],
    scope: DepartmentScope,
    *,
    target_user_id: Optional[UUID] = None,
) -> bool:
    """Enforce admin visibility matrix combined with department/crew scope."""
    vis_admin = getattr(settings_row, "gps_sichtbar_admin", True) if settings_row else True
    vis_hr = getattr(settings_row, "gps_sichtbar_zentral_hr", True) if settings_row else True
    vis_mgr = getattr(settings_row, "gps_sichtbar_abteilungsleiter", True) if settings_row else True
    vis_self = getattr(settings_row, "gps_sichtbar_mitarbeiter_eigene", True) if settings_row else True

    if scope.role == "admin":
        return bool(vis_admin)
    if scope.role == "pruefer_readonly":
        return bool(vis_hr)
    if scope.role == "sachbearbeiter_lohn" and scope.is_tenant_wide:
        return bool(vis_hr)
    if scope.is_self_only:
        if target_user_id is not None and target_user_id != scope.user_id:
            return False
        return bool(vis_self)

    # Scoped managers (disponent, projektleiter, kolonnenfuehrer, scoped sachbearbeiter_lohn)
    if target_user_id is not None and target_user_id == scope.user_id:
        return bool(vis_mgr) or bool(vis_self)
    return bool(vis_mgr)


def has_gps_input(data) -> bool:
    return any(
        getattr(data, attr, None) is not None
        for attr in ("gps_lat", "gps_lng", "gps_status", "gps_accuracy_m", "gps_platform", "gps_source_hint")
    )


class GpsService:
    """Service coordinating GPS policy, geofencing, redaction, and shift route timeline."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def load_tenant_settings(self, tenant_id: UUID) -> Optional[TenantSettings]:
        return await TenantSettingsRepo(self.session).get(tenant_id=tenant_id)

    async def get_policy(self, *, tenant_id: UUID, current_user: TokenPayload) -> GpsPolicyResponse:
        row = await self.load_tenant_settings(tenant_id)
        addon_aktiv = bool(getattr(row, "gps_addon_aktiv", False)) if row else False
        modus: GpsModus = getattr(row, "gps_modus", "optional") if row else "optional"
        green_m = int(getattr(row, "gps_default_radius_green_m", DEFAULT_GREEN_M) or DEFAULT_GREEN_M) if row else DEFAULT_GREEN_M
        yellow_m = int(getattr(row, "gps_default_radius_yellow_m", DEFAULT_YELLOW_M) or DEFAULT_YELLOW_M) if row else DEFAULT_YELLOW_M
        max_acc = int(getattr(row, "gps_max_accuracy_m", DEFAULT_MAX_ACCURACY_M) or DEFAULT_MAX_ACCURACY_M) if row else DEFAULT_MAX_ACCURACY_M

        can_own = True
        can_team = False
        if getattr(current_user, "mitarbeiter", None) is not None:
            scope = await resolve_department_scope(self.session, current_user)
            can_own = resolve_gps_visibility(row, scope, target_user_id=scope.user_id)
            can_team = (not scope.is_self_only) and resolve_gps_visibility(row, scope)

        return GpsPolicyResponse(
            gps_addon_aktiv=addon_aktiv,
            gps_modus=modus,
            effective_enabled=addon_aktiv and modus != "aus",
            default_radius_green_m=green_m,
            default_radius_yellow_m=yellow_m,
            max_accuracy_m=max_acc,
            can_view_own_map=can_own,
            can_view_team_map=can_team,
        )

    async def process_stamp_gps(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: Optional[UUID],
        data,
    ) -> GpsResolvedCapture:
        row = await self.load_tenant_settings(tenant_id)
        if row is not None and (not row.gps_addon_aktiv or row.gps_modus == "aus"):
            return GpsResolvedCapture(
                gps_lat=None,
                gps_lng=None,
                gps_accuracy_m=None,
                gps_status="disabled_by_policy",
                gps_source_hint="unavailable",
                gps_platform=getattr(data, "gps_platform", None),
                gps_zone_status="unknown",
                distance_to_target_m=None,
                matched_standort_id=None,
                coords_stored=False,
            )

        green_m = int(getattr(row, "gps_default_radius_green_m", DEFAULT_GREEN_M) or DEFAULT_GREEN_M) if row else DEFAULT_GREEN_M
        yellow_m = int(getattr(row, "gps_default_radius_yellow_m", DEFAULT_YELLOW_M) or DEFAULT_YELLOW_M) if row else DEFAULT_YELLOW_M
        max_acc = int(getattr(row, "gps_max_accuracy_m", DEFAULT_MAX_ACCURACY_M) or DEFAULT_MAX_ACCURACY_M) if row else DEFAULT_MAX_ACCURACY_M

        lat, lng, acc, status_val, source_hint, platform = classify_gps_capture(
            lat=float(data.gps_lat) if getattr(data, "gps_lat", None) is not None else None,
            lng=float(data.gps_lng) if getattr(data, "gps_lng", None) is not None else None,
            accuracy_m=float(data.gps_accuracy_m) if getattr(data, "gps_accuracy_m", None) is not None else None,
            raw_status=getattr(data, "gps_status", None),
            raw_source_hint=getattr(data, "gps_source_hint", None),
            platform=getattr(data, "gps_platform", None),
            max_accuracy_m=max_acc,
        )

        standorte: List[AuftragStandort] = []
        if lat is not None and lng is not None and auftrag_id is not None:
            standorte = await AuftragStandortRepo(self.session).list_for_auftrag(
                tenant_id=tenant_id, auftrag_id=auftrag_id, nur_aktive=True
            )

        zone_status, dist_m, matched_id = evaluate_geofence_zone(
            lat=lat,
            lng=lng,
            accuracy_m=acc,
            standorte=standorte,
            default_green_m=green_m,
            default_yellow_m=yellow_m,
            max_accuracy_m=max_acc,
        )
        return GpsResolvedCapture(
            gps_lat=lat,
            gps_lng=lng,
            gps_accuracy_m=acc,
            gps_status=status_val,
            gps_source_hint=source_hint,
            gps_platform=platform,
            gps_zone_status=zone_status,
            distance_to_target_m=dist_m,
            matched_standort_id=matched_id,
            coords_stored=(lat is not None and lng is not None),
        )

    async def build_schicht_auswertung(
        self,
        *,
        current_user: TokenPayload,
        tenant_id: UUID,
        target_user_id: UUID,
        von_dt: datetime,
        bis_dt: datetime,
    ) -> GpsSchichtAuswertungResponse:
        scope = await resolve_department_scope(self.session, current_user)
        target_emp = await assert_target_user_access(
            self.session, scope, target_user_id, for_write=False
        )
        settings_row = await self.load_tenant_settings(tenant_id)
        addon_aktiv = bool(getattr(settings_row, "gps_addon_aktiv", False)) if settings_row else False
        modus: GpsModus = getattr(settings_row, "gps_modus", "optional") if settings_row else "optional"
        green_m = int(getattr(settings_row, "gps_default_radius_green_m", DEFAULT_GREEN_M) or DEFAULT_GREEN_M) if settings_row else DEFAULT_GREEN_M
        yellow_m = int(getattr(settings_row, "gps_default_radius_yellow_m", DEFAULT_YELLOW_M) or DEFAULT_YELLOW_M) if settings_row else DEFAULT_YELLOW_M
        max_acc = int(getattr(settings_row, "gps_max_accuracy_m", DEFAULT_MAX_ACCURACY_M) or DEFAULT_MAX_ACCURACY_M) if settings_row else DEFAULT_MAX_ACCURACY_M

        sichtbar = resolve_gps_visibility(settings_row, scope, target_user_id=target_user_id)
        redacted = not sichtbar

        ze_rows = list(
            (
                await self.session.execute(
                    select(Zeiteintrag)
                    .where(Zeiteintrag.tenant_id == tenant_id)
                    .where(Zeiteintrag.user_id == target_user_id)
                    .where(Zeiteintrag.is_storniert.is_(False))
                    .where(Zeiteintrag.timestamp >= von_dt)
                    .where(Zeiteintrag.timestamp <= bis_dt)
                    .order_by(Zeiteintrag.timestamp.asc())
                )
            ).scalars().all()
        )
        zb_rows = list(
            (
                await self.session.execute(
                    select(Zeitbuchung)
                    .where(Zeitbuchung.tenant_id == tenant_id)
                    .where(Zeitbuchung.user_id == target_user_id)
                    .where(Zeitbuchung.is_storniert.is_(False))
                    .where(
                        or_(
                            (Zeitbuchung.start_zeit >= von_dt) & (Zeitbuchung.start_zeit <= bis_dt),
                            (Zeitbuchung.end_zeit.isnot(None))
                            & (Zeitbuchung.end_zeit >= von_dt)
                            & (Zeitbuchung.end_zeit <= bis_dt),
                        )
                    )
                    .order_by(Zeitbuchung.start_zeit.asc())
                )
            ).scalars().all()
        )

        auftrag_ids = list(
            {z.auftrag_id for z in ze_rows if z.auftrag_id is not None}
            | {b.auftrag_id for b in zb_rows if b.auftrag_id is not None}
        )
        auftrag_names: Dict[UUID, str] = {}
        if auftrag_ids:
            a_rows = (
                await self.session.execute(
                    select(Auftrag.id, Auftrag.name).where(
                        Auftrag.tenant_id == tenant_id, Auftrag.id.in_(auftrag_ids)
                    )
                )
            ).all()
            auftrag_names = {aid: name for aid, name in a_rows}

        standort_map = await AuftragStandortRepo(self.session).list_for_auftraege(
            tenant_id=tenant_id, auftrag_ids=auftrag_ids, nur_aktive=True
        )
        standort_by_id: Dict[UUID, AuftragStandort] = {
            s.id: s for sites in standort_map.values() for s in sites
        }

        raw_points: List[GpsWegpunktItem] = []

        def _is_fused_warn(status_val: Optional[str], src_hint: Optional[str], zone_val: Optional[str], acc_val: Optional[float]) -> bool:
            return bool(
                src_hint == "fused_or_network_possible"
                or status_val == "captured_coarse_or_fused"
                or zone_val == "uncertain_accuracy"
                or (acc_val is not None and acc_val > max_acc)
            )

        for e in ze_rows:
            acc = float(e.gps_accuracy_m) if e.gps_accuracy_m is not None else None
            zone_val = getattr(e, "gps_zone_status", None)
            src_hint = getattr(e, "gps_source_hint", None)
            status_val = getattr(e, "gps_status", None)
            matched_id = getattr(e, "matched_standort_id", None)
            raw_points.append(
                GpsWegpunktItem(
                    id=f"ze-{e.id}",
                    quelle="zeiteintrag",
                    ereignis_typ=e.typ,
                    timestamp=e.timestamp,
                    auftrag_id=e.auftrag_id,
                    auftrag_name=auftrag_names.get(e.auftrag_id) if e.auftrag_id else None,
                    notiz=e.notiz,
                    gps_lat=None if redacted else (float(e.gps_lat) if e.gps_lat is not None else None),
                    gps_lng=None if redacted else (float(e.gps_lng) if e.gps_lng is not None else None),
                    gps_accuracy_m=None if redacted else acc,
                    gps_status=status_val,
                    gps_source_hint=src_hint,
                    gps_platform=getattr(e, "gps_platform", None),
                    gps_zone_status=zone_val,
                    distance_to_target_m=(
                        None if redacted else (float(e.distance_to_target_m) if e.distance_to_target_m is not None else None)
                    ),
                    matched_standort_id=None if redacted else matched_id,
                    matched_standort_name=(
                        None if redacted or matched_id is None or matched_id not in standort_by_id
                        else standort_by_id[matched_id].name
                    ),
                    fused_warning=_is_fused_warn(status_val, src_hint, zone_val, acc),
                    gps_redacted=redacted,
                    event_timezone=getattr(e, "event_timezone", None),
                )
            )

        for b in zb_rows:
            if von_dt <= b.start_zeit <= bis_dt:
                s_acc = float(b.start_gps_accuracy_m) if b.start_gps_accuracy_m is not None else None
                s_matched = getattr(b, "start_matched_standort_id", None)
                raw_points.append(
                    GpsWegpunktItem(
                        id=f"zbs-{b.id}",
                        quelle="zeitbuchung_start",
                        ereignis_typ="auftragswechsel_start",
                        timestamp=b.start_zeit,
                        auftrag_id=b.auftrag_id,
                        auftrag_name=auftrag_names.get(b.auftrag_id),
                        notiz=b.intern_notiz or b.notiz,
                        gps_lat=None if redacted else (float(b.start_gps_lat) if b.start_gps_lat is not None else None),
                        gps_lng=None if redacted else (float(b.start_gps_lng) if b.start_gps_lng is not None else None),
                        gps_accuracy_m=None if redacted else s_acc,
                        gps_status=b.start_gps_status,
                        gps_source_hint=b.start_gps_source_hint,
                        gps_platform=b.start_gps_platform,
                        gps_zone_status=b.start_gps_zone_status,
                        distance_to_target_m=(
                            None if redacted else (float(b.start_distance_to_target_m) if b.start_distance_to_target_m is not None else None)
                        ),
                        matched_standort_id=None if redacted else s_matched,
                        matched_standort_name=(
                            None if redacted or s_matched is None or s_matched not in standort_by_id
                            else standort_by_id[s_matched].name
                        ),
                        fused_warning=_is_fused_warn(b.start_gps_status, b.start_gps_source_hint, b.start_gps_zone_status, s_acc),
                        gps_redacted=redacted,
                    )
                )
            if b.end_zeit is not None and von_dt <= b.end_zeit <= bis_dt and (
                b.end_gps_lat is not None or b.end_gps_status is not None
            ):
                e_acc = float(b.end_gps_accuracy_m) if b.end_gps_accuracy_m is not None else None
                e_matched = getattr(b, "end_matched_standort_id", None)
                raw_points.append(
                    GpsWegpunktItem(
                        id=f"zbe-{b.id}",
                        quelle="zeitbuchung_ende",
                        ereignis_typ="auftragswechsel_ende",
                        timestamp=b.end_zeit,
                        auftrag_id=b.auftrag_id,
                        auftrag_name=auftrag_names.get(b.auftrag_id),
                        notiz=b.intern_notiz or b.notiz,
                        gps_lat=None if redacted else (float(b.end_gps_lat) if b.end_gps_lat is not None else None),
                        gps_lng=None if redacted else (float(b.end_gps_lng) if b.end_gps_lng is not None else None),
                        gps_accuracy_m=None if redacted else e_acc,
                        gps_status=b.end_gps_status,
                        gps_source_hint=b.end_gps_source_hint,
                        gps_platform=b.end_gps_platform,
                        gps_zone_status=b.end_gps_zone_status,
                        distance_to_target_m=(
                            None if redacted else (float(b.end_distance_to_target_m) if b.end_distance_to_target_m is not None else None)
                        ),
                        matched_standort_id=None if redacted else e_matched,
                        matched_standort_name=(
                            None if redacted or e_matched is None or e_matched not in standort_by_id
                            else standort_by_id[e_matched].name
                        ),
                        fused_warning=_is_fused_warn(b.end_gps_status, b.end_gps_source_hint, b.end_gps_zone_status, e_acc),
                        gps_redacted=redacted,
                    )
                )

        raw_points.sort(key=lambda item: item.timestamp)

        prev_coords: Optional[Tuple[float, float]] = None
        total_dist = 0.0
        fused_count = 0
        zone_summary: Dict[str, int] = {}
        for item in raw_points:
            if item.fused_warning:
                fused_count += 1
            if item.gps_zone_status:
                zone_summary[item.gps_zone_status] = zone_summary.get(item.gps_zone_status, 0) + 1
            if not redacted and item.gps_lat is not None and item.gps_lng is not None:
                if prev_coords is not None:
                    seg = haversine_distance_m(prev_coords[0], prev_coords[1], item.gps_lat, item.gps_lng)
                    item.segment_distance_from_prev_m = seg
                    total_dist += seg
                prev_coords = (item.gps_lat, item.gps_lng)

        standort_items: List[GpsSchichtStandortItem] = []
        if not redacted:
            for sites in standort_map.values():
                for s in sites:
                    standort_items.append(
                        GpsSchichtStandortItem(
                            id=s.id,
                            auftrag_id=s.auftrag_id,
                            auftrag_name=auftrag_names.get(s.auftrag_id, "Auftrag"),
                            name=s.name,
                            adresse=s.adresse,
                            lat=float(s.lat),
                            lng=float(s.lng),
                            effective_radius_green_m=s.radius_green_m if s.radius_green_m is not None else green_m,
                            effective_radius_yellow_m=s.radius_yellow_m if s.radius_yellow_m is not None else yellow_m,
                            is_primary=s.is_primary,
                        )
                    )

        full_name = (
            f"{target_emp.vorname or ''} {target_emp.nachname or ''}".strip()
            or getattr(target_emp, "name", None)
            or target_emp.email
        )
        return GpsSchichtAuswertungResponse(
            user_id=target_user_id,
            user_name=full_name,
            abteilung=getattr(target_emp, "abteilung", None),
            von=von_dt,
            bis=bis_dt,
            gps_addon_aktiv=addon_aktiv,
            gps_modus=modus,
            gps_sichtbar=sichtbar,
            gps_redacted=redacted,
            max_accuracy_m=max_acc,
            default_radius_green_m=green_m,
            default_radius_yellow_m=yellow_m,
            wegpunkte=raw_points,
            standorte=standort_items,
            total_route_distance_m=round(total_dist, 2),
            fused_warning_count=fused_count,
            zone_summary=zone_summary,
        )
