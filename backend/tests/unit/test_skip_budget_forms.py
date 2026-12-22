"""The forms the budget refuses instead of counting: a skip it could not follow,
unittest's skips, a skip at module level by call.

Each form really skips tests under pytest. The budget reads the source and does
not run it, so it fails closed where it cannot see what a name stands for.
"""

import textwrap

from tests.unit.skip_budget import problems


def source_of(text: str) -> str:
    return textwrap.dedent(text).lstrip("\n")


def test_unplaced_marker_is_refused():
    # kept in a variable, returned by a helper, or put into a list of
    # parameters: the marker skips tests through a name the budget cannot resolve
    source = source_of(
        """
        import pytest

        NO_DB = pytest.mark.skip(reason="#1 db down")

        def myskip(reason):
            return pytest.mark.skip(reason=reason)

        CASES = [pytest.param(1, marks=[pytest.mark.skip(reason="#2")])]

        @NO_DB
        def test_a(): assert 1

        @myskip("#3")
        def test_b(): assert 1

        @pytest.mark.parametrize("x", CASES)
        def test_c(x): assert x
        """
    )
    out_of_place = "skip marker outside a decorator or pytestmark: the budget cannot follow it"
    assert problems(source, "t.py", 3) == [
        f"t.py:3: {out_of_place}",
        f"t.py:6: {out_of_place}",
        f"t.py:8: {out_of_place}",
    ]


def test_pytest_under_another_name_is_refused():
    source = source_of(
        """
        import pytest

        mark = pytest.mark
        s = pytest.skip

        @mark.skip(reason="#1")
        def test_a(): assert 1

        def test_b():
            s("#2")
        """
    )
    alias = "pytest under another name is not counted: import it as the name you want"
    assert problems(source, "t.py", 0) == [f"t.py:3: {alias}", f"t.py:4: {alias}"]


def test_other_markers_may_stay_in_a_name():
    source = source_of(
        """
        import pytest

        SLOW = pytest.mark.slow
        pytestmark = pytest.mark.integration
        """
    )
    assert problems(source, "t.py", 0) == []


def test_marker_named_without_a_call_counts_and_needs_arguments():
    source = source_of(
        """
        from pytest.mark import skip as sk

        @sk
        def test_a(): assert 1
        """
    )
    assert problems(source, "t.py", 1) == ["t.py:3: pytest.mark.skip used without arguments"]


def test_module_skip_by_call_is_refused():
    source = source_of(
        """
        import pytest

        pytest.skip("#1 no db here", allow_module_level=True)
        """
    )
    assert problems(source, "t.py", 1) == [
        "t.py:3: skip at module level is not allowed (pytest.skip allow_module_level=True)"
    ]
    # the form of the tree: a fixture that skips its tests, the module stays
    source = source_of(
        """
        import pytest

        pytest.skip("#1 db not ready", allow_module_level=False)
        """
    )
    assert problems(source, "t.py", 1) == []


def test_unittest_skips_are_refused():
    # unittest's decorators and exceptions skip under pytest as well. The budget
    # counts pytest's forms and refuses the others instead of overlooking them.
    source = source_of(
        """
        import unittest
        from unittest import skip

        @skip("x")
        def test_a(): assert 1

        class TestB(unittest.TestCase):
            @unittest.skipIf(False, "y")
            def test_c(self): assert 1

            def test_d(self):
                raise unittest.SkipTest("z")
        """
    )
    refused = "unittest TestCase and skips are not allowed here: the budget counts pytest's forms"
    assert problems(source, "t.py", 4) == [
        f"t.py:4: {refused}",
        f"t.py:7: {refused}",
        f"t.py:8: {refused}",
        f"t.py:12: {refused}",
    ]


def test_pytestmark_over_a_name_is_refused():
    source = source_of(
        """
        import pytest

        pytestmark = MARK
        """
    )
    blind = "pytestmark over a name: the budget cannot see what it holds"
    assert problems(source, "t.py", 0) == [f"t.py:3: {blind}"]

    source = source_of(
        """
        import pytest

        pytestmark = [pytest.mark.integration, NO_DB, *MORE]
        """
    )
    assert problems(source, "t.py", 0) == [f"t.py:3: {blind}"]
