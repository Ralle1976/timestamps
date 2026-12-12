"""
TimeStamps Backend - Authentication & Authorization
Secure JWT-based authentication with Supabase integration
"""
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import uuid
from datetime import datetime, timezone

from app.core.config import settings
from app.core.identity import resolve_mitarbeiter
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.models.rollen import ist_backoffice_rolle
import structlog

logger = structlog.get_logger()
security = HTTPBearer()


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
    auth_user_id keeps the raw JWT subject (Supabase auth user id);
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

        # Optional tenant hint from custom claims; the DB value wins
        # (Supabase custom-claims hook is not configured by default).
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

            # Decode JWT (Supabase used HS256; self-issued tokens keep the
            # same alg/aud so both verify through this path)
            payload = jwt.decode(
                token,
                settings.JWT_SECRET,
                algorithms=[pinned_alg],
                audience="authenticated",  # Supabase default audience
            )

            # Tokens that carry an issuer must be ours; tokens without
            # iss (legacy Supabase stock) stay acceptable.
            iss = payload.get("iss")
            if iss is not None and iss != settings.JWT_ISSUER:
                raise AuthError("Token issuer is not trusted")

            # Only access tokens authenticate a request. Refresh and
            # password-reset tokens share the signing key and the sub
            # claim, so without this check a 7-day refresh token would
            # work as a Bearer credential. Legacy Supabase access tokens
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
        except JWTError as e:
            logger.warning("token_decode_error", error=str(e))
            raise AuthError("Invalid token")
        except ValueError as e:
            logger.warning("token_validation_error", error=str(e))
            raise AuthError("Token validation failed")


# TimeStamps v2 (MS 1): pruefer_readonly ist ein Nur-Lesen-Prüfer. Jede
# geschützte Route läuft durch get_current_user, deshalb sitzt der
# Schreibblock hier (DB-Autorität, kein Bypass über eine vergessene
# Router-Abhängigkeit). Selbst-Dienste (Logout, eigenes Passwort)
# bleiben erlaubt.
PRUEFER_READONLY_ROLE = "pruefer_readonly"
PRUEFER_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
PRUEFER_WRITE_ALLOWLIST = frozenset(
    {
        f"{settings.API_V1_PREFIX}/auth/logout",
        f"{settings.API_V1_PREFIX}/auth/change-password",
        # Stateless calculation preview without DB side effects
        f"{settings.API_V1_PREFIX}/regeln/simulate",
    }
)


# Dependency: Get current authenticated user
async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> TokenPayload:
    """
    FastAPI dependency to get the current authenticated user.

    Resolves the JWT subject (Supabase auth_user_id) to a mitarbeiter
    row via app.core.identity — the database is the authority, the
    tenant_id claim is only an optional hint (mismatch => DB wins).

    Sets payload.user_id = mitarbeiter.id (FK-safe for write paths),
    payload.tenant_id = mitarbeiter.tenant_id and payload.mitarbeiter
    (resolved row, e.g. for role checks). Unknown or deactivated
    employees are rejected with 401 — no silent pass-through.

    Usage:
        @router.get("/me")
        async def get_me(current_user: TokenPayload = Depends(get_current_user)):
            return {"user_id": current_user.user_id}
    """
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

    payload.user_id = mitarbeiter.id
    payload.tenant_id = mitarbeiter.tenant_id
    payload.mitarbeiter = mitarbeiter

    if settings.DEMO_MODE:
        from app.services.demo_sandbox_service import (
            SANDBOX_COOKIE_NAME,
            apply_demo_tenant_rls,
            verify_sandbox_cookie,
        )

        raw_cookie = request.cookies.get(SANDBOX_COOKIE_NAME) if hasattr(request, "cookies") else None
        verified = verify_sandbox_cookie(raw_cookie)
        if raw_cookie and verified is None:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="Demo-Sandbox abgelaufen — bitte Demo neu starten.",
            )
        if verified is not None and verified[0] != mitarbeiter.tenant_id:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="Token passt nicht zur aktiven Demo-Sandbox.",
            )
        await apply_demo_tenant_rls(db, mitarbeiter.tenant_id)

    # Keep request.state consistent with the resolved identity
    # (tenant_context_middleware only set claim-based values before).
    request.state.user = payload
    request.state.user_id = payload.user_id
    request.state.tenant_id = payload.tenant_id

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
    authorization source: Supabase tokens always carry
    role="authenticated" and user_metadata is client-editable.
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
