"""Routers and services may only use attributes that exist on their
collaborators (regression test for GET /data-breach/list -> 500)."""
from scripts.mounted_modules import mounted_modules

from tests.contract_check import ContractIndex


def _write(root, relative, source):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def test_detects_broken_calls(tmp_path):
    app = tmp_path / "app"
    _write(app, "__init__.py", "")
    _write(app, "repositories/__init__.py", "")
    _write(app, "repositories/bar_repo.py", "class BarRepo:\n    async def get(self):\n        return None\n")
    _write(app, "services/foo_service.py", (
        "from app.repositories.bar_repo import BarRepo\n\n"
        "class FooService:\n"
        "    def __init__(self, session):\n"
        "        self.repo = BarRepo(session)\n\n"
        "    async def broken(self):\n"
        "        return await self.repo.find()\n\n"
        "    async def fine(self):\n"
        "        return await self.repo.get()\n"
    ))
    _write(app, "routers/foo.py", (
        "from app.services.foo_service import FooService\n"
        "from app.repositories import bar_repo\n\n"
        "async def endpoint():\n"
        "    service = FooService(None)\n"
        "    await service.list_things()\n"
        "    await bar_repo.BarRepo(None).get()\n"
        "    await FooService(None).fine()\n"
        "    return await service.fine()\n"
    ))

    index = ContractIndex(app)
    index.build()

    assert sorted(what for _, what in index.missing_attributes("app.services.foo_service")) == [
        "BarRepo.find"
    ]
    assert [what for _, what in index.missing_attributes("app.routers.foo")] == [
        "FooService.list_things"
    ]


def test_mounted_scope():
    modules = mounted_modules()

    # kolonnen_mapping is loaded by the mounted kolonnen router (response helpers)
    assert {"app.api.v1.api", "app.routers.audit", "app.routers.kolonnen_mapping"} <= modules
    assert not {
        "app.routers.muschutz", "app.routers.archive", "app.routers.sync", "app.routers.metrics",
        "app.routers.zeiterfassung",
    } & modules


def test_application_code_keeps_the_contracts():
    index = ContractIndex()
    index.build()

    broken = {
        module: index.missing_attributes(module)
        for module in sorted(mounted_modules())
        if index.missing_attributes(module)
    }
    assert not broken, broken
