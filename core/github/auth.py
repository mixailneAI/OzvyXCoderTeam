"""GitHub token: device reuse, inline acquisition, headers, redaction. Never logged."""

from __future__ import annotations

import base64

from core.github import credentials

TOKEN_NAME = "github"


def get_token(*, interactive: bool | None = None) -> str | None:
    """Stored token, device credential, or inline masked prompt. None when unavailable."""
    found = credentials.resolve_token(interactive=interactive)
    return found.token if found else None


def token_status() -> str:
    """Human-readable source of the token; never the token itself."""
    found = credentials.resolve_token(interactive=False)
    return found.source if found else "absent"


def has_token() -> bool:
    return get_token(interactive=False) is not None


def headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "OzvyXCoderTeam",
    }


def basic_auth(token: str) -> str:
    """Base64 of x-access-token:<token> for git http.extraHeader."""
    raw = f"x-access-token:{token}".encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def redact(text: str, token: str | None) -> str:
    """Strip the token and its base64 form from any message before it is shown."""
    if not token:
        return text
    return text.replace(token, "***").replace(basic_auth(token), "***")
