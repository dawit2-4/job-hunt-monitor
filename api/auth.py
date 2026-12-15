"""API-key authentication.

Every route except /health requires the X-API-Key header,
compared in constant time against the API_KEY environment
variable. If API_KEY is unset the app refuses to start, unless
ALLOW_NO_AUTH=1 is set explicitly for local development — and
even then /applications always requires a key, because it
holds personal data.
"""

import os
import secrets
from typing import Annotated

from fastapi import Header, HTTPException

ApiKeyHeader = Annotated[str | None, Header(alias="X-API-Key")]


def validate_auth_config() -> None:
    """Fail fast at startup rather than serving unauthenticated."""
    if not os.environ.get("API_KEY") and os.environ.get("ALLOW_NO_AUTH") != "1":
        raise RuntimeError(
            "API_KEY is not set, so the API refuses to start. "
            "Set API_KEY to a long random value, or set "
            "ALLOW_NO_AUTH=1 for local development only "
            "(/applications will still require a key)."
        )


def _check(x_api_key: str | None, *, allow_no_auth_bypass: bool) -> None:
    expected = os.environ.get("API_KEY")
    if expected and x_api_key:
        # Compare as bytes: compare_digest rejects non-ASCII str,
        # and a header can contain arbitrary bytes.
        if secrets.compare_digest(
            x_api_key.encode("utf-8"), expected.encode("utf-8")
        ):
            return
    elif (
        not expected
        and allow_no_auth_bypass
        and os.environ.get("ALLOW_NO_AUTH") == "1"
    ):
        return
    raise HTTPException(
        status_code=401,
        detail="Invalid or missing API key",
        headers={"WWW-Authenticate": "ApiKey"},
    )


async def require_api_key(x_api_key: ApiKeyHeader = None) -> None:
    """Auth for ordinary routes; ALLOW_NO_AUTH=1 bypasses it
    only when no API_KEY is configured at all."""
    _check(x_api_key, allow_no_auth_bypass=True)


async def require_api_key_always(x_api_key: ApiKeyHeader = None) -> None:
    """Auth for /applications: personal data, so the dev-only
    ALLOW_NO_AUTH bypass never applies here."""
    _check(x_api_key, allow_no_auth_bypass=False)
