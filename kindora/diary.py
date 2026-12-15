"""A private diary kept on this computer.

Every entry remembers the day it was written (`YYYY-MM-DD`) and the time, so
the page can label the days. One JSON file in the app folder holds the
entries. Nothing here is sent to a model or over the network.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import date, datetime, timedelta

from . import settings

MAX_CHARS = 20000
MAX_ENTRIES = 5000
MOODS = ("Calm", "Okay", "Tired", "Anxious", "Low", "Frustrated")
_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}")


class DiaryError(ValueError):
    """A friendly message the page can show as-is."""


def _file():
    return settings.APP_DIR / "diary.json"


def _clean_text(text: str) -> str:
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS].rstrip()
    if not text:
        raise DiaryError("Write something first.")
    return text


def _clean_mood(mood: str) -> str:
    return mood if mood in MOODS else ""


def _read() -> list[dict]:
    """Read the entries file, ignoring anything that is not a real entry."""
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(data, dict):
        data = data.get("entries")
    if not isinstance(data, list):
        return []
    entries: list[dict] = []
    seen: set[str] = set()
    for raw in data:
        if not isinstance(raw, dict):
            continue
        text = str(raw.get("text") or "").strip()
        day = str(raw.get("date") or "")
        if not text or not _STAMP.fullmatch(day):
            continue
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:  # "2026-13-40" is not a day, so the entry is skipped
            continue
        # One card, one id. A hand-edited file can repeat an id, and deleting
        # one card then silently removed every copy. A repeated or missing id
        # becomes a stable, position-aware one, so the edit and delete buttons
        # on that card still find the entry they belong to.
        time_value = str(raw.get("time") or "00:00")[:5]
        if not re.fullmatch(r"\d{2}:\d{2}", time_value):
            time_value = "00:00"
        base = str(raw.get("id") or "").strip()
        if not base:
            seed = f"{day}|{time_value}|{text}|{len(entries)}"
            base = "e" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:11]
        entry_id, n = base, 2
        while entry_id in seen:
            entry_id = f"{base}-{n}"
            n += 1
        seen.add(entry_id)
        entries.append(
            {
                "id": entry_id,
                "date": day,
                "time": time_value,
                "text": text,
                "mood": _clean_mood(str(raw.get("mood") or "")),
                "created": str(raw.get("created") or ""),
                "updated": str(raw.get("updated") or ""),
            }
        )
    return entries


def _write(entries: list[dict]) -> None:
    settings.APP_DIR.mkdir(parents=True, exist_ok=True)
    settings.harden(settings.APP_DIR, 0o700)
    # Newest day first, newest time first inside a day.
    entries = sorted(entries, key=_order, reverse=True)[:MAX_ENTRIES]
    payload = {"version": 1, "entries": entries}
    path = _file()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    settings.harden(tmp, 0o600)
    tmp.replace(path)
    settings.harden(path, 0o600)


def _order(entry: dict) -> tuple:
    """Days and times, then the exact moment, so same-minute entries stay in order."""
    return (entry["date"], entry["time"], entry.get("created") or "")


def _streak(days: list[str]) -> int:
    """How many days in a row have an entry, counting back from today."""
    known = set(days)
    cursor = date.today()
    if cursor.isoformat() not in known:
        cursor -= timedelta(days=1)
    count = 0
    while cursor.isoformat() in known:
        count += 1
        cursor -= timedelta(days=1)
    return count


def snapshot() -> dict:
    """Everything the diary screen needs, newest entries first."""
    entries = sorted(_read(), key=_order, reverse=True)
    days = sorted({e["date"] for e in entries})
    return {
        "entries": entries,
        "today": date.today().isoformat(),
        "count": len(entries),
        "days": len(days),
        "streak": _streak(days),
        "moods": list(MOODS),
    }


def save(text: str, mood: str = "", entry_id: str = "") -> dict:
    """Add a new entry, or update one when entry_id matches. Returns the entry."""
    clean = _clean_text(text)
    entries = _read()
    now = datetime.now()
    entry_id = str(entry_id or "").strip()
    stamp = now.strftime("%Y-%m-%dT%H:%M")
    for entry in entries:
        if entry_id and entry["id"] == entry_id:
            entry["text"] = clean
            entry["mood"] = _clean_mood(mood) if mood is not None else entry["mood"]
            entry["updated"] = stamp
            _write(entries)
            return dict(entry)
    if entry_id:
        raise DiaryError("That entry is no longer here. It may have been deleted.")
    entry = {
        "id": uuid.uuid4().hex[:12],
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M"),
        "text": clean,
        "mood": _clean_mood(mood),
        "created": now.isoformat(),
        "updated": stamp,
    }
    entries.append(entry)
    _write(entries)
    return dict(entry)


def delete(entry_id: str) -> bool:
    """Remove one entry. Returns True when something was actually removed."""
    entry_id = str(entry_id or "").strip()
    if not entry_id:
        return False
    entries = _read()
    kept = [e for e in entries if e["id"] != entry_id]
    if len(kept) == len(entries):
        return False
    _write(kept)
    return True


def as_text() -> str:
    """A plain text copy of the diary, newest day first."""
    entries = sorted(_read(), key=_order, reverse=True)
    if not entries:
        return "My Kindora diary\n\n(No entries yet.)\n"
    lines = ["My Kindora diary", ""]
    current = ""
    for entry in entries:
        if entry["date"] != current:
            current = entry["date"]
            day = datetime.strptime(current, "%Y-%m-%d")
            lines += [day.strftime("%A, %d %B %Y"), ""]
        mood = f"  ·  feeling {entry['mood']}" if entry["mood"] else ""
        lines.append(f"{entry['time']}{mood}")
        lines += [entry["text"], ""]
    return "\n".join(lines).rstrip() + "\n"
