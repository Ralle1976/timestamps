"""TenantSettingsRepo.get_or_create returns the tenant's row in every case:
the existing one, the new one, or - when a parallel first access won the
unique index - the row the other request created. The first version returned
None on the regular path; every save on the settings page answered 500."""
import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace

from sqlalchemy.exc import IntegrityError

from app.models.tenant import TenantSettings
from app.repositories.tenant_settings_repo import TenantSettingsRepo

TENANT = uuid.uuid4()


class _Session:
    """Just enough of an AsyncSession: a savepoint context and a flush that
    can simulate the unique index."""

    def __init__(self, row=None, race=False):
        self.rows = [row] if row is not None else []
        self.race = race
        self.added = []

    @asynccontextmanager
    async def begin_nested(self):
        yield

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        if self.race:
            self.race = False
            # the request that lost the race: the other one has committed meanwhile
            self.rows = [TenantSettings(id=uuid.uuid4(), tenant_id=TENANT, smtp_host="sunken.example.com")]
            raise IntegrityError("duplicate key", None, Exception("unique"))
        self.rows.extend(self.added)

    async def execute(self, stmt):
        existing = self.rows[0] if self.rows else None
        return SimpleNamespace(scalar_one_or_none=lambda: existing)


async def test_existing_row():
    row = TenantSettings(id=uuid.uuid4(), tenant_id=TENANT)

    result = await TenantSettingsRepo(_Session(row)).get_or_create(tenant_id=TENANT)

    assert result is row


async def test_new_row():
    session = _Session()

    result = await TenantSettingsRepo(session).get_or_create(tenant_id=TENANT)

    assert result is session.added[0]
    assert result.tenant_id == TENANT


async def test_parallel_first_access():
    """Without the savepoint the IntegrityError would abort the whole
    transaction of the request that lost the race."""
    session = _Session(race=True)

    result = await TenantSettingsRepo(session).get_or_create(tenant_id=TENANT)

    assert result is not None and result.smtp_host == "sunken.example.com"
    assert await TenantSettingsRepo(session).get(tenant_id=TENANT) is result
