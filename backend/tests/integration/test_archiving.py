"""
Integration Tests für Archivierungsfunktionalität

Tests:
- Archivierungs-Function archiviert alte Daten
- Archivierte Daten sind read-only (UPDATE/DELETE blockiert)
- Archive-Zugriff nur für Admins
- 10-Jahres-Löschung funktioniert
- Backup-Export korrekt
- Integritätsprüfung via Checksumme
"""
import pytest
import asyncpg
from datetime import datetime, timedelta
import uuid


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
async def test_tenant(db_connection: asyncpg.Connection) -> dict:
    """Erstelle Test-Tenant"""
    tenant_id = uuid.uuid4()
    await db_connection.execute(
        """
        INSERT INTO tenants (id, name, slug, is_active)
        VALUES ($1, $2, $3, $4)
        """,
        tenant_id, "Test Firma", "test-firma", True
    )
    return {
        'id': tenant_id,
        'name': 'Test Firma',
        'slug': 'test-firma'
    }


@pytest.fixture
async def test_user(db_connection: asyncpg.Connection, test_tenant: dict) -> dict:
    """Erstelle Test-Mitarbeiter"""
    user_id = uuid.uuid4()
    await db_connection.execute(
        """
        INSERT INTO mitarbeiter (id, tenant_id, email, name, rolle, is_active)
        VALUES ($1, $2, $3, $4, $5, $6)
        """,
        user_id, test_tenant['id'], "test@test.de", "Test User", "admin", True
    )
    return {
        'id': user_id,
        'tenant_id': test_tenant['id'],
        'email': "test@test.de"
    }


@pytest.fixture
async def old_zeiteintraege(
    owner_db_connection: asyncpg.Connection,
    test_tenant: dict,
    test_user: dict
):
    """Erstelle alte Zeiteinträge (älter als 1 Jahr)

    Der Server setzt den Zeitstempel selbst - der Trigger
    enforce_server_timestamp_and_round ueberschreibt ihn bei jedem
    INSERT. Damit landen alle Eintraege auf "jetzt" und es waere nichts
    zu archivieren. Fuer historische Daten muss der Trigger kurz
    abgeschaltet werden; das darf nur der Tabelleneigner.
    """
    entries = []

    # 5 Einträge vor 2 Jahren
    two_years_ago = datetime.now() - timedelta(days=730)

    await owner_db_connection.execute(
        "ALTER TABLE zeiteintrag DISABLE TRIGGER enforce_server_timestamp_and_round"
    )
    try:
        for i in range(5):
            entry_id = uuid.uuid4()
            timestamp = two_years_ago + timedelta(hours=i)

            await owner_db_connection.execute(
                """
                INSERT INTO zeiteintrag (
                    id, tenant_id, user_id, typ, timestamp, created_at, updated_at,
                    herkunft
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, 'stempel')
                """,
                entry_id, test_tenant['id'], test_user['id'],
                'kommen' if i % 2 == 0 else 'gehen',
                timestamp, timestamp, timestamp
            )

            entries.append({
                'id': entry_id,
                'timestamp': timestamp
            })
    finally:
        await owner_db_connection.execute(
            "ALTER TABLE zeiteintrag ENABLE TRIGGER enforce_server_timestamp_and_round"
        )

    return entries


# =============================================================================
# ARCHIVIERUNGS-TESTS
# =============================================================================

@pytest.mark.asyncio
async def test_archive_old_data_function(
    db_connection: asyncpg.Connection,
    test_tenant: dict,
    old_zeiteintraege: list
):
    """
    Test: archive_old_data() archiviert alte Daten korrekt
    """
    # Cutoff: 1 Jahr alt
    cutoff_date = (datetime.now() - timedelta(days=365)).date()

    # Archivierung durchführen
    results = await db_connection.fetch(
        "SELECT * FROM archive_old_data($1, $2)",
        test_tenant['id'], cutoff_date
    )

    # Prüfe Ergebnisse
    assert len(results) == 3  # zeiteintrag, antrag, arbeitszeitkonto

    zeiteintrag_result = next(r for r in results if r['table_name'] == 'zeiteintrag')
    assert zeiteintrag_result['status'] == 'completed'
    assert zeiteintrag_result['archived_count'] == 5  # Alle 5 Einträge archiviert

    # Prüfe dass Daten im Archiv sind
    archived_count = await db_connection.fetchval(
        "SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = $1",
        test_tenant['id']
    )
    assert archived_count == 5

    # Prüfe Metadaten erstellt
    metadata = await db_connection.fetchrow(
        """
        SELECT * FROM archive_metadata
        WHERE tenant_id = $1 AND table_name = 'zeiteintrag'
        ORDER BY archive_date DESC LIMIT 1
        """,
        test_tenant['id']
    )
    assert metadata is not None
    assert metadata['status'] == 'completed'
    assert metadata['record_count'] == 5
    assert metadata['checksum'] is not None


@pytest.mark.asyncio
async def test_archive_is_readonly(
    db_connection: asyncpg.Connection,
    test_tenant: dict,
    old_zeiteintraege: list
):
    """
    Test: Archive sind Read-Only (UPDATE/DELETE blockiert)
    """
    # Archivierung durchführen
    cutoff_date = (datetime.now() - timedelta(days=365)).date()
    await db_connection.fetch(
        "SELECT * FROM archive_old_data($1, $2)",
        test_tenant['id'], cutoff_date
    )

    # Versuche UPDATE (sollte durch RLS blockiert werden)
    with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError):
        await db_connection.execute(
            """
            UPDATE zeiteintrag_archive
            SET typ = 'gehen'
            WHERE tenant_id = $1
            """,
            test_tenant['id']
        )

    # Versuche DELETE (sollte durch RLS blockiert werden)
    with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError):
        await db_connection.execute(
            """
            DELETE FROM zeiteintrag_archive
            WHERE tenant_id = $1
            """,
            test_tenant['id']
        )

    # SELECT sollte funktionieren
    count = await db_connection.fetchval(
        "SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = $1",
        test_tenant['id']
    )
    assert count == 5


@pytest.mark.asyncio
async def test_10_year_deletion(
    owner_db_connection: asyncpg.Connection,
    test_tenant: dict,
    test_user: dict
):
    """
    Test: 10-Jahres-Löschung funktioniert korrekt
    """
    # Erstelle sehr alte Archiv-Einträge (11 Jahre alt)
    eleven_years_ago = datetime.now() - timedelta(days=365 * 11)

    for i in range(3):
        entry_id = uuid.uuid4()
        timestamp = eleven_years_ago + timedelta(hours=i)

        await owner_db_connection.execute(
            """
            INSERT INTO zeiteintrag_archive (
                id, tenant_id, user_id, typ, timestamp,
                created_at, updated_at, archived_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            entry_id, test_tenant['id'], test_user['id'],
            'kommen', timestamp, timestamp, timestamp, timestamp
        )

    # Erstelle neuere Archiv-Einträge (5 Jahre alt)
    five_years_ago = datetime.now() - timedelta(days=365 * 5)

    for i in range(2):
        entry_id = uuid.uuid4()
        timestamp = five_years_ago + timedelta(hours=i)

        await owner_db_connection.execute(
            """
            INSERT INTO zeiteintrag_archive (
                id, tenant_id, user_id, typ, timestamp,
                created_at, updated_at, archived_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            entry_id, test_tenant['id'], test_user['id'],
            'gehen', timestamp, timestamp, timestamp, timestamp
        )

    # 10-Jahres-Löschung durchführen
    results = await owner_db_connection.fetch(
        "SELECT * FROM delete_old_archived_data($1, $2)",
        test_tenant['id'], 10
    )

    zeiteintrag_result = next(r for r in results if r['table_name'] == 'zeiteintrag_archive')

    # Prüfe dass nur alte Einträge gelöscht wurden
    assert zeiteintrag_result['deleted_count'] == 3  # Nur die 11 Jahre alten

    # Prüfe verbleibende Einträge
    remaining = await owner_db_connection.fetchval(
        "SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = $1",
        test_tenant['id']
    )
    assert remaining == 2  # Nur die 5 Jahre alten bleiben


@pytest.mark.asyncio
async def test_archive_integrity_verification(
    db_connection: asyncpg.Connection,
    test_tenant: dict,
    old_zeiteintraege: list
):
    """
    Test: Integritätsprüfung via Checksumme funktioniert
    """
    # Archivierung durchführen
    cutoff_date = (datetime.now() - timedelta(days=365)).date()
    await db_connection.fetch(
        "SELECT * FROM archive_old_data($1, $2)",
        test_tenant['id'], cutoff_date
    )

    # Integritätsprüfung durchführen
    result = await db_connection.fetchrow(
        "SELECT * FROM verify_archive_integrity($1, $2)",
        test_tenant['id'], 'zeiteintrag'
    )

    assert result['is_valid'] is True
    assert result['expected_checksum'] is not None
    assert result['actual_checksum'] is not None
    assert result['expected_checksum'] == result['actual_checksum']
    assert 'successfully' in result['message'].lower()


@pytest.mark.asyncio
async def test_archive_prevents_duplicates(
    db_connection: asyncpg.Connection,
    test_tenant: dict,
    old_zeiteintraege: list
):
    """
    Test: Archivierung verhindert Duplikate
    """
    cutoff_date = (datetime.now() - timedelta(days=365)).date()

    # Erste Archivierung
    results1 = await db_connection.fetch(
        "SELECT * FROM archive_old_data($1, $2)",
        test_tenant['id'], cutoff_date
    )
    result1 = next(r for r in results1 if r['table_name'] == 'zeiteintrag')
    assert result1['archived_count'] == 5

    # Zweite Archivierung (sollte keine Duplikate erstellen)
    results2 = await db_connection.fetch(
        "SELECT * FROM archive_old_data($1, $2)",
        test_tenant['id'], cutoff_date
    )
    result2 = next(r for r in results2 if r['table_name'] == 'zeiteintrag')
    assert result2['archived_count'] == 0  # Keine neuen Einträge

    # Prüfe Gesamtzahl im Archiv
    total = await db_connection.fetchval(
        "SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = $1",
        test_tenant['id']
    )
    assert total == 5  # Immer noch nur 5, keine Duplikate


@pytest.mark.asyncio
async def test_archive_metadata_creation(
    db_connection: asyncpg.Connection,
    test_tenant: dict,
    old_zeiteintraege: list
):
    """
    Test: Archivierungs-Metadaten werden korrekt erstellt
    """
    cutoff_date = (datetime.now() - timedelta(days=365)).date()

    # Archivierung durchführen
    await db_connection.fetch(
        "SELECT * FROM archive_old_data($1, $2)",
        test_tenant['id'], cutoff_date
    )

    # Prüfe Metadaten für alle 3 Tabellen
    metadata_count = await db_connection.fetchval(
        """
        SELECT COUNT(*) FROM archive_metadata
        WHERE tenant_id = $1
          AND archive_date = CURRENT_DATE
        """,
        test_tenant['id']
    )
    assert metadata_count == 3  # zeiteintrag, antrag, arbeitszeitkonto

    # Prüfe Details für zeiteintrag
    metadata = await db_connection.fetchrow(
        """
        SELECT * FROM archive_metadata
        WHERE tenant_id = $1
          AND table_name = 'zeiteintrag'
          AND archive_date = CURRENT_DATE
        """,
        test_tenant['id']
    )

    assert metadata is not None
    assert metadata['status'] == 'completed'
    assert metadata['record_count'] == 5
    assert metadata['to_date'] == cutoff_date
    assert metadata['checksum'] is not None


@pytest.mark.asyncio
async def test_audit_log_for_deletion(
    owner_db_connection: asyncpg.Connection,
    test_tenant: dict,
    test_user: dict
):
    """
    Test: 10-Jahres-Löschung erstellt Audit-Log
    """
    # Erstelle sehr alte Archiv-Einträge
    eleven_years_ago = datetime.now() - timedelta(days=365 * 11)

    entry_id = uuid.uuid4()
    await owner_db_connection.execute(
        """
        INSERT INTO zeiteintrag_archive (
            id, tenant_id, user_id, typ, timestamp,
            created_at, updated_at, archived_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        """,
        entry_id, test_tenant['id'], test_user['id'],
        'kommen', eleven_years_ago,
        eleven_years_ago, eleven_years_ago, eleven_years_ago
    )

    # 10-Jahres-Löschung durchführen
    await owner_db_connection.fetch(
        "SELECT * FROM delete_old_archived_data($1, $2)",
        test_tenant['id'], 10
    )

    # Prüfe Audit-Log
    audit_log = await owner_db_connection.fetchrow(
        """
        SELECT * FROM audit_log
        WHERE tenant_id = $1
          AND aktion = 'archive_deletion_10y'
          AND entitaet_typ = 'zeiteintrag_archive'
        ORDER BY timestamp DESC
        LIMIT 1
        """,
        test_tenant['id']
    )

    assert audit_log is not None
    assert audit_log['neuer_wert']['deleted_count'] == 1
    assert 'cutoff_date' in audit_log['neuer_wert']
    assert audit_log['neuer_wert']['retention_years'] == 10


# =============================================================================
# CLEANUP
# =============================================================================
#
# Kein eigenes Cleanup: das Conftest leert die DB vor jedem Test. Ein
# Loeschen waere hier auch nicht moeglich - die App-Rolle darf auf den
# Archivtabellen nur lesen.
