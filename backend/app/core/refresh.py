
import hashlib
import secrets
import uuid


def generate_refresh_token() -> str:
    """
    Generate a cryptographically secure random refresh token.
    """
    return secrets.token_urlsafe(64)


def hash_refresh_token(token: str) -> str:
    """
    Create a SHA-256 hash of the refresh token.

    Only this hash will be stored in PostgreSQL.
    """
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def generate_token_family() -> uuid.UUID:
    """
    Generate a unique ID for a refresh-token family.

    All rotated tokens in one login session share this ID.
    """
    return uuid.uuid4()
