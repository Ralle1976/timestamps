"""Passkey-Verwaltung & WebAuthn-Challenges (Smartphone Biometrie).

Speichert ausschliesslich oeffentliche Schluessel in user_passkeys und sichert
Challenges ueber kurzlebige signierte JWTs inkl. Einmal-jti-Sperre ab.
"""
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
import secrets
from typing import Iterable, List, Optional, Tuple
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.security import create_access_token, verify_token
from app.models.mitarbeiter import Mitarbeiter
from app.models.passkey import UserPasskey
from app.repositories.audit_repo import AuditRepo
from app.services import webauthn_crypto

CHALLENGE_TTL_MINUTEN = 3
_CONSUMED_JTIS: "OrderedDict[str, float]" = OrderedDict()
_MAX_USED_JTIS = 4096


def _mark_challenge_used(jti: str, now_ts: float) -> bool:
    """Einmal-Schutz pro Challenge-JWT; False wenn bereits verbraucht."""
    expired = [k for k, exp in _CONSUMED_JTIS.items() if exp < now_ts]
    for k in expired:
        _CONSUMED_JTIS.pop(k, None)
    if jti in _CONSUMED_JTIS:
        return False
    _CONSUMED_JTIS[jti] = now_ts + (CHALLENGE_TTL_MINUTEN * 60) + 30
    while len(_CONSUMED_JTIS) > _MAX_USED_JTIS:
        _CONSUMED_JTIS.popitem(last=False)
    return True


def resolve_rp_and_origins(
    request_origin: Optional[str],
    request_host: Optional[str],
) -> Tuple[str, List[str]]:
    """Leitet zulassige WebAuthn Origins + RP-ID sicher aus Konfiguration und Request ab."""
    configured = [settings.FRONTEND_URL, *settings.BACKEND_CORS_ORIGINS]
    allowed = {o.rstrip("/").lower() for o in configured if o}

    frontend_host = (urlparse(settings.FRONTEND_URL).hostname or "").lower()
    if request_origin:
        parsed = urlparse(request_origin)
        req_host = (parsed.hostname or "").lower()
        req_norm = f"{parsed.scheme}://{parsed.netloc}".rstrip("/").lower()
        is_local = req_host in ("localhost", "127.0.0.1")
        is_subdomain = bool(frontend_host and (req_host == frontend_host or req_host.endswith(f".{frontend_host}")))
        if (is_local or (parsed.scheme == "https" and is_subdomain)) and req_norm:
            allowed.add(req_norm)

    host_only = (request_host or "").split(":")[0].lower()
    if request_origin:
        rp_candidate = (urlparse(request_origin).hostname or "").lower()
    else:
        rp_candidate = host_only
    rp_id = rp_candidate or frontend_host or "localhost"
    return rp_id, sorted(allowed)


def _issue_challenge_token(
    *,
    purpose: str,
    rp_id: str,
    origins: Iterable[str],
    mitarbeiter_id: Optional[UUID] = None,
) -> Tuple[str, str]:
    challenge = webauthn_crypto.b64url_encode(secrets.token_bytes(32))
    jti = secrets.token_urlsafe(16)
    token = create_access_token(
        data={
            "type": "webauthn_challenge",
            "purpose": purpose,
            "challenge": challenge,
            "rp_id": rp_id,
            "origins": list(origins),
            "sub": str(mitarbeiter_id) if mitarbeiter_id else None,
            "jti": jti,
        },
        expires_delta=timedelta(minutes=CHALLENGE_TTL_MINUTEN),
    )
    return challenge, token


async def zaehle_fuer_mitarbeiter(db: AsyncSession, mitarbeiter_id: UUID) -> int:
    count = await db.scalar(
        select(func.count(UserPasskey.id)).where(UserPasskey.mitarbeiter_id == mitarbeiter_id)
    )
    return int(count or 0)


async def liste_fuer_mitarbeiter(db: AsyncSession, mitarbeiter_id: UUID) -> List[UserPasskey]:
    erg = await db.execute(
        select(UserPasskey)
        .where(UserPasskey.mitarbeiter_id == mitarbeiter_id)
        .order_by(UserPasskey.created_at.desc())
    )
    return list(erg.scalars().all())


async def loesche_passkey(
    db: AsyncSession,
    *,
    passkey_id: UUID,
    mitarbeiter: Mitarbeiter,
) -> bool:
    erg = await db.execute(
        select(UserPasskey).where(
            UserPasskey.id == passkey_id,
            UserPasskey.mitarbeiter_id == mitarbeiter.id,
            UserPasskey.tenant_id == mitarbeiter.tenant_id,
        )
    )
    row = erg.scalar_one_or_none()
    if row is None:
        return False
    name = row.geraete_name
    await db.delete(row)
    await db.flush()
    await AuditRepo(db).log(
        tenant_id=mitarbeiter.tenant_id,
        user_id=mitarbeiter.id,
        aktion="passkey_entfernt",
        entitaet_typ="mitarbeiter",
        entitaet_id=mitarbeiter.id,
        alt_wert={"geraete_name": name, "passkey_id": str(passkey_id)},
    )
    return True


async def registrierung_starten(
    db: AsyncSession,
    *,
    mitarbeiter: Mitarbeiter,
    rp_id: str,
    origins: Iterable[str],
) -> Tuple[dict, str]:
    bestehend = await liste_fuer_mitarbeiter(db, mitarbeiter.id)
    challenge, challenge_token = _issue_challenge_token(
        purpose="register",
        rp_id=rp_id,
        origins=origins,
        mitarbeiter_id=mitarbeiter.id,
    )
    display = f"{mitarbeiter.vorname} {mitarbeiter.nachname}".strip() or mitarbeiter.email
    options = {
        "challenge": challenge,
        "rp": {"id": rp_id, "name": "TimeStamps"},
        "user": {
            "id": webauthn_crypto.b64url_encode(mitarbeiter.id.bytes),
            "name": mitarbeiter.email,
            "displayName": display,
        },
        "pubKeyCredParams": [
            {"type": "public-key", "alg": webauthn_crypto.ALG_ES256},
            {"type": "public-key", "alg": webauthn_crypto.ALG_RS256},
            {"type": "public-key", "alg": webauthn_crypto.ALG_EDDSA},
        ],
        "timeout": 90000,
        "attestation": "none",
        "excludeCredentials": [
            {
                "type": "public-key",
                "id": pk.credential_id,
                **({"transports": pk.transports} if pk.transports else {}),
            }
            for pk in bestehend
        ],
        "authenticatorSelection": {
            "residentKey": "preferred",
            "userVerification": "preferred",
        },
    }
    return options, challenge_token


async def registrierung_abschliessen(
    db: AsyncSession,
    *,
    mitarbeiter: Mitarbeiter,
    challenge_token: str,
    raw_id: str,
    client_data_json: str,
    attestation_object: str,
    transports: Optional[List[str]],
    geraete_name: str,
) -> UserPasskey:
    payload = verify_token(challenge_token, expected_type="webauthn_challenge")
    if (
        payload is None
        or payload.get("purpose") != "register"
        or payload.get("sub") != str(mitarbeiter.id)
    ):
        raise webauthn_crypto.WebAuthnError("Registrierungs-Challenge ungueltig oder abgelaufen.")

    jti = str(payload.get("jti") or "")
    if not jti or not _mark_challenge_used(jti, datetime.now(timezone.utc).timestamp()):
        raise webauthn_crypto.WebAuthnError("Challenge wurde bereits verwendet.")

    verified = webauthn_crypto.verify_registration(
        client_data_b64=client_data_json,
        attestation_object_b64=attestation_object,
        raw_id_b64=raw_id,
        expected_challenge=str(payload["challenge"]),
        expected_rp_id=str(payload["rp_id"]),
        allowed_origins=payload.get("origins") or [],
    )

    existing = await db.scalar(
        select(UserPasskey).where(UserPasskey.credential_id == verified.credential_id)
    )
    if existing is not None:
        raise webauthn_crypto.WebAuthnError("Dieser Passkey ist bereits registriert.")

    label = (geraete_name or "").strip()[:80] or "Smartphone / Gerät"
    row = UserPasskey(
        tenant_id=mitarbeiter.tenant_id,
        mitarbeiter_id=mitarbeiter.id,
        credential_id=verified.credential_id,
        public_key_pem=verified.public_key_pem,
        alg=verified.alg,
        sign_count=verified.sign_count,
        transports=transports or None,
        geraete_name=label,
    )
    db.add(row)
    await db.flush()
    await AuditRepo(db).log(
        tenant_id=mitarbeiter.tenant_id,
        user_id=mitarbeiter.id,
        aktion="passkey_registriert",
        entitaet_typ="mitarbeiter",
        entitaet_id=mitarbeiter.id,
        neuer_wert={"geraete_name": label, "passkey_id": str(row.id)},
    )
    return row


async def authentifizierung_starten(
    db: AsyncSession,
    *,
    purpose: str,
    rp_id: str,
    origins: Iterable[str],
    mitarbeiter_id: Optional[UUID] = None,
    allowed_ids: Optional[List[UserPasskey]] = None,
) -> Tuple[dict, str]:
    challenge, challenge_token = _issue_challenge_token(
        purpose=purpose,
        rp_id=rp_id,
        origins=origins,
        mitarbeiter_id=mitarbeiter_id,
    )
    options: dict = {
        "challenge": challenge,
        "rpId": rp_id,
        "timeout": 90000,
        "userVerification": "preferred",
    }
    if allowed_ids is not None:
        options["allowCredentials"] = [
            {
                "type": "public-key",
                "id": pk.credential_id,
                **({"transports": pk.transports} if pk.transports else {}),
            }
            for pk in allowed_ids
        ]
    return options, challenge_token


async def authentifizierung_abschliessen(
    db: AsyncSession,
    *,
    challenge_token: str,
    raw_id: str,
    client_data_json: str,
    authenticator_data: str,
    signature: str,
    expected_purpose: str,
) -> Mitarbeiter:
    payload = verify_token(challenge_token, expected_type="webauthn_challenge")
    if payload is None or payload.get("purpose") != expected_purpose:
        raise webauthn_crypto.WebAuthnError("Passkey-Challenge ungueltig oder abgelaufen.")

    jti = str(payload.get("jti") or "")
    if not jti or not _mark_challenge_used(jti, datetime.now(timezone.utc).timestamp()):
        raise webauthn_crypto.WebAuthnError("Challenge wurde bereits verwendet.")

    erg = await db.execute(
        select(UserPasskey).where(UserPasskey.credential_id == raw_id)
    )
    pk = erg.scalar_one_or_none()
    if pk is None:
        raise webauthn_crypto.WebAuthnError("Unbekannter Passkey.")

    expected_sub = payload.get("sub")
    if expected_sub and str(pk.mitarbeiter_id) != str(expected_sub):
        raise webauthn_crypto.WebAuthnError("Passkey gehoert nicht zu diesem Konto.")

    m_erg = await db.execute(
        select(Mitarbeiter)
        .options(selectinload(Mitarbeiter.kolonne_mitgliedschaften))
        .where(Mitarbeiter.id == pk.mitarbeiter_id)
    )
    mitarbeiter = m_erg.scalar_one_or_none()
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise webauthn_crypto.WebAuthnError("Konto deaktiviert oder nicht gefunden.")

    verified = webauthn_crypto.verify_authentication(
        client_data_b64=client_data_json,
        authenticator_data_b64=authenticator_data,
        signature_b64=signature,
        public_key_pem=pk.public_key_pem,
        alg=pk.alg,
        stored_sign_count=pk.sign_count,
        expected_challenge=str(payload["challenge"]),
        expected_rp_id=str(payload["rp_id"]),
        allowed_origins=payload.get("origins") or [],
    )
    pk.sign_count = verified.new_sign_count
    pk.letzte_nutzung = datetime.now(timezone.utc)
    await db.flush()
    return mitarbeiter
