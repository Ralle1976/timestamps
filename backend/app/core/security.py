"""
TimeStamps Backend - Security & JWT Utilities
Password hashing, JWT token creation/verification, and authentication helpers
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Optional, Dict, Any
import bcrypt
import jwt
from jwt import InvalidTokenError
from passlib.context import CryptContext
import structlog

from app.core.config import settings

logger = structlog.get_logger()

# =============================================================================
# PASSWORD HASHING (bcrypt)
# =============================================================================

# passlib 1.7.4 reads bcrypt.__about__.__version__, removed in bcrypt >= 4.1.
# Expose the real version string so the first hash per process logs cleanly
# without suppressing genuine passlib.handlers.bcrypt warnings.
if not hasattr(bcrypt, "__about__"):
    bcrypt.__about__ = SimpleNamespace(__version__=getattr(bcrypt, "__version__", "unknown"))

# Passlib context for secure password hashing using bcrypt
# bcrypt is OWASP recommended for password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class PasswordHashError(RuntimeError):
    """Password verification failed for a technical reason (broken hash,
    backend misconfiguration). NOT raised for a wrong password — that
    case returns False. Silently mapping this to False would hide a
    broken login backend as "wrong password" (500 instead, see auth router)."""


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.

    Args:
        password: Plain text password

    Returns:
        Hashed password string

    Security:
        - Uses bcrypt with automatic salt generation
        - Computational cost makes brute-force attacks impractical
        - Compliant with OWASP password storage guidelines
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash.

    Args:
        plain_password: Plain text password to verify
        hashed_password: Previously hashed password

    Returns:
        True if password matches, False for a wrong password.

    Raises:
        PasswordHashError: If verification could not run (unknown/corrupt
            hash scheme, bcrypt backend error). A wrong password is a
            normal result (False) and must not be confused with a broken
            backend, which callers surface as HTTP 500.

    Security:
        - Constant-time comparison prevents timing attacks
        - Never logs or stores plain passwords
    """
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception as e:
        logger.error("password_verification_error", error=str(e))
        raise PasswordHashError(str(e)) from e


# =============================================================================
# JWT TOKEN MANAGEMENT
# =============================================================================

def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT access token.

    Args:
        data: Payload data to encode in the token (user_id, tenant_id, etc.)
        expires_delta: Optional custom expiration time

    Returns:
        Encoded JWT token string

    Security:
        - Uses HS256 algorithm (HMAC with SHA-256)
        - Includes expiration time (exp claim)
        - Includes issued-at time (iat claim)
        - aud="authenticated" and iss kept compatible with the existing
          verification path (core/auth.py AuthService.decode_token) so
          self-issued and legacy tokens verify identically
        - Secret key from environment variables

    Example payload:
        {
            "sub": "user_id",
            "tenant_id": "tenant_uuid",
            "email": "user@example.com",
            "role": "employee",
            "exp": 1234567890,
            "iat": 1234567890
        }
    """
    to_encode = data.copy()

    now = datetime.now(timezone.utc)

    # Set expiration time
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(
            minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        )

    # Add standard JWT claims. "type" uses setdefault so specialized
    # issuers (e.g. password_reset) keep their type — otherwise
    # verify_token(expected_type=...) could never accept them.
    to_encode.update({
        "exp": expire,
        "iat": now,
        "aud": "authenticated",
        "iss": settings.JWT_ISSUER,
    })
    to_encode.setdefault("type", "access")

    # Encode token
    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM
    )

    return encoded_jwt


def create_refresh_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT refresh token.

    Args:
        data: Payload data to encode in the token
        expires_delta: Optional custom expiration time

    Returns:
        Encoded JWT refresh token string

    Security:
        - Longer expiration than access tokens
        - Different token type for differentiation (type="refresh");
          verify_token rejects refresh tokens presented as access tokens
          and vice versa (S7)
        - Callers embed token_version for revocation (logout/password
          change bumps the DB value; refresh compares against it)
        - Should be stored securely (httpOnly cookie recommended)
    """
    to_encode = data.copy()

    now = datetime.now(timezone.utc)

    # Set longer expiration for refresh tokens
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(
            days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS
        )

    # Add standard JWT claims
    to_encode.update({
        "exp": expire,
        "iat": now,
        "type": "refresh",
        "aud": "authenticated",
        "iss": settings.JWT_ISSUER,
    })

    # Encode token
    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM
    )

    return encoded_jwt


def verify_token(token: str, expected_type: str = "access") -> Optional[Dict[str, Any]]:
    """
    Verify and decode a JWT token.

    Args:
        token: JWT token string to verify
        expected_type: Required "type" claim. Defaults to "access";
            refresh endpoints pass "refresh". Tokens whose type differs
            are rejected (an access token must not work as a refresh
            token and vice versa — S7) and, if present, an unexpected
            issuer is refused.

    Returns:
        Decoded token payload if valid, None if invalid

    Security:
        - Validates signature
        - Checks expiration time
        - Checks issued-at time
        - Handles all JWT-related exceptions

    Raises:
        None - Returns None for all invalid tokens (fail closed)
    """
    try:
        # Pin to HMAC algorithm (rejects alg=none and asymmetric alg confusion)
        pinned_alg = settings.JWT_ALGORITHM
        if not pinned_alg or pinned_alg.lower() == "none" or pinned_alg not in ("HS256", "HS384", "HS512"):
            logger.error("insecure_jwt_algorithm_configured", alg=pinned_alg)
            return None
        header = jwt.get_unverified_header(token)
        if header.get("alg") != pinned_alg:
            logger.warning("token_alg_mismatch", alg=str(header.get("alg")))
            return None

        # Decode and verify token. audience is passed explicitly: our
        # tokens carry aud="authenticated",
        # and PyJWT rejects aud-bearing tokens decoded without it.
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[pinned_alg],
            audience="authenticated",
        )

        # Additional validation
        if payload.get("exp") is None:
            logger.warning("token_missing_expiration")
            return None

        if payload.get("type") != expected_type:
            logger.warning(
                "token_type_mismatch",
                expected=expected_type,
                actual=payload.get("type"),
            )
            return None

        # Tokens that carry an issuer must come from us (including legacy
        # "timestamps"); tokens without iss stay acceptable for compatibility.
        iss = payload.get("iss")
        if iss is not None and iss not in {settings.JWT_ISSUER, "timestamps"}:
            logger.warning("token_issuer_mismatch", issuer=iss)
            return None

        return payload

    except jwt.ExpiredSignatureError:
        logger.warning("token_expired")
        return None
    except (
        jwt.InvalidAudienceError,
        jwt.InvalidIssuerError,
        jwt.MissingRequiredClaimError,
        jwt.InvalidIssuedAtError,
        jwt.ImmatureSignatureError,
    ):
        logger.warning("token_invalid_claims")
        return None
    except InvalidTokenError as e:
        logger.warning("token_invalid", error=str(e))
        return None
    except Exception as e:
        logger.error("token_verification_error", error=str(e))
        return None


def extract_token_from_header(authorization: str) -> Optional[str]:
    """
    Extract JWT token from Authorization header.

    Args:
        authorization: Authorization header value (e.g., "Bearer token123")

    Returns:
        Extracted token string or None if invalid format

    Security:
        - Validates Bearer scheme
        - Strips whitespace
        - Returns None for malformed headers (fail closed)
    """
    if not authorization:
        return None

    # Check for Bearer scheme
    parts = authorization.split()

    if len(parts) != 2:
        logger.warning("invalid_authorization_header_format", parts_count=len(parts))
        return None

    scheme, token = parts

    if scheme.lower() != "bearer":
        logger.warning("invalid_authorization_scheme", scheme=scheme)
        return None

    return token


def get_token_payload(token: str) -> Optional[Dict[str, Any]]:
    """
    Convenience function to extract and verify token in one step.

    Args:
        token: JWT token string

    Returns:
        Decoded payload or None if invalid
    """
    return verify_token(token)


# =============================================================================
# TOKEN GENERATION HELPERS
# =============================================================================

def create_tokens_for_user(
    user_id: str,
    tenant_id: str,
    email: str,
    role: str,
    token_version: int = 0,
    access_expires_delta: Optional[timedelta] = None,
    refresh_expires_delta: Optional[timedelta] = None,
) -> Dict[str, str]:
    """
    Create both access and refresh tokens for a user.

    Args:
        user_id: User's unique identifier (mitarbeiter.id — compatible
            with the identity resolution in core/identity.py)
        tenant_id: Tenant's unique identifier
        email: User's email address
        role: User's role (admin, manager, employee)
        token_version: Current DB token_version, embedded in the refresh
            token; bumped on logout/password change to revoke it

    Returns:
        Dictionary with access_token and refresh_token

    Example:
        {
            "access_token": "eyJ...",
            "refresh_token": "eyJ...",
            "token_type": "bearer"
        }
    """
    # Common payload data
    payload = {
        "sub": user_id,  # Subject (standard JWT claim)
        "tenant_id": tenant_id,
        "email": email,
        "role": role
    }

    # Create tokens
    access_token = create_access_token(data=payload, expires_delta=access_expires_delta)
    refresh_token = create_refresh_token(
        data={
            "sub": user_id,
            "tenant_id": tenant_id,
            "token_version": token_version,
        },
        expires_delta=refresh_expires_delta,
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


# =============================================================================
# SECURITY UTILITIES
# =============================================================================

def generate_password_reset_token(email: str, user_id: Optional[str] = None) -> str:
    """
    Generate a password reset token.

    Args:
        email: User's email address (sub claim)
        user_id: mitarbeiter.id the token may reset (mid claim). The
            confirm step resolves exactly this account — the same email
            can exist in several tenants, and each account then gets
            its own token/mail.

    Returns:
        JWT token for password reset (TTL via
        PASSWORD_RESET_TOKEN_EXPIRE_MINUTES, default 60 minutes)
    """
    delta = timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES)
    data = {
        "sub": email,
        "type": "password_reset"
    }
    if user_id is not None:
        data["mid"] = user_id
    return create_access_token(data=data, expires_delta=delta)


def verify_password_reset_token(token: str) -> Optional[str]:
    """
    Verify a password reset token and return email.

    Args:
        token: Password reset token

    Returns:
        Email address if valid, None otherwise

    Note: returns only the sub claim. The /auth self-service reset
    flow calls verify_token(expected_type="password_reset") directly
    because it additionally needs the mid claim.
    """
    # verify_token checks the type claim itself (expected_type) — an
    # access/refresh token presented as a reset token is rejected there.
    payload = verify_token(token, expected_type="password_reset")
    if not payload:
        return None

    return payload.get("sub")
