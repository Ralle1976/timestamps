"""MFA-Policy-Logik (DB-frei): Pflicht-Rollen, Default-Set, Enforcement."""
from types import SimpleNamespace

from app.services import mfa_service


def _settings(aktiv=True, alle=False, rollen=None):
    return SimpleNamespace(
        mfa_pflicht_aktiv=aktiv,
        mfa_pflicht_alle_rollen=alle,
        mfa_pflicht_rollen=rollen,
    )


def test_default_rollen_wenn_nichts_konfiguriert():
    assert mfa_service.pflicht_rollen(_settings()) == mfa_service.MFA_DEFAULT_ROLLEN


def test_alle_rollen_expansion():
    from app.models.rollen import MitarbeiterRolle
    alle = tuple(r.value for r in MitarbeiterRolle)
    assert mfa_service.pflicht_rollen(_settings(alle=True)) == alle
    assert "mitarbeiter" in alle


def test_custom_rollen():
    assert mfa_service.pflicht_rollen(
        _settings(rollen=["mitarbeiter", "kolonnenführer"])
    ) == ("mitarbeiter", "kolonnenführer")


def test_mfa_erforderlich_matrize():
    assert not mfa_service.mfa_erforderlich("mitarbeiter", _settings(aktiv=False))
    assert mfa_service.mfa_erforderlich("admin", _settings())  # Default-Set
    assert mfa_service.mfa_erforderlich("sachbearbeiter_lohn", _settings())
    assert mfa_service.mfa_erforderlich("projektleiter", _settings())
    assert not mfa_service.mfa_erforderlich("mitarbeiter", _settings())
    assert mfa_service.mfa_erforderlich("mitarbeiter", _settings(rollen=["mitarbeiter"]))
    assert not mfa_service.mfa_erforderlich("mitarbeiter", _settings(alle=True, aktiv=False))
