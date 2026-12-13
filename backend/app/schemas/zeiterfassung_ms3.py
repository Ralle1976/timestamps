"""Additive Response-Schemas fuer Zeiteintraege (MS3).

`app/models/schemas.py` ist der historisch gewachsene Sammelpunkt und bereits
ueber der Groessen-Grenze. Neue Felder kommen deshalb hier als Erweiterung
dazu, statt die Sammeldatei weiter wachsen zu lassen. Die Basisklasse bleibt
der Vertrag fuer bestehende Clients; die Zusatzfelder sind optional.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from app.models.schemas import ZeitEintragResponse


class ZeitEintragDetailResponse(ZeitEintragResponse):
    """Zeiteintrag inkl. GoBD-Provenienz (Herkunft, Klon-/Korrekturbezug & Sync-Drift)."""

    herkunft: Optional[str] = None
    geklont_von_zeiteintrag_id: Optional[UUID] = None
    korrektur_von_id: Optional[UUID] = None
    erstellt_von_user_id: Optional[UUID] = None
    occurred_at_utc: Optional[datetime] = None
    server_received_at_utc: Optional[datetime] = None
    event_timezone: Optional[str] = None
    client_clock_drift_sec: Optional[int] = None
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    gps_accuracy_m: Optional[float] = None
    gps_status: Optional[str] = None
    gps_source_hint: Optional[str] = None
    gps_platform: Optional[str] = None
    gps_zone_status: Optional[str] = None
    distance_to_target_m: Optional[float] = None
    matched_standort_id: Optional[UUID] = None
    gps_redacted: bool = False
