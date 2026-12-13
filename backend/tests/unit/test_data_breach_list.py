"""DataBreachService.list_breaches (GET /data-breach/list answered 500 in
production because the method the router called did not exist)."""
import uuid

from app.services.data_breach_service import DataBreachService


class _RepoSpy:
    def __init__(self):
        self.calls = []

    async def list_for_tenant(self, **kwargs):
        self.calls.append(kwargs)
        return ["breach"]


async def test_list_breaches_delegates_scoped():
    service = DataBreachService(session=None)
    service.repo = _RepoSpy()
    tenant_id = uuid.uuid4()

    result = await service.list_breaches(tenant_id=tenant_id, limit=20, offset=40)

    assert result == ["breach"]
    assert service.repo.calls == [{"tenant_id": tenant_id, "limit": 20, "offset": 40}]
