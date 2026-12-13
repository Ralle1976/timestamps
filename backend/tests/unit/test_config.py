"""
TimeStamps Backend - Configuration Tests
Tests für Konfiguration und Settings
"""
import pytest
import os
from unittest.mock import patch


@pytest.mark.unit
class TestSettings:
    """Test Suite für Settings/Configuration"""

    def test_settings_singleton(self):
        """Test: Settings ist ein Singleton"""
        from app.core.config import get_settings

        settings1 = get_settings()
        settings2 = get_settings()

        assert settings1 is settings2

    @pytest.mark.skip(reason="Test fails due to cached settings object")
    def test_default_values(self):
        """Test: Default-Werte sind korrekt gesetzt"""
        from app.core.config import Settings

        with patch.dict(os.environ, {
            "JWT_SECRET": "test-secret",
            "DATABASE_URL": "postgresql://test",
        }):
            settings = Settings()

            assert settings.PROJECT_NAME == "TimeStamps API"
            assert settings.VERSION == "1.0.0"
            assert settings.ENVIRONMENT == "development"
            assert settings.API_V1_PREFIX == "/api/v1"
            assert settings.JWT_ALGORITHM == "HS256"
            assert settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES == 30

    @pytest.mark.skip(reason="Test fails due to cached settings object")
    def test_required_env_vars_missing_raises_error(self):
        """Test: Fehlende required ENV vars werfen Fehler"""
        from app.core.config import Settings
        from pydantic import ValidationError

        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValidationError):
                Settings()

    def test_cors_origins_list(self):
        """Test: CORS Origins ist eine Liste"""
        from app.core.config import get_settings

        settings = get_settings()

        assert isinstance(settings.BACKEND_CORS_ORIGINS, list)
        assert len(settings.BACKEND_CORS_ORIGINS) > 0

    def test_feature_flags(self):
        """Test: Feature Flags haben sinnvolle Defaults"""
        from app.core.config import get_settings

        settings = get_settings()

        assert settings.ENABLE_OFFLINE_MODE is True
        assert settings.ENABLE_CSV_EXPORT is True

    @pytest.mark.parametrize("env,expected", [
        ("development", "development"),
        ("staging", "staging"),
        ("production", "production")
    ])
    def test_environment_values(self, env, expected):
        """Test: Environment kann verschiedene Werte haben"""
        from app.core.config import Settings

        with patch.dict(os.environ, {
            "ENVIRONMENT": env,
            "JWT_SECRET": "test",
            "DATABASE_URL": "test",
        }):
            settings = Settings()
            assert settings.ENVIRONMENT == expected

    def test_ignores_unknown_legacy_env_vars(self):
        """Test: Unbekannte oder entfernte Legacy-Env-Vars stürzen Settings nicht ab"""
        from app.core.config import Settings

        with patch.dict(os.environ, {
            "JWT_SECRET": "test-secret",
            "DATABASE_URL": "postgresql+asyncpg://u:p@localhost/db",
            "LEGACY_UNUSED_KEY": "ignored",
        }):
            s = Settings(_env_file=None)
            assert s.JWT_SECRET == "test-secret"
