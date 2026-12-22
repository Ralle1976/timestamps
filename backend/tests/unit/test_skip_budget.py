"""The skip budget guard (tests/unit/skip_budget.py) on written sources, then on the tree."""

import textwrap

from tests.unit.skip_budget import BUDGET, INTEGRATION, XFAIL_RULE, problems


def source_of(text: str) -> str:
    return textwrap.dedent(text).lstrip("\n")


def test_every_form_counts_once():
    source = source_of(
        """
        import pytest as pt
        from pytest import skip

        pytestmark = pt.mark.integration

        @pt.mark.skip(reason="#1 db down")
        @pt.mark.skipif(False, reason="no redis")
        def test_a(): assert 1

        @pytest.mark.parametrize("x", [1, pytest.param(2, marks=pytest.mark.skip(reason="#2"))])
        def test_b(x): assert x

        def test_c():
            skip("#3 not here")
            pytest.importorskip("redis")

        class TestD:
            pytestmark = pytest.mark.skip(reason="#4 class wide")

            def test_e(self): assert 1

            def test_f(self): assert 2
        """
    )
    # test_a 2, the param 1, test_c 2, the class marker on test_e and on test_f 2
    assert problems(source, "t.py", 7) == []
    assert problems(source, "t.py", 6) == ["t.py: 7 skips, budget is 6"]


def test_budget_must_be_exact():
    source = source_of(
        """
        import pytest

        @pytest.mark.skip(reason="x")
        def test_a(): assert 1
        """
    )
    assert problems(source, "t.py", 1) == []
    assert problems(source, "t.py", None) == ["t.py: 1 skips and no budget for this file"]
    assert problems(source, "t.py", 2) == ["t.py: 1 skips, budget is 2"]
    assert problems("def test_a():\n    assert 1\n", "t.py", 0) == []
    assert problems("def test_a():\n    assert 1\n", "t.py", 1) == ["t.py: 0 skips, budget is 1"]


def test_skip_needs_a_reason():
    source = source_of(
        """
        import pytest

        @pytest.mark.skip
        @pytest.mark.skipif(False)
        def test_a(): assert 1

        @pytest.mark.skip(reason="   ")
        def test_b(): assert 1

        def test_c():
            pytest.skip()

        def test_d():
            pytest.skip("#9 fine")

        @pytest.mark.skip(reason=WHY)
        def test_e(): assert 1
        """
    )
    assert problems(source, "t.py", 6) == [
        "t.py:3: pytest.mark.skip used without arguments",
        "t.py:4: pytest.mark.skipif without a reason",
        "t.py:7: pytest.mark.skip without a reason",
        "t.py:11: pytest.skip without a reason",
    ]


def test_reason_may_be_composed():
    # the forms of the tree: an f-string, and one glued together from several literals
    source = source_of(
        """
        import pytest

        @pytest.mark.skip(reason=f"#1 {WHY}")
        def test_a(): assert 1

        def test_b():
            pytest.skip(f"Postgres down ({type(exc).__name__}) - " "needs a real DB")
        """
    )
    assert problems(source, "t.py", 2) == []


def test_xfail_only_strict_with_an_issue():
    source = source_of(
        """
        import pytest

        @pytest.mark.xfail(strict=True, reason="#177 stamp")
        def test_a(): assert 1

        @pytest.mark.xfail(reason="#177 no strict")
        def test_b(): assert 1

        @pytest.mark.xfail(strict=True, reason="flaky")
        def test_c(): assert 1

        @pytest.mark.xfail(strict=False, reason="#177")
        def test_d(): assert 1

        def test_e():
            pytest.xfail("#177 imperative")
        """
    )
    assert problems(source, "t.py", 5) == [
        f"t.py:6: {XFAIL_RULE}",
        f"t.py:9: {XFAIL_RULE}",
        f"t.py:12: {XFAIL_RULE}",
        f"t.py:16: {XFAIL_RULE}",
    ]


def test_module_skip_is_refused():
    source = source_of(
        """
        import pytest

        pytestmark = [pytest.mark.integration, pytest.mark.skip(reason="#1 whole file")]
        """
    )
    assert problems(source, "t.py", 1) == ["t.py:3: skip at module level is not allowed (pytestmark)"]


def test_running_test_needs_a_body():
    source = textwrap.dedent(
        '''
        import pytest

        def test_a(): ...

        def test_b():
            """Only prose."""
            pass

        async def test_c():
            pass

        def test_d():
            assert 1

        def helper(): ...

        class TestE:
            def test_f(self): ...
        '''
    ).lstrip("\n")
    assert problems(source, "t.py", 0) == [
        "t.py:3: test_a has no body",
        "t.py:5: test_b has no body",
        "t.py:9: test_c has no body",
        "t.py:18: test_f has no body",
    ]


def test_skipped_test_may_wait_for_its_body():
    # the known debt of the tree: skipped and still a placeholder. It is in the
    # budget, which goes down as tests get repaired - the body rule starts when
    # the skip goes.
    source = source_of(
        """
        import pytest

        @pytest.mark.skip(reason="#1 endpoint missing")
        def test_a(): pass

        class TestB:
            pytestmark = pytest.mark.skip(reason="#1 class wide")

            def test_c(self): ...
        """
    )
    assert problems(source, "t.py", 2) == []


def test_other_skips_do_not_count():
    # a name that leads back to pytest counts (import_names); other modules
    # keep their own name. unittest's skips are refused, see test_skip_budget_forms
    source = source_of(
        """
        def test_a():
            helper.skip("not pytest")
        """
    )
    assert problems(source, "t.py", 0) == []


def test_skip_budget():
    # the conftest of tests/ sits above the integration suite and can skip it too
    files = sorted(INTEGRATION.rglob("*.py"))
    names = [path.relative_to(INTEGRATION).as_posix() for path in files]
    files.append(INTEGRATION.parent / "conftest.py")
    names.append("../conftest.py")
    found = [f"{name}: budget for a file that does not exist" for name in sorted(set(BUDGET) - set(names))]
    for path, name in zip(files, names):
        found += problems(path.read_text(encoding="utf-8-sig"), name, BUDGET.get(name))
    assert not found, "\n".join(found)
