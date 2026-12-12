"""
TimeStamps - Integration Tests für Immutable Audit Log
Testet die Unveränderlichkeit und Hash-Chain-Integrität
"""
import pytest
import uuid
from datetime import datetime
from typing import AsyncGenerator

from app.services.audit_monitoring import audit_monitor


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
async def test_tenant(db_connection) -> AsyncGenerator[dict, None]:
    """Erstellt Test-Tenant für Tests

    Kein Cleanup: das Conftest leert die DB vor jedem Test. Ein DELETE
    auf tenants wuerde an den Audit-Zeilen dieses Mandanten scheitern
    (audit_log haengt per RESTRICT an tenants).
    """
    tenant_id = await db_connection.fetchval("""
        INSERT INTO tenants (name, slug)
        VALUES ($1, $2)
        RETURNING id
    """, "Test Firma Integration", "test-firma-integration")

    user_id = await db_connection.fetchval("""
        INSERT INTO mitarbeiter (tenant_id, email, name, rolle)
        VALUES ($1, $2, $3, $4)
        RETURNING id
    """, tenant_id, "test@integration.de", "Test User", "admin")

    yield {
        "tenant_id": tenant_id,
        "user_id": user_id
    }


# =============================================================================
# TESTS
# =============================================================================

@pytest.mark.asyncio
async def test_audit_log_insert_works(test_tenant, db_connection):
    """Test: Audit-Log-Insert funktioniert"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]

    entity_id = uuid.uuid4()

    # INSERT Audit-Log-Entry
    entry_id = await db_connection.fetchval("""
        INSERT INTO audit_log (
            tenant_id,
            user_id,
            aktion,
            entitaet_typ,
            entitaet_id,
            neuer_wert
        ) VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
    """, tenant_id, user_id, "test_insert", "test", entity_id, {"test": "data"})

    assert entry_id is not None, "Entry ID should be returned"

    # Prüfe ob Entry existiert
    entry = await db_connection.fetchrow("""
        SELECT * FROM audit_log WHERE id = $1
    """, entry_id)

    assert entry is not None, "Entry should exist in database"
    assert entry['aktion'] == "test_insert"


@pytest.mark.asyncio
async def test_hash_automatically_calculated(test_tenant, db_connection):
    """Test: Hash wird automatisch berechnet (Trigger)"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]
    entity_id = uuid.uuid4()

    # INSERT ohne explizite Hash-Angabe
    entry_id = await db_connection.fetchval("""
        INSERT INTO audit_log (
            tenant_id,
            user_id,
            aktion,
            entitaet_typ,
            entitaet_id,
            neuer_wert
        ) VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
    """, tenant_id, user_id, "hash_test", "test", entity_id, {})

    # Hole Entry
    entry = await db_connection.fetchrow("""
        SELECT current_hash, previous_hash FROM audit_log WHERE id = $1
    """, entry_id)

    # Assertions
    assert entry['current_hash'] is not None, "current_hash should be set"
    assert entry['previous_hash'] is not None, "previous_hash should be set"
    assert len(entry['current_hash']) == 64, "SHA256 hash should be 64 characters"


@pytest.mark.asyncio
async def test_genesis_block_has_previous_hash_genesis(test_tenant, db_connection):
    """Test: Erster Eintrag (Genesis Block) hat previous_hash = 'GENESIS'"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]

    # Eigenen Eintrag anlegen: die DB ist vor jedem Test leer, ein Eintrag
    # aus einem anderen Test waere nicht belastbar.
    await db_connection.execute("""
        INSERT INTO audit_log (
            tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
        ) VALUES ($1, $2, 'genesis_test', 'test', $3, '{}')
    """, tenant_id, user_id, uuid.uuid4())

    # Hole ersten Eintrag für diesen Tenant
    first_entry = await db_connection.fetchrow("""
        SELECT previous_hash, current_hash
        FROM audit_log
        WHERE tenant_id = $1
        ORDER BY sequence_number ASC
        LIMIT 1
    """, tenant_id)

    assert first_entry is not None, "Should have at least one entry"
    assert first_entry['previous_hash'] == 'GENESIS', "First entry should have previous_hash = 'GENESIS'"


@pytest.mark.asyncio
async def test_hash_chain_links_correctly(test_tenant, db_connection):
    """Test: Hash-Chain verknüpft Einträge korrekt"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]

    # INSERT Entry 1
    entity_id_1 = uuid.uuid4()
    await db_connection.execute("""
        INSERT INTO audit_log (
            tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
        ) VALUES ($1, $2, $3, $4, $5, $6)
    """, tenant_id, user_id, "chain_test_1", "test", entity_id_1, {})

    # Hole Hash von Entry 1
    entry1_hash = await db_connection.fetchval("""
        SELECT current_hash FROM audit_log WHERE entitaet_id = $1
    """, entity_id_1)

    # INSERT Entry 2
    entity_id_2 = uuid.uuid4()
    await db_connection.execute("""
        INSERT INTO audit_log (
            tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
        ) VALUES ($1, $2, $3, $4, $5, $6)
    """, tenant_id, user_id, "chain_test_2", "test", entity_id_2, {})

    # Hole previous_hash von Entry 2
    entry2_prev_hash = await db_connection.fetchval("""
        SELECT previous_hash FROM audit_log WHERE entitaet_id = $1
    """, entity_id_2)

    # Assertion: previous_hash von Entry 2 muss gleich current_hash von Entry 1 sein
    assert entry2_prev_hash == entry1_hash, "Hash chain should link correctly"


@pytest.mark.asyncio
async def test_update_is_blocked(test_tenant, db_connection):
    """Test: UPDATE ist blockiert (RLS Policy)"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]
    entity_id = uuid.uuid4()

    # Set session variables für RLS
    await db_connection.execute(
        "SELECT set_config('app.current_tenant_id', $1, false)",
        str(tenant_id)
    )
    await db_connection.execute(
        "SELECT set_config('app.current_user_id', $1, false)",
        str(user_id)
    )

    # INSERT Entry
    entry_id = await db_connection.fetchval("""
        INSERT INTO audit_log (
            tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
        ) VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
    """, tenant_id, user_id, "update_test", "test", entity_id, {})

    # Versuche UPDATE (sollte fehlschlagen)
    with pytest.raises(Exception):  # Should raise permission/policy error
        await db_connection.execute("""
            UPDATE audit_log
            SET aktion = 'modified'
            WHERE id = $1
        """, entry_id)


@pytest.mark.asyncio
async def test_delete_is_blocked(test_tenant, db_connection):
    """Test: DELETE ist blockiert (RLS Policy)"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]
    entity_id = uuid.uuid4()

    # Set session variables für RLS
    await db_connection.execute(
        "SELECT set_config('app.current_tenant_id', $1, false)",
        str(tenant_id)
    )
    await db_connection.execute(
        "SELECT set_config('app.current_user_id', $1, false)",
        str(user_id)
    )

    # INSERT Entry
    entry_id = await db_connection.fetchval("""
        INSERT INTO audit_log (
            tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
        ) VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
    """, tenant_id, user_id, "delete_test", "test", entity_id, {})

    # Versuche DELETE (sollte fehlschlagen)
    with pytest.raises(Exception):  # Should raise permission/policy error
        await db_connection.execute("""
            DELETE FROM audit_log WHERE id = $1
        """, entry_id)


@pytest.mark.asyncio
async def test_integrity_check_detects_valid_chain(test_tenant, db_connection):
    """Test: Integrity-Check erkennt valide Chain"""
    tenant_id = test_tenant["tenant_id"]

    # Prüfe Integrität
    results = await db_connection.fetch("""
        SELECT is_valid FROM verify_audit_log_integrity($1)
    """, tenant_id)

    # Alle Einträge sollten valid sein
    invalid_count = sum(1 for r in results if not r['is_valid'])
    assert invalid_count == 0, f"Should have no invalid entries, but found {invalid_count}"


@pytest.mark.asyncio
async def test_integrity_check_detects_tampering(test_tenant, owner_db_connection):
    """Test: Integrity-Check erkennt Manipulation

    Braucht den Eigner der Tabelle: nur der darf RLS abschalten und das
    Audit-Log ueberhaupt aendern. Die App-Rolle kann das nicht - genau
    das pruefen die beiden Tests darueber.
    """
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]
    entity_id = uuid.uuid4()

    # Deaktiviere RLS temporär (nur für diesen Test)
    await owner_db_connection.execute(
        "ALTER TABLE audit_log DISABLE ROW LEVEL SECURITY"
    )

    try:
        # INSERT Entry
        entry_id = await owner_db_connection.fetchval("""
            INSERT INTO audit_log (
                tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
            ) VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
        """, tenant_id, user_id, "tamper_test", "test", entity_id, {})

        # MANIPULIERE Hash (simuliert Angriff)
        await owner_db_connection.execute("""
            UPDATE audit_log
            SET current_hash = 'TAMPERED_HASH_123456'
            WHERE id = $1
        """, entry_id)

        # Prüfe Integrität (sollte Manipulation erkennen)
        results = await owner_db_connection.fetch("""
            SELECT is_valid FROM verify_audit_log_integrity($1)
        """, tenant_id)

        invalid_count = sum(1 for r in results if not r['is_valid'])
        assert invalid_count > 0, "Should detect tampered entry"

        # Cleanup: Lösche manipulierten Entry
        await owner_db_connection.execute(
            "DELETE FROM audit_log WHERE id = $1", entry_id
        )

    finally:
        # Aktiviere RLS wieder
        await owner_db_connection.execute(
            "ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY"
        )


@pytest.mark.asyncio
async def test_health_check_function(test_tenant, db_connection):
    """Test: Health Check Function liefert korrekte Daten"""
    tenant_id = test_tenant["tenant_id"]

    # Rufe Health Check auf
    health = await db_connection.fetchrow("""
        SELECT * FROM audit_log_health_check($1)
    """, tenant_id)

    # Assertions
    assert health is not None, "Health check should return data"
    assert health['total_entries'] is not None
    assert health['total_entries'] >= 0
    assert 0 <= health['integrity_percentage'] <= 100


@pytest.mark.asyncio
async def test_admin_cannot_delete_via_api(test_tenant, db_connection):
    """Test: Admin kann NICHT löschen (auch nicht via API)"""
    # Dieser Test würde normalerweise über den API-Client gehen
    # Hier simulieren wir das mit direkter DB-Prüfung
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]

    # Set session variables (Admin-Kontext)
    await db_connection.execute(
        "SELECT set_config('app.current_tenant_id', $1, false)",
        str(tenant_id)
    )
    await db_connection.execute(
        "SELECT set_config('app.current_user_id', $1, false)",
        str(user_id)
    )

    # Erstelle Entry
    entity_id = uuid.uuid4()
    entry_id = await db_connection.fetchval("""
        INSERT INTO audit_log (
            tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
        ) VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING id
    """, tenant_id, user_id, "api_delete_test", "test", entity_id, {})

    # Versuche DELETE (auch als Admin blockiert)
    with pytest.raises(Exception):
        await db_connection.execute("DELETE FROM audit_log WHERE id = $1", entry_id)


@pytest.mark.asyncio
async def test_monitoring_service_daily_check(test_tenant, app_db_ready):
    """Test: Monitoring Service Daily Check funktioniert"""
    # Führe Daily Check aus
    result = await audit_monitor.check_integrity_daily()

    # Assertions
    assert result is not None
    assert "tenants_checked" in result
    assert "tenants_ok" in result
    assert result["tenants_checked"] >= 0


@pytest.mark.asyncio
async def test_forensic_export(test_tenant, tmp_path, app_db_ready):
    """Test: Forensischer Export funktioniert"""
    from pathlib import Path

    tenant_id = test_tenant["tenant_id"]

    # Erstelle Export
    export_path = await audit_monitor.export_forensic_evidence(
        tenant_id=tenant_id,
        output_dir=tmp_path
    )

    # Assertions
    assert export_path.exists(), "Export file should exist"
    assert export_path.suffix == ".json", "Export should be JSON"

    # Prüfe Inhalt
    import json
    with open(export_path, 'r') as f:
        data = json.load(f)

    assert "export_metadata" in data
    assert "integrity_summary" in data
    assert "audit_log_chain" in data
    assert data["export_metadata"]["tenant_id"] == str(tenant_id)


# =============================================================================
# BENCHMARK TESTS (Performance)
# =============================================================================

@pytest.mark.asyncio
@pytest.mark.benchmark
async def test_hash_calculation_performance(test_tenant, db_connection, benchmark):
    """Benchmark: Hash-Berechnung sollte schnell sein"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]

    def insert_entry():
        """Helper für Benchmark"""
        entity_id = uuid.uuid4()
        return db_connection.fetchval("""
            INSERT INTO audit_log (
                tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
            ) VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
        """, tenant_id, user_id, "benchmark", "test", entity_id, {})

    # Benchmark (sollte < 10ms sein)
    result = await benchmark(insert_entry)
    assert result is not None


@pytest.mark.asyncio
@pytest.mark.benchmark
async def test_integrity_check_performance(test_tenant, db_connection):
    """Test: Integrity Check sollte auch bei vielen Einträgen schnell sein"""
    tenant_id = test_tenant["tenant_id"]
    user_id = test_tenant["user_id"]

    # Erstelle 100 Einträge
    for i in range(100):
        entity_id = uuid.uuid4()
        await db_connection.execute("""
            INSERT INTO audit_log (
                tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
            ) VALUES ($1, $2, $3, $4, $5, $6)
        """, tenant_id, user_id, f"perf_test_{i}", "test", entity_id, {})

    # Messe Zeit für Integrity Check
    import time
    start = time.time()

    await db_connection.fetch("""
        SELECT * FROM verify_audit_log_integrity($1)
    """, tenant_id)

    duration = time.time() - start

    # Sollte < 1 Sekunde sein für 100 Einträge
    assert duration < 1.0, f"Integrity check took {duration}s (should be < 1s)"
