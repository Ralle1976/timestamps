"""The Alembic revisions must form one linear chain with a single head."""
import re
from pathlib import Path

import pytest

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
REVISION = re.compile(r'^revision(?:\s*:\s*[^=]+)?\s*=\s*["\'](\w+)["\']', re.MULTILINE)
DOWN = re.compile(r'^down_revision(?:\s*:\s*[^=]+)?\s*=\s*(?:None|["\'](\w+)["\'])', re.MULTILINE)


@pytest.fixture(scope="module")
def chain():
    revisions, parents = {}, {}
    for path in sorted(VERSIONS.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        revision = REVISION.search(source)
        down = DOWN.search(source)
        assert revision and down, f"{path.name}: revision/down_revision not declared plainly"
        revisions[revision.group(1)] = path.name
        parents[revision.group(1)] = down.group(1)
    return revisions, parents


def test_revision_ids_are_unique(chain):
    revisions, parents = chain
    assert len(set(revisions)) == len(revisions) == len(parents)


def test_every_parent_exists(chain):
    revisions, parents = chain
    unknown = {name: parent for name, parent in parents.items() if parent and parent not in revisions}
    assert not unknown, unknown


def test_one_root_one_head_no_branch(chain):
    revisions, parents = chain
    roots = [name for name, parent in parents.items() if parent is None]
    referenced = [parent for parent in parents.values() if parent]
    heads = [name for name in revisions if name not in referenced]
    branches = sorted({parent for parent in referenced if referenced.count(parent) > 1})

    assert len(roots) == 1, roots
    assert len(heads) == 1, heads
    assert not branches, branches


PINNED_HEAD = re.compile(r'^ALEMBIC_HEAD = "(\w+)"', re.MULTILINE)


def test_smoke_expects_the_head(chain):
    """The smoke pins the head it expects; a stale pin passes an unmigrated
    database and fails a migrated one."""
    revisions, parents = chain
    referenced = {parent for parent in parents.values() if parent}
    head = next(name for name in revisions if name not in referenced)

    smoke = (VERSIONS.parents[2] / "scripts" / "e2e_smoke.py").read_text(encoding="utf-8")

    assert PINNED_HEAD.search(smoke).group(1) == head
