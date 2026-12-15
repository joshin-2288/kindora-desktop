"""Passcodes for opening the app and for opening the diary.

Only salted hashes are ever written to disk, never the passcode itself. The
file is `lock.json` in the app folder next to the settings, and there is one
entry per lock ("app" and "diary") so the two can be set separately.

A lock can hold a password, a short number PIN, or both, and can say whether
the operating system's face or fingerprint check is allowed as well. The
biometrics themselves never reach Kindora: macOS only reports whether the check
passed.

If a passcode is forgotten, removing `lock.json` clears both locks. That is
the only way back in, on purpose: nothing about the passcode leaves this
computer and there is no reset email to send.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import os
import time

from . import settings

# Named locks. "app" gates the whole window, "diary" gates only the diary.
APP = "app"
DIARY = "diary"

# The ways a lock can be opened. Face and fingerprint are checked by the
# operating system, so they are stored as flags rather than hashes.
METHODS = ("password", "pin", "face", "fingerprint")
BIOMETRIC = ("face", "fingerprint")

MIN_LENGTH = 4
MAX_LENGTH = 64
PIN_MIN = 4
PIN_MAX = 8
ROUNDS = 260_000


class CodeError(ValueError):
    """A message the page can show as it is."""


def _file():
    return settings.APP_DIR / "lock.json"


def _read() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    locks = data.get("locks")
    return locks if isinstance(locks, dict) else {}


def _write(locks: dict) -> None:
    settings.APP_DIR.mkdir(parents=True, exist_ok=True)
    settings.harden(settings.APP_DIR, 0o700)
    path = _file()
    tmp = path.with_suffix(".json.tmp")
    payload = {"version": 2, "locks": locks}
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    settings.harden(tmp, 0o600)
    tmp.replace(path)
    settings.harden(path, 0o600)


def _entry(name: str) -> dict:
    entry = _read().get(name)
    return dict(entry) if isinstance(entry, dict) else {}


def _clean(code: str) -> str:
    return str(code or "").strip()


def _count(value, default: int = 0) -> int:
    """A whole number from a hand-edited file, or the default when it is not one."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _seconds(value, default: float = 0.0) -> float:
    """A timestamp from a hand-edited file, or the default when it is not one."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def hash_code(code: str, salt: bytes | None = None) -> str:
    """`pbkdf2$rounds$salt$hash`, all base64. Safe to store."""
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", _clean(code).encode("utf-8"), salt, ROUNDS)
    return "pbkdf2${}${}${}".format(
        ROUNDS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def _matches(code: str, stored: str) -> bool:
    try:
        scheme, rounds, salt, digest = str(stored).split("$")
        if scheme != "pbkdf2":
            return False
        salt_bytes = base64.b64decode(salt)
        want = base64.b64decode(digest)
        rounds_n = int(rounds)
        # A hand-edited round count of a trillion would freeze the window, so
        # only the range this app has ever written is accepted.
        if not 1_000 <= rounds_n <= 10_000_000:
            return False
        got = hashlib.pbkdf2_hmac("sha256", _clean(code).encode("utf-8"), salt_bytes, rounds_n)
    except (ValueError, TypeError):
        return False
    # Constant time, so the comparison itself gives nothing away.
    return hmac.compare_digest(got, want)


# ---------------------------------------------------------------- passwords
def has_password(name: str = APP) -> bool:
    return bool(_entry(name).get("hash"))


def set_password(name: str, code: str) -> None:
    """Set or replace a password. Raises CodeError when it is too short."""
    code = _clean(code)
    if len(code) < MIN_LENGTH:
        raise CodeError(f"A password needs at least {MIN_LENGTH} characters.")
    if len(code) > MAX_LENGTH:
        raise CodeError(f"Keep the password under {MAX_LENGTH} characters.")
    locks = _read()
    entry = locks.get(name)
    if not isinstance(entry, dict):
        entry = {}
    entry["hash"] = hash_code(code)
    entry["set"] = int(time.time())
    locks[name] = entry
    _write(locks)


def clear_password(name: str = APP) -> None:
    locks = _read()
    entry = locks.get(name)
    if isinstance(entry, dict):
        entry.pop("hash", None)
        _keep_or_drop(locks, name, entry)


# ---------------------------------------------------------------- PINs
def has_pin(name: str = APP) -> bool:
    return bool(_entry(name).get("pin_hash"))


def set_pin(name: str, pin: str) -> None:
    """Set or replace a number PIN. Raises CodeError when it is not 4-8 digits."""
    pin = _clean(pin)
    if not pin.isdigit():
        raise CodeError("A PIN can only use numbers.")
    if not (PIN_MIN <= len(pin) <= PIN_MAX):
        raise CodeError(f"A PIN needs {PIN_MIN} to {PIN_MAX} digits.")
    locks = _read()
    entry = locks.get(name)
    if not isinstance(entry, dict):
        entry = {}
    entry["pin_hash"] = hash_code(pin)
    entry["set"] = int(time.time())
    locks[name] = entry
    _write(locks)


def clear_pin(name: str = APP) -> None:
    locks = _read()
    entry = locks.get(name)
    if isinstance(entry, dict):
        entry.pop("pin_hash", None)
        _keep_or_drop(locks, name, entry)


# ---------------------------------------------------------------- methods
def methods(name: str = APP) -> list[str]:
    """The ways this lock can be opened, in a fixed order."""
    entry = _entry(name)
    raw = entry.get("methods")
    listed = raw if isinstance(raw, (list, tuple)) else ()
    # Face or fingerprint only counts when the saved flag is a real `true`.
    # A hand-edited string such as "false" used to read as truthy and invent
    # a biometric lock with no way back in.
    found = [
        m for m in METHODS
        if m in listed and (m not in BIOMETRIC or entry.get("biometry") is True)
    ]
    # Entries written before methods existed still need to work.
    if entry.get("hash") and "password" not in found:
        found.insert(0, "password")
    if entry.get("pin_hash") and "pin" not in found:
        found.append("pin")
    if entry.get("biometry") is True and not (set(BIOMETRIC) & set(found)):
        found.append("face")
    return found


def set_methods(name: str, chosen: list[str] | tuple[str, ...]) -> None:
    """Remember which methods are switched on for this lock.

    Face or fingerprint is only ever a shortcut, so it is refused when no
    password or PIN is stored: a biometric-only lock has no way back in.
    """
    wanted = {str(item) for item in (chosen or ())}
    locks = _read()
    entry = locks.get(name)
    if not isinstance(entry, dict):
        entry = {}
    if set(BIOMETRIC) & wanted and not (entry.get("hash") or entry.get("pin_hash")):
        raise CodeError("Add a password or PIN as a backup for face or fingerprint unlock.")
    entry["methods"] = [m for m in METHODS if m in wanted]
    entry["biometry"] = bool(set(BIOMETRIC) & wanted)
    _keep_or_drop(locks, name, entry)


def set_biometry(name: str, on: bool) -> None:
    """Keep the old two-way switch working alongside `set_methods`."""
    chosen = set(methods(name))
    if on:
        chosen.add("face")
    else:
        chosen -= set(BIOMETRIC)
    set_methods(name, list(chosen))


def biometry(name: str = APP) -> bool:
    """Whether Touch ID / Face ID is allowed for that lock."""
    return bool(set(BIOMETRIC) & set(methods(name)))


def enabled(name: str = APP) -> bool:
    """True when this lock asks for anything at all."""
    return bool(methods(name))


def has_code(name: str = APP) -> bool:
    return has_password(name) or has_pin(name)


# ---------------------------------------------------------------- checks
MAX_TRIES = 5
COOLDOWN = 30
MAX_WAIT = 300


def wait_time(name: str = APP) -> int:
    """Seconds left before another guess is allowed. 0 means "go ahead"."""
    until = _seconds(_entry(name).get("until"))
    if not math.isfinite(until):
        return 0
    left = until - time.time()
    if left <= 0:
        return 0
    return min(MAX_WAIT, int(left + 0.999))


def _record_failure(name: str) -> None:
    """Count one wrong guess and start a wait after five in a row.

    Each further wrong guess doubles the wait, 30 seconds, then a minute,
    then two, up to the five-minute ceiling: a short PIN cannot be guessed
    through. The count is kept across waits, so the next lockout is longer;
    only a correct code resets it.
    """
    locks = _read()
    entry = locks.get(name)
    if not isinstance(entry, dict):
        return
    tries = _count(entry.get("tries")) + 1
    entry["tries"] = tries
    if tries >= MAX_TRIES:
        step = min(tries - MAX_TRIES, 8)
        entry["until"] = time.time() + min(MAX_WAIT, COOLDOWN * (2 ** step))
    locks[name] = entry
    _write(locks)


def _record_success(name: str) -> None:
    locks = _read()
    entry = locks.get(name)
    if not isinstance(entry, dict) or not (entry.get("tries") or entry.get("until")):
        return
    entry.pop("tries", None)
    entry.pop("until", None)
    locks[name] = entry
    _write(locks)


def verify_code(name: str, code: str) -> bool:
    """True when a password or PIN opens the lock.

    A lock with nothing set stays open. A biometric-only lock has no typed
    code to compare, so it refuses here; the app only stores biometrics next
    to a password or PIN for exactly that reason. Five wrong guesses in a row
    start a short wait, so a four-digit PIN cannot be guessed through.
    """
    entry = _entry(name)
    if not entry:
        return True
    if wait_time(name):
        return False
    code = _clean(code)
    if code:
        if entry.get("hash") and _matches(code, entry["hash"]):
            _record_success(name)
            return True
        if entry.get("pin_hash") and _matches(code, entry["pin_hash"]):
            _record_success(name)
            return True
    if entry.get("hash") or entry.get("pin_hash"):
        _record_failure(name)
        return False
    # No typed code at all. A lock left with only a biometrics flag must not
    # open for an empty box; the app always keeps a password or PIN alongside.
    return not (set(methods(name)) & set(BIOMETRIC))


def check_code(name: str, code: str) -> bool:
    """The older name for `verify_code`, kept for existing callers."""
    return verify_code(name, code)


def set_code(name: str, code: str) -> None:
    """The older name for `set_password`, kept for existing callers."""
    set_password(name, code)


def clear_code(name: str = APP) -> None:
    """Forget every method for this lock (password, PIN and biometrics)."""
    locks = _read()
    if locks.pop(name, None) is not None:
        _write(locks)


def any_set() -> bool:
    return any(enabled(name) for name in (APP, DIARY))


def _keep_or_drop(locks: dict, name: str, entry: dict) -> None:
    """Write an entry, or remove it when the last method was switched off."""
    if entry.get("hash") or entry.get("pin_hash") or entry.get("biometry") is True:
        locks[name] = entry
    else:
        locks.pop(name, None)
    _write(locks)
