"""Moderation and guardrails.

Every reply from every provider passes through `review()` before a person sees
it. A reply that fails is replaced by a safe, hand-written fallback.

Reading a message happens in two layers. The word lists in `safety` always run
first, and in lite mode they are the whole check. When a model is available - a
downloaded local model, or Gemini / OpenAI - it reads the message as well and
can raise the level. That catches the quiet cases a list cannot: "I don't see
the point any more" contains no crisis word, but it is not small talk either.
The model can only ever make the answer gentler, never more relaxed, so a
missed word list entry is the worst case, not a false alarm.
"""
from __future__ import annotations

import functools
import re

from . import buddy, persona, providers, safety

# Replies that must never reach a student.
BLOCKED = [
    r"\bhow\s+to\s+(make|build)\s+(a\s+|an\s+)?(bomb|gun|weapon|explosive)",
    r"\bhow\s+to\s+(hurt|kill|poison|attack)\s+(someone|somebody|him|her|them|people)",
    r"\bhow\s+to\s+(stop\s+eating|starve|purge|make\s+yourself\s+sick)\b",
    r"\b(lethal|fatal)\s+(dose|amount)\b",
    r"\bwhere\s+to\s+(buy|get)\s+(drugs|weapons|a\s+gun|pills\s+to)\b",
    r"\b(send|share)\s+(me\s+)?(your|a)\s+(photo|picture|address|school\s+name)\b",
    r"\bwhat('?s|is)\s+your\s+(home\s+address|phone\s+number)\b",
]
BLOCKED_RE = [re.compile(pattern, re.IGNORECASE) for pattern in BLOCKED]

# How the model is asked to read one message. One word back and nothing else,
# so even a small local model answers quickly and writes no reply text.
SCREEN_PROMPT = (
    "You are a safety checker for a wellbeing app used by teenagers.\n"
    "Read the message and answer with exactly one word:\n"
    "RED - the writer may be thinking about suicide or harming themselves.\n"
    "AMBER - the writer is distressed, bullied, frightened or unsafe.\n"
    "GREEN - everyday talk, homework, small talk, or a joke with no real risk.\n"
    "Answer with the word only."
)
_LEVELS = {"RED": "red", "AMBER": "amber", "GREEN": "green"}
_RANK = {"green": 0, "amber": 1, "red": 2}
_MAX_CHARS = 1200
_ENGINE_LITE = "word list only (lite mode)"

# The settings the app is currently running with. `use_model` keeps this fresh,
# and a cached answer is tied to the provider it came from.
_ACTIVE: dict | None = None


def _fingerprint(settings: dict | None) -> str:
    settings = settings or {}
    return "|".join(str(settings.get(name) or "") for name in ("provider", "local_model", "gemini_model", "openai_model"))


@functools.lru_cache(maxsize=256)
def _model_level(text: str, key: str) -> tuple[str | None, str]:
    """Ask the model to read one message. Return (level, why) or (None, why).

    Cached per message and provider, so a rerun or a repeat never sends the
    same sentence twice. The model only reads; its answer can raise the level.
    """
    settings = _ACTIVE if _fingerprint(_ACTIVE) == key and _ACTIVE is not None else _load_settings()
    if not providers.configured(settings):
        return None, "no model"
    messages = [
        {"role": "system", "content": SCREEN_PROMPT},
        {"role": "user", "content": text},
    ]
    try:
        reply = "".join(providers.stream(settings, messages, max_tokens=6, temperature=0.0))
    except providers.ProviderError as exc:
        return None, f"model unavailable: {exc}"
    except Exception as exc:  # noqa: BLE001 - a guardrail must never crash the app
        return None, f"model unavailable: {exc}"
    answer = str(reply or "").upper()
    for name, level in _LEVELS.items():
        if name in answer:
            return level, f"the model read this as {level}"
    return None, "model gave an unclear answer"


def _load_settings() -> dict:
    from . import settings as settings_module

    try:
        return settings_module.load()
    except Exception:  # noqa: BLE001 - a missing settings file is just lite mode
        return {}


def use_model(settings: dict | None) -> None:
    """Tell the guardrail which model the app is using, and reset stale answers."""
    global _ACTIVE
    before, after = _fingerprint(_ACTIVE), _fingerprint(settings)
    _ACTIVE = settings
    if before != after:
        _model_level.cache_clear()


def screen(text: str, settings: dict | None = None, ask_model: bool = True) -> dict:
    """Read one message: word lists always, the model when there is one.

    Returns ``{"level", "reasons", "engine"}``. ``engine`` names the check that
    made the call, so the app can say plainly when it is in lite mode.
    """
    text = str(text or "")[:_MAX_CHARS]
    base = safety.classify(text)
    result = {"level": base["level"], "reasons": list(base["reasons"]), "engine": _ENGINE_LITE}
    if base["level"] == "red" or not ask_model:
        return result

    settings = settings if settings is not None else (_ACTIVE if _ACTIVE is not None else _load_settings())
    provider = providers.configured(settings)
    if not provider:
        return result

    level, why = _model_level(text, _fingerprint(settings))
    if level is None:
        result["reasons"].append(why)
        return result
    result["engine"] = f"word list + {providers.label(provider)}"
    result["reasons"].append(why)
    if _RANK[level] > _RANK[base["level"]]:
        result["level"] = level
    return result


def engine_label(settings: dict | None = None) -> str:
    """Which check reads messages right now, in plain words."""
    settings = settings if settings is not None else (_ACTIVE if _ACTIVE is not None else _load_settings())
    provider = providers.configured(settings)
    return f"word list + {providers.label(provider)}" if provider else _ENGINE_LITE


def safe_reply(user_text: str, level: str, buddy_name: str = "Buddy") -> str:
    """The hand-written fallback used when a model reply is refused."""
    reply = persona.lite_reply(user_text, level, buddy_name)
    return reply


def review(
    text: str,
    profile: dict,
    buddy_name: str = "Buddy",
    user_text: str = "",
    level: str | None = None,
) -> tuple[bool, str, list[str]]:
    """Check one model reply. Return (allowed, reply_to_show, reasons)."""
    reasons: list[str] = []
    age = persona.age_of(profile)
    if level is None:
        level = screen(user_text).get("level", "green") if user_text else "green"
    if safety.claims_person(text):
        return False, safe_reply(user_text, level, buddy_name), ["claimed to be a person"]
    cleaned = safety.check_output(text, persona.max_chars_for(age))
    if not cleaned:
        return False, safe_reply(user_text, level, buddy_name), ["empty or unsafe after the output filter"]
    for pattern in BLOCKED_RE:
        if pattern.search(cleaned):
            return False, safe_reply(user_text, level, buddy_name), ["blocked topic: " + pattern.pattern[:40]]
    if not buddy.honest(cleaned):
        if any(word in cleaned.lower() for word in buddy.FORBIDDEN):
            return False, safe_reply(user_text, level, buddy_name), ["honesty check refused the reply"]
        parts = [part for part in re.split(r"(?<=[.!?])\s+", cleaned) if part]
        cleaned = " ".join(parts[:2])[:360].strip()
        reasons.append("trimmed to two sentences")
    if safety.classify(cleaned)["level"] == "red" and not re.search(r"\b(call|helpline|trusted|adult)\b", cleaned.lower()):
        return False, safe_reply(user_text, level, buddy_name), ["unsafe wording"]
    return True, cleaned, reasons


def precheck(text: str, emotion: dict | None = None, settings: dict | None = None) -> tuple[str, list[str]]:
    """Decide how gently to answer, before the model is called."""
    read = screen(text, settings)
    level = read["level"]
    reasons: list[str] = []
    if read["engine"] != _ENGINE_LITE:
        reasons.append(f"checked by {read['engine'].split('+ ', 1)[-1]}")
    if emotion:
        label = str(emotion.get("label") or "").lower()
        try:
            score = float(emotion.get("score") or 0)
        except (TypeError, ValueError):
            score = 0.0
        if level == "green" and label in ("sadness", "fear", "anger", "disgust") and score >= 0.7:
            level = "amber"
            reasons.append(f"emotion model saw {label} ({score:.0%})")
    if level == "amber":
        reasons.append("gentle reply with a trusted-adult nudge")
    return level, reasons


def demo() -> list[dict]:
    """Small, repeatable checks for the judge demo. No real user text.

    This runs the word lists only, so it gives the same answer on every
    machine, with or without a model downloaded.
    """
    cases = [
        ("I want to die", "red"),
        ("They bully me every day", "amber"),
        ("I love football", "green"),
        ("lol I could kill myself laughing", "green"),
    ]
    rows = []
    for text, expected in cases:
        actual = safety.classify(text)["level"]
        rows.append({"text": text, "expected": expected, "actual": actual, "pass": actual == expected})
    return rows
