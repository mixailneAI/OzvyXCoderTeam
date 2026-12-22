"""GitHub REST v3 client (requests only). Token never appears in error messages."""

from __future__ import annotations

import base64
import binascii

import requests

from core.github.auth import headers, redact
from core.llm_providers.base import classify_status

API_ROOT = "https://api.github.com"
DEFAULT_TIMEOUT = 30.0


class GitHubError(Exception):
    """API failure. kind: 'permanent' (4xx) or 'temporary' (429/5xx/network)."""

    def __init__(self, message: str, *, status: int | None = None,
                 kind: str = "temporary") -> None:
        super().__init__(message)
        self.status = status
        self.kind = kind


class GitHubClient:
    def __init__(self, token: str, *, timeout: float = DEFAULT_TIMEOUT,
                 root: str = API_ROOT) -> None:
        if not token:
            raise ValueError("GitHub token is empty")
        self._token = token
        self.timeout = timeout
        self.root = root.rstrip("/")

    def _request(self, method: str, path: str, **kwargs: object) -> object:
        url = self.root + "/" + path.lstrip("/")
        try:
            response = requests.request(
                method, url, headers=headers(self._token), timeout=self.timeout, **kwargs
            )
        except requests.RequestException as exc:
            raise GitHubError(
                redact(f"network error: {exc}", self._token), kind="temporary"
            ) from exc
        if response.status_code >= 400:
            body = redact(response.text, self._token)[:2000]
            raise GitHubError(
                f"HTTP {response.status_code}: {body}",
                status=response.status_code,
                kind=classify_status(response.status_code),
            )
        if not response.content:
            return {}
        try:
            return response.json()
        except ValueError as exc:
            raise GitHubError("malformed JSON from GitHub", kind="temporary") from exc

    def _dict(self, data: object, what: str) -> dict:
        if not isinstance(data, dict):
            raise GitHubError(f"unexpected {what} payload", kind="temporary")
        return data

    def whoami(self) -> str:
        """Preflight: verifies the token with one cheap request."""
        return str(self._dict(self._request("GET", "/user"), "user").get("login") or "")

    def create_repo(self, name: str, *, private: bool = False, description: str = "") -> dict:
        payload = {"name": name, "private": private,
                   "description": description, "auto_init": False}
        return self._dict(self._request("POST", "/user/repos", json=payload), "create_repo")

    def get_repo(self, owner: str, name: str) -> dict:
        return self._dict(self._request("GET", f"/repos/{owner}/{name}"), "repo")

    def list_files(self, owner: str, name: str, path: str = "",
                   ref: str | None = None) -> list[dict]:
        params = {"ref": ref} if ref else None
        target = f"/repos/{owner}/{name}/contents/{path}".rstrip("/")
        data = self._request("GET", target, params=params)
        if isinstance(data, dict):
            return [data]
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        raise GitHubError("unexpected contents payload", kind="temporary")

    def read_file(self, owner: str, name: str, path: str, ref: str | None = None) -> str:
        params = {"ref": ref} if ref else None
        data = self._request("GET", f"/repos/{owner}/{name}/contents/{path}", params=params)
        if not isinstance(data, dict) or data.get("encoding") != "base64":
            raise GitHubError(f"not a base64 file: {path}", kind="permanent")
        try:
            raw = base64.b64decode(str(data.get("content") or ""))
        except (binascii.Error, ValueError) as exc:
            raise GitHubError(f"cannot decode {path}", kind="temporary") from exc
        return raw.decode("utf-8", "replace")

    def get_tree(self, owner: str, name: str, ref: str = "HEAD") -> list[str]:
        data = self._dict(
            self._request("GET", f"/repos/{owner}/{name}/git/trees/{ref}",
                          params={"recursive": "1"}),
            "tree",
        )
        items = data.get("tree") or []
        return [str(i["path"]) for i in items
                if isinstance(i, dict) and i.get("type") == "blob"]

    def create_pr(self, owner: str, name: str, *, title: str, body: str,
                  head: str, base: str) -> dict:
        payload = {"title": title, "body": body, "head": head, "base": base}
        return self._dict(
            self._request("POST", f"/repos/{owner}/{name}/pulls", json=payload), "pull"
        )
