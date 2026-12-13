"""Pflicht-2FA (TOTP) - Policy, Setup, Verifikation, Recovery-Codes, Reset.

Secret und Recovery-Codes verlassen die DB nie im Klartext: das TOTP-
Secret liegt Fernet-verschluesselt (SETTINGS_ENCRYPTION_KEY), Recovery-
Codes nur als SHA-256-Hash. Die Klartext-Codes zeigt der Service genau
einmal bei der Bestaetigung.
"""
import hashlib
import secrets as py_secrets
import time
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings_crypto import decrypt_secret, encrypt_secret
from app.models.mfa import UserMfaRecoveryCode, UserMfaTotp
from app.models.rollen import MitarbeiterRolle
from app.models.tenant import TenantSettings
from app.services import totp as totp_modul

# Policy-Default: Pflicht-Rollen, wenn der Mandant nichts konfiguriert.
MFA_DEFAULT_ROLLEN = ("admin", "sachbearbeiter_lohn", "disponent", "projektleiter")
RECOVERY_CODE_ANZAHL = 10
RECOVERY_CODE_LAENGE = 10  # hex-Zeichen, 5+5 mit Bindestrich bei der Ausgabe

_ROLLEN_ALLE = tuple(r.value for r in MitarbeiterRolle)


def pflicht_rollen(settings: TenantSettings) -> tuple[str, ...]:
    """Rollen mit 2FA-Pflicht laut Mandanten-Einstellung."""
    if settings.mfa_pflicht_alle_rollen:
        return _ROLLEN_ALLE
    if settings.mfa_pflicht_rollen:
        return tuple(settings.mfa_pflicht_rollen)
    return MFA_DEFAULT_ROLLEN


def mfa_erforderlich(mitarbeiter_rolle: str, settings: TenantSettings) -> bool:
    """TRUE = dieser Mitarbeiter FAELLT unter die Pflicht (Enforcement am Login)."""
    if not settings.mfa_pflicht_aktiv:
        return False
    return mitarbeiter_rolle in pflicht_rollen(settings)


async def lade_totp(db: AsyncSession, mitarbeiter_id: UUID) -> Optional[UserMfaTotp]:
    erg = await db.execute(
        select(UserMfaTotp).where(UserMfaTotp.mitarbeiter_id == mitarbeiter_id)
    )
    return erg.scalar_one_or_none()


async def setup_starten(
    db: AsyncSession,
    mitarbeiter_id: UUID,
    tenant_id: UUID,
    email: str,
    tenant_name: str,
) -> tuple[UserMfaTotp, str]:
    """Neues Secret anlegen (oder unbestaetigtes ersetzen) + otpauth-URI.

    Ein bereits aktiviertes TOTP wird hier NICHT ueberschrieben - dafuer
    gibt es den Vier-Augen-Reset.
    """
    bestehend = await lade_totp(db, mitarbeiter_id)
    if bestehend is not None and bestehend.enabled:
        raise ValueError("MFA bereits aktiviert")

    secret = totp_modul.generiere_secret()
    zeile = bestehend or UserMfaTotp(mitarbeiter_id=mitarbeiter_id, tenant_id=tenant_id)
    zeile.totp_secret_enc = encrypt_secret(secret)
    zeile.enabled = False
    zeile.confirmed_at = None
    zeile.last_used_step = None
    if bestehend is None:
        db.add(zeile)
    await db.flush()

    uri = totp_modul.provisioning_uri(secret, email, tenant_name)
    return secret, uri


def _geheimer_code(zeile: UserMfaTotp) -> str:
    secret = decrypt_secret(zeile.totp_secret_enc)
    if secret is None:
        raise RuntimeError("TOTP-Secret nicht entschluesselbar (Key fehlt?)")
    return secret


async def bestaetigen(
    db: AsyncSession,
    mitarbeiter_id: UUID,
    code: str,
    jetzt: Optional[datetime] = None,
) -> list[str]:
    """Aktiviert TOTP nach erstem gueltigen Code; liefert Recovery-Codes EINMALIG."""
    zeile = await lade_totp(db, mitarbeiter_id)
    if zeile is None or zeile.enabled:
        raise ValueError("Kein laufendes Setup")

    sekunde = (jetzt or datetime.now(timezone.utc)).timestamp()
    ergebnis = totp_modul.verifiziere(_geheimer_code(zeile), code, sekunde)
    if not ergebnis.gueltig:
        raise ValueError("Code ungueltig")

    zeile.enabled = True
    zeile.confirmed_at = jetzt or datetime.now(timezone.utc)
    zeile.last_used_step = ergebnis.step

    await db.execute(
        UserMfaRecoveryCode.__table__.delete().where(
            UserMfaRecoveryCode.mitarbeiter_id == mitarbeiter_id
        )
    )
    codes: list[str] = []
    for _ in range(RECOVERY_CODE_ANZAHL):
        roh = py_secrets.token_hex(RECOVERY_CODE_LAENGE // 2 * 2)[:RECOVERY_CODE_LAENGE]
        formatiert = f"{roh[:5]}-{roh[5:]}"
        codes.append(formatiert)
        db.add(UserMfaRecoveryCode(
            mitarbeiter_id=mitarbeiter_id,
            tenant_id=zeile.tenant_id,
            code_hash=_code_hash(roh),
        ))
    await db.flush()
    return codes


async def verify_login(
    db: AsyncSession, mitarbeiter_id: UUID, code: str
) -> bool:
    """TOTP am Login; merkt den Treffer-Step (Replay-Schutz)."""
    zeile = await lade_totp(db, mitarbeiter_id)
    if zeile is None or not zeile.enabled:
        return False
    ergebnis = totp_modul.verifiziere(
        _geheimer_code(zeile), code, time.time(), letzter_step=zeile.last_used_step
    )
    if not ergebnis.gueltig:
        return False
    zeile.last_used_step = ergebnis.step
    await db.flush()
    return True


async def recovery_verbrauchen(
    db: AsyncSession, mitarbeiter_id: UUID, code: str
) -> bool:
    """Einmal-Code einloesen (verbraucht_am gesetzt)."""
    roh = code.strip().replace("-", "").lower()
    if not roh:
        return False
    erg = await db.execute(
        select(UserMfaRecoveryCode).where(
            UserMfaRecoveryCode.mitarbeiter_id == mitarbeiter_id,
            UserMfaRecoveryCode.code_hash == _code_hash(roh),
            UserMfaRecoveryCode.verbraucht_am.is_(None),
        )
    )
    zeile = erg.scalar_one_or_none()
    if zeile is None:
        return False
    zeile.verbraucht_am = datetime.now(timezone.utc)
    await db.flush()
    return True


async def reset_ausfuehren(db: AsyncSession, mitarbeiter_id: UUID) -> None:
    """Vier-Augen-Reset: TOTP + Recovery-Codes loeschen (neuer Setup-Zwang)."""
    zeile = await lade_totp(db, mitarbeiter_id)
    if zeile is not None:
        await db.delete(zeile)
    await db.execute(
        UserMfaRecoveryCode.__table__.delete().where(
            UserMfaRecoveryCode.mitarbeiter_id == mitarbeiter_id
        )
    )
    await db.flush()


def _code_hash(roher_code: str) -> str:
    """SHA-256 ueber den normalisierten Code (Entropie macht hash ok)."""
    return hashlib.sha256(roher_code.encode("utf-8")).hexdigest()
