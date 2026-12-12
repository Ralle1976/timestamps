"""
Unit Tests for the Antrag model (no database required)
Covers the 'angezeigt' status constraint and the is_anzeige property
from Phase 2 (krank = Anzeige, §5 EFZG)
"""
import pytest

from app.models.antrag import Antrag


class TestAntragModelAnzeige:
    """Test krank = Anzeige (§5 EFZG) on the Antrag model"""

    @staticmethod
    def _status_check_constraint():
        return next(
            c
            for c in Antrag.__table__.constraints
            if getattr(c, "name", None) == "check_status_values"
        )

    def test_check_constraint_contains_angezeigt(self):
        """Test that the status CHECK constraint allows 'angezeigt'"""
        sqltext = self._status_check_constraint().sqltext.text
        assert "angezeigt" in sqltext
        for allowed in ("offen", "genehmigt", "abgelehnt", "zurückgezogen"):
            assert allowed in sqltext

    def test_is_anzeige_true_for_krank(self):
        """Test that a sick report is classified as notification"""
        antrag = Antrag(typ="krank", status="angezeigt")
        assert antrag.is_anzeige is True

    def test_is_anzeige_false_for_urlaub(self):
        """Test that vacation is a regular request, not a notification"""
        antrag = Antrag(typ="urlaub", status="offen")
        assert antrag.is_anzeige is False
