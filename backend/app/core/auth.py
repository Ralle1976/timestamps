"""
TimeStamps Backend - Authentication & Authorization
Secure HS256 JWT authentication and database-authoritative RBAC.
"""
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from types import SimpleNamespace
from typing import Optional
import hashlib
import uuid
from datetime import datetime, timezone

from app.core.config import settings
from app.core.pruefer_allowlist import PRUEFER_WRITE_ALLOWLIST
from app.core.identity import resolve_mitarbeiter
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.models.rollen import ist_backoffice_rolle
from app.models.wave5 import ApiToken
import structlog

logger = structlog.get_logger()
security = HTTPBearer(auto_error=False)


def hash_api_key(raw_key: str) -> str:
    """SHA-256 hex digest of a raw X-API-Key."""
    return hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()


async def resolve_api_token(db: AsyncSession, raw_key: str) -> Optional[ApiToken]:
    """Lookup an active ApiToken by SHA-256 hash."""
    token_hash = hash_api_key(raw_key)
    return (
        await db.execute(
            select(ApiToken).where(
                ApiToken.token_hash == token_hash,
                ApiToken.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()


class AuthError(HTTPException):
    """Custom authentication error"""

    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class TokenPayload:
    """JWT Token Payload.

    After get_current_user the fields are DB-resolved:
    user_id = mitarbeiter.id (FK-safe for write paths) and
    tenant_id = mitarbeiter.tenant_id (database authority).
    auth_user_id keeps the raw JWT subject;
    mitarbeiter carries the resolved row for role checks.
    """

    def __init__(self, payload: dict):
        sub = payload.get("sub")
        if not sub:
            raise AuthError("Token missing user_id (sub)")
        try:
            self.auth_user_id: uuid.UUID = uuid.UUID(str(sub))
        except (TypeError, ValueError):
            raise AuthError("Token has invalid user_id (sub)")

        # Alias for the raw subject; overwritten with mitarbeiter.id
        # by get_current_user once the identity is resolved.
        self.user_id: uuid.UUID = self.auth_user_id
        self.mitarbeiter: Optional[Mitarbeiter] = None
        self.api_token_id: Optional[uuid.UUID] = None
        self.api_token_scope: Optional[str] = None

        # Optional tenant hint from claims; the DB value is always authoritative.
        tenant_id_str = payload.get("tenant_id")
        self.tenant_id: Optional[uuid.UUID] = (
            uuid.UUID(tenant_id_str) if tenant_id_str else None
        )

        self.email: str = payload.get("email", "")
        self.role: str = payload.get("role", "authenticated")
        self.exp: int = payload.get("exp", 0)

    def is_expired(self) -> bool:
        """Check if token is expired"""
        return datetime.now(timezone.utc).timestamp() > self.exp

    def validate(self):
        """Validate token payload.

        tenant_id is intentionally NOT required here: it is resolved
        from the mitarbeiter row in get_current_user (DB authority).
        """
        if not self.user_id:
            raise AuthError("Token missing user_id (sub)")

        if self.is_expired():
            raise AuthError("Token has expired")


class AuthService:
    """Authentication Service"""

    @staticmethod
    def decode_token(token: str) -> TokenPayload:
        """
        Decode and validate JWT token

        Args:
            token: JWT token string

        Returns:
            TokenPayload: Decoded token payload

        Raises:
            AuthError: If token is invalid or expired
        """
        try:
            # Pin to symmetric HMAC algorithm; explicitly reject alg=none / confusion
            pinned_alg = settings.JWT_ALGORITHM
            if not pinned_alg or pinned_alg.lower() == "none" or pinned_alg not in ("HS256", "HS384", "HS512"):
                raise AuthError("Unsupported token algorithm")
            header = jwt.get_unverified_header(token)
            if header.get("alg") != pinned_alg:
                raise AuthError("Invalid token algorithm")

            # Decode JWT with pinned HS256 algorithm and expected audience
            payload = jwt.decode(
                token,
                settings.JWT_SECRET,
                algorithms=[pinned_alg],
                audience="authenticated",
            )

            # Tokens that carry an issuer must match our issuer (or legacy
            # "timestamps"); legacy tokens without iss remain acceptable.
            iss = payload.get("iss")
            if iss is not None and iss not in {settings.JWT_ISSUER, "timestamps"}:
                raise AuthError("Token issuer is not trusted")

            # Only access tokens authenticate a request. Refresh and
            # password-reset tokens share the signing key and the sub
            # claim, so without this check a 7-day refresh token would
            # work as a Bearer credential. Legacy access tokens
            # carry no type claim and stay accepted.
            token_type = payload.get("type")
            if token_type is not None and token_type != "access":
                logger.warning("token_type_rejected", token_type=str(token_type))
                raise AuthError("Token is not an access token")

            # Create and validate payload
            token_payload = TokenPayload(payload)
            token_payload.validate()

            logger.info(
                "token_decoded",
                user_id=str(token_payload.user_id),
                tenant_id=str(token_payload.tenant_id),
            )

            return token_payload

        except AuthError:
            raise
        except jwt.ExpiredSignatureError:
            logger.warning("token_decode_expired")
            raise AuthError("Token has expired")
        except InvalidTokenError as e:
            logger.warning("token_decode_error", error=str(e))
            raise AuthError("Invalid token")
        except ValueError as e:
            logger.warning("token_validation_error", error=str(e))
            raise AuthError("Token validation failed")


# TimeStamps v2 (MS 1): pruefer_readonly ist ein Nur-Lesen-Prüfer. Jede
# geschützte Route läuft durch get_current_user, deshalb sitzt der
# Schreibblock hier (DB-Autorität, kein Bypass über eine vergessene
# Router-Abhängigkeit). Selbst-Dienste (Logout, eigenes Passwort)
# bleiben erlaubt; die Ausnahmen stehen in pruefer_allowlist.
PRUEFER_READONLY_ROLE = "pruefer_readonly"
PRUEFER_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


# Dependency: Get current authenticated user
async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> TokenPayload:
    """
    FastAPI dependency to get the current authenticated user (JWT Bearer or X-API-Key).
    """
    if credentials is not None:
        scheme = getattr(credentials, "scheme", "Bearer") or "Bearer"
        if scheme.lower() != "bearer" or not getattr(credentials, "credentials", None):
            raise AuthError("Missing Authorization header or X-API-Key")
        payload = AuthService.decode_token(credentials.credentials)

        mitarbeiter = await resolve_mitarbeiter(
            db, payload.auth_user_id, claim_tenant_id=payload.tenant_id
        )
        if mitarbeiter is None:
            logger.warning(
                "identity_unresolved",
                auth_user_id=str(payload.auth_user_id),
                path=request.url.path,
            )
            raise AuthError("No employee profile found for the authenticated user")
        if not mitarbeiter.is_active:
            raise AuthError("Employee profile is deactivated")

        resolved_role = (
            str(mitarbeiter.rolle)
            if getattr(mitarbeiter, "rolle", None)
            else str(payload.role)
        )
        payload.user_id = mitarbeiter.id
        payload.tenant_id = mitarbeiter.tenant_id
        payload.mitarbeiter = mitarbeiter
        # Persist scalar identifiers on request.state immediately so logging /
        # exception handlers never touch ORM relations after get_db() rollback/close.
        request.state.user = payload
        request.state.user_id = payload.user_id
        request.state.tenant_id = payload.tenant_id
        request.state.role = resolved_role

        if (
            mitarbeiter.rolle == PRUEFER_READONLY_ROLE
            and request.method in PRUEFER_WRITE_METHODS
            and request.url.path not in PRUEFER_WRITE_ALLOWLIST
        ):
            logger.warning(
                "pruefer_readonly_write_blocked",
                user_id=str(mitarbeiter.id),
                method=request.method,
                path=request.url.path,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Read-only role: writes are not permitted",
            )
    else:
        raw_api_key = request.headers.get("X-API-Key")
        if not raw_api_key or not raw_api_key.strip():
            raise AuthError("Missing Authorization header or X-API-Key")

        api_token = await resolve_api_token(db, raw_api_key)
        if api_token is None:
            raise AuthError("Invalid API key")

        now_utc = datetime.now(timezone.utc)
        exp_at = api_token.gueltig_bis
        if exp_at is not None:
            if exp_at.tzinfo is None:
                exp_at = exp_at.replace(tzinfo=timezone.utc)
            if exp_at < now_utc:
                raise AuthError("API key has expired")

        if api_token.scope == "read" and request.method in PRUEFER_WRITE_METHODS:
            request.state.user_id = api_token.erstellt_von or api_token.id
            request.state.tenant_id = api_token.tenant_id
            request.state.role = PRUEFER_READONLY_ROLE
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="API key read scope: writes are not permitted",
            )

        actor_id = api_token.erstellt_von or api_token.id
        creator_email = f"api-key+{api_token.prefix}@system.local"
        if api_token.erstellt_von is not None:
            creator = (
                await db.execute(
                    select(Mitarbeiter).where(
                        Mitarbeiter.id == api_token.erstellt_von,
                        Mitarbeiter.tenant_id == api_token.tenant_id,
                    )
                )
            ).scalar_one_or_none()
            if creator is not None:
                if not creator.is_active:
                    raise AuthError("API key creator account is deactivated")
                actor_id = creator.id
                creator_email = creator.email

        if api_token.scope == "admin":
            eff_role = "admin"
            eff_perms = None
        elif api_token.scope == "read_write":
            eff_role = "disponent"
            eff_perms = {
                "auftraege_bearbeiten": True,
                "auswertung_export": True,
                "mitarbeiter_lesen": "alle",
                "auftraege_sichtbarkeit": "alle",
            }
        else:
            eff_role = PRUEFER_READONLY_ROLE
            eff_perms = None

        principal = SimpleNamespace(
            id=actor_id,
            tenant_id=api_token.tenant_id,
            email=creator_email,
            name=f"API Key ({api_token.name})",
            vorname="API",
            nachname=api_token.name,
            rolle=eff_role,
            abteilung=None,
            kolonne_id=None,
            kolonne_mitgliedschaften=[],
            erfasst_eigene_zeit=False,
            is_active=True,
            berechtigungen_json=eff_perms,
            preferred_locale="de",
            token_version=0,
        )
        api_token.letzte_nutzung_am = now_utc

        payload = TokenPayload(
            {
                "sub": str(actor_id),
                "tenant_id": str(api_token.tenant_id),
                "email": creator_email,
                "role": "authenticated",
                "exp": int(now_utc.timestamp()) + 3600,
            }
        )
        payload.user_id = actor_id
        payload.tenant_id = api_token.tenant_id
        payload.mitarbeiter = principal  # type: ignore[assignment]
        payload.api_token_id = api_token.id
        payload.api_token_scope = api_token.scope

    if settings.DEMO_MODE:
        from app.services.demo_sandbox_service import (
            SANDBOX_COOKIE_NAME,
            apply_demo_tenant_rls,
            ensure_sandbox_not_expired,
            verify_sandbox_cookie,
        )

        raw_cookie = request.cookies.get(SANDBOX_COOKIE_NAME) if hasattr(request, "cookies") else None
        verified = verify_sandbox_cookie(raw_cookie)
        if raw_cookie and verified is None:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="Demo-Sandbox abgelaufen — bitte Demo neu starten.",
            )
        if verified is not None and verified[0] != payload.tenant_id:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="Token passt nicht zur aktiven Demo-Sandbox.",
            )
        await ensure_sandbox_not_expired(db, payload.tenant_id)
        await apply_demo_tenant_rls(db, payload.tenant_id)

    # Keep request.state consistent with the resolved identity
    # (tenant_context_middleware only set claim-based values before).
    resolved_role = (
        str(payload.mitarbeiter.rolle)
        if getattr(payload, "mitarbeiter", None) and getattr(payload.mitarbeiter, "rolle", None)
        else str(payload.role)
    )
    request.state.user = payload
    request.state.user_id = payload.user_id
    request.state.tenant_id = payload.tenant_id
    request.state.role = resolved_role

    structlog.contextvars.bind_contextvars(
        tenant_id=str(payload.tenant_id) if payload.tenant_id else None,
        user_id=str(payload.user_id) if payload.user_id else None,
        role=resolved_role,
    )

    return payload


# Dependency: Get current user's tenant_id
async def get_current_tenant_id(
    current_user: TokenPayload = Depends(get_current_user),
) -> uuid.UUID:
    """
    FastAPI dependency to get current user's tenant_id (DB-resolved)

    Usage:
        @router.get("/data")
        async def get_data(tenant_id: uuid.UUID = Depends(get_current_tenant_id)):
            # tenant_id resolved from the mitarbeiter row
    """
    return current_user.tenant_id


# Dependency: Require admin role
# Only tenant admins hold full administrative privileges. Operational roles
# (kolonnenführer, disponent/projektleiter, sachbearbeiter_lohn) must use
# dedicated operational guards rather than ADMIN_ROLES.
ADMIN_ROLES = ("admin",)
PLANER_ROLES = ("admin", "disponent", "projektleiter", "kolonnenführer")
PLANER_BACKOFFICE_ROLES = (
    "admin",
    "disponent",
    "projektleiter",
    "kolonnenführer",
    "sachbearbeiter_lohn",
    "pruefer_readonly",
)


async def require_admin(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """
    FastAPI dependency to require admin role

    Usage:
        @router.delete("/user/{user_id}")
        async def delete_user(
            user_id: uuid.UUID,
            admin: TokenPayload = Depends(require_admin)
        ):
            # Only admins can execute this

    Identity and role come exclusively from the database: the identity
    is resolved by get_current_user (JWT sub -> mitarbeiter), the role
    is read from mitarbeiter.rolle. JWT role claims are not an
    authorization source because role claims are not trusted over DB state.
    """
    mitarbeiter = current_user.mitarbeiter

    if (
        not mitarbeiter
        or not mitarbeiter.is_active
        or mitarbeiter.rolle not in ADMIN_ROLES
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    return current_user


async def require_tenant_admin(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Nur die Rolle 'admin' des Mandanten - für Einstellungen, die den
    ganzen Mandanten betreffen (Mailweg, Mindestlohn). kolonnenführer hat
    Betriebsrechte (ADMIN_ROLES), diese Einstellungen aber nicht."""
    mitarbeiter = current_user.mitarbeiter

    if (
        not mitarbeiter
        or not mitarbeiter.is_active
        or mitarbeiter.rolle != "admin"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    return current_user


async def require_backoffice(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Nur Verwaltungsrollen — der Backoffice-Cockpit ist kein Feld-Arbeitsplatz.

    Projektleiter, Sachbearbeiter_lohn und Pruefer_readonly haben keine
    Adminrechte, arbeiten aber im Backoffice (ihre Startroute ist /cockpit).
    Fuer Cockpit-Kennzahlen reicht deshalb die Verwaltungsrolle.
    """
    mitarbeiter = current_user.mitarbeiter

    if (
        not mitarbeiter
        or not mitarbeiter.is_active
        or not ist_backoffice_rolle(mitarbeiter.rolle)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Backoffice-Zugang erforderlich",
        )

    return current_user


async def require_lohn_oder_pruefer(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Lesezugriff auf Monatsabschluss-Cockpit & GoBD Z1/Z2/Z3 (Admin, Lohn, Pruefer)."""
    mitarbeiter = current_user.mitarbeiter
    if (
        not mitarbeiter
        or not mitarbeiter.is_active
        or mitarbeiter.rolle not in ("admin", "sachbearbeiter_lohn", "pruefer_readonly")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Lohn- oder Prüfer-Berechtigung erforderlich",
        )
    return current_user


async def require_planer(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Einsatz-/Planungszugriff (Admin, Disponent/Projektleiter, Kolonnenfuehrer)."""
    mitarbeiter = current_user.mitarbeiter
    if not mitarbeiter or not mitarbeiter.is_active or mitarbeiter.rolle not in PLANER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Planungs-Berechtigung erforderlich",
        )
    return current_user


async def require_planer_oder_backoffice(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Lesezugriff auf Team-/Mitarbeiter-Auswahl fuer Planer, Lohn & Pruefer."""
    mitarbeiter = current_user.mitarbeiter
    if (
        not mitarbeiter
        or not mitarbeiter.is_active
        or mitarbeiter.rolle not in PLANER_BACKOFFICE_ROLES
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Planungs- oder Backoffice-Berechtigung erforderlich",
        )
    return current_user


async def require_admin_oder_pruefer(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Nur-Lesen-Zugriff fuer Admin & pruefer_readonly auf Audit, Zeitmodelle & Saetze.
    Schreibzugriffe fuer pruefer_readonly blockiert bereits get_current_user."""
    mitarbeiter = current_user.mitarbeiter
    if (
        not mitarbeiter
        or not mitarbeiter.is_active
        or mitarbeiter.rolle not in ("admin", "pruefer_readonly")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin- oder Prüfer-Berechtigung erforderlich",
        )
    return current_user


async def require_audit_leser(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Lesezugriff auf Audit-Log & Objekt-Historie (Admin, Lohn, Pruefer oder audit_lesen)."""
    from app.core.berechtigungen import resolve_berechtigungen

    mitarbeiter = current_user.mitarbeiter
    if not mitarbeiter or not mitarbeiter.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Audit-Leseberechtigung erforderlich",
        )
    if (
        mitarbeiter.rolle in ("admin", "pruefer_readonly", "sachbearbeiter_lohn")
        or resolve_berechtigungen(mitarbeiter).audit_lesen
    ):
        return current_user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Admin-, Lohn- oder Prüfer-Berechtigung erforderlich",
    )


async def require_lohn_schreiber(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """Schreibzugriff auf Lohn-Festschreibung, Retro-Deltas & Festgehalt (nie pruefer_readonly)."""
    mitarbeiter = current_user.mitarbeiter
    if (
        not mitarbeiter
        or not mitarbeiter.is_active
        or mitarbeiter.rolle not in ("admin", "sachbearbeiter_lohn")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Lohn-Admin-Berechtigung erforderlich (Prüfer sind nur lesend)",
        )
    return current_user


# Optional: Get user from request state (set by middleware)
def get_user_from_request(request: Request) -> Optional[TokenPayload]:
    """
    Get user from request state (set by auth middleware)

    Usage:
        user = get_user_from_request(request)
        if user:
            # authenticated
    """
    return getattr(request.state, "user", None)
