"""Workday account settings, shared by the app and the terminal.

Whether the app may sign in or create Workday accounts lives in config.yaml. The password you chose for new
accounts lives in macOS Keychain only: never in the profile, which is synced to your account and, for the
terminal, may be a file in a git checkout. POCKET_AGENT_ACCOUNT_PASSWORD still wins, as it did before.
"""
from __future__ import annotations

import os

import yaml

from pocket_agent.config import config_path

ENV = "POCKET_AGENT_ACCOUNT_PASSWORD"
_SERVICE = "pocket-agent:workday-default"
_NAME = "password"
MIN_LENGTH = 8


def _ring():
    from pocket_agent.account.auth import _keyring
    return _keyring()


def _stored() -> str:
    from pocket_agent.account.client import AccountError
    try:
        return _ring().get_password(_SERVICE, _NAME) or ""
    except AccountError:
        return ""  # No Keychain; a new password is generated for each account instead.


def password() -> str:
    """The password for new Workday accounts, or "" to generate one per account."""
    return os.environ.get(ENV, "") or _stored()


def enabled() -> bool:
    return bool((_config().get("workday") or {}).get("accounts"))


def status() -> dict:
    return {"enabled": enabled(), "password_saved": bool(_stored()), "password_from_env": bool(os.environ.get(ENV))}


def problem(value: str) -> str:
    """Why a password cannot be saved, or ""."""
    if len(value) < MIN_LENGTH:
        return f"Use at least {MIN_LENGTH} characters."
    if value != value.strip() or any(c in value for c in "\r\n\t"):
        return "Remove spaces at the start or end, and line breaks."
    return ""


def save(*, accounts: bool | None = None, new_password: str | None = None) -> None:
    if new_password:
        _ring().set_password(_SERVICE, _NAME, new_password)
    if accounts is not None:
        data = _config()
        data.setdefault("workday", {})["accounts"] = accounts
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def forget_password() -> None:
    ring = _ring()
    if ring.get_password(_SERVICE, _NAME):
        ring.delete_password(_SERVICE, _NAME)


def _config() -> dict:
    path = config_path()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    return data if isinstance(data, dict) else {}
