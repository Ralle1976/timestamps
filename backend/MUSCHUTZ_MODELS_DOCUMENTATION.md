# MuSchG Models Documentation

## Overview
This document describes the SQLAlchemy models for implementing MuSchG (Mutterschutzgesetz - Maternity Protection Law) compliance in the TimeStamps application.

## Models

### 1. MutterschutzProfil
**Purpose**: Central profile for tracking maternity protection periods for employees.

**Key Fields**:
- `employee_id`: Foreign key to Mitarbeiter (employee)
- `schwangerschaft_gemeldet_am`: Date when pregnancy was reported
- `errechneter_entbindungstermin`: Calculated/estimated delivery date
- `tatsaechlicher_entbindungstermin`: Actual delivery date (filled after birth)
- `schutzfrist_beginn`: Start of protection period (6 weeks before delivery)
- `schutzfrist_ende`: End of protection period (8 weeks after delivery)
- `status`: Current status (AKTIV/BEENDET)

**Business Logic**:
- Protection period automatically calculated from delivery date
- Status tracking for active/completed protection periods
- Unique constraint per employee and tenant

### 2. Beschaeftigungsverbot
**Purpose**: Tracks employment bans during maternity protection period.

**Key Fields**:
- `employee_id`: Foreign key to employee
- `typ`: Type of ban (ABSOLUT/INDIVIDUELL/BETRIEBLICH)
- `von_datum`/`bis_datum`: Validity period of the ban
- `begruendung`: Detailed justification
- `aerztliches_attest_vorhanden`: Medical certificate available
- `genehmigt_von`/`genehmigt_am`: Approval information

**Business Logic**:
- Multiple types of employment bans supported
- Medical certificate tracking
- Approval workflow integration
- Current activity checking

### 3. Stillzeit
**Purpose**: Records breastfeeding periods during maternity protection.

**Key Fields**:
- `employee_id`: Foreign key to employee
- `datum`: Date of breastfeeding
- `dauer_minuten`: Duration in minutes
- `erfasst_um`: Timestamp when recorded
- `notiz`: Optional notes

**Business Logic**:
- Duration validation (1-120 minutes)
- Automatic timestamp on creation
- Indexing for efficient querying by employee and date

### 4. Gefaehrdungsbeurteilung
**Purpose**: Risk assessments for pregnant employees' workplaces.

**Key Fields**:
- `employee_id`: Foreign key to employee
- `datum`: Assessment date
- `gefaehrdungsfaktoren`: JSON field with hazard factors
- `massnahmen`: Measures taken to reduce risks
- `beurteilung_ergebnis`: Assessment result
- `genehmigt_von`/`genehmigt_am`: Approval information

**Business Logic**:
- JSON storage for flexible hazard factor documentation
- Structured assessment results
- Approval workflow integration
- Next assessment scheduling

## Enums

### MutterschutzStatus
- `AKTIV`: Maternity protection period is active
- `BEENDET`: Maternity protection period is completed

### BeschaeftigungsverbotTyp
- `ABSOLUT`: Absolute employment ban
- `INDIVIDUELL`: Individual ban based on risk assessment
- `BETRIEBLICH`: Operational employment ban

## Relationships

### Tenant Relationships
All models support multi-tenancy through foreign keys to the Tenant model:
- Each model has a `tenant_id` foreign key
- Cascade deletion ensures tenant data isolation
- Indexes optimize queries by tenant

### Employee Relationships
- One-to-one: `MutterschutzProfil` to `Mitarbeiter`
- One-to-many: `Mitarbeiter` to `Beschaeftigungsverbot`, `Stillzeit`, `Gefaehrdungsbeurteilung`
- Self-referencing: Approval relationships (`genehmigt_von`)

## Database Constraints

### Check Constraints
- Status value validation
- Date range validations (protection periods, employment bans)
- Duration validations (breastfeeding periods)
- Approval consistency checks

### Unique Constraints
- One maternity profile per employee per tenant
- Prevent duplicate entries

### Indexes
- Employee + date combinations for efficient querying
- Foreign key optimizations
- Status and type filtering

## Usage Examples

### Creating a Maternity Protection Profile
```python
from datetime import date, timedelta
from app.models.muschutz import MutterschutzProfil, MutterschutzStatus

profile = MutterschutzProfil(
    tenant_id=tenant_id,
    employee_id=employee_id,
    schwangerschaft_gemeldet_am=date.today(),
    errechneter_entbindungstermin=date.today() + timedelta(days=180),
    schutzfrist_beginn=date.today() + timedelta(days=138),  # 6 weeks before
    schutzfrist_ende=date.today() + timedelta(days=242),    # 8 weeks after
    status=MutterschutzStatus.AKTIV.value
)
```

### Recording Breastfeeding Time
```python
from app.models.muschutz import Stillzeit

stillzeit = Stillzeit(
    tenant_id=tenant_id,
    employee_id=employee_id,
    mutterschutz_profil_id=profile_id,
    datum=date.today(),
    dauer_minuten=30,
    notiz="Morning breastfeeding"
)
```

### Creating an Employment Ban
```python
from app.models.muschutz import Beschaeftigungsverbot, BeschaeftigungsverbotTyp

verbot = Beschaeftigungsverbot(
    tenant_id=tenant_id,
    employee_id=employee_id,
    mutterschutz_profil_id=profile_id,
    typ=BeschaeftigungsverbotTyp.INDIVIDUELL.value,
    von_datum=date.today(),
    bis_datum=date.today() + timedelta(days=90),
    begruendung="Risk assessment revealed workplace hazards",
    aerztliches_attest_vorhanden=True
)
```

## Compliance Features

### Legal Compliance
- MuSchG-compliant protection period calculations
- Employment ban documentation with justifications
- Risk assessment requirements
- Medical certificate tracking

### Audit Trail
- Creation and update timestamps
- Approval workflows with approver tracking
- Change history through update timestamps

### Multi-Tenancy
- Complete tenant isolation
- Cascade deletion for data cleanup
- Tenant-specific indexes for performance

## Migration Notes

When adding these models to an existing database:
1. Run database migration to create new tables
2. Update existing employee records if needed
3. Configure tenant relationships
4. Test with sample data

## Security Considerations

### Data Protection
- Sensitive medical information handling
- GDPR compliance for personal data
- Access control through tenant isolation

### Privacy
- Medical data minimization
- Purpose limitation for data collection
- Employee consent documentation

## Performance Optimization

### Indexing Strategy
- Primary keys on UUID for scalability
- Composite indexes for common query patterns
- Foreign key indexes for join optimization

### Query Optimization
- Eager loading for relationship queries
- Pagination for large result sets
- Filtered indexes for status queries