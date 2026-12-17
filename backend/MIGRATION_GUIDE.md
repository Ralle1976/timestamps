# Datenbank-Migration Guide für Export Models

## Übersicht
Dieses Dokument beschreibt die notwendigen Datenbank-Migrationen für die neuen Export-Models.

## Neue Tabellen

### 1. export_jobs
Speichert GoBD-konforme Export-Aufträge für Betriebsprüfungen.

```sql
CREATE TABLE export_jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
    export_typ VARCHAR(50) NOT NULL CHECK (export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')),
    zeitraum_von TIMESTAMP WITH TIME ZONE NOT NULL,
    zeitraum_bis TIMESTAMP WITH TIME ZONE NOT NULL,
    format VARCHAR(10) NOT NULL CHECK (format IN ('CSV', 'XML')),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    datei_pfad TEXT,
    pruefsumme_sha256 VARCHAR(64),
    erstellt_am TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    abgeschlossen_am TIMESTAMP WITH TIME ZONE,
    CONSTRAINT check_zeitraum_valid CHECK (zeitraum_bis >= zeitraum_von)
);

CREATE INDEX idx_export_jobs_tenant_status ON export_jobs(tenant_id, status);
CREATE INDEX idx_export_jobs_typ_zeitraum ON export_jobs(export_typ, zeitraum_von, zeitraum_bis);
CREATE INDEX idx_export_jobs_erstellt ON export_jobs(erstellt_am DESC);
```

### 2. export_templates
Speichert wiederverwendbare Export-Vorlagen.

```sql
CREATE TABLE export_templates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    export_typ VARCHAR(50) NOT NULL CHECK (export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')),
    feldschema JSONB NOT NULL,
    encoding VARCHAR(50) NOT NULL DEFAULT 'UTF-8' CHECK (encoding IN ('UTF-8', 'ISO-8859-1', 'UTF-16')),
    trennzeichen VARCHAR(10) NOT NULL DEFAULT ';',
    aktiv BOOLEAN NOT NULL DEFAULT true
);

CREATE INDEX idx_export_templates_tenant_typ ON export_templates(tenant_id, export_typ);
CREATE INDEX idx_export_templates_aktiv ON export_templates(aktiv);
```

### 3. export_protokoll
Protokolliert alle Export-Aktivitäten für GoBD-Konformität.

```sql
CREATE TABLE export_protokoll (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    export_job_id UUID NOT NULL REFERENCES export_jobs(id) ON DELETE CASCADE,
    aktion VARCHAR(100) NOT NULL,
    details JSONB,
    zeitstempel TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_export_protokoll_job_zeit ON export_protokoll(export_job_id, zeitstempel DESC);
CREATE INDEX idx_export_protokoll_aktion ON export_protokoll(aktion);
```

### 4. archivierte_exports
Speichert Informationen zu archivierten Exporten mit digitaler Signatur.

```sql
CREATE TABLE archivierte_exports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    export_job_id UUID UNIQUE NOT NULL REFERENCES export_jobs(id) ON DELETE CASCADE,
    archiv_pfad TEXT NOT NULL,
    signatur TEXT,
    signiert_am TIMESTAMP WITH TIME ZONE,
    aufbewahrungsfrist_bis TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE INDEX idx_archivierte_exports_aufbewahrung ON archivierte_exports(aufbewahrungsfrist_bis);
```

## Migrationsscript

### PostgreSQL Migration
```sql
-- Begin Transaction
BEGIN;

-- 1. export_jobs Tabelle erstellen
CREATE TABLE export_jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
    export_typ VARCHAR(50) NOT NULL CHECK (export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')),
    zeitraum_von TIMESTAMP WITH TIME ZONE NOT NULL,
    zeitraum_bis TIMESTAMP WITH TIME ZONE NOT NULL,
    format VARCHAR(10) NOT NULL CHECK (format IN ('CSV', 'XML')),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    datei_pfad TEXT,
    pruefsumme_sha256 VARCHAR(64),
    erstellt_am TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    abgeschlossen_am TIMESTAMP WITH TIME ZONE,
    CONSTRAINT check_zeitraum_valid CHECK (zeitraum_bis >= zeitraum_von)
);

-- 2. export_templates Tabelle erstellen
CREATE TABLE export_templates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    export_typ VARCHAR(50) NOT NULL CHECK (export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')),
    feldschema JSONB NOT NULL,
    encoding VARCHAR(50) NOT NULL DEFAULT 'UTF-8' CHECK (encoding IN ('UTF-8', 'ISO-8859-1', 'UTF-16')),
    trennzeichen VARCHAR(10) NOT NULL DEFAULT ';',
    aktiv BOOLEAN NOT NULL DEFAULT true
);

-- 3. export_protokoll Tabelle erstellen
CREATE TABLE export_protokoll (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    export_job_id UUID NOT NULL REFERENCES export_jobs(id) ON DELETE CASCADE,
    aktion VARCHAR(100) NOT NULL,
    details JSONB,
    zeitstempel TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- 4. archivierte_exports Tabelle erstellen
CREATE TABLE archivierte_exports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    export_job_id UUID UNIQUE NOT NULL REFERENCES export_jobs(id) ON DELETE CASCADE,
    archiv_pfad TEXT NOT NULL,
    signatur TEXT,
    signiert_am TIMESTAMP WITH TIME ZONE,
    aufbewahrungsfrist_bis TIMESTAMP WITH TIME ZONE NOT NULL
);

-- 5. Indizes erstellen
CREATE INDEX idx_export_jobs_tenant_status ON export_jobs(tenant_id, status);
CREATE INDEX idx_export_jobs_typ_zeitraum ON export_jobs(export_typ, zeitraum_von, zeitraum_bis);
CREATE INDEX idx_export_jobs_erstellt ON export_jobs(erstellt_am DESC);
CREATE INDEX idx_export_templates_tenant_typ ON export_templates(tenant_id, export_typ);
CREATE INDEX idx_export_templates_aktiv ON export_templates(aktiv);
CREATE INDEX idx_export_protokoll_job_zeit ON export_protokoll(export_job_id, zeitstempel DESC);
CREATE INDEX idx_export_protokoll_aktion ON export_protokoll(aktion);
CREATE INDEX idx_archivierte_exports_aufbewahrung ON archivierte_exports(aufbewahrungsfrist_bis);

-- 6. Standard-Vorlagen erstellen (optional)
INSERT INTO export_templates (tenant_id, name, export_typ, feldschema, encoding, trennzeichen) VALUES
('00000000-0000-0000-0000-000000000000', 'SV-Prüfung Standard', 'SV_PRUEFUNG', 
'{"fields": ["mitarbeiter_id", "mitarbeiter_name", "datum", "arbeitsbeginn", "arbeitsende", "pause_dauer", "gesamt_arbeitszeit"]}'::jsonb, 'UTF-8', ';'),
('00000000-0000-0000-0000-000000000000', 'Lohnsteuer Standard', 'LOHNSTEUER', 
'{"fields": ["mitarbeiter_id", "mitarbeiter_name", "datum", "arbeitsbeginn", "arbeitsende", "reisezeit", "homeoffice"]}'::jsonb, 'UTF-8', ';'),
('00000000-0000-0000-0000-000000000000', 'FKS-Zoll Standard', 'FKS_ZOLL', 
'{"fields": ["mitarbeiter_id", "mitarbeiter_name", "datum", "arbeitsbeginn", "arbeitsende", "mindestlohn_geprueft", "ausweis_vorhanden"]}'::jsonb, 'UTF-8', ';');

-- Commit Transaction
COMMIT;
```

## Alembic Migration (Python)

Für Alembic könnte die Migration so aussehen:

```python
# alembic/versions/xxx_add_export_models.py
"""Add export models for GoBD compliance

Revision ID: xxx
Revises: previous_revision
Create Date: 2024-01-01 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'xxx'
down_revision = 'previous_revision'
branch_labels = None
depends_on = None


def upgrade():
    # export_jobs Tabelle
    op.create_table('export_jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('erstellt_von', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('export_typ', sa.String(length=50), nullable=False),
        sa.Column('zeitraum_von', sa.DateTime(timezone=True), nullable=False),
        sa.Column('zeitraum_bis', sa.DateTime(timezone=True), nullable=False),
        sa.Column('format', sa.String(length=10), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('datei_pfad', sa.Text(), nullable=True),
        sa.Column('pruefsumme_sha256', sa.String(length=64), nullable=True),
        sa.Column('erstellt_am', sa.DateTime(timezone=True), nullable=False),
        sa.Column('abgeschlossen_am', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['erstellt_von'], ['mitarbeiter.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')"),
        sa.CheckConstraint("format IN ('CSV', 'XML')"),
        sa.CheckConstraint("status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')"),
        sa.CheckConstraint('zeitraum_bis >= zeitraum_von')
    )
    
    op.create_index('idx_export_jobs_tenant_status', 'export_jobs', ['tenant_id', 'status'])
    op.create_index('idx_export_jobs_typ_zeitraum', 'export_jobs', ['export_typ', 'zeitraum_von', 'zeitraum_bis'])
    op.create_index('idx_export_jobs_erstellt', 'export_jobs', ['erstellt_am'], postgresql_ops={'erstellt_am': 'DESC'})
    
    # Weitere Tabellen analog...


def downgrade():
    op.drop_index('idx_export_jobs_erstellt', table_name='export_jobs')
    op.drop_index('idx_export_jobs_typ_zeitraum', table_name='export_jobs')
    op.drop_index('idx_export_jobs_tenant_status', table_name='export_jobs')
    op.drop_table('export_jobs')
    
    # Weitere Tabellen analog...
```

## Testing

Nach der Migration sollten folgende Tests durchgeführt werden:

1. **Tabellen-Existenz**: Überprüfen ob alle Tabellen erstellt wurden
2. **Constraints**: Testen der Check-Constraints
3. **Indizes**: Verifizieren der erstellten Indizes
4. **Foreign Keys**: Testen der Fremdschlüssel-Beziehungen
5. **CRUD-Operationen**: Testen der grundlegenden Datenbankoperationen

## Rollback-Plan

Im Falle von Problemen:

1. **Sicherung**: Vor der Migration eine Datenbanksicherung erstellen
2. **Downgrade**: Verwendung der Alembic-Downgrade-Funktion
3. **Manuelles Rollback**: Manuelles Löschen der Tabellen falls erforderlich

```sql
-- Manuelles Rollback
DROP TABLE IF EXISTS archivierte_exports;
DROP TABLE IF EXISTS export_protokoll;
DROP TABLE IF EXISTS export_templates;
DROP TABLE IF EXISTS export_jobs;
```