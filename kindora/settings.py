"""Settings for every Kindora front end.

One JSON file holds the profile, the buddy name, the theme and the API keys.
Environment variables win when the file has no key.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import time
from pathlib import Path

from . import persona, safety

APP_DIR = Path(os.environ.get("KINDORA_HOME", Path.home() / ".kindora"))
SETTINGS_FILE = APP_DIR / "settings.json"

DEFAULT_PROFILE = {
    "name": "",
    "age": 14,
    "birthday": "",
    "tone": "gentle",
    "country": "IN",
    # People the student can actually reach: mum, dad, an aunt, a coach. Kept
    # as roles and numbers only, on this computer, never sent anywhere.
    "contacts": [],
}

DEFAULTS: dict = {
    "profile": DEFAULT_PROFILE,
    "setup_done": False,
    "buddy_name": "Buddy",
    "theme": "Sunset",
    # Mid-tone is the default: neither a white glare nor a black hole.
    "mode": "mid",
    "provider": "gemini",
    "gemini_key": "",
    "gemini_model": "gemini-flash-latest",
    "openai_key": "",
    "openai_model": "gpt-4o-mini",
    "hf_token": "",
    "hf_model": "Qwen/Qwen2.5-7B-Instruct",
    "vertex_project": "",
    "vertex_model": "gemini-2.5-flash",
    "local_model": "",
    "local_model_path": "",
    # The buddy is a lantern: a drawing style, a light colour, a pattern in the
    # glass, a face and two worn things. Every value is from a fixed list in
    # kindora/buddy.py, so a look can never point at a picture or a network file.
    "buddy_look": {
        "style": "cartoon",
        "color": "amber",
        "pattern": "plain",
        "eyes": "round",
        "mouth": "smile",
        "topper": "none",
        "accessory": "none",
    },
    # Reading size, as a percentage of the design size. The whole app scales from
    # this one number, so a person who needs larger text does not have to zoom
    # the page and lose the layout with it.
    "text_scale": 100,
    # The floating buddy can be switched off, and the choice is remembered here
    # rather than in the browser: the rail switch and Settings then always agree,
    # and the buddy stays hidden on the next visit too.
    "buddy_hidden": False,
    "custom_themes": {},
    "background": "",
    # Sound and voice are explicit choices, not surprises. Effects are quiet and
    # on; the buddy stays silent until it is asked to speak.
    "sound": True,
    "voice": False,
}

ENV_KEYS = {
    "gemini_key": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "openai_key": ("OPENAI_API_KEY",),
    "hf_token": ("HF_TOKEN", "HUGGINGFACE_API_KEY"),
    "vertex_project": ("GOOGLE_CLOUD_PROJECT", "VERTEX_PROJECT"),
}


def _env_key(name: str) -> str:
    for var in ENV_KEYS.get(name, ()):
        value = os.environ.get(var, "").strip()
        if value:
            return value
    return ""


def harden(path: Path, mode: int) -> None:
    """Keep private files private. On Windows the mode is a best effort."""
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def _read() -> dict:
    try:
        # utf-8-sig also reads files saved with a BOM by other editors.
        with SETTINGS_FILE.open("r", encoding="utf-8-sig") as fh:
            loaded = json.load(fh)
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        return {}


def key_state(name: str) -> str:
    """Where a secret comes from: "saved", "environment" or "".

    Only the state is returned, never the value, so a page can say a key is
    set without the key itself ever reaching it.
    """
    if str(_read().get(name) or "").strip():
        return "saved"
    if _env_key(name):
        return "environment"
    return ""


def load() -> dict:
    """Read the settings file and fill in every missing value."""
    data = _read()

    merged = copy.deepcopy(DEFAULTS)
    merged.update({k: v for k, v in data.items() if k not in ("profile", "custom_themes", "buddy_look")})
    if isinstance(data.get("custom_themes"), dict):
        merged["custom_themes"] = data["custom_themes"]
    if isinstance(data.get("buddy_look"), dict):
        look = copy.deepcopy(DEFAULTS["buddy_look"])
        look.update({k: v for k, v in data["buddy_look"].items() if k in look})
        merged["buddy_look"] = look
    profile = copy.deepcopy(DEFAULT_PROFILE)
    if isinstance(data.get("profile"), dict):
        profile.update(data["profile"])
    # A settings file written by an older version, or edited by hand, can hold
    # values that no screen expects. Settle them here, once, so every page and
    # every provider can trust what it reads instead of crashing on a bad value.
    profile["name"] = str(profile.get("name") or "")[:24]
    profile["birthday"] = str(profile.get("birthday") or "")
    profile["tone"] = profile.get("tone") if profile.get("tone") in persona.TONES else "gentle"
    country = str(profile.get("country") or "").upper()
    profile["country"] = country if country in safety.LINES else "IN"
    try:
        age = int(float(profile.get("age") or DEFAULT_PROFILE["age"]))
    except (TypeError, ValueError, AttributeError):
        age = DEFAULT_PROFILE["age"]
    profile["age"] = min(max(age, persona.MIN_AGE), 120)
    # Contacts are a list of small dicts. Anything else in the file (a string,
    # a dict, a list of strings from an older copy) is dropped rather than
    # crashing a screen that only wants to draw three phone numbers.
    contacts = profile.get("contacts")
    if isinstance(contacts, list):
        profile["contacts"] = [
            {"role": str(item.get("role") or "")[:24], "phone": str(item.get("phone") or "")[:24]}
            for item in contacts
            if isinstance(item, dict) and str(item.get("phone") or "").strip()
        ][:4]
    else:
        profile["contacts"] = []
    merged["profile"] = profile

    # Text size is one of four numbers the slider can hold. Anything else is
    # treated as the design size rather than crashing the panel that reads it.
    try:
        scale = int(float(merged.get("text_scale", 100)))
    except (TypeError, ValueError, AttributeError):
        scale = 100
    merged["text_scale"] = max(90, min(140, scale))

    # Names and choices are read as text. A list or a number here would either
    # crash a string method on the next screen or make the palette lookup fail,
    # so they are settled alongside the rest of the file.
    merged["buddy_name"] = (str(merged.get("buddy_name") or "").strip() or "Buddy")[:16]
    merged["theme"] = (str(merged.get("theme") or "").strip() or "Sunset")[:40]
    mode = str(merged.get("mode") or "mid").strip().lower() or "mid"
    from . import theme as theme_card

    # Only the three depths exist. A list or a stray word from a hand-edited
    # file must not reach a selectbox that expects one of them.
    merged["mode"] = mode if mode in theme_card.TONES else "mid"
    provider = str(merged.get("provider") or "").strip().lower() or "gemini"
    # Only a provider this build knows can be used. An edited file naming
    # something else used to leave every screen in lite mode with no way to
    # tell why; settle it to the default, which the AI panel shows plainly.
    from . import providers as provider_card

    if provider not in provider_card.PROVIDERS and provider != provider_card.LOCAL:
        provider = "gemini"
    merged["provider"] = provider

    # Each custom theme is two or three colours. A value that is not a dict
    # cannot be drawn, so it is dropped instead of taking every page down.
    themes = {}
    if isinstance(merged.get("custom_themes"), dict):
        for name, entry in merged["custom_themes"].items():
            if not isinstance(entry, dict):
                continue
            clean = {key: str(entry.get(key) or "") for key in ("bg", "accent", "accent2")}
            if clean["bg"]:
                themes[str(name)[:40]] = clean
    merged["custom_themes"] = themes

    for key in ENV_KEYS:
        if not str(merged.get(key) or "").strip():
            merged[key] = _env_key(key)
    return merged


def save(patch: dict) -> dict:
    """Merge the patch into the settings file and return the new settings."""
    current = load()
    if isinstance(patch.get("profile"), dict):
        patch = dict(patch, profile={**current["profile"], **patch["profile"]})
    current.update(patch)

    # A key that only came from the environment is used, never copied to disk.
    disk = dict(current)
    for key in ENV_KEYS:
        if key in patch:
            continue
        value = str(disk.get(key) or "").strip()
        if value and value == _env_key(key):
            disk[key] = ""

    APP_DIR.mkdir(parents=True, exist_ok=True)
    harden(APP_DIR, 0o700)
    tmp = SETTINGS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(disk, indent=2), encoding="utf-8")
    harden(tmp, 0o600)
    # Another app or a backup agent can hold the old file open for a moment.
    # Retry briefly before giving up.
    for attempt in range(6):
        try:
            tmp.replace(SETTINGS_FILE)
            break
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.08 * (attempt + 1))
    harden(SETTINGS_FILE, 0o600)
    return current


def _remove(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def reset() -> None:
    """Forget everything (used by the "start over" button).

    Settings alone are not everything: the diary, both locks, downloaded
    models and a background picture all live in the same folder and hold
    personal data, so they go too.
    """
    _remove(SETTINGS_FILE)
    _remove(SETTINGS_FILE.with_suffix(".json.tmp"))
    _remove(APP_DIR / "diary.json")
    _remove(APP_DIR / "chat.json")
    _remove(APP_DIR / "chat.json.tmp")
    _remove(APP_DIR / "lock.json")
    _remove(APP_DIR / "background.png")
    shutil.rmtree(APP_DIR / "models", ignore_errors=True)
    for leftover in APP_DIR.glob("*.part"):
        _remove(leftover)
    try:
        APP_DIR.rmdir()  # only succeeds when nothing is left
    except OSError:
        pass
