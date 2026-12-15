"""The one saved Talk conversation, kept on this computer.

Unlike the short-lived session state, this file lets a conversation carry on
across views, reloads and restarts. It holds one continuous thread of user and
assistant messages in the same app folder as the diary, with no network access.
"""
from __future__ import annotations

import json

from . import settings

MAX_MESSAGES = 5000
MAX_CHARS = 20000


def _file():
    return settings.APP_DIR / "chat.json"


def _clean(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    role = str(raw.get("role") or "").strip()
    if role not in ("user", "assistant"):
        return None
    text = str(raw.get("text") or "").strip()
    if not text:
        return None
    return {"role": role, "text": text[:MAX_CHARS]}


def load() -> list[dict]:
    """Read the saved conversation, ignoring anything malformed."""
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(data, dict):
        data = data.get("messages")
    if not isinstance(data, list):
        return []
    out: list[dict] = []
    for raw in data:
        message = _clean(raw)
        if message:
            out.append(message)
    return out[-MAX_MESSAGES:]


def save(messages: list[dict]) -> list[dict]:
    """Replace the saved conversation with this continuous thread."""
    clean = [
        message
        for message in (_clean(raw) for raw in (messages or []))
        if message
    ][-MAX_MESSAGES:]
    settings.APP_DIR.mkdir(parents=True, exist_ok=True)
    settings.harden(settings.APP_DIR, 0o700)
    payload = {"version": 1, "messages": clean}
    path = _file()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    settings.harden(tmp, 0o600)
    tmp.replace(path)
    settings.harden(path, 0o600)
    return clean


def clear() -> None:
    """Remove the saved conversation."""
    try:
        _file().unlink()
    except OSError:
        pass
