"""GPS & OpenStreetMap Add-on: Tenant-Konfiguration, Auftrags-Standorte, Stempel-Wegpunkte.

Revision ID: x1a2b3c4d5e6
Revises: w1a2b3c4d5e6
Create Date: 2026-12-12
"""
from typing import List, Sequence, Union

from alembic import op

revision: str = "x1a2b3c4d5e6"
down_revision: Union[str, None] = "w1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_GPS_STATUS_ENUM = (
    "'captured_high_accuracy', 'captured_coarse_or_fused', 'permission_denied', "
    "'signal_unavailable', 'timeout', 'not_supported', 'skipped_by_user', 'disabled_by_policy'"
)
_GPS_SOURCE_ENUM = "'gnss_candidate', 'fused_or_network_possible', 'unavailable'"
_GPS_PLATFORM_ENUM = "'android', 'ios', 'desktop'"
_GPS_ZONE_ENUM = "'green', 'yellow', 'red', 'uncertain_accuracy', 'unknown'"

_UPGRADE_STATEMENTS: List[str] = [
    # 1. TenantSettings: Modulares GPS-Add-on, Radien & Sichtbarkeits-Matrix
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_addon_aktiv BOOLEAN NOT NULL DEFAULT false",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_modus TEXT NOT NULL DEFAULT 'optional'",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_default_radius_green_m INTEGER NOT NULL DEFAULT 100",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_default_radius_yellow_m INTEGER NOT NULL DEFAULT 300",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_max_accuracy_m INTEGER NOT NULL DEFAULT 150",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_retention_days INTEGER NOT NULL DEFAULT 90",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_sichtbar_admin BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_sichtbar_zentral_hr BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_sichtbar_abteilungsleiter BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE tenant_settings ADD COLUMN IF NOT EXISTS gps_sichtbar_mitarbeiter_eigene BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_modus_values",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_gps_modus_values "
        "CHECK (gps_modus IN ('aus', 'optional', 'aussendienst_pflicht', 'immer_pflicht_mit_consent'))"
    ),
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_radii_valid",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_gps_radii_valid "
        "CHECK (gps_default_radius_green_m >= 10 AND gps_default_radius_yellow_m > gps_default_radius_green_m "
        "AND gps_default_radius_yellow_m <= 50000)"
    ),
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_max_accuracy_valid",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_gps_max_accuracy_valid "
        "CHECK (gps_max_accuracy_m >= 20 AND gps_max_accuracy_m <= 5000)"
    ),
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_retention_valid",
    (
        "ALTER TABLE tenant_settings ADD CONSTRAINT check_gps_retention_valid "
        "CHECK (gps_retention_days >= 7 AND gps_retention_days <= 3650)"
    ),
    # 2. Neue Tabelle: auftrag_standort (Mehrfach-Standorte pro Auftrag)
    """
    CREATE TABLE IF NOT EXISTS auftrag_standort (
        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        auftrag_id UUID NOT NULL REFERENCES auftraege(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        adresse TEXT NULL,
        lat NUMERIC(10, 7) NOT NULL,
        lng NUMERIC(11, 7) NOT NULL,
        radius_green_m INTEGER NULL,
        radius_yellow_m INTEGER NULL,
        is_primary BOOLEAN NOT NULL DEFAULT false,
        is_active BOOLEAN NOT NULL DEFAULT true,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT check_standort_lat CHECK (lat >= -90 AND lat <= 90),
        CONSTRAINT check_standort_lng CHECK (lng >= -180 AND lng <= 180),
        CONSTRAINT check_standort_radii CHECK (
            (radius_green_m IS NULL OR (radius_green_m >= 10 AND radius_green_m <= 50000))
            AND (radius_yellow_m IS NULL OR (radius_yellow_m >= 10 AND radius_yellow_m <= 50000))
            AND (radius_green_m IS NULL OR radius_yellow_m IS NULL OR radius_yellow_m > radius_green_m)
        )
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_auftrag_standort_tenant_auftrag ON auftrag_standort (tenant_id, auftrag_id)",
    # 3. Zeiteintrag (Schicht A): W3C/Fused-Telemetrie & Zonenbewertung
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS gps_accuracy_m NUMERIC(8, 2) NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS gps_status TEXT NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS gps_source_hint TEXT NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS gps_platform TEXT NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS gps_zone_status TEXT NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS distance_to_target_m NUMERIC(10, 2) NULL",
    "ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS matched_standort_id UUID NULL REFERENCES auftrag_standort(id) ON DELETE SET NULL",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_accuracy",
    "ALTER TABLE zeiteintrag ADD CONSTRAINT check_zeiteintrag_gps_accuracy CHECK (gps_accuracy_m IS NULL OR gps_accuracy_m >= 0)",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_status",
    f"ALTER TABLE zeiteintrag ADD CONSTRAINT check_zeiteintrag_gps_status CHECK (gps_status IS NULL OR gps_status IN ({_GPS_STATUS_ENUM}))",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_source_hint",
    f"ALTER TABLE zeiteintrag ADD CONSTRAINT check_zeiteintrag_gps_source_hint CHECK (gps_source_hint IS NULL OR gps_source_hint IN ({_GPS_SOURCE_ENUM}))",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_platform",
    f"ALTER TABLE zeiteintrag ADD CONSTRAINT check_zeiteintrag_gps_platform CHECK (gps_platform IS NULL OR gps_platform IN ({_GPS_PLATFORM_ENUM}))",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_zone_status",
    f"ALTER TABLE zeiteintrag ADD CONSTRAINT check_zeiteintrag_gps_zone_status CHECK (gps_zone_status IS NULL OR gps_zone_status IN ({_GPS_ZONE_ENUM}))",
    "CREATE INDEX IF NOT EXISTS idx_zeiteintrag_matched_standort ON zeiteintrag (matched_standort_id)",
    # 4. Zeitbuchung / zeiteintrag_leistungen (Schicht B: Start- & End-Wegpunkt)
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_gps_lat NUMERIC(10, 8) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_gps_lng NUMERIC(11, 8) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_gps_accuracy_m NUMERIC(8, 2) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_gps_status TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_gps_source_hint TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_gps_platform TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_gps_zone_status TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_distance_to_target_m NUMERIC(10, 2) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS start_matched_standort_id UUID NULL REFERENCES auftrag_standort(id) ON DELETE SET NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_gps_lat NUMERIC(10, 8) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_gps_lng NUMERIC(11, 8) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_gps_accuracy_m NUMERIC(8, 2) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_gps_status TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_gps_source_hint TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_gps_platform TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_gps_zone_status TEXT NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_distance_to_target_m NUMERIC(10, 2) NULL",
    "ALTER TABLE zeiteintrag_leistungen ADD COLUMN IF NOT EXISTS end_matched_standort_id UUID NULL REFERENCES auftrag_standort(id) ON DELETE SET NULL",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_accuracy",
    "ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_start_gps_accuracy CHECK (start_gps_accuracy_m IS NULL OR start_gps_accuracy_m >= 0)",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_status",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_start_gps_status CHECK (start_gps_status IS NULL OR start_gps_status IN ({_GPS_STATUS_ENUM}))",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_source_hint",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_start_gps_source_hint CHECK (start_gps_source_hint IS NULL OR start_gps_source_hint IN ({_GPS_SOURCE_ENUM}))",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_platform",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_start_gps_platform CHECK (start_gps_platform IS NULL OR start_gps_platform IN ({_GPS_PLATFORM_ENUM}))",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_zone_status",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_start_gps_zone_status CHECK (start_gps_zone_status IS NULL OR start_gps_zone_status IN ({_GPS_ZONE_ENUM}))",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_accuracy",
    "ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_end_gps_accuracy CHECK (end_gps_accuracy_m IS NULL OR end_gps_accuracy_m >= 0)",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_status",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_end_gps_status CHECK (end_gps_status IS NULL OR end_gps_status IN ({_GPS_STATUS_ENUM}))",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_source_hint",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_end_gps_source_hint CHECK (end_gps_source_hint IS NULL OR end_gps_source_hint IN ({_GPS_SOURCE_ENUM}))",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_platform",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_end_gps_platform CHECK (end_gps_platform IS NULL OR end_gps_platform IN ({_GPS_PLATFORM_ENUM}))",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_zone_status",
    f"ALTER TABLE zeiteintrag_leistungen ADD CONSTRAINT check_zb_end_gps_zone_status CHECK (end_gps_zone_status IS NULL OR end_gps_zone_status IN ({_GPS_ZONE_ENUM}))",
]

_DOWNGRADE_STATEMENTS: List[str] = [
    # 4. zeiteintrag_leistungen
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_zone_status",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_platform",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_source_hint",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_status",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_end_gps_accuracy",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_zone_status",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_platform",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_source_hint",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_status",
    "ALTER TABLE zeiteintrag_leistungen DROP CONSTRAINT IF EXISTS check_zb_start_gps_accuracy",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_matched_standort_id",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_distance_to_target_m",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_gps_zone_status",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_gps_platform",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_gps_source_hint",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_gps_status",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_gps_accuracy_m",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_gps_lng",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS end_gps_lat",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_matched_standort_id",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_distance_to_target_m",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_gps_zone_status",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_gps_platform",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_gps_source_hint",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_gps_status",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_gps_accuracy_m",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_gps_lng",
    "ALTER TABLE zeiteintrag_leistungen DROP COLUMN IF EXISTS start_gps_lat",
    # 3. zeiteintrag
    "DROP INDEX IF EXISTS idx_zeiteintrag_matched_standort",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_zone_status",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_platform",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_source_hint",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_status",
    "ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS check_zeiteintrag_gps_accuracy",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS matched_standort_id",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS distance_to_target_m",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS gps_zone_status",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS gps_platform",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS gps_source_hint",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS gps_status",
    "ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS gps_accuracy_m",
    # 2. auftrag_standort
    "DROP INDEX IF EXISTS idx_auftrag_standort_tenant_auftrag",
    "DROP TABLE IF EXISTS auftrag_standort",
    # 1. tenant_settings
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_retention_valid",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_max_accuracy_valid",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_radii_valid",
    "ALTER TABLE tenant_settings DROP CONSTRAINT IF EXISTS check_gps_modus_values",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_sichtbar_mitarbeiter_eigene",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_sichtbar_abteilungsleiter",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_sichtbar_zentral_hr",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_sichtbar_admin",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_retention_days",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_max_accuracy_m",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_default_radius_yellow_m",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_default_radius_green_m",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_modus",
    "ALTER TABLE tenant_settings DROP COLUMN IF EXISTS gps_addon_aktiv",
]


def upgrade() -> None:
    for stmt in _UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in _DOWNGRADE_STATEMENTS:
        op.execute(stmt)
